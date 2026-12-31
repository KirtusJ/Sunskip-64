"""Check the director's video against the supplied session, host and link logs."""
from pathlib import Path
import argparse,gzip,json,subprocess
from contest import ROOT, SHA, observed, replay

def lines(f):
    return [json.loads(line) for line in gzip.open(f)]

def inspect(movie,directory):
    meta=json.loads((directory/'session.json').read_bytes())
    assert SHA(movie.read_bytes())==meta['sha256']
    for key,name in [('profile','firefox/profile.js'),('distribution','firefox/policies.json'),
                     ('adapter','net/link.py'),('worker','game/server/duet')]:
        assert SHA((ROOT/name).read_bytes())==meta[key]
    windows=meta['windows']
    for field in ['window','pid','endpoint']:
        assert len({r[field] for r in windows})==len(windows)==2
    assert all(w['executable']=='firefox-esr' for w in windows)
    identity=[t.split(' · ')[:2] for t in meta['titles']]
    assert identity[0][0]=='P1' and identity[1][0]=='P2' and identity[0][1]==identity[1][1]
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-show_entries',
            'stream=width,height,nb_frames,duration,codec_name,r_frame_rate,avg_frame_rate,pix_fmt',movie]))['streams']
    stream,=streams
    assert all(stream[k]==v for k,v in meta['probe']['streams'][0].items())
    frames_json=json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-show_entries',
            'packet=pts_time',movie]))['packets']
    timestamps=sorted(float(row['pts_time']) for row in frames_json)
    assert len(timestamps)==len(set(timestamps))==int(stream['nb_frames'])
    subprocess.run(['ffmpeg','-v','error','-xerror','-threads','1','-filter_threads','1',
                    '-i',movie,'-f','null','-'],check=True)
    logs=lines(directory/'host.jsonl.gz')
    frames=replay([m for t,m,_ in logs[1:]])
    transitions=[]
    previous=None
    for i,((t,m,h),body) in enumerate(zip(logs,frames,strict=True)):
        assert t==i and SHA(body)==h
        stage,bits,scores=observed(body)[1:4]
        if (stage,bits,scores)!=previous:
            transitions.append(dict(tick=t,stage=stage,bits=bits,scores=scores))
        previous=(stage,bits,scores)
    paths=[]
    for i,w in enumerate(windows):
        log=lines(directory/f'player{i+1}.jsonl.gz')
        plan=log[0]
        assert plan['seed']==meta['seed']+i
        for k,k2 in [('rtt','rtt_ms'),('jitter','jitter_ms'),('loss','loss_pct')]:
            assert plan[k]==w[k2]
        result={}
        for k in ('up','down'):
            rows=[r for r in log if r.get('direction')==k]
            release=[r['seq'] for r in rows if r['event']=='deliver']
            drops=[e['ack'] for e in rows if e['event']=='drop']
            retries=sum(e['event']=='retry' for e in rows)
            last=rows[-1]
            assert last['event']=='summary' and last['retries']==retries
            assert release==list(range(1,last['delivered']+1))
            assert last['data_drops']==drops.count(False) and last['ack_drops']==sum(drops)
            result[k]=dict(ordered_releases=len(release),unreleased=last['issued']-len(release),
                           data_drops=drops.count(False),ack_drops=sum(drops),retries=retries)
        paths.append(result)
    return dict(sha256=meta['sha256'],video=stream,room=identity[0][1],
        max_pts_gap_ms=round(max(b-a for a,b in zip(timestamps,timestamps[1:]))*1000,3),
        native=len(frames),ticks_nonzero_mask=[sum(bool(m[i]) for t,m,_ in logs[1:]) for i in range(2)],
        stages_and_credit=transitions,links=paths)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Keep assertions enabled')
    p=argparse.ArgumentParser()
    p.add_argument('movie',type=Path)
    p.add_argument('directory',type=Path,nargs='?',default=ROOT/'results/firefox')
    a=p.parse_args()
    print(json.dumps(inspect(a.movie,a.directory),indent=2))
