"""Measure what the guest reports. Use complete, consecutive timing batches."""
import csv, gzip, math, statistics, re, sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
FINAL=(HERE.parent/'os/evidence/SHA256SUMS').read_text().split()[0]
def require(test,why):
    if not test: raise ValueError(why)

def parse(folder,label,scene):
    log=(folder/(label+'.log')).read_text().splitlines()
    image=log[0].split()[1]
    require(len(image)==64 and 'desktop 1280x800' in log[0],label)
    stamps={}
    title=[]
    with gzip.open(folder/(label+'-serial.log.gz'),'rt',errors='replace') as source:
        for line in source:
            if line.startswith('SKTIME '):
                _,last,*segments=line.split()
                require(len(segments)==12,'incomplete batch')
                for index,segment in enumerate(segments,int(last)-11):
                    require(index not in stamps,'duplicate')
                    row=tuple(map(int,segment.split(',')))
                    require(len(row)==7,'wrong columns')
                    stamps[index]=row
            if line.startswith('SUNSKIP mask=0 ') and ' mode=0 ' in line:
                title.append(int(line.split()[2].split('=')[1]))
    spans=[]
    if scene=='title':
        require('PASS idle' in log and len(title)>=29,'short idle trial '+label)
        # Reports every 30 simulation ticks. Skip the title's initial hold.
        # Bound the measurement by starts, so the far endpoint is excluded.
        spans.append((title[14],title[27]))
    else:
        require(('PASS '+label if scene=='game' else 'PASS orbit') in log,label)
        for line in log:
            if line.startswith('timing '):
                x=line.split()
                spans.append((int(x[2]),int(x[3])))
        require(len(spans)==3,label)
    gaps=[]
    work=[]
    elapsed=0
    for a,b in spans:
        require(b>a>0,'bad endpoints')
        work.extend(stamps[i] for i in range(a,b))
        elapsed+=sum(stamps[i][0] for i in range(a+1,b+1))
        gaps.extend(stamps[i][5] for i in range(a+1,b))
    require(all(row[4] in (1,2) for row in work),'missing receipt')
    active=[sum(row[1:4]) for row in work]
    percentile=lambda samples,p:sorted(samples)[math.ceil(len(samples)*p)-1]/1000
    ms=lambda values:statistics.mean(values)/1000
    result=dict(scene=scene,run=label,frames=len(work),guest_seconds=elapsed/1e6,
                guest_fps=len(work)*1e6/elapsed,
                logic_ms=ms([row[1] for row in work]),frame_ms=ms([row[2] for row in work]),
                present_ms=ms([row[3] for row in work]),active_ms=ms(active),
                active_over_budget=sum(t*60>1000000 for t in active),
                gaps=len(gaps),median_ms=percentile(gaps,.50),p95_ms=percentile(gaps,.95),
                p99_ms=percentile(gaps,.99),max_ms=max(gaps)/1000,
                gaps_over_25=sum(g>25000 for g in gaps),ack_2=sum(row[4]==2 for row in work),
                image=image)
    return {k:(round(v,6) if isinstance(v,float) else v) for k,v in result.items()}

def rows():
    images={}
    for key in ('0a','1a','2a','2b','1b','0b'):
        row=parse(HERE/'measure/tiers','geo-'+key,'running')
        require(row['image']==images.setdefault(key[0],row['image']),'tier mismatch')
        yield row
    require(len(set(images.values()))==3,'duplicates')
    for key in ('release-a','large-a','0a','1a','2a','2b','1b','0b','large-b','release-b'):
        row=parse(HERE/'measure/title',key,'title')
        require(row['image']==images.get(key[0],FINAL),'unexpected title disk')
        yield row
    for label in ('gallery-a','small-a','small-b','gallery-b'):
        location=HERE/'measure/variants'
        row=parse(location,label,'title')
        kind=label.split('-')[0]
        log=(location/(kind+'-build.log')).read_text()
        require(('input '+FINAL) in log and log.splitlines()[-1].split()[0]==row['image'],'wrong control')
        require(row['image']!=FINAL and images.setdefault(kind,row['image'])==row['image'],'duplicate control')
        yield row
    for key in ('orbit','diagonal','airtime'):
        row=parse(HERE.parent/'os/evidence',key,'game')
        require(row['image']==FINAL,'unexpected game disk')
        yield row

if __name__=='__main__':
    data=list(rows())
    writer=csv.DictWriter(sys.stdout,list(data[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
