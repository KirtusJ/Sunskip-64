"""Propose Lattice revisions from new Sunskip surveys. Never writes the database."""
import argparse
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
# Add a new stage name and panel offset here before surveying a new world.
PANELS = {
    0: ("Aerie", 0, 0),
    1: ("Rime", 17800, 0),
    2: ("Chute", 32000, -31600),
    3: ("Court", 17800, -10300),
    4: ("Vault", 0, -12000),
}


def rows(path):
    points = {}
    with path.open(encoding="utf8", newline="") as file:
        for number, raw in enumerate(csv.DictReader(file, delimiter="\t"), 2):
            row = {k: int(v) for k, v in raw.items()}
            key = row["stage"], row["id"]
            if key in points:
                raise ValueError(f"{path} repeats point {key}")
            points[key] = row, f"{path.name} row {number}"
    return points


def description(row):
    text = f"Game XYZ ({row['x']}, {row['y']}, {row['z']})."
    if "tick" not in row:
        return text + f" Half-size {row['halfwidth']} × {row['halfdepth']}."
    return (text + f" Pilot reaches this point on tick {row['tick']} at X "
            f"{row['foot_x']}, Z {row['foot_z']}. Camera {row['yaw'] * 360 / 1024:g}°.")


def propose(db, arrivals, survey):
    records = {r["id"]: r for r in db["revisions"] if r["version"] == db["heads"][r["id"]]}
    placed = {(r["payload"]["stage"], r["payload"]["id"]): r
              for r in records.values() if r["kind"] in ("Landmark", "Support")}
    missing = (set(placed) | set(arrivals)) - set(survey)
    if missing:
        raise ValueError(f"Review removed or renumbered points before proceeding: {sorted(missing)}")
    template = next(iter(placed.values()))["components"][0]
    changes = []
    for key, (ground, source) in survey.items():
        label, ox, oz = PANELS[key[0]]
        row, source = arrivals.get(key, (ground, source))
        if any(ground[k] != row[k] for k in ground.keys() & row.keys()):
            raise ValueError(f"The surveys disagree at {key}")
        previous = placed.get(key)
        kind = "Landmark" if key in arrivals else "Support"
        if previous:
            name = previous["id"]
            metric = previous["components"][0].copy()
            before = previous["body"]
            if "Game XYZ (" not in before:
                raise ValueError(f"Review the manually edited location text for {name}")
            prefix = before.split("Game XYZ (")[0]
        else:
            name = f"{label.lower()}{key[1]:02}"
            if name in records:
                raise ValueError(f"Existing Lattice record conflicts with new point {name}")
            prefix = label + ". "
            metric = dict(template, priority=18, measure="Half-width at rest")
        metric.update(xyz=[row["x"] + ox, row["z"] + oz, row["y"]],
                      radius=row["halfwidth"], source=source)
        fields = dict(kind=kind, components=[metric], payload=row, body=prefix + description(row))
        if previous and all(previous[field] == value for field, value in fields.items()):
            continue
        op = "revise" if previous else "create"
        change = dict(op=op, id=name, author="Sunskip flight tests", **fields)
        if not previous:
            change["title"] = f"{label} {key[1]:02} · {kind}"
            change["links"] = [{"to": "atlas", "type": "locates"}]
        changes.append(change)
    return {"expected": db["generation"], "changes": changes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=HERE / "flight-review.json")
    parser.add_argument("--survey", type=Path, default=HERE / "survey.tsv")
    parser.add_argument("--landings", type=Path, default=HERE / "landings.tsv")
    options = parser.parse_args()
    batch = propose(json.loads(options.db.read_text(encoding="utf8")),
                    rows(options.landings), rows(options.survey))
    count = len(batch["changes"])
    print(f"{count} proposed changes.", file=sys.stderr)
    if count:
        print("Review prose, hazards, slope links and dependents before locking.", file=sys.stderr)
    json.dump(batch, sys.stdout, indent=2, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
