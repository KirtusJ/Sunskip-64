"""Package a detached game host needing no client, textures or game sources."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED,ZipInfo
import sys
ROOT=Path(__file__).resolve().parent
HELP=b"""Sunskip 64   |   WebSocket host
================================
Python 3.11+ and the requirements in requirements.txt are needed.
The supplied workers target x86-64. Linux requires glibc 2.34 or newer.
The Windows worker is a cross-build, untested on Windows.

Install the dependencies inside a virtual environment.
  python -m pip install -r requirements.txt
On Linux enable both native workers.
  chmod +x server/sim server/duet
For a static site running at http://127.0.0.1:8080 launch this service.
  python serve.py --game-only --origin http://127.0.0.1:8080

Client URL for a local two-port test with the default client
  http://127.0.0.1:8080/?server=ws://127.0.0.1:8765/play

The process binds to loopback by default. Use --help for options.
The host has no HTTP game page. The client requires a separate HTTP server.
See the full distribution for source, notices, protocol and tests.
Duo holds disconnected seats for 30 seconds. State is kept in RAM. Stop with Ctrl+C.
"""
def make(target):
    with ZipFile(target,'w') as z:
        def add(name,data,mode=0o644):
            x=ZipInfo(name,(2026,12,30,0,0,0));x.external_attr=(0o100000|mode)<<16
            z.writestr(x,data,compress_type=ZIP_DEFLATED,compresslevel=9)
        add('START.txt',HELP)
        for name in ['requirements.txt','serve.py','rooms.py','server/duet','server/duet.exe','server/DUET.md','ROOMS.md','server/sim','server/sim.exe','upstream/tests/route.tsv','server/PROTOCOL.md']:
            add(name,(ROOT/name).read_bytes(),0o755 if name.startswith(('server/sim','server/duet')) else 0o644)
        for f in sorted((ROOT/'upstream/Heliograph/notices').iterdir()):
            add('notices/'+f.name,f.read_bytes())
if __name__=='__main__':make(sys.argv[1])
