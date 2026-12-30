"""Build the offline lesson index from Lattice landmarks and the film pilot."""
import csv, json, subprocess
from pathlib import Path
base = Path(__file__).resolve().parent
tests = base.parent / "tests"
db = json.loads((tests/"flight-review.json").read_text())
cues = sorted((r for r in db["revisions"] if r["version"] == db["heads"].get(r["id"]) and r["kind"] == "Landmark"), key=lambda r:r["payload"]["call"])
rows = list(csv.DictReader((tests/"landings.tsv").read_text().splitlines(),delimiter="\t"))
assert len(cues) == len(rows) == 54
frames = [list(map(int,r.split())) for r in subprocess.check_output(["sh",str(base/"trace.sh")],text=True).splitlines()]
assert len(frames)==6000
# Compare route starts to the same frame states the viewer consumes.
openings = [i for i,f in enumerate(frames) if f[1]==3 and f[9]==1 and
            (i==0 or frames[i-1][9]!=1 or frames[i-1][1]!=3 or f[3]<frames[i-1][3])]
assert len(openings)==6
group = -1
targets = []
for cue,row in zip(cues,rows):
    p = cue["payload"]
    assert p == {k:int(v) for k,v in row.items()}, cue["id"]
    s = p["stage"]
    i = p["id"]
    # Film has a two-second title, three two-second result cards and
    # 416 frames at the final score before the two bell climbs.
    n = p["call"] - 1 + [120,240,360,896,480][s]
    f = frames[n]
    # The chute's Y is the centre of the gate, not the track beneath
    # the rider. trace.sh checks the banked contact height every tick.
    assert f[1:5]+f[6:8] == [s,i,p["tick"],p["foot_x"],p["foot_z"],p["yaw"]], (cue["id"],n,f,p)
    if s!=2: assert f[5]==p["y"]
    assert frames[n-1][1:3] != f[1:3]
    current = (4 if i<28 else 5) if s==3 else (3 if s==4 else s)
    if current!=group:
        assert current==group+1 and (not targets or targets[-1][1]<openings[current]) and openings[current]<n
        group=current
    else:
        assert targets[-1][1]<n
    targets.append([cue["id"],n,p["surface"],p["role"]])
def dump(data):
    return json.dumps(data,separators=(',',':'))
print("const targets="+dump(targets)+", frames="+dump(frames)+";")

