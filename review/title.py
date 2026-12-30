"""Reproduce the title workload with the release disk and two temporary controls.
Run from a trusted release on x86-64 Linux. Only observations survive.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse, gzip, os, shutil, subprocess, sys
from costs import HERE, FINAL, require, parse
ROOT=HERE.parent

def change(path,before,after):
    code=path.read_text()
    require(code.count(before)==1,'unexpected code in '+str(path))
    path.write_text(code.replace(before,after))

def driver(tmp):
    # Idle defaults to a maximized window. The default client is smaller
    # than the original minimum pixel-change threshold. Use its content area.
    job=tmp/'native.py'
    shutil.copy(ROOT/'os/tests/guest.py',job)
    change(job,"not in ('bells'","not in ('idle','bells'")
    change(job,'a.width*a.height//4','640*360//4')
    return job

def build(tmp,method,out):
    src=tmp/('src-'+method)
    src.mkdir()
    for folder in ('game','tools','Heliograph','os'):
        shutil.copytree(ROOT/folder,src/folder)
    if method=='gallery':
        # Keep all the original bytes linked in. Select the play meshes
        # for the architectural layer in both modes.
        change(src/'game/palace.txt','b = concert(i,wide)','b = concert(i,0)')
    elif method=='small':
        # Isolate the fast world path including its simplified sky and
        # expansion. Keep the title models. Never reuse a title cache in play.
        p=src/'game/sun.txt'
        change(p,'if a[SK_SPEED] and m[M_MODE] != 0 {','if a[SK_SPEED] {')
        change(p,'65536+m[M_CLEAR]','65536+m[M_CLEAR]+131072*(m[M_MODE] == 0)')
        change(p,'        ct_decks(s,c,a[SK_COURT],m)\n        sk_shadow',
               '        if m[M_MODE] != 0 { ct_decks(s,c,a[SK_COURT],m) }\n        sk_shadow')
    else: raise ValueError(method)
    dest=tmp/('image-'+method)
    with (out/(method+'-build.log')).open('wb') as log:
        subprocess.run([sys.executable,'-B',src/'os/refresh.py',ROOT/'Sunskip-64.iso.gz',dest],
                       cwd=src,stdout=log,stderr=subprocess.STDOUT,check=True)
    return dest/'Sunskip-64.iso'

def measure(out,methods):
    out.mkdir()
    os.environ['OVMF']=str(ROOT/'firmware')
    os.environ['SUNSKIP_DISPLAY']='1280x800'
    with TemporaryDirectory() as scratch:
        tmp=Path(scratch)
        default=driver(tmp)
        images={}
        for method in methods:
            if method in ('small','gallery'):
                images[method]=build(tmp,method,out)
            else:
                if 'release' not in images:
                    with gzip.open(ROOT/'Sunskip-64.iso.gz') as f, (tmp/'ready.iso').open('wb') as g:
                        shutil.copyfileobj(f,g)
                    images['release']=tmp/'ready.iso'
                images[method]=images['release']
        for suffix,order in [('a',methods),('b',methods[::-1])]:
            for method in order:
                label=method+'-'+suffix
                dest=tmp/label
                job=ROOT/'os/tests/guest.py' if method=='large' else default
                with (out/(label+'.log')).open('wb') as log:
                    subprocess.run([sys.executable,'-B',job,images[method],dest,'idle'],
                                   stdout=log,stderr=subprocess.STDOUT,check=True)
                (out/(label+'-serial.log.gz')).write_bytes(gzip.compress((dest/'serial.log').read_bytes(),mtime=0))
                row=parse(out,label,'title')
                if method in ('release','large'): require(row['image']==FINAL,'release disk mismatch')
                print(label,row,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination',type=Path)
    p.add_argument('--controls',action='store_true',help='build and measure the temporary controls only')
    a=p.parse_args()
    measure(a.destination.resolve(),['gallery','small'] if a.controls else ['release','large'])
