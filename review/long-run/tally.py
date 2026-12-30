"""Recount the longer W + E run without changing any timing window."""
from pathlib import Path
import sys,gzip,csv,math,statistics
here=Path(__file__).resolve().parent
image=(here.parents[1]/'os/evidence/SHA256SUMS').read_text().split()[0]
log=(here/'orbit.log').read_text().splitlines()
def require(condition,message):
    if not condition:raise ValueError(message)
require(image in log[0] and 'PASS orbit' in log,'image or completion')
stamps={}
for line in gzip.open(here/'serial.log.gz','rt',errors='ignore'):
    if line.startswith('SKTIME '):
        _,last,*batch=line.split()
        require(len(batch)==12,'missing timing')
        for n,fields in enumerate(batch,int(last)-11):
            require(n not in stamps,'duplicate timestamp')
            stamps[n]=list(map(int,fields.split(',')))
def summarise(label,group):
    frames=sum(b-a for a,b,t,s in group)
    ticks=sum(t for a,b,t,s in group)
    seconds=sum(s for a,b,t,s in group)
    rows=[stamps[i] for a,b,t,s in group for i in range(a,b)]
    gaps=sorted(stamps[i][5] for a,b,t,s in group for i in range(a+1,b))
    require(all(r[4] in (1,2) for r in rows),'bad compositor receipt')
    active=[sum(r[1:4]) for r in rows]
    p=lambda q:round(gaps[math.ceil(q*len(gaps))-1]/1000,3)
    return [label,frames,ticks,round(seconds,6),round(frames/seconds,5),round(statistics.mean(active)/1000,3),sum(t*60>1000000 for t in active),len(gaps),p(.5),p(.95),p(.99),p(1),sum(t>25000 for t in gaps)]
data=[]
for l in log:
    if not l.startswith('timing '):continue
    chunks=l.split()
    require(chunks[1]=='court-native-'+str(len(data)),'window order')
    a,b,c,d=map(int,chunks[2:6])
    require(b>a and (not data or data[-1][1]<=a),'non-positive or overlapping sample')
    data.append((a,b,d-c,float(chunks[7])))
require(len(data)==36,'wrong number of windows')
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow('window,frames,ticks,seconds,host_fps,mean_active_ms,over_budget,gaps,p50_ms,p95_ms,p99_ms,max_ms,above_25_ms'.split(','))
for i,w in enumerate(data):
    out.writerow(summarise(i,[w]))
for i in range(0,len(data),6):
    out.writerow(summarise('group-'+str(i//6),data[i:i+6]))
out.writerow(summarise('pooled',data))
