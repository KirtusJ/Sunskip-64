"""Capture the full X11 screen while two real Firefox processes play Sunskip.
External keyboard and mouse only. No code injection and no browser protocol."""
import argparse,subprocess as sp,sys,os,time,shutil,hashlib,secrets,json,re,tempfile,signal,gzip
from pathlib import Path
from contextlib import ExitStack
from time import monotonic as now,sleep
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
XDOT='xdotool'
def command(*a):return sp.check_output(list(map(str,a)),timeout=6).decode().strip()
def x(*a):return command(XDOT,*a)
def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:proc.wait(timeout=5)
        except sp.TimeoutExpired:proc.kill();proc.wait()
def filehash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def launch(out,number,seed,rate):
    out.mkdir(parents=True,exist_ok=False)
    browser=Path(os.environ['FIREFOX']).resolve()
    assert json.loads((browser.parent/'distribution/policies.json').read_text())==json.loads((HERE/'policies.json').read_text())
    display='127.0.0.1:'+str(number)
    os.environ.update(DISPLAY=display,MOZ_ENABLE_WAYLAND='0',GDK_BACKEND='x11',
      LIBGL_ALWAYS_SOFTWARE='1',LP_NUM_THREADS='3',MOZ_CRASHREPORTER_DISABLE='1')
    meta=dict(version=command(browser,'--version'),esr_launcher=filehash(browser),
        engine=filehash(browser.parent/'libxul.so'),distribution=filehash(HERE/'policies.json'),
        profile=filehash(HERE/'profile.js'),worker=filehash(ROOT/'game/server/duet'),
        adapter=filehash(ROOT/'net/link.py'),geometry=[1920,960],rate=rate,seed=seed,windows=[],events=[])
    def save(): (out/'session.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n')
    with tempfile.TemporaryDirectory() as d,ExitStack() as cleanup:
        tmp=Path(d)
        def start(tag,args):
            log=cleanup.enter_context((out/(tag+'.log')).open('wb'))
            task=sp.Popen(list(map(str,args)),stdout=log,stderr=sp.STDOUT)
            cleanup.callback(stop,task)
            return task
        auth=tmp/'xauthority';auth.touch(mode=0o600)
        os.environ['XAUTHORITY']=str(auth)
        command('xauth','add',display,'.',secrets.token_hex(16))
        xv=start('display',['Xvfb',':'+str(number),'-auth',auth,'-nolisten','unix','-nolisten','local',
                           '-listen','tcp','-pn','-noreset','-screen','0','1920x960x24','+extension','GLX'])
        sleep(.5);assert xv.poll() is None
        host=start('server',[sys.executable,ROOT/'game/serve.py','--port',8765,'--record',out/'host'])
        links=[];wins=[];processes=[]
        for i,(r,j,l) in enumerate([(50,5,0.25),(100,20,2)]):
            tag='player'+str(i+1)
            links.append(start('link'+str(i+1),[sys.executable,ROOT/'net/link.py','--listen',8790+i,'--target',8765,
                '--profile','clean','--rtt',r,'--jitter',j,'--loss',l,'--seed',seed+i,'--log',out/(tag+'.jsonl')]))
            profile=tmp/tag;profile.mkdir();shutil.copy(HERE/'profile.js',profile/'user.js')
            proc=start(tag,[browser,'-no-remote','-profile',profile,'-new-window','about:support'])
            processes.append(proc)
            deadline=now()+20
            while now()<deadline:
                if proc.poll()!=None:raise RuntimeError('Firefox exited')
                try:
                    windows=x('search','--onlyvisible','--class','firefox').splitlines()
                    ids=[v for v in windows if v not in wins and 'Troubleshooting' in x('getwindowname',v)]
                    if ids:break
                except sp.CalledProcessError:pass
                sleep(.15)
            else:raise RuntimeError('Firefox startup timeout')
            w=ids[0];wins.append(w)
            x('windowsize',w,960,960,'windowmove',w,960*i,0,'windowfocus',w)
            sleep(.65)
            pid=int(x('getwindowpid',w))
            info=dict(pid=pid,executable=Path(f'/proc/{pid}/exe').resolve().name,
               window=w,geometry=x('getwindowgeometry',w),title=x('getwindowname',w),
               rtt_ms=r,jitter_ms=j,loss_pct=l,endpoint='http://127.0.0.1:'+str(8790+i))
            meta['windows'].append(info)
            assert pid==proc.pid and 'firefox' in info['executable']
        assert wins[0]!=wins[1]
        sleep(1.2)
        def focus(i):x('windowraise',wins[i],'windowfocus',wins[i])
        def key(*names):x('key','--delay',50,*names)
        def nav(i):
            focus(i);key('ctrl+l');sleep(.12)
            x('type','--delay',46,meta['windows'][i]['endpoint']+'/')
            sleep(.34);key('Return')
        def click(i,px,py):
            focus(i);x('mousemove',960*i+px,py);sleep(.16);x('click',1)
        def waittitle(i,pattern,seconds=8):
            deadline=now()+seconds
            while now()<deadline:
                title=x('getwindowname',wins[i])
                m=re.search(pattern,title)
                if m:return m
                sleep(.1)
            raise RuntimeError('Unexpected Firefox title '+title)
        def mark(event):
            sec=round(now()-starttime,3)
            print(sec,event,flush=True)
            meta['events'].append([sec,event]);save()
        focus(0);x('mousemove',450,42)
        assert all(p.poll() is None for p in links+[host,xv]+processes)
        movie=out/'firefox.mp4'
        rec=start('capture',['ffmpeg','-nostdin','-hide_banner','-loglevel','warning','-y',
            '-f','x11grab','-framerate',rate,'-video_size','1920x960','-draw_mouse','1','-i',display,
            '-an','-c:v','libx264','-preset','ultrafast','-crf','16','-threads','4',
            '-pix_fmt','yuv420p','-movflags','+faststart',movie])
        starttime=now();mark('Firefox support pages')
        sleep(1);key('alt+h');sleep(.55);key('a');sleep(1.1)
        tree=command('xwininfo','-root','-tree')
        meta['dialog']=[row.strip() for row in tree.splitlines() if 'About' in row]
        mark('Firefox About dialog')
        sleep(1.6)
        if meta['dialog']:
            d=meta['dialog'][0].split()[0]
            x('windowfocus',int(d,16));key('Escape');sleep(.25)
        else:key('Escape')
        mark('P1 opens the game');nav(0);waittitle(0,'Palace Duet')
        sleep(.75);mark('P2 opens the game');nav(1);waittitle(1,'Palace Duet')
        sleep(.85);mark('P1 creates a room');click(0,755,548)
        code=waittitle(0,r'P1 . ([A-Z2-9]{6}) . Sunskip').group(1)
        sleep(.7);mark('P2 enters the code');click(1,717,668)
        x('type','--delay',130,code);sleep(.38);click(1,849,668)
        waittitle(1,'P2 . '+code)
        meta['titles']=[x('getwindowname',w) for w in wins]
        mark('Shared room')
        sleep(1.35)
        x('mousemove',959,890)
        focus(1);mark('Teal jumps');key('space');sleep(.55)
        focus(0);mark('Gold jumps');key('space');sleep(1.15)
        mark('Gold heads for the left painting')
        x('keydown','w','keydown','a');sleep(1.56);x('keyup','a')
        sleep(1.32);key('space');sleep(.19);x('keyup','w')
        sleep(1.25)
        focus(1);mark('Teal runs');x('keydown','w');sleep(1.93);x('keyup','w')
        sleep(.85)
        focus(0);mark('Gold follows');x('keydown','w');sleep(1.91);x('keyup','w')
        sleep(1.1)
        mark('Gold opens the shared map');key('p');sleep(.6)
        focus(1);key('e');sleep(1)
        mark('Teal closes the map');key('p');sleep(.62)
        key('space');sleep(1.05)
        mark('Teal returns both to court');key('x');sleep(1)
        mark('Teal runs toward Aurora Chute')
        x('keydown','w','keydown','d');sleep(1.56);x('keyup','d')
        sleep(1.32);key('space');sleep(.24);x('keyup','w');sleep(1.25)
        mark('Two views on the chute')
        key('space');sleep(.43);focus(0);key('space');sleep(2.25)
        assert all(p.poll() is None for p in links+[host,xv,rec]+processes)
        mark('End of continuous capture')
        rec.send_signal(signal.SIGINT);rc=rec.wait(timeout=10)
        assert rc in (0,255)
        meta['sha256']=filehash(movie)
        meta['probe']=json.loads(command('ffprobe','-v','error','-of','json','-show_entries','stream=width,height,nb_frames,duration,codec_name,r_frame_rate',movie))
        save()
        for p in processes:stop(p)
        sleep(.25)
    for f in out.glob('*.jsonl'):
        f.with_suffix('.jsonl.gz').write_bytes(gzip.compress(f.read_bytes(),mtime=0));f.unlink()
    records=list((out/'host').glob('*.jsonl'));assert len(records)==1
    (out/'host.jsonl.gz').write_bytes(gzip.compress(records[0].read_bytes(),mtime=0))
    records[0].unlink();(out/'host').rmdir()
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('dest',type=Path);a.add_argument('--display',type=int,default=91)
    a.add_argument('--seed',type=int,default=610);a.add_argument('--fps',type=int,default=24)
    o=a.parse_args();launch(o.dest.resolve(),o.display,o.seed,o.fps)
