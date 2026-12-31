"""Exercise the Duet transport using known binary payloads in both directions.

Runs solely on loopback. The endpoint is a synthetic byte fixture and makes
no gameplay or rendering claim. Keeps compact traces for independent readback.
"""
import argparse
import asyncio
from contextlib import suppress
import gzip
import hashlib
import json
import math
from pathlib import Path
import platform
import random
import struct
import sys
import tempfile
import time
import websockets
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from analyze import analyze,check
from link import Link,Log,Plan,Faults,PROFILES,LOOPBACK,WINDOW,SEGMENT

SIZES=[0,1,7,8,32,125,126,127,400,512,1192,1196,1198,1199,1200,1201,2379,2656,32768,65535]
SEED=64
DUPLEX=[('clean',PROFILES['clean'],None),
        ('delay',(80,0,0),None),
        ('jitter',(80,16,0),None),
        ('loss',(80,0,2),None),
        ('mobile',PROFILES['mobile'],None),
        ('rough',PROFILES['rough'],None),
        ('repeat',PROFILES['rough'],None),
        ('burst',(40,5,0),Faults(burst_at=26,burst_count=5,burst_direction='both')),
        ('blackout',(40,5,0),Faults(blackout_at=160,blackout_ms=350,blackout_direction='down')),
        ('cutoff',(0,0,100),None)]


def data(seed):
    rng=random.Random(seed)
    sizes=[rng.randrange(150,551) for _ in range(120)]+SIZES+[rng.randrange(150,551) for _ in range(60)]
    return [rng.randbytes(n) for n in sizes]


def digest(blocks):
    h=hashlib.sha256()
    for block in blocks:
        h.update(struct.pack('<I',len(block)))
        h.update(block)
    return h.hexdigest()


def compress(raw,path):
    path.write_bytes(gzip.compress(raw,mtime=0))


def outlines(trace):
    # Compare only first-attempt decisions, never the timer-dependent recovery schedule.
    lines=[json.loads(line) for line in gzip.decompress(trace.read_bytes()).splitlines()]
    shape=sorted((r['direction'],r['seq'],r['delay_ms'],r['selected'])
                 for r in lines if r['event']=='send' and not r['ack'] and r['attempt']==1)
    return hashlib.sha256(json.dumps(shape).encode()).hexdigest()


async def trial(root,name,values,faults):
    cutoff=name=='cutoff'
    inputs,outputs=data(811),data(912)
    received=[]
    returned=[]
    closed=asyncio.Event()
    plan=Plan(*values,SEED)
    began=time.monotonic()
    path=root/(name+'.jsonl')
    log=Log(path)
    log('start',profile=name,**vars(plan),timeout_ms=plan.timeout,segment=SEGMENT,window=WINDOW,
        **(dict(faults=vars(faults)) if faults else {}))

    async def echo(ws):
        try:
            async for item in ws:
                received.append(item)
                await ws.send(outputs[len(received)-1])
        except ConnectionClosed:
            if not cutoff:
                raise
        finally:
            closed.set()

    async with serve(echo,LOOPBACK,0,compression=None,ping_interval=None,max_queue=512) as upstream:
        proxy=Link(upstream.sockets[0].getsockname()[1],plan,log,faults)
        async with await asyncio.start_server(proxy.handle,LOOPBACK,0) as listeners:
            address='ws://'+LOOPBACK+':'+str(listeners.sockets[0].getsockname()[1])+'/play'
            async with connect(address,compression=None,proxy=None,ping_interval=None,max_queue=512) as sock:
                if cutoff:
                    await sock.send(b'pending')
                    with suppress(ConnectionClosed):
                        returned.append(await sock.recv())
                    check(not received and not returned,'Cutoff leaked bytes')
                else:
                    for i,block in enumerate(inputs):
                        await sock.send(block)
                        if i<120:
                            await asyncio.sleep(.003)
                    for _ in outputs:
                        returned.append(await sock.recv())
            await asyncio.wait_for(closed.wait(),5)
        await proxy.stop()
        log('stop',flows=proxy.flows)
        log.close()
    if not cutoff:
        check(received==inputs,'Host did not get byte-exact sequence')
        check(returned==outputs,'Client did not get byte-exact sequence')
    zipped=root/(name+'.jsonl.gz')
    compress(path.read_bytes(),zipped)
    path.unlink()
    recording=analyze(zipped)
    check(len(recording['directions'])==2,'Expected a single duplex test')
    d={x['direction']:x for x in recording['directions']}
    if cutoff:
        check(d['up']['data_drops']==8 and d['up']['delivered']==0,'Cutoff did not exhaust eight attempts')
        check(any(r['reason']=='TimeoutError' for r in recording['end_events']),'Missing timeout')
    else:
        for leg in d.values():
            check(leg['delivered']>=len(inputs),'Truncated run')
            check(leg['first_data_drops']==leg['recovered_first_drops'],'Unrecovered first drop')
            check(leg['unreleased_at_end']==0,'Unexpected undelivered segments')
            if name=='burst':
                check(leg['first_data_drops']==5,'Unexpected burst cardinality')
        if name=='blackout':
            check(d['down']['loss_by_cause'].get('blackout_data',0)>0,'Missing downlink drops')
            check(d['up']['loss_by_cause'].get('blackout_ack',0)>0,'Missing return ACK drops')
            check(d['up']['data_drops']==0 and d['down']['ack_drops']==0,'Blackout hit wrong direction')
    return dict(test=name,elapsed_s=round(time.monotonic()-began,4),
                payloads=[dict(direction=k,count=len(items),size=sum(map(len,items)),digest=digest(items))
                          for k,items in [('up',received),('down',returned)]],
                primary_draw_sha256=outlines(zipped),trace_sha256=hashlib.sha256(zipped.read_bytes()).hexdigest(),
                audit=recording)


