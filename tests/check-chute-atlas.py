"""Check the game survey, selected Lattice revisions and offline atlas."""
import base64
import csv
import hashlib
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent
db_bytes = (root / 'Aurora-Lattice.json').read_bytes()
db = json.loads(db_bytes)
match = re.search(r"atlas-packet' content='([a-zA-Z0-9+/=]+)'",
                  (root / 'Aurora-Atlas.html').read_text(encoding='utf-8'))
if not match or not __debug__:
    raise SystemExit('Run with assertions enabled and an embedded atlas')
packet = json.loads(base64.b64decode(match[1], validate=True))
assert packet['snapshot'] == hashlib.sha256(db_bytes).hexdigest()
heads = db['heads']
current = {r['id']: r for r in db['revisions'] if r['version'] == heads[r['id']]}
assert len(current) == len(heads)
for r in current.values():
    for link in r['links']:
        assert heads[link['to']] == link['version'], (r['id'], link)
with (root / 'chute-survey.tsv').open(encoding='utf-8') as f:
    rows = list(csv.DictReader(f, delimiter='\t'))
locations = {tuple(int(row[key]) for key in ('x', 'z', 'y')) for row in rows}
marks = packet['points']
assert {tuple(p['xyz']) for p in marks} == locations
assert len(marks) == len(locations) == 136
assert {p['id'] for p in marks} == {r['id'] for r in current.values() if r['components']}
for p in marks:
    record = current[p['id']]
    assert not p['unsettled']
    for key in ('title', 'body', 'kind', 'version'):
        assert p[key] == record[key], (p['id'], key)
    for key in ('xyz', 'radius', 'source'):
        assert p[key] == record['components'][0][key], (p['id'], key)
bonus = [r for r in rows if r['series'] in ('Ring', 'Eclipse', 'Solstice', 'House', 'Lantern')]
assert len(bonus) == 22
for row in bonus:
    record = current[row['series'].lower() + row['index']]
    assert record['payload'] == {k:int(v) for k,v in row.items() if k != 'series'}
print('PASS 136 unique atlas coordinates, including four rings, twelve bonus jump poses, three buildings and three lantern crossings')
