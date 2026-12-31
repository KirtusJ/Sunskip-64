"""Build a client-only web ZIP with a default WebSocket endpoint, if needed."""
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import argparse,json
ROOT=Path(__file__).resolve().parent
def make(target,endpoint=None):
    if endpoint:
        u=urlsplit(endpoint)
        if u.scheme not in ('ws','wss') or not u.hostname or u.username or u.password or u.fragment:
            raise ValueError('Use a ws:// or wss:// endpoint without credentials or fragments.')
    with ZipFile(target,'w') as z:
        def add(name,data):
            item=ZipInfo(name,(2026,12,30,0,0,0));item.external_attr=0o100644<<16
            z.writestr(item,data,compress_type=ZIP_DEFLATED,compresslevel=9)
        for name in ['index.html','style.css','player.js','view.js','gl.js','heliograph.pack','view.wasm','palace.png']:
            data=(ROOT/'client'/name).read_bytes()
            if name=='player.js' and endpoint:
                match=b"new URLSearchParams(location.search).get('server')||"
                assert data.count(match)==1
                data=data.replace(match,match+json.dumps(endpoint).encode()+b'||')
            add(name,data)
        for f in sorted((ROOT/'upstream/Heliograph/notices').iterdir()):
            add('notices/'+f.name,f.read_bytes())
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--server')
    a=p.parse_args()
    make(a.output,a.server)
