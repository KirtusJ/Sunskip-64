"""Use Kirtus Justus's Lattice to track each component and invalidate affected observations.
Point --db at a WORKING COPY of Sunskip.json. Run scan after each edit.
Record a result only after inspecting the corresponding log. Repairs are explicit.
"""
import argparse, hashlib, json, subprocess
from pathlib import Path
from graphlib import TopologicalSorter
base=Path(__file__).resolve().parents[1]
groups={
    "padsrc":["PlayPad.py","tests/pad.py"],
    "osbits":["os/keys.txt","os/sunskip.txt","os/overlay.txt","firmware/*.fd","Sunskip-64.iso.gz","prepare.py","Play.cmd","Play.sh","os/refresh.py"],
    "tests":["tests/packaging.py","tests/mailpilot.txt","tests/skyline.txt","tests/check-*.sh","tests/check-*.txt","tests/spiral.txt","tests/stick-*.txt","Verify.sh"],
    "engine":["Heliograph/core/render.txt","tools/helio","tools/load.txt","tools/profile.py","tools/load-report.*","Heliograph/shared/*.txt"],
    "motion":["game/motion.txt","game/keepsake.txt"],
    "actor":["game/bird.txt","game/comet.txt","game/regalia.txt"],
    "hud":["game/display64.txt"],
    "world":["game/bearings.txt","game/post.txt","game/mesh.txt","game/palace.txt","game/court.txt","game/land.txt","tests/nests.txt","game/sky.txt"],
    "chute":["game/chute*.txt","tests/chutepilot.txt"],
    "lens":["game/sun.txt"],
    "ridge":["tests/flight2.txt","tests/landings.tsv","tests/route.tsv"],
    "present":["Heliograph/tailorbird/*.txt"],
    "flight":["tests/check-game.txt","tests/check-models.txt","tests/moving-view.txt","tests/sight.txt"],
    "media":["tools/mailtour.*","tools/highlights.sh","tools/replay.*","school/*.mp4","school/*.js","school/index.py","school/trace.sh","school/sticks.py","school/*.tsv","school/Stick-Lab.html","tools/controls.sh","tools/showcase.*","tools/strip.txt"],
}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def fingerprint(globs):
    return {p.relative_to(base).as_posix():digest(p) for spec in globs for p in sorted(base.glob(spec)) if p.is_file()}
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument("--db",required=True,type=Path)
ap.add_argument("--cli",default="lattice")
ap.add_argument("mode",choices=["scan","verify","record","rebase","status"])
ap.add_argument("id",nargs="?")
ap.add_argument("--depends",nargs="*",default=[])
ap.add_argument("--files",nargs="*",default=[])
ap.add_argument("--body")
opt=ap.parse_args()
def db(): return json.loads(opt.db.read_text())
def run(*cmd):
    args=[opt.cli,"--db",str(opt.db),*cmd]
    return json.loads(subprocess.check_output(args,text=True))
def state():
    store=db()
    return {r["id"]:r for r in store["revisions"] if r["version"]==store["heads"].get(r["id"])}
def report():
    st=state()
    dirty=set()
    graph={k:{v["to"] for v in r["links"]} for k,r in st.items()}
    for k in TopologicalSorter(graph).static_order():
        reason=[v["to"] for v in st[k]["links"] if v["to"] in dirty or v["version"]!=st[v["to"]]["version"]]
        if reason:
            dirty.add(k)
            print("Review",k,"after",",".join(reason))
    return dirty
if opt.mode in ("scan","verify"):
    st=state()
    changed=[]
    for id_,specs in groups.items():
        now=fingerprint(specs)
        if not now: raise SystemExit("No sources for "+id_)
        prev=(st[id_]["payload"] or {}).get("sha256")
        if now!=prev:
            changed.append(id_)
            if opt.mode=="scan":
                run("revise",id_,"--data",json.dumps({"payload":{"sha256":now}}))
    print("Changed", changed)
    drift=report()
    if opt.mode=="verify":
        for name,entry in st.items():
            for rel,expected in (entry["payload"] or {}).get("evidence",{}).items():
                path=base/rel
                if not path.is_file() or digest(path)!=expected: raise SystemExit("Stale evidence "+rel)
        if changed or drift: raise SystemExit("Review required")
elif opt.mode=="record":
    if not opt.body or not opt.id: raise SystemExit("Supply id and --body")
    exists=opt.id in state()
    if any(x in report() for x in opt.depends): raise SystemExit("Review upstream inputs first")
    files=fingerprint(opt.files)
    if opt.files and not files: raise SystemExit("No evidence files")
    args=["revise",opt.id] if exists else ["create",opt.id,opt.id,"--kind","Observation"]
    run(*args,"--body",opt.body,"--data",json.dumps({"payload":{"evidence":files}}))
    previous=[x["to"] for x in state()[opt.id]["links"]]
    for target in opt.depends:
        if target not in previous: run("link",opt.id,target)
    if previous: run("repair",opt.id)
elif opt.mode=="rebase":
    if not opt.id: raise SystemExit("Select a reviewed component")
    pending=report()
    if any(x["to"] in pending for x in state()[opt.id]["links"]): raise SystemExit("Review dependencies first")
    if opt.id in pending: run("repair",opt.id)
else: report()
