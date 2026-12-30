"""Verify and, if necessary, expand the single Tailorbird boot image."""
from pathlib import Path
import gzip
import hashlib
import os
import tempfile

ROOT = Path(__file__).resolve().parent


def prepare(base=ROOT):
    path = base / "Sunskip-64.iso"
    checks = (base / "os/evidence/SHA256SUMS").read_text().splitlines()
    expected, = [line.split()[0] for line in checks if line.split()[-1] == path.name]
    if path.exists():
        with path.open("rb") as source:
            current = hashlib.sha256()
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                current.update(chunk)
            if current.hexdigest() != expected:
                raise SystemExit(f"{path} differs from this release. Move it aside to preserve it.")
        return path
    print("Unpacking the Tailorbird boot disk…", flush=True)
    h = hashlib.sha256()
    tmp = tempfile.NamedTemporaryFile(dir=base, prefix=".sunskip-", delete=False)
    try:
        with tmp, gzip.open(path.with_suffix(".iso.gz"), "rb") as image:
            for block in iter(lambda: image.read(1024 * 1024), b""):
                if tmp.tell() + len(block) > 128 * 1024 * 1024:
                    raise SystemExit("Unexpected disk length.")
                h.update(block)
                tmp.write(block)
        if h.hexdigest() != expected:
            raise SystemExit("Disk checksum mismatch. Download the complete project again.")
        if path.exists():
            raise SystemExit("A disk appeared during extraction. Run the launcher again.")
        os.replace(tmp.name, path)
        return path
    finally:
        Path(tmp.name).unlink(missing_ok=True)


if __name__ == "__main__":
    prepare()
