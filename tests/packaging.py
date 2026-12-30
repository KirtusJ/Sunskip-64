"""Exercise the launcher on an extracted, compressed-only game in a spaced path."""
import gzip
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

base = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base))
from prepare import prepare

with tempfile.TemporaryDirectory(prefix="Sunskip QA ") as work:
    here=Path(work)
    (here/"os/evidence").mkdir(parents=True)
    for name in ("Sunskip-64.iso.gz","os/evidence/SHA256SUMS"):
        shutil.copyfile(base/name,here/name)
    image=prepare(here)
    assert prepare(here)==image
    assert not list(here.glob(".sunskip-*"))
    print("PASS compressed-only extraction, content checksum and warm launch")
    image.write_bytes(b"preserve a modified image")
    try:
        prepare(here)
    except SystemExit as e:
        assert "differs" in str(e)
    else: raise AssertionError("changed disk accepted")
    assert image.read_bytes()==b"preserve a modified image"
    image.unlink()
    with gzip.open(here/"Sunskip-64.iso.gz","wb") as f:
        f.write(b"wrong archive")
    try:
        prepare(here)
    except SystemExit as e:
        assert "checksum mismatch" in str(e)
    else: raise AssertionError("incorrect archive accepted")
    assert not image.exists() and not list(here.glob(".sunskip-*"))
    print("PASS changed disk preserved and wrong archive rejected without residue")

