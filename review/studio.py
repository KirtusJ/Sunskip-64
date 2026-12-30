"""Build the offline palace comparison from real Heliograph buffers and telemetry."""
from pathlib import Path
from base64 import b64encode
from tempfile import TemporaryDirectory
import hashlib, statistics, subprocess, csv, json, gzip, sys, struct
from costs import HERE,rows,require
ART=HERE.parent/'art'
sys.path.insert(0,str(ART))
import study

def embed(blob):
    return 'data:image/png;base64,'+b64encode(blob).decode()

def graphics():
    # Heliograph supplies the pixels. FFmpeg only encodes the BGR0 plane.
    info=json.loads((ART/'study.json').read_text())['cases']
    with gzip.open(ART/'counters.csv.gz','rt') as stream:
        trace={(int(r['detail']),int(r['width']),int(r['angle_index'])):r for r in csv.DictReader(stream)}
    require(len(trace)==2160,'art counters')
    data={}
    with TemporaryDirectory() as tmp:
        work=Path(tmp)
        study.prepare(work)
        for i in range(3):
            source=work/'three.bin'
            source.write_bytes(b''.join((ART/f'{part}-{i}.hg').read_bytes() for part in ['sun','west','east']))
            for w in (320,640):
                key=f'{i}-{w}'
                case=info[key]
                require(study.sha(source.read_bytes())==case['mesh_sha256'],key)
                frames=study.run(work,source,w,True)
                require(study.sha(frames)==case['colour_depth_sha256'],key)
                n=w*(w*9//16)*4
                planes=b''.join(frames[j*2*n:j*2*n+n] for j in range(12))
                subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo',
                    '-pix_fmt','bgr0','-s',f'{w}x{w*9//16}','-i','-','-pix_fmt','rgb24',
                    '-threads','1',str(work/'shot%02d.png')],input=planes,check=True)
                images=[embed((work/f'shot{j+1:02d}.png').read_bytes()) for j in range(12)]
                data[key]=dict(images=images,vertices=case['vertices'],triangles=case['triangles'],
                    size=case['mesh_bytes'],writes=[int(trace[i,w,30*j]['writes']) for j in range(12)])
    return data

def measurements():
    report=json.loads((HERE/'measure/detail.json').read_text())
    with gzip.open(HERE/'measure/detail.csv.gz','rt') as f:
        samples=list(csv.reader(f))[1:]
    require(len(report)==12 and len(samples)==4104,'wrong detail counts')
    for d in report:
        key=[str(d['level']),str(d['width']),d['course']]
        series=[r[4:] for r in samples if r[:3]==key]
        require(len(series)==d['frames'] and max(int(r[9]) for r in series)==d['peak_submitted'],'wrong trace')
        require(statistics.median(d['batch_ms_per_frame'])==d['median_ms'],'bad median')
    return report

def render():
    data=dict(guest=list(rows()),host=measurements(),visuals=graphics())
    template=(HERE/'studio.in').read_text()
    return template.replace('%%DATA%%',json.dumps(data,separators=(',',':'))).replace(
        '%%PANORAMA%%',embed((HERE/'Palace.png').read_bytes())).encode()

if __name__=='__main__':
    page=render()
    out=HERE/'Sunskip-64-Studio.html'
    if '--check' in sys.argv: require(page==out.read_bytes(),'Studio mismatch. Check FFmpeg version and traces.')
    else: out.write_bytes(page)
    print('Studio',len(page),'bytes',hashlib.sha256(page).hexdigest())
