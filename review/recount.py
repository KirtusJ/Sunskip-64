"""Recompute frame counts, gaps and sampled control overlaps without the timing chart."""
from pathlib import Path
from math import ceil
from hashlib import sha256
import gzip, subprocess, sys
root=Path(__file__).resolve().parents[1]
ev=root/'os/evidence'
image=sha256((root/'Sunskip-64.iso').read_bytes()).hexdigest()
assert image==(ev/'SHA256SUMS').read_text().split()[0]
print('Image',image)
for test in ('orbit','diagonal','airtime'):
    lines=(ev/(test+'.log')).read_text().splitlines()
    assert image in lines[0] and ('PASS '+test) in lines
    stamps={}
    for line in gzip.open(ev/(test+'-serial.log.gz'),'rt',errors='replace').read().splitlines():
        if not line.startswith('SKTIME '):continue
        parts=line.split()
        last=int(parts[1])
        for shift,segment in enumerate(parts[:1:-1]):
            assert last-shift not in stamps
            stamps[last-shift]=list(map(int,segment.split(',')))
    intervals=[]
    total=0
    wall=0
    ticks=0
    for line in lines:
        if not line.startswith('timing '):continue
        cells=line.split()
        a,b,c,d=map(int,cells[2:6])
        total+=b-a
        ticks+=d-c
        wall+=float(cells[7])
        assert all(stamps[i][4]==2 for i in range(a,b))
        intervals += [stamps[i][5] for i in range(a+1,b)]
    assert len(intervals)==total-3
    intervals.sort()
    quantiles=[intervals[ceil(q*len(intervals))-1]/1000 for q in (.5,.95,.99,1)]
    print(test,total,ticks,'%.6f s %.5f FPS'%(wall,total/wall),'median / p95 / p99 / max ms',quantiles,'above 25 ms',sum(x>25000 for x in intervals),'of',len(intervals))

counts=[]
for name in ('flight','slide'):
    rows=(root/'school'/(name+'.tsv')).read_text().splitlines()[1:]
    counts.append(len(rows))
    last=None
    clips={}
    for i,line in enumerate(rows):
        parts=line.split()
        frame,k,stage,x,y,z,yaw,pitch,vx,vy,vz,floor=map(int,parts[:12])
        assert frame==i and len(parts)==13
        tag=parts[12]
        data=clips.setdefault(tag,[0]*5)
        data[0]+=1
        if last and tag==last[0]:
            pan=((yaw-last[1]+512)%1024)-512
            tilt=pitch-last[2]
            data[1]+=pan
            data[2]=max(data[2],abs(pan))
            data[3]=max(data[3],abs(tilt))
            if pan and tilt and floor<0 and k&15 and k&393216 and k&98304 and (x,z)!=last[3]:
                data[4]+=1
        last=(tag,yaw,pitch,(x,z))
    for key,data in clips.items():
        print(key,'frames / net yaw / max yaw step / max pitch step / simultaneous airborne input and motion',*data)
for clip,n in (('sticks',sum(counts)),('lesson',6000)):
    output=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames,r_frame_rate','-of','csv=p=0',str(root/'school'/(clip+'.mp4'))],text=True)
    assert output.strip()=='60/1,'+str(n),output
    print('Host clip',clip,n,'frames')
print('PASS independent tally')
