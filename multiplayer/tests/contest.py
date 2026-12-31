"""Independent live-input challenge for the Duet server using two WebSockets.

Uses the ordinary immediate-input API. No browser scripting, scheduled-input
mode, scoring commands or worker state edits. A fresh worker replays accepted
controls and compares every delivered world state to the receipts.
"""
from __future__ import annotations
import argparse, asyncio, base64, contextlib, gzip, hashlib, json
from pathlib import Path
import re
import socket, statistics, struct, subprocess, sys, tempfile, time

from websockets.asyncio.client import connect
ROOT=Path(__file__).resolve().parents[1]
GAME=ROOT/'game'
WORKER=GAME/'server/duet'
CLOCK=time.perf_counter_ns
U32=struct.Struct('<I')
PAIR=struct.Struct('<II')
SHA=lambda b:hashlib.sha256(b).hexdigest()
now=lambda:(CLOCK()-origin)//1000
origin=CLOCK()

def observed(frame):
    """Return tick, stage, bits, scores, P1 X and Z from a DUO1 body."""
    magic,n,m,bits,left,right=struct.unpack_from('<4s5I',frame)
    assert magic==b'DUO1' and n+m+24==len(frame) and min(n,m)>=32
    assert frame[24:28]==frame[24+n:28+n]==b'S3D1'
    assert frame[28:40]==frame[28+n:40+n] and bits.bit_count()==left+right
    x,_,z=struct.unpack_from('<3i',frame,40)
    return U32.unpack_from(frame,36)[0],frame[29],bits,(left,right),x,z

def replay(masks):
    """Read exactly one startup snapshot and one per pair of masks."""
    raw=subprocess.run([WORKER],input=b''.join(PAIR.pack(*m) for m in masks),
                       capture_output=True,timeout=20,check=True).stdout
    offset=0
    packets=[]
    for i in range(len(masks)+1):
        n,=U32.unpack_from(raw,offset);offset+=4
        body=raw[offset:offset+n];offset+=n
        assert observed(body)[0]==i
        packets.append(body)
    assert offset==len(raw)
    return packets

@contextlib.contextmanager
def service(tmp):
    """Launch the unchanged game service on loopback with its test recorder."""
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
    with subprocess.Popen([sys.executable,'-B',str(GAME/'serve.py'),'--game-only',
                           '--port',str(port),'--record',str(tmp)],stdout=subprocess.DEVNULL) as proc:
        try:
            for i in range(100):
                if proc.poll() is not None:raise RuntimeError('Server stopped')
                try:
                    with socket.create_connection(('127.0.0.1',port),timeout=.15):break
                except OSError:time.sleep(.04)
            else:raise TimeoutError('Server start')
            yield port
        finally:
            proc.terminate();proc.wait(timeout=5)

class Seat:
    def __init__(self,ws,num):
        self.ws,self.num=ws,num
        self.active=False
        self.incoming=[]
        self.outgoing=[]
        self.frame=(-1,-1,0,(0,0),0,0)
        self.mask=0

    async def listen(self):
        async for p in self.ws:
            t=now()
            if isinstance(p,str):
                r=json.loads(p)
                if r['type']=='seats':self.active=all(r['connected'])
                else:raise RuntimeError(r['type'])
                continue
            self.frame=observed(p[:-8])
            self.incoming.append([t,base64.b64encode(p).decode()])

    async def send(self,mask):
        self.mask=mask;seq=len(self.outgoing)+1
        self.outgoing.append([now(),seq,mask])
        await self.ws.send(PAIR.pack(seq,mask))
        return seq

    async def refresh(self):
        while True:
            await asyncio.sleep(.04)
            if self.active and self.outgoing and now()-self.outgoing[-1][0]>=165000:
                await self.send(self.mask)

async def join(stack,port,seat,room):
    ws=await stack.enter_async_context(connect(f'ws://127.0.0.1:{port}/play',
                         proxy=None,compression=None,ping_interval=None,max_queue=512))
    await ws.send(json.dumps(dict(type='hello',version=2,room=room)))
    r=json.loads(await ws.recv())
    assert r['type']=='ready' and r['seat']==seat and not r['horizon']
    return Seat(ws,seat),r['room']

async def until(condition,seconds=6):
    async with asyncio.timeout(seconds):
        while not condition():await asyncio.sleep(.001)

