"""Turn the tested Rime Crown fixture into centre-line replays.
Only sampling is added to _gust. Winning conditions, controls and physics
are those of the motion test. A fresh state is used for each path.
"""
import csv, json, subprocess, tempfile, shutil
from pathlib import Path
base=Path(__file__).resolve().parents[1]
s=(base/"tests/gust.txt").read_text().split("fn main()")[0]
s=s.replace("    for t in 1 .. 120 {","    record(m)\n    for t in 1 .. 120 {").replace("        mo_step(m,mask)","        mo_step(m,mask)\n        record(m)")
s+="""
fn record(m) {
    put(decimal(m[M_X])," ",decimal(m[M_Y])," ",decimal(m[M_Z])," ",decimal(m[M_ORBIT])," ")
}
fn measure(run,flap,choice) {
    m = _start()
    grid = list(4) grid[0] = run grid[1] = 0 grid[2] = 0 grid[3] = 1
    tap = flap
    if choice == 0 { tap = 0 }
    if choice == 1 { tap -= 5 }
    if choice == 3 { tap += 5 }
    if choice >= 4 { grid[3] = 18+(choice-4)*4 }
    ok = _gust(m,tap,grid,flap)
    put(decimal(ok),"\\n")
}
fn main() {
    for run in 6 .. 15 {
        for flap in 18 .. 37 {
            for i in 0 .. 7 { measure(run,flap,i) }
        }
    }
    return 0
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"wind.txt"
    p.write_text(s)
    for f in ("motion.txt","chute.txt"): shutil.copy(base/"game"/f,d)
    out=subprocess.check_output([base/"tools"/"helio","run",p,"--memory","400000000","--steps","30000000000"],text=True)
paths=[]
grid=list(csv.reader((base/"tests/gust.tsv").read_text().splitlines(),delimiter="\t"))[1:]
assert len(grid)==171
for i,line in enumerate(out.splitlines()):
    row=list(map(int,line.split()))
    win=row.pop()
    assert win in (0,1) and len(row)%4==0 and 4<=len(row)<=480
    hits=int(grid[i//7][i%7+2])
    assert not (win and hits==0 or not win and hits==9)
    paths.append([win,hits,row])
assert len(paths)==1197
print("const tracks="+json.dumps(paths,separators=(",",":"))+";")
