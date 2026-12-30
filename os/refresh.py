"""Rebuild a trusted Sunskip disk from its own sources and the local game.

Run from the release root with Python 3.8+ on x86-64 Linux. The disk contains
the kernel, the raw Hall, the system manifest, builder and application sources.
Pass the packaged gzip image or its uncompressed contents. The builder is unmodified.
"""
from hashlib import sha256
import gzip
from pathlib import Path
import re
from shutil import copyfile
from struct import unpack_from
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUNNER = ROOT / 'tools/helio'
HALL = '3abad9e465ff330f5311db0a1575aec57fde3e277e7c8fc581a27a28d9c45938'


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def read_catalogue(raw):
    i = raw.index(b'\rBOOTX64.EFI;1', 16*2048, 512*2048)
    start = unpack_from('<I', raw, i - 30)[0] * 2048
    size = unpack_from('<I', raw, i - 22)[0]
    exe = raw[start:start+size]
    require(len(exe) == size and exe[:2] == b'MZ' and exe[408:414] == b'.rdata', 'EFI layout')
    size, offset = unpack_from('<II', exe, 424)
    cat = exe[offset:offset+size]
    magic, count, end = unpack_from('<8sQQ', cat)
    require(magic == b'TAIRBOS1' and 1 <= count <= 400 and 25664 <= end <= len(cat), 'catalogue')
    parts = {}
    for i in range(count):
        field, data, length, code, n = unpack_from('<32sQQQQ', cat, 64+i*64)
        name = field.rstrip(b'\0').decode('ascii')
        require(name and name not in parts and 25664 <= data <= data+length <= code <= code+n <= end, name)
        parts[name] = cat[data:data+length], cat[code:code+n]
    return parts


