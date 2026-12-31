"""Generate the ACR reference using the stock Linux x86-64 Sunskip runner."""
from pathlib import Path
import argparse,csv,hashlib,json,shutil,struct,subprocess,tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SHA=lambda b:hashlib.sha256(b).hexdigest()
STATE=struct.Struct('<163q384s')
PIXELS=640*360*4
# Intentional controls for title, takeoff, occlusion, portal wipes, all rooms,
# all finishes, map overlays, motion blur impostors and changing speeds.
SHOTS={
 'campaign':[0,1,30,120,180,189,190,194,200,220,300,378,379,380,381,600,870,1073,1074,1110,
             1233,1240,1250,1400,1600,1950,2318,2319,2450,2508,2513,2540,2560,2750,2840,3000,
             3220,3470,3471,3500,3565,3574,3620,3770,3950,4100,4204],
 'roof':[26,70,88,124,174,215,258,283,315,369,414,489,552,590,610,666,720],
 'detour':[1,3,16,37,58,68,72,75,80,88,94,101,116,133,185,224,252,280,320],
 'panorama':[180,300,420,590,750,840,935,1130,1319,1320]
}
def held(*pairs):return [m for n,m in pairs for _ in range(n)]
def route(src):
    rows=[list(map(int,r)) for r in list(csv.reader((src/'tests/route.tsv').read_text().splitlines(),delimiter='\t'))[1:]]
    seq=[]
    for r,q in zip(rows,rows[1:]):
        assert len(seq)+1==r[0]
        seq.extend([r[1]]*(q[0]-r[0]))
    assert rows[-1][:2]==[len(seq)+1,-1]
    return seq,rows
def traces(src,work):
    sim=['./helio','run','roof.txt','--steps','8000000000']
    roof=subprocess.check_output(sim,cwd=work)
    assert len(roof)==720*4
    left,right,up,down=131072,262144,32768,65536
    detour=held((1,128),(15,4),(2,4+16+right+up),(19,4+right+up),(1,4+16+right+up),(22,2+left+down),
        (7,8+down+left),(1,64),(3,0),(1,512+1024),(2,0),(1,256),(2,0),(1,1024),(10,4+16+left+down),
        (1,0),(1,64),(3,0),(15,4+16+16384),(6,0),(1,32),(18,4+2),(1,1024),(20,up+left),(1,1024),
        (37,down+right+1),(1,2048),(113,512),(37,0))
    return {'campaign':route(src)[0],'roof':list(struct.unpack('<720I',roof)),'detour':detour,'panorama':[0]*1320}
def check_tsv(src,states):
    _,rows=route(src)
    for r in rows:
        s=states[r[0]-1]
        got=[s[j] for j in (8,10,0,1,2,6,160,161,30,9,33,39)]
        assert got==r[2:],(r,got)
    return len(rows)
def render(src,work,dest,name,masks):
    d=dest/name
    d.mkdir(exist_ok=True,parents=True)
    sequence=struct.pack('<%dI'%len(masks),*masks)
    (work/'masks').write_bytes(sequence)
    (d/'masks').write_bytes(sequence)
    use=set(SHOTS[name])
    assert min(use)>=0 and max(use)<=len(masks)
    (work/'show').write_bytes(bytes(i in use for i in range(len(masks)+1)))
    args=['./helio','run','oracle.txt','heliograph.pack','masks','show','--allow','functions','--steps','900000000000','--memory','512000000']
    states=[];frames={};overlap=0
    with (d/'states').open('wb') as f,subprocess.Popen(args,cwd=work,stdout=subprocess.PIPE) as p:
        for i in range(len(masks)+1):
            s=p.stdout.read(STATE.size)
            if len(s)!=STATE.size:raise RuntimeError((name,i,len(s),s[:100]))
            f.write(s)
            now=STATE.unpack(s)
            if i:
                prev=states[-1]
                k=masks[i-1]
                overlap+=int(bool(k&15 and k&393216 and k&98304 and now[6]<0 and (now[0],now[2])!=(prev[0],prev[2]) and now[30]!=prev[30] and now[83]!=prev[83]))
            states.append(now)
            if i in use:
                frame=p.stdout.read(PIXELS)
                assert len(frame)==PIXELS
                (d/f'{i}.bgrx').write_bytes(frame);frames[i]=SHA(frame)
        assert not p.stdout.read(1) and p.wait()==0
    report={'steps':len(masks),'sequence_sha256':SHA(sequence),'native_records_sha256':SHA((d/'states').read_bytes()),
            'native_bgrx':frames,'max_trail_counter':max(s[162] for s in states),
            'stages':sorted({s[8] for s in states}),'modes':sorted({s[9] for s in states}),
            'airborne_motion_and_both_axes':overlap,'end':[states[-1][j] for j in (8,9,160,161)]}
    if name=='campaign':
        report['route_rows_checked']=check_tsv(src,states)
        assert report['end']==[4,4,40,0]
    print(name,len(masks),len(frames),'pair(s)',report['end'],'trail',report['max_trail_counter'],'both axes',overlap,flush=True)
    return report
def run(src,dest):
    files=[src/'tools/helio',src/'Heliograph/assets/heliograph.pack',*sorted((src/'game').glob('*.txt')),
            src/'Heliograph/shared/scene.txt',src/'Heliograph/shared/hud.txt']
    expected={file:sha for sha,file in [s.split(None,1) for s in (src/'SHA256SUMS').read_text().splitlines()]}
    for f in files+[src/'tests/route.tsv']:
        assert SHA(f.read_bytes())==expected[f.relative_to(src).as_posix()],f
    probe=[HERE/(n+'.txt') for n in ['skyline','spiral','oracle','roof']]
    out={'upstream_manifest':SHA((src/'SHA256SUMS').read_bytes()),'runner':SHA(files[0].read_bytes()),
         'route':SHA((src/'tests/route.tsv').read_bytes()),'probe':{f.name:SHA(f.read_bytes()) for f in probe},
         'traces':{}}
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        for f in files+probe:shutil.copy(f,work/f.name)
        (work/'helio').chmod(0o700)
        for name,m in traces(src,work).items():out['traces'][name]=render(src,work,dest,name,m)
    (dest/'oracle.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch',type=Path)
    parser.add_argument('--upstream',type=Path,default=ROOT/'upstream')
    o=parser.parse_args();run(o.upstream.resolve(),o.scratch.resolve())