def negatives(root):
    """Ensure the analyzer rejects four altered copies of one evidence trace."""
    raw=gzip.decompress((root/'loss.jsonl.gz').read_bytes())
    rejected={}
    with tempfile.TemporaryDirectory() as tmp:
        for test in ('draw','release','drop','size'):
            rows=[json.loads(line) for line in raw.splitlines()]
            if test=='draw':
                x=next(r for r in rows if r['event']=='send')
                x['selected']=not x['selected']
            elif test=='drop':
                x=next(r for r in rows if r['event']=='drop')
                rows.remove(x)
            elif test=='release':
                x=next(r for r in rows if r['event']=='deliver')
                x['seq']+=1
            else:
                x=next(r for r in rows if r['event']=='deliver')
                x['bytes']+=1
            target=Path(tmp)/'test.jsonl'
            target.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            try:
                analyze(target)
            except ValueError as err:
                rejected[test]=str(err)
            else:
                raise AssertionError('Accepted altered evidence '+test)
    return rejected


def verify(root,record):
    tests=record['runs']
    check(record['rejected']==negatives(root),'Negative-control outcomes changed')
    check([x['test'] for x in tests]==[x[0] for x in DUPLEX],'Unexpected case order')
    for x in tests:
        path=root/(x['test']+'.jsonl.gz')
        check(x['trace_sha256']==hashlib.sha256(path.read_bytes()).hexdigest(),'Trace digest changed')
        check(x['audit']==analyze(path),'Audit output changed')
        check(x['primary_draw_sha256']==outlines(path),'First-attempt draws changed')
        for expected,stream in zip([811,912],x['payloads']):
            blocks=[] if x['test']=='cutoff' else data(expected)
            check(stream['digest']==digest(blocks),'Payload digest changed')
            check(stream['count']==len(blocks) and stream['size']==sum(map(len,blocks)),'Payload length changed')
    check(tests[5]['primary_draw_sha256']==tests[6]['primary_draw_sha256'],'Seeded first-attempt decisions differed')


async def run(root):
    root.mkdir(parents=True)
    trials=[]
    for case in DUPLEX:
        print(case[0],file=sys.stderr,flush=True)
        trials.append(await asyncio.wait_for(trial(root,*case),45))
    record=dict(os=platform.platform(),python=platform.python_version(),websockets=websockets.__version__,
                seed=SEED,runs=trials,rejected=negatives(root))
    verify(root,record)
    (root/'control.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--readback',action='store_true')
    args=p.parse_args()
    if args.readback:
        verify(args.output,json.loads((args.output/'control.json').read_text()))
    else:
        asyncio.run(run(args.output))
    print('Transport controls verified')