def stage(parts, tree):
    pins = {name: h for h, name in (line.split() for line in (HERE/'base.sha256').read_text().splitlines())}
    for name, h in [('build.txt', pins['build.txt']), ('kernel.canary', pins['kernel.canary']), ('hall', HALL)]:
        require(digest(parts[name][0]) == h, name)
        print('matched', name, h)
    for line in parts['system.txt'][0].decode().splitlines():
        if not line or line.startswith('#'):
            continue
        kind, name, relative = line.split()
        if kind in ('file', 'hall', 'tool'):
            target = tree/relative
            require(not Path(relative).is_absolute() and '..' not in Path(relative).parts, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(parts[name][0])
    for local, stored in [('core/render.txt', 'hall/heliograph.txt'), ('assets/heliograph.pack', 'heliograph.pack'),
                          ('shared/scene.txt', 'lib/scene.txt'), ('shared/hud.txt', 'lib/hud.txt')]:
        require((ROOT/'Heliograph'/local).read_bytes() == parts[stored][0], local)


def build(tree, path):
    with path.with_suffix('.log').open('w') as report:
        subprocess.run([RUNNER, 'run', 'build.txt', 'system.txt', '--read', '.', '--allow', 'programs',
                        '--allow', 'log', '--memory', '1800000000', '--steps', '1000000000000',
                        '--output', path], check=True, cwd=tree, stderr=subprocess.STDOUT, stdout=report)


def refresh(source, dest):
    with (gzip.open if source.suffix == '.gz' else open)(source,'rb') as stream:
        base = stream.read(128*1024*1024)
    h = digest(base)
    require(h == (HERE/'evidence/SHA256SUMS').read_text().split()[0], 'unrecognised release image')
    print('input', h)
    parts = read_catalogue(base)
    dest.mkdir()
    tree = dest/'os'
    tree.mkdir()
    stage(parts, tree)
    old = dest/'baseline.iso'
    build(tree, old)
    require(base == old.read_bytes(), 'failed unmodified rebuild')
    old.unlink()
    print('PASS byte-identical unmodified rebuild')
    apps = tree/'assets/apps.txt'
    lines = apps.read_bytes().splitlines(keepends=True)
    require(lines[-1].startswith(b'sunskip|'), 'missing launcher entry')
    lines[-1] = (HERE/'app.txt').read_bytes()
    require(lines[-1].startswith(b'sunskip|') and lines[-1].endswith(b'|single|256\n')
            and lines[-1].count(b'\n') == 1, 'launcher entry')
    apps.write_bytes(b''.join(lines))
    screen = tree/'programs/screen.txt'
    original_screen = screen.read_bytes()
    marker = b'# An opt-in game window receives a matching release'
    require(original_screen.count(marker) == 1, 'unexpected desktop overlay')
    keys = (HERE/'keys.txt').read_bytes()
    require(keys.startswith(marker), 'unexpected game key module')
    screen.write_bytes(original_screen.split(marker)[0]+keys)
    manifest = tree/'system.txt'
    marker = b'file programs/sunskip.txt programs/sunskip.txt\n'
    original, sep, tail = manifest.read_bytes().partition(marker)
    require(sep and marker not in tail, 'missing or ambiguous game manifest')
    updated = original + sep
    changed = {'system.txt', 'apps.txt', 'screen', 'programs/screen.txt', 'sunskip', 'sunskip.icon', 'install.stub', 'programs/sunskip.txt'}
    for line in tail.decode().splitlines():
        kind, name, path = line.split()
        require(kind == 'file' and name == path and re.fullmatch('lib/[a-zA-Z0-9_]+[.]txt', path), line)
        changed.add(name)
        (tree/path).unlink()
    for src in sorted((ROOT/'game').glob('*.txt')):
        name = 'lib/'+src.name
        require(not (tree/name).exists() and re.fullmatch('lib/[a-zA-Z0-9_]+[.]txt', name), name)
        changed.add(name)
        copyfile(src, tree/name)
        updated += f'file {name} {name}\n'.encode()
    manifest.write_bytes(updated)
    copyfile(HERE/'sunskip.txt', tree/'programs/sunskip.txt')
    copyfile(HERE/'sunskip.icon', tree/'assets/icons/sunskip.icon')
    check = dest/'check'
    check.mkdir()
    for src in [*sorted((tree/'lib').glob('*.txt')), tree/'programs/sunskip.txt']:
        copyfile(src, check/src.name)
    hb, eh = check/'game.hb', check/'game.eh'
    subprocess.run([RUNNER, 'make', 'sunskip.txt', '--output', 'game.hb'], cwd=check, check=True)
    # Avoid overwriting the screen library of the same basename.
    copyfile(screen, check/'desktop-program.txt')
    subprocess.run([RUNNER, 'make', 'desktop-program.txt', '--output', 'desktop.hb'], cwd=check, check=True)
    subprocess.run([RUNNER, 'code', 'desktop.hb', 'desktop.eh'], cwd=check, check=True)
    subprocess.run([RUNNER, 'code', hb, eh], check=True)
    image = dest/'staged.iso'
    build(tree, image)
    subprocess.run([RUNNER, 'run', HERE/'verify.txt', image, hb, eh, '--memory', '600000000',
                    '--read', '.'], cwd=tree, check=True)
    for reference, error in [(hb, 'Sunskip bytecode mismatch'), (eh, 'Sunskip executable mismatch')]:
        short = check/'shortened'
        short.write_bytes(reference.read_bytes()[:-1])
        a, b = (short, eh) if reference == hb else (hb, short)
        probe = subprocess.run([RUNNER, 'run', HERE/'verify.txt', image, a, b, '--memory', '600000000',
                                '--read', '.'], cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        require(probe.returncode and error.encode() in probe.stdout, 'truncated comparison control')
        print('PASS truncated reference rejected with', error)
        short.unlink()
    result = image.read_bytes()
    fresh = read_catalogue(result)
    for name in (parts.keys() | fresh.keys()) - changed:
        require(fresh.get(name) == parts.get(name), 'changed OS component '+name)
    require(fresh['sunskip'] == (hb.read_bytes(), eh.read_bytes()), 'unexpected program')
    desktop = ((check/'desktop.hb').read_bytes(), (check/'desktop.eh').read_bytes())
    require(fresh['screen'] == desktop, 'window service compilation')
    print('PASS independent window service compilation including pressed and released keys')
    print('PASS unchanged data and machine code for', len(parts.keys()-changed), 'other parts')
    print('EH02 SHA256', digest(eh.read_bytes()))
    image.rename(dest/'Sunskip-64.iso')
    line = digest(result)+'  Sunskip-64.iso\n'
    (dest/'SHA256SUMS').write_text(line)
    print(line, end='')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: python3 os/refresh.py Sunskip-64.iso.gz NEW_DIRECTORY')
    refresh(Path(sys.argv[1]), Path(sys.argv[2]).resolve())
