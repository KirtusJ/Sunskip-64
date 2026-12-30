"""Check decoded frame clocks, regenerate cue data and spot-check the films.

Run python3 -B school/check.py with Python 3.9+, Pillow, FFmpeg and the
bundled Linux host runner. This checks media, never guest frame rates.
"""
import json
from fractions import Fraction
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

from PIL import Image, ImageChops, ImageStat

school = Path(__file__).resolve().parent
root = school.parent
helio = root / 'tools/helio'
pack = root / 'Heliograph/assets/heliograph.pack'
width, height = 640, 360
raw_size = width * height * 4


def verify(ok, why):
    if not ok:
        raise ValueError(why)


def film(name, rows, h, ticks):
    path = school / (name + '.mp4')
    info = json.loads(sp.check_output([
        'ffprobe', '-v', 'error', '-show_entries',
        'stream=width,height,time_base,avg_frame_rate:packet=pts,flags',
        '-of', 'json', path]))
    stream, = info['streams']
    verify((stream['width'], stream['height']) == (width,h), name+' size')
    verify(Fraction(stream['avg_frame_rate']) == 60, name+' rate')
    step = Fraction(stream['time_base']) * 60
    packets = info['packets']
    verify(all('D' not in p['flags'] for p in packets), name+' discarded packet')
    verify(sorted(p['pts']*step for p in packets)==list(range(rows)), name+' frame clock')
    # Decode in presentation order. Keep the game area above the controls.
    picks = '+'.join('eq(n\\,%d)' % i for i in sorted(ticks))
    data = sp.check_output([
        'ffmpeg', '-v', 'error', '-xerror', '-threads', '2', '-i', path,
        '-vf', f'select={picks},crop={width}:{height}:0:0',
        '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'])
    size = width * height
    verify(len(data) == len(ticks)*size, name+' decoded samples')
    print('PASS',name,rows,'video packets on a 60 Hz grid')
    return {t: Image.frombytes('L',(width,height),data[k*size:(k+1)*size])
            for k,t in enumerate(sorted(ticks))}


def compare(d, source, frames, chunk, start):
    program = d / (source + '.hb')
    sp.run([helio,'make',d/(source+'.txt'),'--output',program],check=True,stdout=sp.DEVNULL)
    parts = {}
    for t in frames:
        part = (t-start)//chunk
        parts.setdefault(part,[]).append(t)
    diffs = {}
    for part, selected in parts.items():
        # Showcase reserves zero for its text trace. Other pilots
        # use zero-based chunk numbers.
        index = part+1 if source=='showcase' else part
        args = ['='+str(index)] + (['=0'] if source=='chutetour' else [])
        with sp.Popen([helio,'run',program,pack,*args,'--allow','functions',
                       '--memory','512000000','--steps','80000000000'],stdout=sp.PIPE) as p:
            t = start + part*chunk
            while True:
                raw = p.stdout.read(raw_size)
                if not raw:
                    break
                verify(len(raw)==raw_size, source+' short image')
                if t in selected:
                    ref = Image.frombytes('RGB',(width,height),raw,'raw','BGRX').convert('L')
                    diff = ImageChops.difference(ref,frames[t])
                    diffs[t] = ImageStat.Stat(diff).mean[0]
                t += 1
            verify(p.wait()==0, source+' pilot')
    verify(diffs.keys()==frames.keys(), source+' incomplete comparison')
    print(source,'mean absolute luma differences out of 255 by frame',
          {k:round(v,3) for k,v in sorted(diffs.items())})
    # Allow lossy AVC chroma conversion and compression. The limit is an
    # alarm for stale scenes or gross misalignment, not a pixel identity test.
    verify(max(diffs.values())<6.0, source+' image differs from pilot')


def main():
    for maker,asset in [('index','tape'),('wind','wind'),('sticks','sticks')]:
        data = sp.check_output([sys.executable,'-B',school/(maker+'.py')])
        verify(data == (school/(asset+'.js')).read_bytes(), asset+' index')
    print('PASS all three offline indexes reproduced')
    a = len((school/'flight.tsv').read_text().splitlines())-1
    b = len((school/'slide.tsv').read_text().splitlines())-1
    lesson = film('lesson',6000,360,[0,120,271,324,376,480,1717,3100,4018,4323,5329,5805,5999])
    controls = film('sticks',a+b,456,[50,122,365,499,901,1303,a-1,a,a+362,a+853,a+1033,a+1456,a+1916,a+b-1])
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        for src in sorted((root/'game').glob('*.txt')):
            shutil.copy(src,d)
        for folder,stems in [('Heliograph/shared','scene hud'),('tools','replay showcase'),
                             ('tests','flight2 spiral nests chutepilot chutecheckpilot chutetour')]:
            for stem in stems.split():
                shutil.copy(root/folder/(stem+'.txt'),d)
        compare(d,'replay',lesson,300,0)
        compare(d,'showcase',{t:x for t,x in controls.items() if t<a},240,0)
        with (d/'motion.txt').open('a') as out:
            out.write('\nfn ch_start_room(m) { _begin_course(m,2) }\n')
        compare(d,'chutetour',{t:x for t,x in controls.items() if t>=a},204,a)
    print('PASS',len(lesson)+len(controls),'sampled host renders')


if __name__ == '__main__':
    main()
