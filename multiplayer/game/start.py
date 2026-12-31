"""Launch a local Sunskip Palace session. See serve.py for a detached host."""
from pathlib import Path
import argparse,os,platform,socket,subprocess,sys,threading,time,webbrowser

ROOT=Path(__file__).resolve().parent
WIN=os.name=='nt'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--no-browser',action='store_true')
    p.add_argument('--port',type=int,default=8765)
    o=p.parse_args()
    if sys.version_info<(3,11):sys.exit('Use Python 3.11 or later.')
    try:
        from aiohttp.web import AppKey
    except ImportError:
        env=ROOT/'.sunskip'
        exe=env/('Scripts/python.exe' if WIN else 'bin/python')
        if Path(sys.prefix)==env:
            sys.exit('Install requirements.txt in the .sunskip environment.')
        if not exe.exists():
            print('Creating a Python environment in .sunskip for the local server.',flush=True)
            subprocess.check_call([sys.executable,'-m','venv',str(env)])
        if subprocess.run([str(exe),'-c','from aiohttp.web import AppKey'],stderr=subprocess.DEVNULL).returncode:
            subprocess.check_call([str(exe),'-m','pip','install','-r',str(ROOT/'requirements.txt')])
        sys.exit(subprocess.call([str(exe),str(ROOT/'start.py'),*sys.argv[1:]]))
    from serve import SIM,create_app,web
    from rooms import DUET
    for executable,magic in [(SIM,b'S3D1'),(DUET,b'DUO1')]:
        try:
            if not WIN:executable.chmod(executable.stat().st_mode|0o100)
            initial=subprocess.check_output([executable],input=b'',timeout=5)
            if initial[4:8]!=magic:raise RuntimeError('Wrong game protocol')
        except (OSError,subprocess.SubprocessError) as exc:
            sys.exit(f'{exc}\nRun python rebuild.py --server with a native C compiler for {platform.machine()}.')
    host='127.0.0.1'
    with socket.socket() as probe:
        try:probe.bind((host,o.port))
        except OSError:probe.bind((host,0))
        port=probe.getsockname()[1]
    url=f'http://{host}:{port}/'
    print(f'Sunskip 64   /   Palace Duet\n\nOpen {url}\nKeep this window open while playing. Ctrl+C stops the server.\n',flush=True)
    if not o.no_browser:
        def launch():
            for _ in range(60):
                try:
                    with socket.create_connection((host,port),timeout=.2):pass
                except OSError:
                    time.sleep(.06)
                    continue
                webbrowser.open(url)
                return
        threading.Thread(target=launch,daemon=True).start()
    web.run_app(create_app(),host=host,port=port,access_log=None,print=None)

if __name__=='__main__':main()
