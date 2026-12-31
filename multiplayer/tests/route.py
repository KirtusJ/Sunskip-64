"""Two scheduled controllers requesting up to eight future ticks, mirroring game/proof/pilot.js.
This is a deterministic route stressor. It does not predict human inputs."""
import asyncio,gzip,sys,struct,json,tempfile,hashlib
from contextlib import ExitStack
from pathlib import Path
from websockets.asyncio.client import connect
from scenarios import ROOT,flags,SCENARIOS
from analyze_runs import expected,read,analyze,hashof
from world import TEAM,expand
sys.path.insert(0,str(ROOT/'game/qa'))
from flight import run
route=expand(TEAM,2)
N=len(route)
assert N==4204
def save(path,data):
    path.write_bytes(gzip.compress(data,compresslevel=6,mtime=0))
async def enter(ws,room):
    await ws.send(json.dumps(dict(type='hello',version=2,room=room,controls='timed')))
    m=json.loads(await ws.recv())
    assert m['type']=='ready' and m['horizon']==8,m.get('type')
    return m['room']
async def pilot(ws,seat):
    sent=0;live=False;seen=-1;records=[]
    async for packet in ws:
        if isinstance(packet,str):
            m=json.loads(packet)
            if m['type']=='seats':live=all(m['connected'])
            continue
        if not live: continue
        tick=struct.unpack_from('<I',packet,36)[0]
        if tick<=seen:continue
        seen=tick
        ack=struct.unpack_from('<II',packet,len(packet)-8)[seat]
        records.append([tick,ack,hashof(packet[:-8])])
        if tick>=N:return records
        sent=max(sent,tick)
        while sent<min(tick+8,N):
            await ws.send(struct.pack('<II',sent+1,route[sent][seat]))
            sent+=1
    raise RuntimeError('controller disconnected')
async def race(endpoints):
    a,b=['ws://'+x+'/play' for x in endpoints]
    async with connect(a,proxy=None) as ws1,connect(b,proxy=None) as ws2:
        room=await enter(ws1,'create')
        assert await enter(ws2,room)==room
        return await asyncio.gather(pilot(ws1,0),pilot(ws2,1))
def record(dest,tag,seed):
    dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
        tmp=Path(tmp)
        host=stack.enter_context(run([ROOT/'game/serve.py','--port','@PORT','--record',tmp/'record']))
        links=[stack.enter_context(run(flags(tag,seed+i,host.split(':')[1],tmp/f'link{i}'))) for i in range(2)]
        logs=asyncio.run(asyncio.wait_for(race(links),95))
        stack.close()
        save(dest/'host.jsonl.gz',next((tmp/'record').glob('*.jsonl')).read_bytes())
        for i in range(2):
            save(dest/f'link{i}.jsonl.gz',(tmp/f'link{i}').read_bytes())
            save(dest/f'seat{i}.json.gz',json.dumps(logs[i]).encode())
def check(dest):
    path=dest/'host.jsonl.gz'
    states=expected(path)
    planned=route
    actual=[json.loads(x)[1] for x in read(path).splitlines()[1:N+1]]
    assert len(actual)==N
    summary={'profile':dest.name,'seats':[]}
    for i in range(2):
        net=analyze(dest/f'link{i}.jsonl.gz')
        cfg=net['config']
        assert tuple(cfg[k] for k in ['rtt','jitter','loss'])==SCENARIOS[dest.name][:3]
        logs=json.loads(read(dest/f'seat{i}.json.gz'))
        assert logs[-1][0]>=N
        prev=-1
        for t,ack,digest in logs:
            assert prev<t and ack<=t and hashof(states[t].packet)==digest
            prev=t
        late=[t for t,ack,_ in logs if 1<=t<=N and ack!=t]
        diff=[j+1 for j,(x,y) in enumerate(zip(planned,actual,strict=True)) if x[i]!=y[i]]
        summary['seats'].append(dict(seed=cfg['seed'],observed=sum(1<=t<=N for t,_,_ in logs),ack_behind=len(late),
         first_behind=late[:5],wrong_mask=len(diff),first_different=diff[:5]))
    f=states[N]
    summary.update(verified=len(states),total=f.first.total,mode=f.first.mode,stage=f.first.stage,falls=f.first.falls)
    return summary
if __name__=='__main__':
    base=Path(sys.argv[1]).resolve()
    if sys.argv[2]=='check':
        rows=[check(x) for x in sorted(base.iterdir()) if x.is_dir()]
        print(json.dumps(rows,indent=2))
    else:
        for tag in sys.argv[2:]:
            record(base/tag,tag,8610)
            print(check(base/tag),flush=True)
