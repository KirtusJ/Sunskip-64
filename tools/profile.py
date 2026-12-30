"""Profile the host render. No simulated frame is called a display refresh."""
import argparse, csv, gzip, hashlib, json, platform, shutil, statistics, subprocess, tempfile, time
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
CASES={0:"still",1:"orbit",2:"spiral",3:"campaign",4:"flock-4",16:"flock-16",64:"flock-64",256:"flock-256",1024:"flock-1024"}
HEADER="frame mask stage yaw pitch floor vx vy vz submitted checked culled vertices raster covered visible samples writes"
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument("dest",type=Path)
ap.add_argument("--passes",default=3,type=int)
opt=ap.parse_args()
if opt.passes < 1: ap.error("at least one pass is required")
out=opt.dest
out.mkdir(parents=True)
summary=[]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for pattern in ("game/*.txt","Heliograph/shared/scene.txt","Heliograph/shared/hud.txt","tests/flight2.txt","tests/chutepilot.txt","tests/spiral.txt","tools/load.txt"):
        for p in ROOT.glob(pattern): shutil.copyfile(p,d/p.name)
    tool=ROOT/"tools/helio"
    subprocess.run([tool,"make",d/"load.txt","--output",d/"load.hb"],check=True)
    for q in [1,0]:
        for mode,name in CASES.items():
            label=f"{name}-"+("320" if q else "640")
            elapsed=[]
            for iteration in range(opt.passes):
                t=time.perf_counter_ns()
                raw=subprocess.check_output([tool,"run",d/"load.hb",ROOT/"Heliograph/assets/heliograph.pack",f"={mode}",f"={q}",
                                             "--allow","functions","--memory","512000000","--steps","500000000000"])
                elapsed.append(time.perf_counter_ns()-t)
                if iteration: assert raw==first, f"counters changed in {label}"
                else: first=raw
            rows=[tuple(map(int,line.split())) for line in raw.splitlines()]
            for i,row in enumerate(rows):
                assert len(row)==18 and row[0]==i and row[-1]<=row[-2] and row[9]>0
            if mode==1: assert len({r[3] for r in rows})>=128
            if mode==3: assert {r[2] for r in rows}==set(range(5))
            ms=[round(x/len(rows)/1e6,5) for x in elapsed]
            stats={"case":name,"width":320 if q else 640,"frames":len(rows),"batch_ms_per_frame":ms,
                   "median_ms":statistics.median(ms),"sha256":hashlib.sha256(raw).hexdigest()}
            for key,j in (("triangles",9),("vertices",12),("writes",17)):
                values=sorted(row[j] for row in rows)
                stats[key]=[values[len(values)//2],values[(95*len(values)-1)//100],values[-1]]
            summary.append(stats)
            (out/(label+".txt.gz")).write_bytes(gzip.compress(HEADER.encode()+b"\n"+raw,mtime=0))
            print(label, len(rows),ms,stats["triangles"],flush=True)
(out/"profile.json").write_text(json.dumps({"host":platform.system()+" "+platform.machine(),"runs":summary},indent=2)+"\n")