async def play(a,b,count,early_gate=False):
    await until(lambda: a.active and b.active and min(a.frame[0],b.frame[0])>0)
    await b.send(0)
    await a.send(5)
    await until(lambda:a.frame[4]<=(early_gate or -2950))
    await a.send(4)
    await until(lambda:a.frame[5]>=3100)
    await a.send(20)
    await asyncio.sleep(.50 if early_gate else .05)
    await a.send(4)
    try:await until(lambda:a.frame[1]==0)
    except TimeoutError:
        print("P1 gate / final state",a.frame,file=sys.stderr)
        raise
    await a.send(0)
    await until(lambda:b.frame[1]==0)
    attempts=[]
    for index in range(count):
        # Re-enter with repeated R taps so all races have the same launch pads.
        reset=await a.send(32)
        await asyncio.sleep(.05);await a.send(0)
        await asyncio.sleep(.65)
        await until(lambda: a.frame[2]==b.frame[2]==0)
        assert a.frame[1]==b.frame[1]==0
        early=await b.send(4)
        await asyncio.sleep(.150)
        late=await a.send(4)
        await until(lambda:a.frame[2]==2)
        first=a.frame[0]
        await asyncio.sleep(.22)
        await a.send(0);await b.send(0)
        await until(lambda:b.frame[2]==2)
        assert a.frame[3]==b.frame[3]
        attempts.append([reset,late,early,first])
        await asyncio.sleep(.45)
    return attempts

async def session(ports,count,early_gate=False):
    async with contextlib.AsyncExitStack() as stack:
        a,code=await join(stack,ports[0],0,'create')
        b,_=await join(stack,ports[1],1,code)
        tasks=[asyncio.create_task(f()) for s in [a,b] for f in [s.listen,s.refresh]]
        try:
            attempts=await play(a,b,count,early_gate)
        finally:
            for task in tasks:task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
        for s in [a,b]:
            await s.ws.send('{"type":"leave"}')
        return dict(rx=[a.incoming,b.incoming],tx=[a.outgoing,b.outgoing],attempts=attempts)

