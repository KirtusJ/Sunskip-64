"""Replay identical button sequences with and without jump carry.

Optional --summit reads the previous release straight from its own folder.
The game under test always uses its shipped sources. Only the independent
pace control changes a literal in a temporary copy.
"""
import argparse
import hashlib
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
from collections import namedtuple

here = Path(__file__).resolve().parent
Sample = namedtuple("Sample", "trial tick buttons x y z vx vy vz floor stage lens yaw pitch")
names = ("run", "sprint", "jump", "diagonal", "orbit", "vertical", "flap",
         "soar", "run_up", "chain", "redirect", "release", "reverse",
         "kick", "old_release", "early_release", "portrait")
header = ("model case launch_tick launch_speed apex_y apex_speed contact_tick "
          "floor speed_plus_3 dx dz forward_drift brake_ticks lenses "
          "yaw_first yaw_last pitch_min pitch_max trace_sha256").split()
baseline = {
    "motion.txt": "403301cab1cd9234b77fcbc578d825f7fe117e3a6364d2440d5b5c48ae149407",
    "chute.txt": "8aad33c2a9f0e87983ab3bc8a9dad90fdf923e5222000c8687e13ebf9b35d548",
}


def collect(runner, root, variant):
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        for name, digest in baseline.items():
            source = root / "game" / name
            if variant == "summit" and hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unrecognized Summit reference {source}")
            shutil.copy(source, tmp)
        if variant == "pace":
            p = tmp / "motion.txt"
            s = p.read_text()
            limit = "const MO_CARRY_LIMIT = 20"
            if s.count(limit) != 1:
                raise ValueError("Expected exactly one carry ceiling")
            p.write_text(s.replace(limit, "const MO_CARRY_LIMIT = 0"))
        program = tmp / "momentum.txt"
        shutil.copy(here / program.name, program)
        trace = subprocess.check_output([runner, "run", program])
    rows = [[] for _ in names]
    for line in trace.splitlines():
        r = Sample(*map(int, line.split()))
        if r.tick != len(rows[r.trial]):
            raise ValueError("Non-contiguous trial")
        rows[r.trial].append(r)
    if any(len(case) != 202 for case in rows):
        raise ValueError("Incomplete trial")
    return rows


def speed(p):
    return f"{math.hypot(p.vx, p.vz):.2f}"


def measure(variant, name, rows, start):
    # For stops and steering cuts, measure forward distance remaining
    # after the last unchanged update. A reversal may skip zero.
    drift = ticks = "-"
    if name in ("run", "sprint", "release", "redirect", "reverse"):
        cut = 32 if name in ("run", "sprint") else 35
        stop = next(p for p in rows[cut:] if p.vz <= 0)
        drift = max(p.z for p in rows[cut-1:stop.tick+1]) - rows[cut-1].z
        ticks = stop.tick - cut + 1
    launch = apex_y = apex = contact = floor = plus3 = "-"
    if name in ("run", "sprint"):
        end = stop
        start = 31
        launch = speed(rows[start])
    elif name == "portrait":
        end = next(p for p in rows[start:] if p.stage == 0)
        launch = speed(rows[start])
        contact = end.tick
        floor = "entry"
    else:
        launch = speed(rows[start])
        # Compare both hits and misses at the exact vertical crossing.
        if name in ("old_release", "early_release"):
            end = next(p for p in rows[start:] if p.vy <= 0 and p.y <= 1040 and p.tick > 50)
        else:
            end = next(p for p in rows[start:] if p.floor >= 0)
        peak = max(rows[start:end.tick+1], key=lambda p: p.y)
        apex_y, apex = peak.y, speed(peak)
        contact, floor = end.tick, end.floor
        if floor >= 0:
            plus3 = speed(rows[end.tick+3])
    a = rows[start-1] if start else rows[0]._replace(x=-2161, z=2450)
    dx, dz = end.x-a.x, end.z-a.z
    if name == "portrait":
        dx = dz = "-"
    if name in ("run", "sprint"):
        dx, dz = end.x-rows[start].x, end.z-rows[start].z
    window = rows[start:end.tick+1]
    lenses = ",".join(map(str, dict.fromkeys(p.lens for p in window)))
    trace = "".join(" ".join(map(str, p))+"\n" for p in window).encode()
    return (variant, name, start, launch, apex_y, apex, contact, floor, plus3, dx, dz,
            drift, ticks, lenses, rows[start].yaw, end.yaw, min(p.pitch for p in window),
            max(p.pitch for p in window), hashlib.sha256(trace).hexdigest())


def table(variant, rows):
    for name, case in zip(names, rows):
        if name == "chain":
            for n, start in enumerate((8, 62, 124), 1):
                yield measure(variant, f"chain_{n}", case, start)
        else:
            tick = {"kick": 0, "old_release": 9, "early_release": 9, "portrait": 95}.get(name, 8)
            yield measure(variant, name, case, tick)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", type=Path, default=here.parent / "tools/helio")
    parser.add_argument("--summit", type=Path)
    parser.add_argument("--print", action="store_true", help="Print regenerated rows to stdout")
    args = parser.parse_args()
    models = [("pace", here.parent), ("carry", here.parent)]
    if args.summit:
        models.insert(0, ("summit", args.summit))
    output = ["\t".join(header)]
    held = None
    for variant, root in models:
        samples = collect(args.runner.resolve(), root, variant)
        keys = [[p.buttons for p in trial] for trial in samples]
        if held is not None and held != keys:
            raise ValueError("The models did not receive identical inputs")
        held = keys
        for row in table(variant, samples):
            output.append("\t".join(map(str, row)))
    if args.print:
        print("\n".join(output))
        return
    expected = (here / "momentum.tsv").read_text().splitlines()
    if not args.summit:
        expected = [r for r in expected if not r.startswith("summit\t")]
    if output != expected:
        raise SystemExit("Motion measurements changed. Compare --print with momentum.tsv")
    print(f"PASS {len(output)-1} momentum measurements over {len(models)} models")


if __name__ == "__main__":
    main()
