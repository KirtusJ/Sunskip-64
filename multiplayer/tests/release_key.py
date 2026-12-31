"""Release W during an uplink outage. Measure server movement and recovery in two live browsers."""
from trials import ROOT,HERE,run,pack,sync_playwright,os,json,ExitStack,tempfile,Path,sys,struct
from analyze_runs import expected,read,analyze,checkbytes,first
import time
def one(browsers,base,duration,seed,leased=False,hold=400):
    dest=base/f'{duration}-{seed}'
    dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as d,ExitStack() as ctx:
        tmp=Path(d)
        server=ctx.enter_context(run([HERE/'lease_host.py','@PORT',tmp/'record',tmp/'fresh'] if leased else [ROOT/'game/serve.py','--port','@PORT','--record',tmp/'record']))
        link=ctx.enter_context(run([ROOT/'net/link.py','--listen','@PORT','--target',server.split(':')[1],
            '--profile','clean','--rtt',100,'--jitter',20,'--loss',0,'--seed',seed,
            '--blackout-at',2300,'--blackout-ms',duration,'--blackout-direction','up','--log',tmp/'trace']))
        errors=[];captures=[{},{}];pages=[]
        for i,browser in enumerate(browsers):
            p=browser.new_page(viewport={'width':960,'height':760});pages.append(p)
            p.set_default_timeout(8000)
            # The two observers compose in either order. Use one script for determinism.
            p.add_init_script(script=(HERE/'probe.js').read_text()+((HERE/'lease.js').read_text() if leased else ''))
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.on('crash',lambda _:errors.append('crash'))
            def recv(raw,i=i):
                if isinstance(raw,bytes):
                    t=struct.unpack_from('<I',raw,36)[0]
                    captures[i][t]=raw[:-8]
            p.on('websocket',lambda ws,cb=recv:ws.on('framereceived',cb))
        a,b=pages
        try:
            a.goto('http://'+server);a.click('#create');a.wait_for_selector('#roomCode')
            b.goto('http://'+link);b.fill('#code',a.inner_text('#roomCode'));b.click('#join')
            b.wait_for_selector('#status.live')
            b.wait_for_function('probe.sends.length && performance.now() - probe.sends[0][0]>=1860')
            b.keyboard.down('w');b.wait_for_timeout(hold);b.keyboard.up('w')
            b.wait_for_timeout(1800)
            a.keyboard.press('Space',delay=72);b.wait_for_timeout(1000)
            observed=[p.evaluate('probe') for p in pages]
        finally:
            for page in pages[::-1]:page.close()
        time.sleep(.2);ctx.close()
        for path,name in [(next((tmp/'record').glob('*.jsonl')),'host'),(tmp/'trace','link')]:
            (dest/(name+'.jsonl.gz')).write_bytes(pack(path.read_bytes()))
        for i,seen in enumerate(captures):
            (dest/f'p{i+1}.bin.gz').write_bytes(pack(b''.join(struct.pack('<I',len(body))+body for body in seen.values())))
        if leased:(dest/'fresh.jsonl.gz').write_bytes(pack((tmp/'fresh').read_bytes()))
        (dest/'data.json.gz').write_bytes(pack(json.dumps(dict(seed=seed,duration=duration,errors=errors,pages=observed)).encode()))
    return verify(dest)
def verify(dest):
    data=json.loads(read(dest/'data.json.gz'))
    a,b=data['pages']
    assert not data['errors'] and all(p['joins']==1 and not p['closes'] for p in [a,b])
    states=expected(dest/'host.jsonl.gz')
    common=checkbytes(dest/'p1.bin.gz',states)&checkbytes(dest/'p2.bin.gz',states)
    net=analyze(dest/'link.jsonl.gz')
    assert net['flows']==1 and net['config']['seed']==data['seed']
    events=[json.loads(line) for line in read(dest/'link.jsonl.gz').splitlines()]
    origin=next(r['t'] for r in events if r['event']=='open')
    leased=(dest/"fresh.jsonl.gz").exists()
    cmds=[e for e in events if e['event']=='send' and e['direction']=='up' and not e['ack'] and e['attempt']==1 and e['bytes']==(18 if leased else 14)]
    assert len(cmds)>=len(b["sends"]) and all(cmds[j]["seq"]==v[1]+1 for j,v in enumerate(b["sends"]))
    down=first(b['sends'],lambda r:r[2]==4)
    up=first(b['sends'],lambda r:r[1]>down[1] and r[2]==0)
    ack=first(b['arrivals'],lambda r:r[2]>=up[1])
    cmd=cmds[b['sends'].index(up)]
    seq=cmd['seq']
    discarded=[r for r in events if r['event']=='drop' and r['direction']=='up' and r['seq']==seq and not r['ack']]
    masks=[json.loads(l)[1] for l in read(dest/'host.jsonl.gz').splitlines()[1:]]
    held=[t for t,m in enumerate(masks,1) if m[1]&4]
    spans=[]
    for t in held:
        if not spans or t!=spans[-1][-1]+1:spans.append([t,t])
        else:spans[-1][-1]=t
    assert any(r[3]>0 for r in b['draws']) and ack and len(held)>0
    stale=0
    if leased:
        issued=[json.loads(line) for line in read(dest/'fresh.jsonl.gz').splitlines()]
        for tick,number,mask,seen,drop in issued:
            assert 0<=seen<=tick and drop==bool(mask and (mask&~15)==0 and tick-seen>=24)
            stale+=drop
    return dict(leased=leased,stale=stale,seed=data['seed'],ms=data['duration'],key_ms=round(up[0]-down[0],2),
        release_into_outage=round(cmd['t']-origin-2300,2),release_discards=len(discarded),
        ack_ms=round(ack[0]-up[0],2),held_ticks=len(held),periods=spans,
        z_start=states[0].second.z,z_first_neutral=states[held[-1]+1].second.z,z_last=states[-1].second.z,common=len(common),verified=len(states))
if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    if sys.argv[2]=='check':print(json.dumps([verify(d) for d in sorted(folder.iterdir()) if d.is_dir()],indent=2))
    else:
        with sync_playwright() as p:
            bs=[p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']) for _ in range(2)]
            try:
                for seed in map(int,sys.argv[2:]):
                    for duration in (0,350,950,1200):print(one(bs,folder,duration,seed,os.getenv('LEASE')=='1'),flush=True)
            finally:
                for b in bs:b.close()