def pct(v,p):return sorted(v)[max(0,(len(v)*p+99)//100-1)]

def summary(v):
    return dict(n=len(v),lo=round(min(v),3),median=round(statistics.median(v),3),
                p95=round(pct(v,95),3),hi=round(max(v),3))

def analyse(data):
    for component in ['serve.py','rooms.py','server/duet']:
        assert SHA((GAME/component).read_bytes())==data['versions'][component]
    logs=data['room'];masks=[r[1] for r in logs[1:]]
    frames=replay(masks)
    assert logs[0][1] is None
    for i,(t,_,digest) in enumerate(logs):
        assert i==t and SHA(frames[i])==digest
    maps=[];parts=[]
    for seat,rx in enumerate(data['rx']):
        by_tick={};last=-1;seq=-1;acks=[];sent=data['tx'][seat]
        for ts,b64 in rx:
            msg=base64.b64decode(b64,validate=True)
            tick=observed(msg[:-8])[0]
            assert tick>=last and msg[:-8]==frames[tick]
            ack=PAIR.unpack_from(msg,len(msg)-8)[seat]
            assert ack>=seq
            if ack and ack>seq:
                before,check,mask=sent[ack-1]
                assert check==ack and ts>=before and logs[tick][1][seat]==mask
                acks.append((ts-before)/1000)
            by_tick.setdefault(tick,(ts,msg));last=tick;seq=ack
        gaps=[(z[0]-y[0])/1000 for y,z in zip(rx,rx[1:])]
        parts.append(dict(unique_ticks=len(by_tick),missing_within_span=last-min(by_tick)+1-len(by_tick),
                          controls_sent=len(sent),ack_observed_ms=summary(acks),
                          receive_gap_ms=summary(gaps),gaps_over_100ms=sum(g>100 for g in gaps)))
        maps.append(by_tick)
    common=sorted(maps[0].keys() & maps[1].keys())
    assert len(common)>200 and all(maps[0][k][1][:-8]==maps[1][k][1][:-8] for k in common)
    skew=[(maps[1][k][0]-maps[0][k][0])/1000 for k in common]
    path={}
    if data['profile']!='direct':
        from linkcheck import check
        both=data['profile'].endswith('-both')
        flows=2 if both else 1
        path=check(data['link'],flow=flows,flows=flows)
        if both:
            other=check(data['link'],flow=1,flows=flows)
            assert len(other['up'].pop('controls'))==len(data['tx'][0])
            other['down'].pop('controls')
            path['p1']=other
        controls=path['up'].pop('controls');path['down'].pop('controls')
        assert len(controls)==len(data['tx'][1])
        assert data['link_sha256']==SHA((ROOT/'net/link.py').read_bytes()),'Source has changed'
    if path:
        plan=data['link'][0]
        expected_link={'clean':(0,0,0),'home':(40,5,.5),'fixed':(100,0,0),
                       'mobile':(100,20,2),'rough':(180,40,5)}[data['profile'].removesuffix('-both')]
        assert tuple(plan[k] for k in ['rtt','jitter','loss'])==expected_link
        assert plan['seed']==data['seed']
    races=[]
    for reset,s0,s1,seen in data['attempts']:
        def tick_for(seat,seq):
            return next(k for k in common if PAIR.unpack_from(maps[seat][k][1],len(maps[seat][k][1])-8)[seat]==seq)
        anchor=tick_for(0,reset)
        start=[next(t for t,m,_ in logs if t>anchor and m[i]&4) for i in (0,1)]
        actual=next(t for t in range(anchor,seen+1) if observed(frames[t])[2])
        award=observed(frames[actual])[3]
        assert actual in common and seen>=actual and observed(frames[actual])[2]==2
        # Hold the observed launch command through a solo pickup. The real
        # slower player can release after the winner takes the crystal. Verify
        # the solo inputs up through that first award against both real streams.
        assert logs[anchor][1]==[32,0]
        ack_offsets=[]
        for i,seq in enumerate((s0,s1)):
            assert all(logs[t][1][i]==(4 if t>=start[i] else 0) for t in range(anchor+1,actual+1)
                       if not (i==0 and t<start[i] and logs[t][1][0]==32))
            first=maps[i][start[i]][1]
            ack=PAIR.unpack_from(first,len(first)-8)[i]
            assert ack>=seq and all(m==4 for _,_,m in data['tx'][i][seq-1:ack])
            ack_offsets.append(ack-seq)
        individual=[]
        for i in range(2):
            solo=masks[:start[i]-1]+[[4,0] if i==0 else [0,4]]*120
            solo=[m if t<=anchor else [m[0],0] if i==0 else [0,m[1]] for t,m in enumerate(solo,1)]
            lone=replay(solo)
            arrival=next((t for t in range(anchor,len(lone)) if observed(lone[t])[2]),None)
            assert arrival is not None and observed(lone[arrival])[3][i]==1
            individual.append(arrival)
        check=[v if v is not None else len(frames) for v in individual]
        expected=0 if check[0]<=check[1] else 1
        assert min(check)==actual and award[expected]==1 and sum(award)==1
        lead=(data['tx'][0][s0-1][0]-data['tx'][1][s1-1][0])/1000
        races.append(dict(start_tick=start,p2_sent_earlier_ms=round(lead,3),p2_server_lead_ticks=start[0]-start[1],
                          superseded_starts=ack_offsets,solo_held_pickup_tick=individual,team_tick=actual,poll_lag_ticks=seen-actual,credited_seat=expected+1))
        if path:
            num,ms,attempt=controls[s1-1]
            races[-1].update(p2_seq=s1,link_segment=num,link_release_ms=ms,link_attempt=attempt)
    return dict(profile=data['profile'],early_gate=data.get('early_gate'),seed=data['seed'],run_versions=data['versions'],link=path,
                native_states=len(frames),common_states=len(common),paired_receive_skew_p2_minus_p1_ms=summary(skew),seats=parts,races=races)

@contextlib.asynccontextmanager
async def path_for(port,name,seed,folder):
    if name=='direct':
        yield port
        return
    log=folder/(name+'-'+str(seed)+'.log')
    if log.exists():raise FileExistsError(log)
    baseline=name.removesuffix('-both')
    settings=['--profile',baseline] if baseline!='fixed' else ['--profile','clean','--rtt','100']
    proc=await asyncio.create_subprocess_exec(sys.executable,'-B',str(ROOT/'net/link.py'),
           '--listen','0','--target',str(port),*settings,'--seed',str(seed),
           '--log',str(log),stdout=asyncio.subprocess.PIPE)
    try:
        greeting=await asyncio.wait_for(proc.stdout.readline(),10)
        address=re.search(rb'http://127[.]0[.]0[.]1:([0-9]+)/',greeting)
        if not address:raise RuntimeError('Link setup failed')
        yield int(address[1])
    finally:
        proc.terminate()
        await asyncio.wait_for(proc.wait(),5)

async def record(profile,seed,count,out,early_gate=False):
    with tempfile.TemporaryDirectory() as tmp:
        with service(tmp) as port:
            async with path_for(port,profile,seed,out.parent) as path:
                data=await session([path if profile.endswith('-both') else port,path],count,early_gate)
                if early_gate:data["early_gate"]=early_gate
                await asyncio.sleep(.1)
        log,=Path(tmp).glob('*.jsonl')
        data['room']=[json.loads(s) for s in log.read_text().splitlines()]
    if profile!='direct':
        path=out.parent/(profile+'-'+str(seed)+'.log')
        data['link']=[json.loads(line) for line in path.read_text().splitlines()]
        path.unlink()
        data['link_sha256']=SHA((ROOT/'net/link.py').read_bytes())
    import websockets
    data.update(profile=profile,seed=seed,versions=dict(python=sys.version.split()[0],websockets=websockets.__version__,
              **{f:SHA((GAME/f).read_bytes()) for f in ['serve.py','rooms.py','server/duet']}))
    out.write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0))
    return data

if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions for the challenge')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('capture',type=Path);p.add_argument('--record',metavar='PROFILE')
    p.add_argument('--count',type=int,default=4);p.add_argument('--seed',type=int,default=2981)
    p.add_argument('--early-gate',type=int,help='Negative X threshold to start turning earlier and hold jump longer during setup only')
    a=p.parse_args()
    if a.record:
        if a.capture.exists():raise FileExistsError(a.capture)
        data=asyncio.run(record(a.record,a.seed,a.count,a.capture,a.early_gate))
    else:data=json.loads(gzip.decompress(a.capture.read_bytes()))
    print(json.dumps(analyse(data),indent=2))
