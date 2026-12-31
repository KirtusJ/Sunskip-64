"""Verify actual game state and summarize transfer, receipt and composite timing."""
from pathlib import Path
import gzip,json,sys,hashlib,struct,math,statistics,os
from collections import defaultdict
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'game/proof'),str(ROOT/'net')]
from world import frames
from analyze import analyze,quantiles
WORKER=ROOT/'game/server'/('duet.exe' if os.name=='nt' else 'duet')
def read(f):return gzip.decompress(f.read_bytes())
def hashof(b):return hashlib.sha256(b).hexdigest()
def expected(path):
    rows=[json.loads(x) for x in read(path).splitlines()]
    assert rows[0][:2]==[0,None]
    correct=[]
    for f,r in zip(frames(WORKER,[x[1] for x in rows[1:]]),rows,strict=True):
        assert f.first.tick==r[0] and hashof(f.packet)==r[2]
        correct.append(f)
    return correct
def checkbytes(path,truth):
    raw=read(path);i=0;seen=set();last=-1
    while i<len(raw):
        n=struct.unpack_from('<I',raw,i)[0];i+=4
        t=struct.unpack_from('<I',raw,i+36)[0]
        assert t>last and truth[t].packet==raw[i:i+n]
        seen.add(t);last=t;i+=n
    assert i==len(raw)
    return seen
def first(xs,pred):
    return next((x for x in xs if pred(x)),None)
def delta(row,t):return round(row[0]-t,3) if row else None
def analyze_run(path):
    measure=json.loads(read(path/'measure.json.gz'))
    assert not measure['errors'] and measure['link_sha']==hashof((ROOT/'net/link.py').read_bytes())
    expected_frames=expected(path/'host.jsonl.gz')
    ts=[checkbytes(path/f'p{i}.bin.gz',expected_frames) for i in (1,2)]
    net=analyze(path/'link.jsonl.gz')
    assert net['flows']==1
    cfg=net['config'];assert measure['params'][:3]==[cfg[k] for k in ['rtt','jitter','loss']]
    assert cfg['seed']==measure['seed']
    a,b=measure['pages']
    for i,p in enumerate([a,b]):
        assert p['seat']==i and p['joins']==1 and not p['closes']
        for field in ['draws','arrivals']:
            for _,tick,ack,gold,teal in p[field]:
                f=expected_frames[tick]
                assert f.first.y==gold and f.second.y==teal and tick in ts[i]
    jumps=[r for r in b['sends'] if r[2]&16]
    # Match each press to its own native airborne interval. Do not censor late
    # arrivals when a later press has already been sent. Fail closed on an ambiguous pairing.
    leaps=[t for t in range(1,len(expected_frames)) if expected_frames[t].second.y>0 and expected_frames[t-1].second.y==0]
    applied=[json.loads(line)[1][1] for line in read(path/'host.jsonl.gz').splitlines()[1:]]
    rising=[t+1 for t,m in enumerate(applied) if m&16 and (not t or not applied[t-1]&16)]
    assert rising==leaps and len(leaps)==len(jumps)==measure['count'],(path,len(jumps),rising,leaps)
    samples=[]
    for i,(start,seq,mask) in enumerate(jumps):
        end=jumps[i+1][0] if i+1<len(jumps) else float('inf')
        onset=leaps[i]
        stop=onset
        while stop<len(expected_frames) and expected_frames[stop].second.y>0:stop+=1
        ack=first(b['arrivals'],lambda x:x[0]>=start and x[2]>=seq)
        assert ack and onset<=ack[1]<stop
        own=first(b['draws'],lambda x:onset<=x[1]<stop)
        peer=any(onset<=r[1]<stop for r in a['draws'])
        if own:assert own[2]>=seq and own[0]>=ack[0]
        samples.append(dict(seq=seq,tick=onset,end_exclusive=stop,ack=delta(ack,start),air=delta(own,start),
                            peer=peer,after_next=bool(own and own[0]>=end)))
    start=jumps[0][0]-100;end=jumps[-1][0]+1200
    def intervals(source):
        points=[x[0] for x in source if start<=x[0]<=end]
        return [round(q-p,3) for p,q in zip(points,points[1:])]
    dc=intervals(b['draws']);rc=intervals(b['arrivals'])
    both=ts[0]&ts[1]
    return dict(tag=measure['tag'],seed=measure['seed'],profile=measure['params'],
        verified=len(expected_frames),matched=len(both),first=min(both),last=max(both),
        received=list(map(len,ts)),server_jumps=len(leaps),jump_ticks=leaps,samples=samples,
        gold_draws=len(a['draws']),teal_draws=len(b['draws']),composite_gap=quantiles(dc),
        arrival_gap=quantiles(rc),gaps_over_100=sum(g>100 for g in dc),net=net['directions'])
def summarize(results):
    tags=defaultdict(list)
    for r in results:tags[r['tag']].append(r)
    out={}
    for tag,rs in tags.items():
        samples=[x for r in rs for x in r['samples']]
        def total(key):return sum(r[key] for r in rs)
        def transport(key):return sum(d[key] for r in rs for d in r['net'])
        out[tag]=dict(n=len(rs),attempts=len(samples),profile=rs[0]['profile'],air=quantiles([v['air'] for v in samples if v['air'] is not None]),
            ack=quantiles([v['ack'] for v in samples if v['ack'] is not None]),
            air_count=sum(v['air'] is not None for v in samples),ack_count=sum(v['ack'] is not None for v in samples),
            after_next=sum(v['after_next'] for v in samples),peer_count=sum(v['peer'] for v in samples),native_jumps=total('server_jumps'),
            common=total('matched'),server=total('verified'),gaps_over_100=total('gaps_over_100'),
            worst_gap=max(r['composite_gap']['max'] for r in rs),worst_receive_gap=max(r['arrival_gap']['max'] for r in rs),
            data_drops=transport('data_drops'),ack_drops=transport('ack_drops'),retries=transport('retries'),
            data_in=transport('received_data'),ack_in=transport('received_ack'),
            unreleased=transport('unreleased_at_end'))
    return out
if __name__=='__main__':
    paths=sorted(Path(sys.argv[1]).glob('*/measure.json.gz'))
    data=[analyze_run(p.parent) for p in paths]
    summary=summarize(data)
    for tag,r in summary.items():
        print(tag,r['attempts'],r['native_jumps'],r['air_count'],r['air']['p50'],r['air']['p95'],r['worst_gap'],r['data_drops'],r['common'])
    if len(sys.argv)>2:
        out=Path(sys.argv[2])
        out.mkdir(exist_ok=True,parents=True)
        for file,value in [('summary',summary),('runs',data)]:
            (out/(file+'.json')).write_text(json.dumps(value,indent=2)+'\n')
