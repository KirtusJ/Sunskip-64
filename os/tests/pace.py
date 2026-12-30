"""Read guest.py timing windows and SKTIME batches from one run."""
from collections import Counter
import gzip
from math import ceil
from pathlib import Path
from statistics import mean
import sys


def serial_text(path):
    """Allow the archived serial logs or fresh plain QEMU logs."""
    if path.suffix != '.gz' and not path.exists():
        path = path.with_suffix('.log.gz')
    if path.suffix == '.gz':
        with gzip.open(path,'rt',encoding='utf-8',errors='replace') as src:
            return src.read()
    return path.read_text(encoding='utf-8',errors='replace')


def metrics(series):
    v = sorted(series)
    return [round(x/1000, 3) for x in
            (mean(v), *(v[ceil(len(v)*f)-1] for f in (.50,.95,.99)), max(v))]


def report(logfile, serial):
    rows = {}
    for line in serial_text(serial).splitlines():
        if line.startswith('SKTIME '):
            _, end, *values = line.split()
            for i, value in enumerate(values, int(end) + 1 - len(values)):
                if i in rows:
                    raise ValueError('duplicate sample %d' % i)
                rows[i] = [int(x) for x in value.split(',')]
    found = False
    running, intervals, elapsed, ticks = [], [], 0.0, 0
    for line in logfile.read_text().splitlines():
        if not line.startswith('timing '):
            continue
        found = True
        _, label, begin, end, *_ = line.split()
        a, b = int(begin), int(end)
        # Input observations are sent just before rendering that frame.
        # Row N times start(N)-start(N-1) and work on frame N itself.
        dt = [rows[i][0] for i in range(a+1,b+1)]
        logic, render, present, ack, gaps, holds = zip(*(rows[i][1:] for i in range(a,b)))
        active = [sum(parts) for parts in zip(logic,render,present)]
        if label.startswith(('court-native-', 'diagonal-native-', 'airtime-native-')):
            # The driver keeps running and turning between windows. Include
            # neither those pauses between readings nor a gap across them.
            keys = 'W+L+alternating-I/K' if label.startswith('diagonal-') else 'W+E'
            if label.startswith('airtime-'):
                keys = 'W+L+alternating-I/K+double-jumps'
            running.extend(active)
            intervals.extend(gaps[1:])
            fields = line.split()
            elapsed += float(fields[7])
            ticks += int(fields[5])-int(fields[4])
        print(line)
        print('  completed',len(dt),'over 16.667ms',sum(t>16667 for t in dt),
              'over 25ms',sum(t>25000 for t in dt),
              'acknowledgements',dict(Counter(ack)))
        if min(ack) < 1 or max(ack)>2:
            raise ValueError('frame without compositor acknowledgement')
        print('  receipt gaps', len(gaps)-1,'over 16.667ms',sum(t>16667 for t in gaps[1:]),
              'over 25ms',sum(t>25000 for t in gaps[1:]),'active over budget',sum(t>16667 for t in active))
        print('  ms             mean  p50    p95    p99    worst')
        for what, series in (('start gaps',dt),('receipt gaps',gaps[1:]),('active',active),('hold',holds),('logic',logic),('sk_frame',render),('presentation',present)):
            print('  %-12s'%what,*metrics(series))
    if running:
        print(f'pooled {keys} {len(running)} frames {ticks} ticks {elapsed:.6f} s {len(running)/elapsed:.5f} FPS')
        print('  active', len(running), *metrics(running))
        print('  receipt gaps', len(intervals), *metrics(intervals))
        print('  receipt gaps above 25ms',sum(g>25000 for g in intervals))
    if not found:
        raise ValueError('no observations')


if __name__ == '__main__':
    report(Path(sys.argv[1]),Path(sys.argv[2]))
