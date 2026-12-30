"""Compare steady-state simulation steps in the court and on the first ledge.

The reference uses a full scan of the court and the ordinary ferry search.
Both versions share initialization, jump logic, camera and slide sources.
No rendering, OS or wall clock measurements are involved.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
runner = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else root / "tools" / "helio"


def replace_block(source, start, end, body):
    pos = source.index(start)
    return source[:pos] + body + source[source.index(end, pos):]


def reference(source):
    source = replace_block(source, "    first = 0\n    if m[M_STAGE] == 3",
                           "        p = road[i]\n",
                           "    for i in 0 .. len(road) {\n")
    return replace_block(source, "    movers = m[M_FERRIES]", "        phase =", """
    for i in 1 .. len(m[M_ROAD])-1 {
        p = mo_ledge(m,i)
        if p[7] != 1 { continue }
""")


def budget(work):
    lo, hi = 0, 10_000_000
    final = None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        r = subprocess.run([runner, "run", "test.txt", "--steps", str(mid)],
                           capture_output=True, cwd=work)
        if r.returncode == 0:
            hi, final = mid, r.stdout
        elif b"no steps left" in r.stderr:
            lo = mid
        else:
            raise RuntimeError(r.stderr.decode())
    if final is None:
        raise RuntimeError("Budget ceiling too small")
    return hi, final


def run(work):
    shutil.copy(root / "game" / "chute.txt", work)
    source = (root / "game" / "motion.txt").read_text()
    print("room\tmodel\tsteps_1024\tsteps_2048\tsteps_per_update")
    for room, setup in [
        ("Sun Court", ""),
        ("Aerie Pass", "m[M_X] = -3200 m[M_Z] = 3800 m[M_Y] = 270 m[M_VY] = 4 mo_step(m,128)"),
    ]:
        for variant, text in [("scan", reference(source)), ("indexed", source)]:
            (work / "motion.txt").write_text(text)
            totals = []
            for n in (1024, 2048):
                (work / "test.txt").write_text(f"""use motion
fn main() {{
    m = mo_new()
    {setup}
    for t in 0 .. {n} {{ mo_step(m,512) }}
    put(decimal(m[M_TICK])," ",decimal(m[M_ORBIT])," ",decimal(m[M_FLOOR]),"\\n")
}}
""")
                total, state = budget(work)
                expected = f"{n} 0 {0 if setup else 7}\n".encode()
                if state != expected:
                    raise ValueError((room, n, state, expected))
                totals.append(total)
            print(room, variant, *totals, f"{(totals[1]-totals[0])/1024:g}", sep="\t")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        run(Path(temp))
