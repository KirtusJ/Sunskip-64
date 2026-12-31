"""Exercise the shipped worker via its two-mask pipe protocol. No state injection."""
import argparse
from collections import namedtuple
import csv
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / 'proof/team.tsv'
SOLO = ROOT / 'upstream/tests/route.tsv'
View = namedtuple('View', 'mode stage total gems falls tick x y z yaw pitch')
Frame = namedtuple('Frame', 'first second bits credits packet')
OPEN = [(5, 0)] * 96 + [(4, 0)] * 81 + [(20, 0)] + [(4, 0)] * 8


def expand(path, count):
    with path.open() as f:
        rows = list(csv.reader(f, delimiter='\t'))[1:]
    assert int(rows[0][0]) == 1 and int(rows[-1][1]) == -1
    masks = []
    for row, stop in zip(rows, rows[1:]):
        span = int(stop[0]) - int(row[0])
        values = tuple(map(int, row[1:count+1]))
        assert span > 0 and len(values) == count and all(0 <= m <= 511999 for m in values)
        masks.extend([values] * span)
    return masks


def compose():
    """Reconstruct the fixture from the solo campaign using held controls only."""
    p1 = [m for m, in expand(SOLO, 1)]
    p2 = p1.copy()
    # One player opens each painting while the other waits in Sun Court.
    for waiting, start, end in [(p2, 0, 189), (p1, 1073, 1233),
                                (p1, 2318, 2508), (p2, 3470, 3565)]:
        waiting[start:end] = [0] * (end - start)
    # Offset the two runs on foot, and steer P2 into the first bend.
    for player, start, end, delay in [(p1, 189, 1073, 14), (p1, 1233, 2318, 17),
                                      (p2, 3565, 4204, 7)]:
        player[start:end] = [0] * delay + player[start:end-delay]
    for i in range(2508, 2519):
        p2[i] |= 1
    return list(zip(p1, p2))


def decode(packet, tick):
    magic, n, m, bits, a, b = struct.unpack_from('<4sIIIII', packet)
    assert magic == b'DUO1' and 24 + n + m == len(packet)
    views = []
    for s in packet[24:24+n], packet[24+n:]:
        assert 32 <= len(s) <= 1316 and s[:4] == b'S3D1'
        views.append(View(*struct.unpack_from('<4BIIiiiHh', s, 4)))
    x, y = views
    assert x[:6] == y[:6] and x.tick == tick
    assert x.gems == bits.bit_count() == a + b
    return Frame(x, y, bits, (a, b), packet)


def frames(worker, actions):
    # communicate drains the worker concurrently, including tick zero.
    wire = b''.join(struct.pack('<II', *pair) for pair in actions)
    result = subprocess.run([worker], input=wire, stdout=subprocess.PIPE, check=True, timeout=60)
    pos = 0
    for tick in range(len(actions) + 1):
        size, = struct.unpack_from('<I', result.stdout, pos)
        pos += 4
        yield decode(result.stdout[pos:pos+size], tick)
        pos += size
    assert pos == len(result.stdout)


def smoke(worker):
    # Opposite court paintings on the very same tick, P1 prevails.
    race = [(k, 6 if k == 5 else k) for k, _ in OPEN]
    assert list(frames(worker, race))[-1].first.stage == 0
    assert list(frames(worker, [(0, k) for _, k in race]))[-1].first.stage == 2
    # With P1 waiting seven frames, both hit the first crystal on tick 293.
    # Either rider alone can reach it on that tick. A one-tick delay changes credit.
    a = [0] * 7 + [4] * 100
    b = [4] * 107
    idle = [0] * len(b)
    for l, r, expected in [(a, idle, (1, 0)), (idle, b, (0, 1)), (a, b, (1, 0)),
                           ([0] + a[:-1], b, (0, 1))]:
        history = list(frames(worker, OPEN + list(zip(l, r))))
        assert history[186].first.stage == 0 and history[-2].bits == 0
        assert history[-1].first.tick == 293 and history[-1].bits == 2
        assert history[-1].credits == expected
    follow = OPEN + [(0, 4)] * 107 + [(4, 0)] * 104
    history = list(frames(worker, follow))
    assert all(f.credits == (0, 1) and f.bits == 2 for f in history[293:])
    assert history[-1].first.z >= history[293].second.z - 400
    # P2 pauses, both hold movement, P1 resumes. P2 retries then P1 exits.
    actions = follow + [(4, 64)] + [(4, 1)] * 90 + [(64, 1), (0, 32), (2048, 0)]
    history = list(frames(worker, actions))
    paused = history[len(follow)+1:-3]
    assert len(paused) == 91 and all(f.first.mode == 2 for f in paused)
    assert all(f.first[6:] == paused[0].first[6:] and f.second[6:] == paused[0].second[6:]
               and f.bits == 2 for f in paused)
    assert history[-3].first.mode == 1 and history[-3].bits == 2
    assert history[-2].first.stage == 0 and history[-2].first.total == 0
    assert history[-1].first.stage == 3 and history[-1].bits == 0
    return {'first_crystal_tick': 293, 'tie_credit': [1, 0], 'one_tick_later': [0, 1],
            'duplicate_credit': False, 'pause_frames': len(paused), 'retry_exit': True}


def run(worker, actions):
    digest = hashlib.sha256()
    stages = []
    previous = None
    for f in frames(worker, actions):
        digest.update(struct.pack('<I', len(f.packet)))
        digest.update(f.packet)
        if previous is not None:
            if f.first.stage == previous.first.stage and f.first.mode >= 3 > previous.first.mode:
                stages.append([f.first.tick, f.first.stage, *f.credits])
        previous = f
    return {'length_prefixed_sha256': digest.hexdigest(), 'finish_tick_stage_p1_p2': stages,
            'total': f.first.total, 'falls': f.first.falls, 'mode': f.first.mode}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--worker', type=Path, default=ROOT / 'server/duet')
    args = parser.parse_args()
    worker = args.worker.resolve()
    if not __debug__:
        raise RuntimeError('Run without Python -O so checks execute')
    checks = smoke(worker)
    actions = expand(TEAM, 2)
    assert actions == compose() and len(actions) == 4204
    result = run(worker, actions)
    assert run(worker, actions) == result
    assert result['finish_tick_stage_p1_p2'] == [
        [1073, 0, 2, 7], [2318, 1, 6, 5], [3470, 2, 6, 7], [4204, 4, 6, 1]]
    assert result['total'] == 40 and result['falls'] == 0 and result['mode'] == 4
    only_a = run(worker, [(a, 0) for a, b in actions])
    only_b = run(worker, [(0, b) for a, b in actions])
    assert only_a['total'] < 40 and only_b['total'] < 40
    print(json.dumps({'fixture': 'proof/team.tsv', 'ticks': len(actions),
                      'distinct_input_ticks': sum(a != b for a, b in actions),
                      'checks': checks, 'both': result, 'repeat_identical': True,
                      'only_p1_input': only_a, 'only_p2_input': only_b}, indent=2))


if __name__ == '__main__':
    main()
