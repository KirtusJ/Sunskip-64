"""Benchmark imported architecture in the complete Heliograph scene.

The camera and simulation evolve through the regular Sunskip input path.
Only game/concert.txt varies between temporary jobs. These are host batch
averages including initialization, capture and output, never guest FPS.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from statistics import median
import csv, gzip, io, json, shutil, struct, subprocess, sys, time
from embed import generate, PARTS, ROOT
def run(out):
    out.mkdir(parents=True)
    tool=ROOT/'tools/helio'
    pack=ROOT/'Heliograph/assets/heliograph.pack'
    with TemporaryDirectory() as folder:
        work=Path(folder)
        for pattern in ('game/*.txt','tests/flight2.txt','tests/spiral.txt','tests/chutepilot.txt','Heliograph/shared/scene.txt','Heliograph/shared/hud.txt','tools/load.txt'):
            for src in ROOT.glob(pattern): shutil.copy(src,work/src.name)
        data=[]
        for level in range(3):
            (work/'concert.txt').write_bytes(generate(ROOT/'art',level,level))
            output=work/('tier%d.hb'%level)
            subprocess.run([tool,'make',work/'load.txt','--output',output],check=True)
            stat=[struct.unpack_from('<II', (ROOT/'art'/f'{n}-{level}.hg').read_bytes()) for n in PARTS]
            data.append([sum(x) for x in zip(*stat)])
        table=io.StringIO()
        frames=csv.writer(table)
        frames.writerow('level,width,course,frame,mask,stage,yaw,pitch,floor,vx,vy,vz,submitted,checked,culled,vertices,raster,covered,visible,samples,writes'.split(','))
        report=[]
        for q in (1,0):
            for mode,key in [(1,'turn'),(2,'flight')]:
                width=320 if q else 640
                raw={};times=[[],[],[]]
                for order in ((0,1,2),(2,0,1),(1,2,0)):
                    for level in order:
                        start=time.monotonic_ns()
                        current=subprocess.check_output([tool,'run',work/('tier%d.hb'%level),pack,f'={mode}',f'={q}','--allow','functions','--memory','512000000','--steps','100000000000'])
                        elapsed=time.monotonic_ns()-start
                        if current!=raw.setdefault(level,current): raise ValueError('nondeterministic counters')
                        times[level].append(elapsed/1000000/len(current.splitlines()))
                reference=None
                for level in range(3):
                    rows=[list(map(int,row.split())) for row in raw[level].splitlines()]
                    route=[r[:9] for r in rows]
                    if reference is not None and route!=reference: raise ValueError('input, pose or motion diverged')
                    reference=route
                    assert len(rows)==(384 if mode==1 else 300) and all(len(row)==18 for row in rows)
                    frames.writerows([level,width,key,*row] for row in rows)
                    n,t=data[level]
                    report.append(dict(level=level,vertices=n,triangles=t,width=width,course=key,frames=len(rows),
                         batch_ms_per_frame=times[level],median_ms=median(times[level]),
                         mean_submitted=sum(r[9] for r in rows)/len(rows),peak_submitted=max(r[9] for r in rows),
                         mean_transformed=sum(r[12] for r in rows)/len(rows),peak_writes=max(r[17] for r in rows),
                         sha256=sha256(raw[level]).hexdigest()))
                    print(width,key,level,t,round(median(times[level]),4),'ms',report[-1]['peak_submitted'],'peak submitted',flush=True)
        (out/'detail.json').write_text(json.dumps(report,indent=2)+'\n')
        (out/'detail.csv.gz').write_bytes(gzip.compress(table.getvalue().encode(),mtime=0))
if __name__=='__main__': run(Path(sys.argv[1]))
