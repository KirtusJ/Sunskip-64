"""Render one offline interactive report. Run after profile.py."""
import gzip, json, hashlib, sys
from pathlib import Path
root=Path(sys.argv[1])
data=json.loads((root/'profile.json').read_text())
for run in data['runs']:
    key=f"{run['case']}-{run['width']}"
    rows=gzip.decompress((root/(key+'.txt.gz')).read_bytes()).split(b'\n',1)[1]
    assert hashlib.sha256(rows).hexdigest()==run['sha256']
    counts=[list(map(int,row.split())) for row in rows.splitlines()]
    assert len(counts)==run['frames']
    run['series']=[[r[i] for i in (2,3,4,9,12,16,17)] for r in counts]
    if run['case'].startswith('flock-'):
        orbit=next(b for b in data['runs'] if b['case']=='orbit' and b['width']==run['width'])
        extra=int(run['case'].split('-')[1])
        base=orbit['series'][:60]
        assert all(a[:3]==b[:3] and a[3]-b[3]==extra*460 for a,b in zip(run['series'],base))
        run['extraWrites']=sum(a[-1]-b[-1] for a,b in zip(run['series'],base))
for a,b in zip(data['runs'][:9],data['runs'][9:]):
    assert all(x[:4]==y[:4] for x,y in zip(a['series'],b['series']))
template=Path(__file__).with_suffix('.in').read_text()
(root/'Flight-Recorder.html').write_text(template.replace('@DATA@',json.dumps(data,separators=(',',':'))))
print('Verified',sum(r['frames'] for r in data['runs']),'rows and',len(data['runs']),'trace hashes')
