"""Exercise the private network fixture at Festival size without touching the release."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT/'art'
WINGS = ('sun-2.hg', 'east-2.hg', 'west-2.hg')


def replay(disk, destination, mode):
    full = mode != 'centre'

    name = 'festival.hg' if full else WINGS[0]
    payload = b''.join((ART/f).read_bytes() for f in (WINGS if full else WINGS[:1]))
    driver = (ROOT/'os/network/transfer.py').read_text()
    if "mesh = root/'art'/'sun-1.hg'" not in driver:
        raise RuntimeError('Expected the packaged Gallery fixture')
    with TemporaryDirectory() as directory:
        base = Path(directory)
        art = base/'art'
        art.mkdir()
        lab = base/'os/network'
        lab.mkdir(parents=True)
        for f in ('Concert.blend', 'export.py'):
            shutil.copyfile(ART/f, art/f)
        shutil.copytree(ROOT/'firmware', base/'firmware')
        (art/name).write_bytes(payload)
        script = lab/'transfer.py'
        if mode == 'rebake':
            # --write targets the temporary exporter's own folder. Keep the
            # fixed response bytes outside that folder for comparison.
            opts = "'--one', 'sun-1.hg', str(out)"
            read = 'body = out.read_bytes()'
            if driver.count(opts) != 1 or driver.count(read) != 1:
                raise RuntimeError('The export interface changed')
            driver = driver.replace(opts, "'--write'")
            driver = driver.replace(read,
                f"body = b''.join((root/'art'/f).read_bytes() for f in {WINGS!r})")
        script.write_text(driver.replace('sun-1.hg', name))
        args = [sys.executable, '-B', str(script), str(disk), str(destination)]
        if mode != 'full':
            args.append('--blender')
        subprocess.run(args,check=True)


if __name__ == '__main__':
    if len(sys.argv)!=4 or sys.argv[1] not in ('centre','full','rebake'):
        sys.exit('Usage: festival.py centre|full|rebake Sunskip-64.iso NEW_DIRECTORY')
    replay(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve(),sys.argv[1])
