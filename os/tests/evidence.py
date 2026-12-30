"""Re-read delivered guest observations. This does not boot a new VM."""
import ast
import gzip
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re
import sys

from pace import report, serial_text


ROOT = Path(__file__).resolve().parents[2]
WINDOWS = ('airtime','diagonal','orbit','bench')


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def verify(folder):
    compressed = ROOT/'Sunskip-64.iso.gz'
    if compressed.exists():
        with gzip.open(compressed, 'rb') as stream:
            iso = sha256(stream.read()).hexdigest()
    else:
        iso = sha256((ROOT/'Sunskip-64.iso').read_bytes()).hexdigest()
    require((folder/'SHA256SUMS').read_text().split() == [iso, 'Sunskip-64.iso'], 'different disk image')
    print('image',iso)
    names = sorted({p.name.split('-serial.log')[0] for p in folder.glob('*-serial.log*')})
    for name in (*WINDOWS, 'flight', 'act', 'camera', 'slide', 'slide1080', 'controls',
                 'slot', 'nest', 'residency', 'bells', 'mail', 'checkpoint', 'endurance',
                 'lab', 'idle', 'gutter'):
        require(name in names,'missing '+name)
    for name in names:
        logfile, serial = folder/(name+'.log'), folder/(name+'-serial.log')
        lines = logfile.read_text().splitlines()
        require(lines[0].startswith('image '+iso+' desktop '), 'stale run '+name)
        label = {'small':'controls', 'full':'controls', 'slide1080':'slide'}.get(name, name)
        if label == 'slide':
            resolution = '1920x1080' if name == 'slide1080' else '1280x800'
            require(lines[0].endswith('desktop '+resolution), 'slide desktop '+name)
        require('PASS '+label in lines, 'incomplete run '+name)
        raw = serial_text(serial)
        require('network address 10.0.2.15' in raw.splitlines(), 'DHCP '+name)
        require('SUNSKIP ready' in raw and 'SUNSKIP exit' in raw and 'stopped:' not in raw, 'guest exit '+name)
        states = set()
        samples = []
        for row in raw.splitlines():
            if row.startswith('SUNSKIP mask='):
                sample = {k:int(v) for k,v in re.findall(r'(\w+)=(-?\d+)', row)}
                states.add(frozenset(sample.items()))
                samples.append(sample)
        count = 0
        for line in lines:
            if " {'mask':" not in line:
                continue
            state = ast.literal_eval(line[line.index('{'):])
            require(frozenset(state.items()) in states, ('observation missing from serial',name,state))
            count += 1
        print('PASS',name,count,'reported states matched serial')
        if name == 'mail':
            seals = list(dict.fromkeys(s['seals'] for s in samples))
            require(seals == [0,8,9,11,27,59], ('postmarks',seals))
            require(all(not s['falls'] for s in samples), 'unplanned fall')
            for stage,incoming,steps in ((4,0,4),(1,8,3),(2,9,3),(5,11,3)):
                legs = {s['leg'] for s in samples if s['stage']==stage and s['seals']==incoming}
                require(legs==set(range(steps)), ('postmark legs',stage,legs))
            require(any(s['seals']==27 and s['floor']==3 and s['stage']==5 and
                        s['air'] for s in samples), 'Meteor Drop landing')
            require(any(s['seals']==59 and s['floor']==33 and s['stage']==4 for s in samples),
                    'Postmaster rooftop')
            print('verified postmarks and rooftop',*seals)
        if name == 'bells':
            ledges = []
            for s in samples:
                if s['floor']>=25 and (not ledges or ledges[-1]!=s['floor']):
                    ledges.append(s['floor'])
            require(ledges==[25,26,27,35,34,33,28,29,30,31,32,33], ('roof paths',ledges))
            require(samples[-1]['seals']&32 and samples[-1]['bells']==3, 'bells and rooftop')
            print('verified both roof paths',*ledges)
        if label == 'slide':
            turns = []
            for tag in ('ok downhill look ', 'ok reverse both slide axes '):
                hits = [ast.literal_eval(line[len(tag):]) for line in lines if line.startswith(tag)]
                require(len(hits)==1, 'missing camera input '+name)
                turns.append(hits[0])
            a,b = turns
            require(a['stage']==b['stage']==3 and a['floor']==b['floor']==-1 and
                    a['tick'] < b['tick'] and a['chdist'] < b['chdist'] and
                    a['pan']>0>b['pan'] and a['tilt']<0<b['tilt'] and
                    a['peek']>b['peek'] and not (a['spin'] or b['spin']), 'slide reversal '+name)
            print('verified airborne reversal',resolution,a['tick'],b['tick'])
            require(any(s['stage']==3 and s['mode']>=3 and s['halos']==7 and s['stars']==3
                        and s['gems']==13 and not s['falls'] for s in samples), 'slide finish')
            require('SUNSKIP loaded clears=4 gems=13' in raw, 'restore after slide')
        if name == 'checkpoint':
            trail = [ast.literal_eval(line[5:])['floor'] for line in lines if line.startswith('land ')]
            require(trail[:5] == [0,14,1,15,2], ('Aerie ramp test',trail))
            require(any(s['stage']==1 and s['falls']==1 and s['home']>0 and
                        s['floor']==s['home']==s['gems'] for s in samples),
                    'missing checkpoint recovery')
            require(any(s['stage']==1 and s['mode']>=3 and s['falls']==1 and
                        s['gems']==9 and s['clears']==1 for s in samples),
                    'missing checkpoint finish')
            print('verified both Aerie ramps, one fall and a nine-crystal recovery')
        if name == 'residency':
            readings = {int(i):int(n) for i,n in re.findall(r'SUNSKIP sample=(\d+) freepages=(\d+)',raw)}
            for label,start,mask in (('standing',180,0),('yaw',2100,262144)):
                values = [readings[i] for i in range(start,start+1801,60)]
                used = values[0]-values[-1]
                span = max(values)-min(values)
                row = f'pages {label} {start} {start+1800} {values[0]} {values[-1]} used {used} range {span}'
                require(row in lines and span<=32, ('free pages',label))
                series = [s for s in samples if start<=s['frame']<start+1800]
                require(len(series)>=50 and all(s['mask']==mask and s['mode']==1 and s['stage']==4
                        and s['pan']==(8 if mask else 0) for s in series), ('page controls',label))
                print(row)
        if name == 'act':
            speeds = [38,42,46,50]
            for i,speed in enumerate(speeds):
                require(any(s['mask']==4 and s['vz']==speed and s['carry']==4*i and
                            (not i or (s['floor']==-1 and s['takeoff']==i))
                            for s in samples), ('jump acceleration',speed))
            for speed in (57,67):
                require(any(s['vz']==speed and s['mask']&16388==16388 for s in samples),
                        ('sprint and long jump',speed))
            print('verified jump speeds',*speeds,'sprint 57 long jump 67')
        if name == 'nest':
            require(any(s['eggs']==s['nova']==s['prism']==1 and s['nest']==6 and
                        s['takeoff']==3 and s['floor']==23 for s in samples), 'sixth shelf')
            for pair in (2,4):
                require(any(s['nest']==2 and s['floor']==-1 and s['glint']==pair and
                            s['pan'] and s['tilt'] and s['mask']&15 and s['mask']&393216 and
                            s['mask']&98304 and s['air']==int(pair==2) for s in samples),
                        ('missing airborne target',pair))
        if name == 'flight':
            clears = [ast.literal_eval(line[6:]) for line in lines if line.startswith('clear ')]
            require([(s['stage'],s['clears'],s['gems'],s['falls']) for s in clears] ==
                    [(1,1,9,0),(2,3,11,0),(3,7,13,0),(5,23,7,0)], 'campaign')
            print('course ticks',*(s['tick'] for s in clears))
        if name in WINDOWS:
            check = StringIO()
            with redirect_stdout(check):
                report(logfile, serial)
            result = check.getvalue()
            require(result == (folder/(name+'-pace.log')).read_text(),'pace output '+name)
            timing = [line.split() for line in lines if line.startswith('timing ')]
            require(len(timing) == (7 if name=='bench' else 3),'window count')
            for t in timing:
                duration = float(t[7])
                if name in ('airtime','diagonal'):
                    start, stop = int(t[4]), int(t[5])
                    series = [s for s in samples if start <= s['tick'] <= stop and s['mode']==1]
                    require((series[0]['frame'],series[-1]['frame']) == (int(t[2]),int(t[3])),
                            ('counter boundaries',t))
                    require(all(s['pan']==8 and (s['mask'] & 262148)==262148 for s in series),
                            ('continuous W and L',t))
                    pairs = list(zip(series,series[1:]))
                    both = sum(a['yaw']!=b['yaw'] and a['angle']!=b['angle'] for a,b in pairs)
                    require(both >= 30 and max(s['angle'] for s in series)-min(s['angle'] for s in series)>=48,
                            ('insufficient diagonal sweep',t))
                    if name == 'airtime':
                        jumps = sum(a['floor']>=0 and b['floor']<0 and b['vy']>0 for a,b in pairs)
                        flaps = sum(a['air'] and not b['air'] and b['floor']<0 and b['vy']>0 for a,b in pairs)
                        flying = sum(a['floor']<0 and b['floor']<0 and a['yaw']!=b['yaw'] and
                                     a['angle']!=b['angle'] and (a['x'],a['z'])!=(b['x'],b['z'])
                                     for a,b in pairs)
                        i = int(t[1].rsplit('-',1)[1])
                        counts = [line for line in lines if line.startswith('takeoffs ')][i]
                        require([jumps,flaps,flying]==list(map(int,re.findall(r'\d+',counts))),
                                ('airborne count mismatch',t))
                        print('verified', t[1], jumps, 'takeoffs',flaps,'flaps',flying,'moving intervals')
                require(duration >= 5 and abs((int(t[3])-int(t[2]))/duration-float(t[9])) < 0.006,
                        ('FPS',t))
                require(abs((int(t[5])-int(t[4]))/duration-float(t[11])) < 0.006, ('ticks',t))
            for line in result.splitlines():
                if line.startswith('pooled '):
                    print(line)
    print('PASS',len(names),'recorded sessions and all timing reports')


if __name__ == '__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'os/evidence')
