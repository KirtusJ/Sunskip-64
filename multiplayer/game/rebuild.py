"""Regenerate the renderer and headless simulation from the pinned Palace subset."""
from pathlib import Path
import argparse,hashlib,os,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parent
def run(*args):
    print(' '.join(map(str,args)),flush=True)
    subprocess.run(args,cwd=ROOT,check=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--server',action='store_true',help='Only rebuild the native simulation')
    p.add_argument('--windows',action='store_true',help='Also build x86-64 Windows via Zig')
    o=p.parse_args()
    src=ROOT/'upstream'
    for line in (src/'SHA256SUMS').read_text().splitlines():
        expected,path=line.split('  ',1)
        if hashlib.sha256((src/path).read_bytes()).hexdigest()!=expected:sys.exit('Changed upstream file '+path)
    py=sys.executable
    run(py,'engine/humboldt/transpile.py','upstream','engine/humboldt/game.h','--fuse-paste')
    run(py,'server/generate.py')
    flags=['-O3','-fwrapv','-fno-strict-aliasing','-std=c11']
    for worker in ('server/sim','server/duet'):
        if os.name!='nt':
            run(os.getenv('CC','gcc'),*flags,worker+'.c','-o',worker)
        if o.windows or os.name=='nt':
            run(py,'-m','ziglang','cc','-target','x86_64-windows-gnu',*flags,'-s',worker+'.c','-o',worker+'.exe')
    if not o.server:
        run(py,'client/generate.py')
        shutil.copyfile(src/'Heliograph/assets/heliograph.pack',ROOT/'client/heliograph.pack')
        args=(ROOT/'client/build.sh').read_text().split('python -m ziglang cc ')[1].split()
        subprocess.run([py,'-m','ziglang','cc',*args],check=True,cwd=ROOT/'client')
if __name__=='__main__':main()
