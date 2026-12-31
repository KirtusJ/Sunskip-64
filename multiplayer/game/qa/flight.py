"""Launch temporary local test servers on available loopback ports."""
from contextlib import contextmanager
from pathlib import Path
import socket,subprocess,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

@contextmanager
def run(args):
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
    with subprocess.Popen([sys.executable,*[str(x).replace('@PORT',str(port)) for x in args]],stdout=subprocess.DEVNULL) as proc:
        try:
            for i in range(100):
                if proc.poll()!=None: raise RuntimeError('Startup failed')
                try:
                    with socket.create_connection(('127.0.0.1',port),timeout=.3):break
                except OSError:time.sleep(.05)
            else: raise TimeoutError()
            yield '127.0.0.1:'+str(port)
        finally:
            proc.terminate()
            proc.wait()

