"""Generate the offline timing viewer using only the delivered logs."""
from pathlib import Path
from pace import serial_text
import json
import re
import sys

NAMES = {
    'airtime':'Moving double jumps',
    'diagonal':'Running with two axes',
    'orbit':'Running with E',
    'court-1x':'Court · standing',
    'court-standing-orbit-1x':'Court · standing turn',
    'court-running-orbit-1x':'Court · running turn',
    'court-2x':'Court · standing at 2×',
    'court-running-orbit-2x':'Court · running turn at 2×',
    'pass-1x':'Aerie · standing',
    'pass-orbit-1x':'Aerie · turning',
}


def read(folder, mode):
    times, states = {}, []
    for line in serial_text(folder/(mode+'-serial.log')).splitlines():
        if line.startswith('SKTIME '):
            _, end, *samples = line.split()
            for idx, row in enumerate(samples, int(end)-len(samples)+1):
                if idx in times:
                    raise ValueError(('duplicate',idx))
                times[idx] = list(map(int,row.split(',')))
        if line.startswith('SUNSKIP mask='):
            m = dict((k,int(v)) for k,v in re.findall(r'(\w+)=(-?\d+)',line))
            states.append([m[k] for k in ('frame','tick','mask','yaw','angle','x','y','z','air','floor')])
    for line in (folder/(mode+'.log')).read_text().splitlines():
        if not line.startswith('timing '):
            continue
        _, label, begin, end, t0, t1, _, seconds, *_ = line.split()
        first, last = int(begin), int(end)
        title = NAMES[label] if mode=='bench' else NAMES[mode]+' · '+str(int(label[-1])+1)
        rows = [times[idx] for idx in range(first,last)]
        observations = [row for row in states if first <= row[0] < last]
        if not observations or observations[0][0] != first or any(r[4] not in (1,2) for r in rows):
            raise ValueError(('incomplete capture', label))
        yield dict(title=title, mode=mode, first=first, ticks=int(t1)-int(t0),
                   seconds=float(seconds), rows=rows, states=observations)


def main(root):
    records = [x for name in ('airtime','diagonal','orbit','bench') for x in read(root,name)]
    if len(records)!=16:
        raise ValueError('expected all 16 timed windows')
    template = Path(__file__).with_name('timing.template').read_text()
    html = template.replace('@@DATA@@',json.dumps(records,separators=(',',':')))
    html = html.replace('@@DIGEST@@',(root/'SHA256SUMS').read_text().split()[0])
    (root/'Timing.html').write_text(html)
    print('PASS',len(records),'windows',sum(len(r['rows']) for r in records),'frames')


if __name__ == '__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'evidence')
