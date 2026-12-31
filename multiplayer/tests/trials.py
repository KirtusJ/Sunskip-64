"""Two independent Chromium processes. Exercise the unmodified UI against controlled link conditions."""
from pathlib import Path
from contextlib import ExitStack
from playwright.sync_api import sync_playwright
import hashlib,sys,os,json,struct,gzip,time,random,shutil,tempfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'game/qa'))
from flight import run
# RTT ms, uniform one-way half-width ms, independent per-attempt drop %, optional fault.
SCENARIOS={
    'loopback':(0,0,0,[]),
    'nearby':(24,3,.1,[]),
    'fixed':(50,5,.25,[]),
    'delay':(100,0,0,[]),
    'variable':(100,20,0,[]),
    'lossy':(100,20,2,[]),
    'distant':(180,40,5,[]),
    'burst':(100,20,0,['--burst-at',168,'--burst-count',5]),
    'outage':(100,20,0,['--blackout-at',4400,'--blackout-ms',350,'--blackout-direction','both'])
}
def flags(tag,seed,port,path):
    r,j,l,x=SCENARIOS[tag]
    return [ROOT/'net/link.py','--listen','@PORT','--target',port,'--profile','clean','--rtt',r,'--jitter',j,'--loss',l,'--seed',seed,'--log',path,*x]
def sha(x):return hashlib.sha256(x).hexdigest()
def pack(data):return gzip.compress(data,compresslevel=6,mtime=0)
def trial(browsers,tag,seed,work,count=10):
    work.mkdir(exist_ok=False,parents=True)
    starts=[];captures=[{},{}];errors=[]
    with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
        tmp=Path(tmp)
        host=stack.enter_context(run([ROOT/'game/serve.py','--port','@PORT','--record',tmp/'record']))
        # P1 has a direct reference connection. P2 always traverses the relay.
        link=stack.enter_context(run(flags(tag,seed,host.split(':')[1],tmp/'relay')))
        def setup(i):
            page=browsers[i].new_page(viewport={'width':1000,'height':790})
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('crash',lambda _:errors.append('crash'))
            page.set_default_timeout(8000)
            page.add_init_script(path=HERE/'probe.js')
            def recv(data):
                if isinstance(data,bytes):
                    t=struct.unpack_from('<I',data,36)[0]
                    d=data[:-8]
                    if t in captures[i] and captures[i][t]!=d:errors.append('inconsistent repeat')
                    captures[i][t]=d
            page.on('websocket',lambda ws:ws.on('framereceived',recv))
            return page
        a,b=pages=[setup(0),setup(1)]
        a.goto('http://'+host+'/');a.click('#create')
        a.wait_for_selector('#roomCode');code=a.inner_text('#roomCode')
        b.goto('http://'+link+'/');b.fill('#code',code);b.click('#join')
        for p in pages:p.wait_for_selector('#status.live')
        a.wait_for_timeout(570)
        a.keyboard.press('Space',delay=45)
        b.wait_for_function("probe.draws.some(r=>r[3]>0)")
        a.wait_for_timeout(450)
        t0=time.monotonic()
        for k in range(count):
            b.wait_for_timeout(max(0,(t0+1.33*k-time.monotonic())*1000))
            starts.append(round((time.monotonic()-t0)*1000,2))
            b.keyboard.press('Space',delay=62)
        b.wait_for_timeout(1750)
        samples=[p.evaluate('window.probe') for p in pages]
        for p in reversed(pages):p.close()
        time.sleep(.15)
        stack.close()
        records=list((tmp/'record').glob('*.jsonl'))
        assert len(records)==1
        for file,data in [('link',(tmp/'relay').read_bytes()),('host',records[0].read_bytes())]:
            (work/(file+'.jsonl.gz')).write_bytes(pack(data))
        for i in range(2):
            (work/f'p{i+1}.bin.gz').write_bytes(pack(b''.join(struct.pack('<I',len(d))+d for d in captures[i].values())))
        profile=dict(tag=tag,params=SCENARIOS[tag],seed=seed,browser=browsers[0].version,count=count,
            link_sha=sha((ROOT/'net/link.py').read_bytes()),starts=starts,errors=errors,pages=samples)
        (work/'measure.json.gz').write_bytes(pack(json.dumps(profile,separators=(',',':')).encode()))
        assert not errors and all(p['joins']==1 and not p['closes'] and p['seat']==i for i,p in enumerate(samples))
        print(tag,seed,len(captures[0]),len(captures[1]),[len(p['draws']) for p in samples],flush=True)
def batch(dest,seed,tags,count=10):
    with sync_playwright() as p:
        browsers=[p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']) for _ in range(2)]
        try:
            for tag in tags:trial(browsers,tag,seed,dest/(tag+'-'+str(seed)),count)
        finally:
            for b in browsers:b.close()
if __name__=='__main__':
    dest=Path(sys.argv[1]).resolve()
    for arg in sys.argv[2:]:
        seed,*tags=arg.split(',')
        if not tags:
            tags=list(SCENARIOS);random.Random(int(seed)).shuffle(tags)
        batch(dest,int(seed),tags)
