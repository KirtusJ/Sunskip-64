"""Re-run the palace-only Heliograph turntable study from the repository."""
import argparse
import gzip
import hashlib
import json
import platform
import shutil
import statistics
import struct
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PACK = ROOT/'Heliograph/assets/heliograph.pack'
BATCH = 360
COUNTS = ('source', 'submitted', 'culled', 'transformed', 'rasterized',
          'covered_triangles', 'writing_triangles', 'samples', 'writes')


def require(good, why):
    if not good:
        raise ValueError(why)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def prepare(work):
    for src in ('Heliograph/shared/scene.txt', 'game/mesh.txt'):
        shutil.copy(ROOT/src, work)
    # Include the real game palette without the selected embedded court LOD.
    source = (ROOT/'game/palace.txt').read_text()
    start = source.index('data PAL_COLOURS =')
    end = source.index('\n}', source.index('fn pal_ink'))+2
    (work/'palace.txt').write_text('use mesh\n'+source[start:end]+'\n')
    shutil.copy(HERE/'turntable.txt', work)


def run(work, source, width, shots=False, renderer='helio'):
    return subprocess.check_output([
        ROOT/'tools'/renderer, 'run', work/'turntable.txt', PACK, source,
        f'={width}', f'={int(shots)}', '--allow', 'functions',
        '--memory', '160000000', '--steps', '30000000000'
    ])


def frame_check(work, source, width):
    value = run(work, source, width, True)
    require(len(value) == 12*width*width*9//16*8, 'Missing sampled views')
    require(value == run(work, source, width, True, 'reference'),
            'Colour or depth disagrees with oracle')
    palette = (ROOT/'game/palace.txt').read_text()
    strip = bytes.fromhex(palette.split('data PAL_COLOURS =', 1)[1].split('fn pal_ink', 1)[0])
    swatches = {int.from_bytes(strip[k:k+3], 'big') for k in range(0,len(strip),3)}
    area = width*width*9//16
    for j in range(12):
        colours = memoryview(value)[j*area*8:j*area*8+4*area].cast('I')
        require(set(colours) <= swatches | {0}, 'Unexpected palette colour')
        require(not any(any(edge) for edge in (colours[:width], colours[-width:],
                                               colours[::width], colours[width-1::width])),
                'Silhouette outside turntable view')
    return sha(value)


def inspect(work, record):
    result = {}
    traces = ['detail,width,angle_index,' + ','.join(COUNTS)]
    for level in range(3):
        parts = [(HERE/f'{wing}-{level}.hg').read_bytes() for wing in ('sun', 'west', 'east')]
        source = work/f'flight-{level}.bin'
        source.write_bytes(b''.join(parts))
        v, t, _ = zip(*(struct.unpack_from('<III', b) for b in parts))
        verts = sum(v)
        tris = sum(t)
        for width in (320, 640):
            key = f'{level}-{width}'
            digest = frame_check(work, source, width)
            raw = run(work, source, width)
            rows = list(struct.iter_unpack('<9I', raw))
            require(len(rows) == BATCH, key+' length')
            for i, values in enumerate(rows):
                require(values[:4] == (tris, tris, 0, verts), key+' incomplete submission')
                require(values[-1] > 0, key+' empty image')
                traces.append(','.join(map(str, (level, width, i, *values))))
            result[key] = dict(mesh_bytes=source.stat().st_size,
                               mesh_sha256=sha(source.read_bytes()),
                               colour_depth_sha256=digest,
                               counter_sha256=sha(raw),
                               triangles=tris, vertices=verts,
                               peak_writes=max(row[-1] for row in rows),
                               batch_ms_per_frame=[])
    if record:
        # Rotate the three detail settings through first, middle and last.
        for turn in range(3):
            for index in range(3):
                level = (turn + index) % 3
                source = work/f'flight-{level}.bin'
                for width in ((640, 320) if turn == 1 else (320, 640)):
                    case = result[f'{level}-{width}']
                    tick = time.perf_counter()
                    repeat = run(work, source, width)
                    ms = (time.perf_counter()-tick)*1000/BATCH
                    require(sha(repeat) == case['counter_sha256'], 'Counter drift')
                    case['batch_ms_per_frame'].append(round(ms, 5))
    for key, row in result.items():
        samples = row['batch_ms_per_frame']
        print(key, row['triangles'], 'triangles,', row['vertices'], 'vertices',
              f'median {statistics.median(samples):.4f} ms' if samples else '')
    return result, ('\n'.join(traces)+'\n').encode()


def main():
    options = argparse.ArgumentParser()
    options.add_argument('--record', action='store_true', help='Overwrite local measurements')
    args = options.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        work = Path(tmp)
        prepare(work)
        data, traces = inspect(work, args.record)
    dest = HERE/'study.json'
    counts = HERE/'counters.csv.gz'
    metadata = dict(host_runner=sha((ROOT/'tools/helio').read_bytes()),
                    reference=sha((ROOT/'tools/reference').read_bytes()),
                    probe=sha((HERE/'turntable.txt').read_bytes()), batch_frames=BATCH)
    if args.record:
        dest.write_text(json.dumps(dict(system=platform.platform(), **metadata, cases=data),
                                   indent=2)+'\n')
        counts.write_bytes(gzip.compress(traces, mtime=0))
        print('Saved', len(data), 'cases.')
    else:
        saved = json.loads(dest.read_text())
        require(all(saved[k] == v for k,v in metadata.items()), 'Changed probe or runner')
        expected = saved['cases']
        for case in expected.values():
            values = case['batch_ms_per_frame']
            require(len(values) == 3 and min(values) > 0, 'Missing time sample')
            case['batch_ms_per_frame'] = []
        require(data == expected, 'Results have changed')
        require(traces == gzip.decompress(counts.read_bytes()), 'Counter table differs')
        print('Verified 2160 frame counters and 72 colour/depth snapshots.')


if __name__ == '__main__':
    main()

