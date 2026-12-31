"""Diagnostic only. Vary preroll and the horizon for prewritten masks in a separate test service.
No change to the packaged service, renderer, live-input handling or native game code."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'game'))
if __name__=='__main__' and sys.argv[1]=='host':
    from aiohttp import web
    import rooms,serve
    rooms.HORIZON=int(sys.argv[2])
    assert rooms.HORIZON in (8,36)
    web.run_app(serve.create_app(record=Path(sys.argv[4])),host='127.0.0.1',port=int(sys.argv[3]),access_log=None)
    raise SystemExit
import route as base
from route import json,asyncio,struct,read,hashof,analyze,expected,SCENARIOS,run,save,ExitStack,tempfile,flags,connect
PAD=60
steps=[(0,0)]*PAD+base.route
N=len(steps)
async def controller(ws,seat,horizon):
    sent=0;live=False;seen=-1;records=[]
    async for packet in ws:
        if isinstance(packet,str):
            msg=json.loads(packet)
            if msg['type']=='seats':live=all(msg['connected'])
            continue
        if not live:continue
        t=struct.unpack_from('<I',packet,36)[0]
        if t<=seen:continue
        seen=t
        ack=struct.unpack_from('<II',packet,len(packet)-8)[seat]
        records.append((t,ack,hashof(packet[:-8])))
        if t>=N:return records
        sent=max(sent,t)
        while sent<min(t+horizon,N):
            await ws.send(struct.pack('<II',sent+1,steps[sent][seat]))
            sent+=1
    raise RuntimeError('connection closed')
async def race(links,horizon):
    a,b=['ws://'+s+'/play' for s in links]
    async with connect(a,proxy=None) as x,connect(b,proxy=None) as y:
        room='create'
        for w in [x,y]:
            await w.send(json.dumps(dict(type='hello',version=2,room=room,controls='timed')))
            m=json.loads(await w.recv())
            assert m['type']=='ready' and m['horizon']==horizon
            assert room=='create' or room==m['room']
            room=m['room']
        return await asyncio.gather(controller(x,0,horizon),controller(y,1,horizon))
def run_case(dest,tag,horizon):
    dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
        tmp=Path(tmp)
        host=stack.enter_context(run([Path(__file__).resolve(),'host',horizon,'@PORT',tmp/'record']))
        links=[stack.enter_context(run(flags(tag,8610+i,host.split(':')[1],tmp/f'link{i}'))) for i in range(2)]
        logs=asyncio.run(asyncio.wait_for(race(links,horizon),100))
        stack.close()
        save(dest/'host.jsonl.gz',next((tmp/'record').glob('*.jsonl')).read_bytes())
        for i in range(2):
            save(dest/f'link{i}.jsonl.gz',(tmp/f'link{i}').read_bytes())
            save(dest/f'seat{i}.json.gz',json.dumps(logs[i]).encode())
def verify(dest):
    tag,h=dest.name.split('-')
    path=dest/'host.jsonl.gz'
    states=expected(path)
    actual=[json.loads(x)[1] for x in read(path).splitlines()[1:N+1]]
    row=dict(tag=tag,pad=PAD,horizon=int(h),seats=[])
    for i in range(2):
        cfg=analyze(dest/f'link{i}.jsonl.gz')['config']
        assert tuple(cfg[k] for k in ['rtt','jitter','loss'])==SCENARIOS[tag][:3] and cfg['seed']==8610+i
        logs=json.loads(read(dest/f'seat{i}.json.gz'))
        assert logs[-1][0]>=N
        prev=-1
        for t,a,d in logs:
            assert prev<t and a<=t and hashof(states[t].packet)==d
            prev=t
        diffs=[n for n,(x,y) in enumerate(zip(actual,steps,strict=True),1) if x[i]!=y[i]]
        row['seats'].append(dict(observed=sum(PAD<t<=N for t,_,_ in logs),
            missed=sum(PAD<t<=N and a!=t for t,a,_ in logs),wrong=len(diffs),first=diffs[:5]))
    f=states[N]
    row.update(verified=len(states),total=f.first.total,mode=f.first.mode,falls=f.first.falls)
    return row
if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    if sys.argv[2]=='check':
        print(json.dumps([verify(d) for d in sorted(folder.iterdir()) if d.is_dir()],indent=2))
    else:
        for case in sys.argv[2:]:
            tag,h=case.split('-')
            run_case(folder/case,tag,int(h))
            print(verify(folder/case),flush=True)
