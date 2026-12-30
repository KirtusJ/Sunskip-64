"""Cross-check the two Humboldt surveys, Lattice workspace and offline viewer."""
import base64
import csv
import hashlib
import json
import re
from pathlib import Path

directory = Path(__file__).resolve().parent


def read(name):
    return (directory / name).read_text(encoding="utf-8")


def rows(name):
    values = csv.DictReader(read(name).splitlines(), delimiter="\t")
    result = {}
    for no, row in enumerate(values, 2):
        point = {k: int(v) for k, v in row.items()}
        key = point["stage"], point["id"]
        assert key not in result, key
        result[key] = point, f"{name} row {no}"
    return result


def validate():
    landings = rows("landings.tsv")
    survey = rows("survey.tsv")
    assert len(survey) == 74 and len(landings) == 54
    assert set(landings) <= set(survey)
    db = json.loads(read("flight-review.json"))
    heads = db["heads"]
    records = {r["id"]: r for r in db["revisions"] if r["version"] == heads[r["id"]]}
    assert set(records) == set(heads)
    # Link the atlas to the simulation and graded-contact results.
    # A table can have a consistent layout even after gameplay changes.
    motion = (directory.parent / "game" / "motion.txt").read_bytes()
    assert hashlib.sha256(motion).hexdigest() in records["core"]["body"], "Stale motion core"
    hashes = records["motionchecks"]["payload"]["grade_sha256"]
    expected = {"bank.txt", "lawns.txt", "rampcheck.txt", "variation.tsv", "meter.tsv"}
    assert set(hashes) == expected, "Incomplete grade evidence"
    for name in sorted(expected):
        observed = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        assert observed == hashes[name], "Stale grade evidence for " + name
    for record in records.values():
        for link in record["links"]:
            assert link["version"] == heads[link["to"]], (record["id"], link)
    packet = re.search(r"atlas-packet' content='([a-zA-Z0-9+/=]+)'", read("Flight-Atlas.html"))
    viewer = json.loads(base64.b64decode(packet[1], validate=True))
    points = {p["id"]: p for p in viewer["points"]}
    assert len(points) == len(viewer["points"]) == len(survey)
    offsets = [(0, 0), (17800, 0), (32000, -31600), (17800, -10300), (0, -12000)]
    seen = set()
    for name, point in points.items():
        record = records[name]
        assert not point["unsettled"], name
        for field in ("title", "body", "version", "kind"):
            assert point[field] == record[field], (name, field)
        p = record["payload"]
        key = p["stage"], p["id"]
        assert key not in seen, key
        seen.add(key)
        ground = survey[key][0]
        old = landings.get(key, survey[key])
        assert old == (p, point["source"]), name
        assert record["kind"] == ("Landmark" if key in landings else "Support"), name
        assert all(p[k] == ground[k] for k in p.keys() & ground.keys()), name
        ox, oz = offsets[key[0]]
        xyz = [p["x"] + ox, p["z"] + oz, p["y"]]
        metric = record["components"][0]
        assert point["xyz"] == metric["xyz"] == xyz, name
        assert point["radius"] == metric["radius"] == p["halfwidth"], name
        if ground["role"] == 4:
            links = {q["type"]: records[q["to"]]["payload"] for q in record["links"]}
            assert links["high"]["id"] == ground["next"], name
            assert links["low"]["y"] < ground["y"] < links["high"]["y"], name
    assert seen == set(survey)
    # Recheck the elevated crossing with the independent gameplay trace.
    skyline = list(csv.DictReader(read("skyline.tsv").splitlines(), delimiter=" "))
    assert len(skyline) == 720
    contacts = []
    for before, after in zip(skyline, skyline[1:]):
        i = int(after["floor"])
        if int(before["floor"]) >= 0 or i < 0:
            continue
        contacts.append(i)
        p = records[f"court{i:02}"]["payload"]
        assert int(after["stage"]) == 3 and int(after["y"]) == p["y"]
        dx = max(0, abs(int(after["x"]) - p["x"]) - p["halfwidth"])
        dz = max(0, abs(int(after["z"]) - p["z"]) - survey[3, i][0]["halfdepth"])
        assert dx*dx + dz*dz <= 95*95
    assert contacts == [28, 29, 30, 31, 32, 33, 34, 35, 27]
    wind = list(csv.DictReader(read("gust.tsv").splitlines(), delimiter="\t"))
    study = records["windcheck"]["payload"]
    assert len(wind) * 9 == study["cases_per_column"]
    for key, count in study["landings"].items():
        assert sum(int(r[key]) for r in wind) == count, key
    for cost in csv.DictReader(read("meter.tsv").splitlines(), delimiter="\t"):
        room = {"Sun Court": "court", "Aerie Pass": "aerie"}[cost["room"]]
        variant = {"scan": "full", "indexed": "indexed"}[cost["model"]]
        assert int(cost["steps_per_update"]) == records["courtgrid"]["payload"][room][variant]
    print("PASS offline Lattice viewer and workspace agree with both surveys")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to retain checks")
    validate()
