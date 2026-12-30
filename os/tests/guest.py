"""Boot the unmodified ISO and steer its ordinary keyboard via QMP.

All observations are standard desktop screendumps or game serial messages.
The driver has no in-guest counterpart. Each run creates a temporary system
disk overlay and a private firmware variables file in a new directory.
"""
import hashlib
import gzip
import json
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import sys
import time
import threading

from PIL import Image


if len(sys.argv) != 4 or sys.argv[3] not in ('mail','residency', 'flight', 'controls', 'checkpoint', 'bench', 'slot', 'film', 'bells', 'endurance', 'repeat', 'lab', 'idle', 'slide', 'orbit', 'act', 'gutter', 'nest', 'camera', 'diagonal', 'airtime'):
    sys.exit('Usage: guest.py Sunskip-64.iso.gz NEW_DIRECTORY mail|residency|flight|controls|checkpoint|bench|slot|film|bells|endurance|repeat|lab|idle|slide|orbit|act|gutter|nest|camera|diagonal|airtime')
display = os.environ.get('SUNSKIP_DISPLAY', '1280x800')
if display not in ('1024x768', '1280x800', '1920x1080'):
    sys.exit('Choose 1024x768, 1280x800 or 1920x1080')
xres, yres = map(int, display.split('x'))
image = Path(sys.argv[1]).resolve()
work = Path(sys.argv[2]).resolve()
work.mkdir()
if image.suffix == '.gz':
    out = work/'Sunskip-64.iso'
    with gzip.open(image,'rb') as stream, out.open('xb') as dst:
        shutil.copyfileobj(stream,dst)
    image = out
    expected = Path(__file__).resolve().parents[1]/'evidence/SHA256SUMS'
    if hashlib.sha256(image.read_bytes()).hexdigest() != expected.read_text().split()[0]:
        raise ValueError('unrecognised compressed image')
serial = work / 'serial.log'
bundle = Path(__file__).resolve().parents[2]/'firmware'
fw = Path(os.environ.get('OVMF', bundle if (bundle/'OVMF_CODE_4M.fd').exists() else '/usr/share/OVMF'))
shutil.copyfile(fw / 'OVMF_VARS_4M.fd', work / 'vars.fd')
p = subprocess.Popen([
    'qemu-system-x86_64', '-machine', 'q35', '-m', '1024', '-smp', '2',
    '-accel', 'tcg,thread=multi', '-cpu', 'max',
    '-drive', f'if=pflash,format=raw,readonly=on,file={fw}/OVMF_CODE_4M.fd',
    '-drive', f'if=pflash,format=raw,file={work}/vars.fd',
    '-display', 'none', '-vga', 'none',
    '-device', f'VGA,edid=on,xres={xres},yres={yres},vgamem_mb=64',
    '-serial', 'file:' + str(serial), '-qmp', 'stdio', '-no-reboot',
    '-drive', f'format=raw,file={image},if=none,id=d0,snapshot=on',
    '-device', 'virtio-blk-pci,drive=d0,bootindex=0',
    '-netdev', 'user,id=lan,restrict=on,ipv6=off',
    '-device', 'virtio-net-pci,netdev=lan,romfile='
], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)


def receive():
    if not select.select([p.stdout], [], [], 20)[0]:
        raise TimeoutError('QEMU')
    return json.loads(p.stdout.readline())


qmp_lock = threading.Lock()


def send(cmd, **kw):
    with qmp_lock:
        return transact(cmd, **kw)


def transact(cmd, **kw):
    p.stdin.write(json.dumps({'execute': cmd, 'arguments': kw}).encode() + b'\n')
    while True:
        r = receive()
        if 'error' in r:
            raise ValueError(r)
        if 'return' in r:
            return r['return']


def hit(*keys, down=True):
    send('input-send-event', events=[
        {'type': 'key', 'data': {'down': down, 'key': {'type': 'qcode', 'data': k}}}
        for k in keys
    ])


def tap(*keys):
    hit(*keys)
    time.sleep(0.04)
    hit(*reversed(keys), down=False)
    time.sleep(0.035)


def log():
    # Each byte is one offset unit, even for firmware messages before boot.
    return serial.read_bytes().decode('latin-1')


def wait(msg, offset=0):
    stop = time.monotonic() + 30
    while time.monotonic() < stop:
        if msg in log()[offset:]:
            return
        time.sleep(0.04)
    raise Exception(log()[-500:])


def capture(name):
    f = work / (name + '.ppm')
    send('screendump', filename=str(f))
    finish_capture(name)


def finish_capture(name):
    f = work / (name + '.ppm')
    pic = Image.open(f)
    if pic.size != (xres, yres):
        raise ValueError(('unexpected guest size', pic.size, display))
    pic.save(work / (name + '.png'))
    pic.close()
    f.unlink()
    print('capture', name, flush=True)


OFFSET = 0
HELD = set()


def change(*wanted):
    release = HELD - set(wanted)
    new = set(wanted) - HELD
    if release or new:
        send('input-send-event', events=[
            {'type': 'key', 'data': {'down': down, 'key': {'type': 'qcode', 'data': k}}}
            for group,down in [(release, False), (new, True)] for k in sorted(group)
        ])
    HELD.clear()
    HELD.update(wanted)


def sample():
    global OFFSET
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        # Poll just the tail, so long trials do not repeatedly decode
        # the whole device log while the guest is rendering.
        with serial.open('rb') as f:
            f.seek(OFFSET)
            text = f.read().decode('latin-1')
        m = re.search(r'^SUNSKIP mask=.+? gz=-?\d+\r?\n', text, re.M)
        if m:
            OFFSET += m.end()
            return {k: int(v) for k, v in re.findall(r'(\w+)=(-?\d+)', m.group())}
        if 'stopped:' in text or p.poll() is not None:
            break
        time.sleep(0.004)
    raise TimeoutError(log()[-550:])


def expect(label, condition, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        s = sample()
        if condition(s):
            print('ok', label, s, flush=True)
            return s
    raise TimeoutError((label, s))


def press(key, bit):
    global OFFSET
    OFFSET = len(log())
    tap(key)
    return expect(key, lambda s: s['mask'] & bit)


def shot(name):
    # Allow a complete frame to present after a state change.
    time.sleep(0.25)
    capture(name)


def reset_hub():
    change()
    r = press('x', 2048)
    if r['stage'] != 4 or r['orbit'] or r['x'] or r['z'] != -2500:
        raise ValueError(r)
    expect('court', lambda s: not s['mask'] and s['stage'] == 4)


def painting(stage, locked=False):
    # Walk across the court. Reach the back wall and check that only a
    # jump can enter the painting. The centre canvas starts locked.
    if stage == 5:
        press('ret', 128)
        expect('turn to moon', lambda s: s['orbit'] == 512 and not s['mask'])
        shot('moon')
    if stage == 1:
        change('a')
        expect('west', lambda s: s['x'] <= -2990)
    if stage == 3:
        change('d')
        expect('east', lambda s: s['x'] >= 2990)
    change('w')
    expect('frame', lambda s: s['z'] * (-1 if stage == 5 else 1) >= 3650 and s['stage'] == 4, 35)
    change()
    expect('grounded', lambda s: not s['mask'] and s['floor'] >= 0 and s['stage'] == 4)
    shot('locked' if locked else 'painting%d' % stage)
    press('spc', 16)
    if locked:
        expect('closed', lambda s: s['y'] > 320 and s['stage'] == 4 and s['clears'] == 0)
        shot('denied')
        expect('landed in court', lambda s: s['floor'] >= 0 and s['stage'] == 4)
    else:
        expect('inside', lambda s: s['stage'] == stage and s['mode'] == 1)
        if stage == 3:
            capture('course3')
        else:
            shot('course%d' % stage)



def atlas(initial):
    # The map's orbit and pitch belong to the overlay. Compare both
    # telemetry and the rendered pixels after making a complete cycle.
    baseline = {k: v for k, v in initial.items() if k not in ('atlas', 'mask', 'frame')}

    def stable(s):
        if any(s[k] != v for k, v in baseline.items()):
            raise ValueError(('paused state changed', baseline, s))

    def pixels(name):
        with Image.open(work / (name + '.png')) as pic:
            return hashlib.sha256(pic.crop((0, 90, xres, yres-32)).tobytes()).hexdigest()

    def view(key, bit, target, name):
        state = press(key, bit)
        stable(state)
        if state['atlas'] != target:
            raise ValueError(('atlas heading', target, state))
        stable(expect('map key up', lambda s: not s['mask']))
        shot(name)
        return pixels(name)

    if initial['atlas'] != 0 or initial['orbit'] != 0:
        raise ValueError(initial)
    top = pixels('pause')
    east = view('e', 512, 128, 'atlas-east')
    tilt = view('c', 1024, 1152, 'atlas-tilt')
    side = view('c', 1024, 2176, 'atlas-side')
    if len({top, east, tilt, side}) != 4:
        raise ValueError('unchanged map view')
    if view('c', 1024, 128, 'atlas-east-again') != east:
        raise ValueError('pitch cycle changed map')
    if view('q', 256, 0, 'atlas-restored') != top:
        raise ValueError('reverse orbit changed map')
    change('w', 'spc')
    stable(expect('paused jump and run', lambda s: s['mask'] == 20))
    change()
    stable(expect('paused release', lambda s: not s['mask']))
    print('PASS atlas distinct views, exact pixel return, stable game state', top, flush=True)


def controls():
    first = press('e', 512)
    expect('orbit right', lambda s: s['orbit'] == 128 and not s['mask'])
    shot('orbit')
    press('e', 512)
    expect('quarter turn', lambda s: s['orbit'] == 256)
    change('w')
    o = expect('camera relative', lambda s: s['x'] > 220 and s['vx'] > 0)
    if o['z'] != first['z']:
        raise ValueError(o)
    change()
    press('q', 256)
    expect('orbit left', lambda s: s['orbit'] == 128)
    for i in (1, 2, 0):
        if press('c', 1024)['zoom'] != i:
            raise ValueError('wrong lens')
        shot('lens%d' % i)
    press('ret', 128)
    expect('face court wall', lambda s: s['orbit'] == 0 and not s['mask'])
    reset_hub()
    change('right', 'd')
    expect('direction aliases', lambda s: s['x'] > 140 and s['mask'] == 2)
    change('d')
    expect('D still held', lambda s: s['x'] > 600 and s['mask'] == 2)
    change()
    expect('released', lambda s: s['mask'] == 0)
    change('left')
    expect('left', lambda s: s['mask'] == 1)
    tap('meta_l')
    wait('SUNSKIP focus=0')
    change()
    time.sleep(0.65)
    if 'SUNSKIP mask=' in log().split('SUNSKIP focus=0')[-1]:
        raise ValueError('background motion')
    global OFFSET
    OFFSET = len(log())
    tap('esc')
    expect('focus restored without stale motion', lambda s: not s['mask'] and not s['vx'])
    reset_hub()
    painting(2, locked=True)
    reset_hub()
    painting(1)
    press('e', 512)
    expect('look off course', lambda s: s['orbit'] == 128 and not s['mask'])
    change('spc')
    expect('hold jump', lambda s: s['floor'] == -1 and s['air'] == 1)
    airborne = press('ret', 128)
    if airborne['floor'] >= 0:
        raise ValueError('airborne sample missed')
    landed = expect('no auto-flap', lambda s: s['floor'] == 0 and s['mask'] == 16)
    if landed['orbit'] != 128:
        raise ValueError('airborne Enter rotated the camera')
    change()
    expect('jump released', lambda s: not s['mask'])
    press('ret', 128)
    expect('face pass target', lambda s: s['orbit'] == 0 and not s['mask'])
    a = press('p', 64)
    b = expect('pause', lambda s: s['mode'] == 2 and s['frame'] > a['frame'] + 2)
    if a['tick'] != b['tick']:
        raise ValueError('paused clock advanced')
    capture('pause')
    atlas(b)
    tap('ret')
    resumed = expect('resume', lambda s: s['mode'] == 1 and s['tick'] > a['tick'])
    if resumed['orbit'] != b['orbit'] or resumed['zoom'] != b['zoom'] or resumed['floor'] != 0:
        raise ValueError(resumed)
    press('spc', 16)
    time.sleep(0.24)
    press('z', 16)
    expect('Z flap', lambda s: s['floor'] == -1 and s['air'] == 0)
    o = press('r', 32)
    if o['tick'] or o['stage'] != 1 or o['floor'] != 0:
        raise ValueError(o)
    reset_hub()
    tap('meta_l', 'down')
    shot('restored')


def slide(s):
    """Travel conservatively. Build speed before both gaps on the crystal route."""
    d = s['chdist']
    if d >= 78400:
        return set()
    # Same line as CH_LINE in chute.txt, in lateral world units.
    lane = [0, 0, -700, 800, 0, 500, -800, 0, 800, -800, 400, -700, 800, -400, 0]
    sector, along = divmod(min(d + 580, 78399), 5600)
    aim = lane[sector] + int((lane[sector+1]-lane[sector])*along/5600)
    rings = {1: 200, 6: 200, 12: -300}
    if sector in rings:
        through = rings[sector]
        if along <= 2800:
            aim = lane[sector] + int((through-lane[sector])*along/2800)
        else:
            aim = through + int((lane[sector+1]-through)*(along-2800)/2800)
    e = aim - s['edge'] - 7*s['drift'] - 4*s['push']
    keys = {'s'}
    gap = (25200 if d <= 26600 else 58800)-d
    if -1400 < gap < 2900:
        keys = {'w'}
        if -280 <= gap <= 1240:
            keys.add('spc')
            keys.add('q' if d < 40000 else 'e')
    if any(200 <= mark-d <= 1000 for mark in (8400, 36400, 70000)):
        keys.add('spc')
    if e > 110:
        keys.add('d')
    if e < -110:
        keys.add('a')
    return keys



def chute_camera():
    # The rider follows the track. Viable yaw is measured relative
    # to the path-following camera, separately from Q/E spins.
    change('s','k','l','spc')
    a = expect('slide launch and camera',lambda s:s['floor']<0 and s['mask']==327704)
    change('s','k','l')
    b = expect('downhill look',lambda s:s['peek']>56 and s['angle'] < a['angle']-10)
    if b['floor']>=0 or b['spin'] or (b['yaw']-b['orbit']) % 1024 != b['peek']%1024:
        raise ValueError(('spin or heading error',b))
    change('s','i','j')
    c = expect('reverse both slide axes',lambda s:s['pan']==-8 and s['tilt']==4 and s['peek']<b['peek'])
    if c['spin'] or c['chdist']<=b['chdist'] or c['floor']>=0:
        raise ValueError(('late slide camera reversal',c))
    # The full-resolution PNG encoder can take longer than the jump.
    # Observe both camera axes first. Save the raw frame and encode at the finish.
    send('screendump', filename=str(work / 'slide-pan.ppm'))
    change('s','ret')
    expect('centre slide',lambda s:s['mask']==136)
    change('s')
    d = expect('forward again',lambda s:not s['pitch'] and not s['peek'] and s['yaw']==s['orbit'])
    if d['chdist']>=5000 or d['spin']:
        raise ValueError(('uncentred slide',d))
    print('PASS two-axis slide jump without spending a trick', flush=True)


def slalom():
    started = time.monotonic()
    previous = 0
    gap1 = gap2 = False
    halos = 0
    while time.monotonic()-started < 75:
        s = sample()
        if s['stage'] != 3 or s['falls']:
            raise ValueError(('unexpected slide state',s))
        if s['mode'] >= 3:
            change()
            print('clear',s,flush=True)
            shot('clear3')
            if s['gems'] != 13 or not s['clears'] & 4 or not gap1 or not gap2:
                raise ValueError(('incomplete chute',s))
            if s['halos'] != 7 or s['stars'] != 3:
                raise ValueError(('incomplete aerials', s))
            print('PASS 13 gates, three halos and a full spin across each broken span', flush=True)
            return
        if s['gems'] != previous:
            print('gate',s,flush=True)
            previous = s['gems']
        d=s['chdist']
        change(*slide(s))
        if s['halos'] != halos:
            print('halo', s, flush=True)
            halos = s['halos']
            if halos == 1:
                capture('halo')
        if not gap1 and 25100 < d < 26600 and s['floor'] == -1:
            gap1 = True
            capture('crossing3')
        if not gap2 and 58700 < d < 60200 and s['floor'] == -1:
            gap2 = True
            capture('gap')
    raise TimeoutError('chute')

def camera():
    # Tap, release and flap while forwarding a diagonal camera chord.
    change('w', 'spc')
    launch = expect('launch with W', lambda s: s['mask'] == 20 and s['floor'] < 0)
    change('w')
    expect('unarmed tap', lambda s: s['mask'] == 4 and s['tick'] > launch['tick']+3)
    change('w', 'i', 'l', 'z')
    flap = expect('W I L Z', lambda s: s['mask'] == 294932 and s['air'] == 0)
    if not (flap['floor'] < 0 and flap['pan'] > 0 and flap['tilt'] > 0 and flap['surge'] > 0):
        raise ValueError(('diagonal flap failed', flap))
    change('w', 'i', 'l')
    up = expect('pan right and pitch up', lambda s: s['mask'] == 294916 and s['pan'] == 8 and s['pitch'] > 12)
    if not (up['angle'] > launch['angle'] and up['yaw'] == up['orbit'] > flap['yaw'] and
            up['y'] > flap['y'] > launch['y'] and up['x'] > launch['x'] and up['z'] > launch['z']):
        raise ValueError(('first arc', launch, flap, up))
    capture('look-up')
    change('a', 'j', 'k')
    turn = expect('reverse input', lambda s: s['mask'] == 196609)
    down = expect('pan left and pitch down', lambda s: s['mask'] == 196609 and s['pan'] == -8
                  and s['tilt'] < 0 and s['pitch'] < -10 and s['vx'] < 0)
    if not (down['floor'] < 0 and down['angle'] < up['angle'] and
            0 < ((turn['yaw']-down['yaw']) & 1023) < 512 and down['air'] == 0):
        raise ValueError(('airborne reversal', up, down))
    capture('look-down')
    change('w', 'i', 'j', 'k', 'l')
    brake = expect('opposing axes brake', lambda s: s['mask'] == 491524 and not s['pan'] and not s['tilt'])
    hold = expect('opposing axes hold', lambda s: s['tick'] >= brake['tick']+6)
    if (hold['yaw'],hold['angle']) != (brake['yaw'],brake['angle']):
        raise ValueError(('drift while opposed', brake, hold))
    change()
    expect('land with both axes released', lambda s: s['floor'] >= 0 and not s['mask'] and not s['falls'])
    press('ret',128)
    expect('home both axes',lambda s: not s['mask'] and not s['orbit'] and not s['pitch'] and s['angle']==-29)
    reset_hub()
    change('l')
    expect('unbroken pan',lambda s: 180 < s['yaw'] < 400 and s['pan'] == 8)
    change()
    coast = expect('release pan',lambda s: not s['mask'])
    still = expect('stopped pan',lambda s: not s['pan'] and s['tick']>coast['tick']+6)
    if (still['yaw']-coast['yaw']) & 1023:
        raise ValueError(('coast past first release tick',coast,still))
    reset_hub()
    print('PASS double jump with both camera axes, left reversal, braking, centre and release',flush=True)


def diagonal():
    # Hold W and L throughout. Reverse the vertical input using the
    # observed offset. Test both axes in motion, not one at its end stop.
    airborne = sys.argv[3] == 'airtime'
    axis = 'k'
    change('w','l','k')
    expect('start diagonals',lambda s: s['mask']==327684 and s['pan']==8)
    for index in range(3):
        first = sample()
        begin = time.monotonic()
        records = [first]
        while True:
            r = records[-1]
            if r['pitch'] < -56:
                axis = 'i'
            elif r['pitch'] > -8:
                axis = 'k'
            keys = {'w','l',axis}
            if airborne and not r['mask'] & 16 and (r['floor'] >= 0 or (r['air'] and r['vy'] <= 5)):
                keys.add('spc')
            change(*keys)
            s = sample()
            elapsed = time.monotonic()-begin
            records.append(s)
            if elapsed >= 5:
                break
        # The emulated keyboard can separate the I release and K
        # make, or the inverse, by a tick even in one QMP transaction.
        # Check rotation itself, retain every transition in the sample.
        transitions = 0
        for j,r in enumerate(records):
            if (r['mask'] & ~16) == 262148:
                transitions += 1
                if j+1 < len(records) and (records[j+1]['tick']-r['tick']>2 or not records[j+1]['mask']&98304):
                    raise ValueError(('pitch input lost',r))
            if (r['stage']!=4 or r['mode']!=1 or (r['mask'] & ~16) not in (327684,294916,262148)
                or r['yaw']!=r['orbit'] or r['pan']!=8 or not -133<=r['angle']<=-7):
                raise ValueError(('diagonal lost',r))
        for a,b in zip(records,records[1:]):
            dt = b['tick']-a['tick']
            if (b['yaw']-a['yaw'])%1024 != 8*dt%1024 or abs(b['angle']-a['angle']) > dt*4:
                raise ValueError(('discontinuous view',a,b))
        angles = [r['angle'] for r in records]
        both = sum(a['angle']!=b['angle'] and a['yaw']!=b['yaw'] for a,b in zip(records,records[1:]))
        if (max(angles)-min(angles) < 48 or both < 30 or
                len({r['x'] for r in records}) < 8 or len({r['yaw'] for r in records}) < 16):
            raise ValueError(('insufficient diagonal motion',angles,both))
        nf = s['frame']-first['frame']
        nt = s['tick']-first['tick']
        if airborne:
            jumps = sum(a['floor'] >= 0 and b['floor'] < 0 and b['vy'] > 0
                        for a,b in zip(records,records[1:]))
            flaps = sum(a['air'] and not b['air'] and b['vy']>0 and b['floor']<0
                        for a,b in zip(records,records[1:]))
            flying = sum(a['floor']<0 and b['floor']<0 and a['angle']!=b['angle']
                         and a['yaw']!=b['yaw'] and (a['x'],a['z'])!=(b['x'],b['z'])
                         for a,b in zip(records,records[1:]))
            if min(jumps,flaps)<2 or flying<30 or s['falls']:
                raise ValueError(('airtime', jumps, flaps, flying, s))
            print('takeoffs',jumps,'flaps',flaps,'airborne intervals with position and both angles changing',flying)
        print('timing', '%s-native-%d'%(sys.argv[3],index), first['frame'], s['frame'], first['tick'],
              s['tick'], 'seconds %.6f frames/s %.2f ticks/s %.2f' %
              (elapsed,nf/elapsed,nt/elapsed),flush=True)
        print('angle range', min(angles), max(angles), 'both changed in',both,'of',len(records)-1,
              'successive observation intervals, pitch transitions', transitions, flush=True)
    change()
    time.sleep(0.8)


def actions():
    # Hold W across launch, release and flap. Change heading and
    # steer across the camera's forward vector before touching down.
    change('w', 'spc')
    a = expect('takeoff', lambda s: s['floor'] == -1 and s['air'] and s['vy'] > 0)
    change('w')
    expect('jump released in motion', lambda s: s['mask'] == 4 and s['vz'] > 0 and s['air'])
    change('w', 'e', 'spc')
    b = expect('early wingbeat', lambda s: s['mask'] == 532 and s['surge'] > 0 and not s['air'])
    change('w', 'e')
    c = expect('airborne bank', lambda s: s['orbit'] >= 64 and s['vx'] > 0 and s['vz'] > 0)
    if not (a['tick'] < b['tick'] < c['tick'] and a['y'] < b['y'] < c['y']
            and a['orbit'] < b['orbit'] < c['orbit'] and c['x'] > a['x'] and c['z'] > a['z']):
        raise ValueError(('airborne movement', a, b, c))
    capture('wingbeat')
    change('a', 'q')
    d = expect('reverse in air', lambda s: s['mask'] == 257 and s['vx'] < 0 and s['orbit'] < c['orbit'])
    if d['floor'] != -1 or d['air'] or d['tick']-a['tick'] >= 80:
        raise ValueError(('airborne reversal', d))
    change()
    expect('touchdown', lambda s: s['floor'] >= 0 and s['air'] and not s['falls'])
    reset_hub()
    # Keep W across landing reports. Each fresh rebound should build
    # four units of momentum without a sprint, flap or camera snap.
    change('w')
    expect('base pace', lambda s:s['mask']==4 and s['vz']==38)
    # Request each follow-up with a fresh press after the landing report.
    for j in range(1, 4):
        change('w', 'spc')
        launch = expect('launch %d' % j, lambda s: s['mask'] == 20 and s['floor'] == -1)
        if launch['chain'] != j or launch['vy'] <= 0:
            raise ValueError(('wrong chain', launch))
        change('w')
        expect('carry %d' % j, lambda s: s['floor']==-1 and s['mask']==4
               and s['carry']==4*j and s['vz']==38+4*j)
        if j == 3:
            expect('third peak', lambda s: s['y'] > 1150 and s['floor'] == -1)
            capture('triple')
        expect('land %d' % j, lambda s: s['floor'] >= 0 and s['mask'] == 4)
    change()
    reset_hub()
    print('PASS early double jump, simultaneous turn, steering reversal and three launch chain', flush=True)
    change('w','v')
    expect('sprint', lambda s:s['mask']==16388 and s['vz']==57)
    change('w','v','spc')
    expect('long jump', lambda s:s['floor']==-1 and s['vz']==67)
    change('w','v')
    expect('release jump',lambda s:s['mask']==16388)
    press('e',512)
    soaring=expect('bank airborne',lambda s:s['floor']==-1 and s['orbit']==128 and s['vx']>0)
    capture('long')
    change()
    expect('land',lambda s:s['floor']>=0)
    reset_hub()
    # Establish the standing modifier first. If the keyboard delivers
    # Space one tick before V, the second event requests an aerial dive.
    change('v')
    expect('hold V while grounded',lambda s:s['mask']==16384 and s['floor']>=0)
    change('v','spc')
    expect('vertical',lambda s:s['mask']==16400 and s['floor']==-1)
    change()
    expect('high jump',lambda s:s['y']>980 and s['air']==1)
    change('v','w')
    expect('dive',lambda s:not s['air'] and s['floor']==-1 and s['vz']>45)
    capture('dive')
    change()
    expect('down',lambda s:s['floor']>=0)
    reset_hub()
    print('PASS sprint, long jump with airborne camera turn, standing launch and dive',flush=True)

def steer(x, z):
    # Favour the long leg until the shorter one requires a diagonal.
    keys = set()
    if abs(x) > 130 and abs(x) * 5 > abs(z) * 2:
        keys.add('right' if x > 0 else 'left')
    if abs(z) > 130 and abs(z) * 5 > abs(x) * 2:
        keys.add('up' if z > 0 else 'down')
    return keys


def prism():
    # Face the third shelf, then pan up and left on the first rise
    # and down and right on the second. Steer relative to the moving lens.
    import math
    press('q',256)
    expect('face nest',lambda s:s['orbit']==896 and not s['mask'])
    change('w')
    expect('nest run',lambda s:s['vz']>20)
    change('w','i','j','spc')
    start = expect('rise', lambda s:s['mask']==163860 and s['floor']<0)
    change('w','i','j')
    first = expect('gold marks',lambda s:s['glint']==2 or not s['air'] or s['vy']<0)
    if first['glint']!=2:
        raise ValueError(('missed first pair',first))
    change('w','d')
    expect('flap window',lambda s:s['tick']-start['tick']>=24)
    change('w','d','spc','k')
    flap = expect('prism flap',lambda s:not s['air'])
    change('w','d','k')
    expect('turn back',lambda s:s['tick']>=flap['tick']+3)
    change('w','d','k','l')
    while True:
        r = sample()
        if r['falls'] or r['tick']-start['tick']>120:
            raise ValueError(('lost prism landing',r))
        if r['floor']>=0:
            change()
            print('prism landing',r,flush=True)
            if r['floor']!=20 or r['prism']!=1 or r['eggs']!=1 or r['glint']!=4:
                raise ValueError(('unearned prism',r))
            break
        a = r['orbit'] * math.tau/1024
        dx, dz = -3070-r['x'], -4530-r['z']
        keys = steer(dx*math.cos(a)-dz*math.sin(a),dx*math.sin(a)+dz*math.cos(a))
        if r['glint']<4:
            keys.update(('k','l'))
        change(*keys)
    shot('prism')
    time.sleep(0.45)
    capture('hatch')
    press('ret',128)
    expect('face next shelf',lambda s:s['orbit']==768 and not s['pitch'] and not s['mask'])
    for yaw in (896,0):
        press('e',512)
        expect('restore heading',lambda s:s['orbit']==yaw and not s['mask'])
    print('PASS both prism pairs in one moving double jump',flush=True)
    return r


def nova():
    """Three successive launches with no flap until the final climb."""
    s = expect('ready on nest',lambda s:s['floor']==20 and not s['vx'] and not s['vz'])
    for j,(x,z) in enumerate([(-4510,-4530), (-4510,-3270), (-3140,-1900)], 1):
        keys = steer(x-s['x'], z-s['z'])
        change(*keys, 'spc')
        launch = expect('nova launch',lambda r:r['floor']<0 and r['mask'] & 16)
        if launch['takeoff'] != j:
            raise ValueError(('broken launch chain',launch))
        change(*keys)
        flapped = False
        while True:
            s = sample()
            dt = s['tick']-launch['tick']
            if dt > 130 or s['falls']:
                raise ValueError(('missed nova shelf',s))
            if s['floor'] >= 0:
                change()
                print('nova shelf',s,flush=True)
                if s['nest']!=3+j or s['floor']!=20+j or s['eggs']!=1:
                    raise ValueError(('nova landing order',s))
                break
            keys = steer(x-s['x'], z-s['z'])
            if j==3 and dt >= 30 and not flapped:
                keys.add('spc')
                flapped = True
            change(*keys)
    if s['nova'] != 1 or not s['hatch'] or not flapped:
        raise ValueError(('no nova',s))
    shot('nova')
    print('PASS Aerie triple launch to the sixth shelf',flush=True)


def night_nest():
    """Climb the three shelves behind the Aerie entrance."""
    for i, (x, z) in enumerate([(0,-4520), (-1540,-6060), (-3070,-4530)], 1):
        s = expect('stationary', lambda s: s['stage']==1 and s['floor']>=0 and not s['vx'] and not s['vz'])
        if i == 3:
            s = prism()
            break
        keys = steer(x-s['x'], z-s['z'])
        change(*keys, 'spc')
        launch = expect('night launch', lambda s: s['mask'] & 16 and s['floor'] < 0)
        change(*keys)
        expect('night crest', lambda s: s['tick']-launch['tick'] >= 23)
        change(*keys, 'spc')
        expect('night flap', lambda s: not s['air'] and s['floor'] < 0)
        change(*keys)
        while True:
            s = sample()
            if s['tick']-launch['tick'] > 155 or s['falls']:
                raise ValueError(('missed shelf',s))
            if s['floor'] >= 0:
                change()
                print('night shelf',s,flush=True)
                if s['nest'] != i or s['floor'] != i+17 or bool(s['eggs']) != (i==3):
                    raise ValueError(('wrong shelf',s))
                break
            change(*steer(x-s['x'], z-s['z']))
        if i == 1:
            shot('shelf')
    if s['eggs'] != 1 or not s['hatch']:
        raise ValueError(('no egg',s))
    nova()
    reset_hub()
    painting(1)
    expect('egg kept after re-entry', lambda s: s['eggs']==1 and not s['nest'] and not s['hatch'])
    expect('earned extras kept',lambda s:s['nova']==1 and s['prism']==1)
    print('PASS three consecutive Aerie shelves, egg hatch and re-entry', flush=True)


def ridge_crossing(s):
    # Stop on the launch pad, aim, then fly and steer against the wind.
    # The same keyboard sequence is open-loop tested in tests/gust.txt.
    change()
    expect('at wind marker', lambda r: r['mask'] == 0 and r['stage'] == 2)
    press('ret', 128)
    aim = expect('face the cleft', lambda r: r['orbit'] == 128 and not r['mask'])
    if aim['last'] != 10 or aim['gems'] != 10 or aim['floor'] != 10:
        raise ValueError(('wrong launch', aim))
    change('w', 'v')
    run = expect('run', lambda r: r['mask'] == 16388)
    expect('set up', lambda r: r['tick'] - run['tick'] >= 6)
    change('w', 'v', 'spc')
    launch = expect('soar', lambda r: r['mask'] == 16404 and r['floor'] == -1)
    change('w', 'v')
    expect('apex', lambda r: r['tick'] - launch['tick'] >= 23)
    change('w', 'v', 'spc', 'q')
    expect('flap and turn', lambda r: r['mask'] == 16660 and r['air'] == 0)
    change('w', 'v')
    line = expect('corrected heading', lambda r: r['orbit'] == 0)
    if sys.argv[3] == 'flight':
        capture('wind')
    end = expect('catch', lambda r: r['floor'] >= 0)
    change()
    if end['floor'] != 11 or end['falls'] != 0:
        raise ValueError(('missed icy ledge', end, line))


def flight(stage, checkpoint, stop_at=None):
    if stage == 3:
        return slalom()
    # Read the telemetry for this landing and its next moving target.
    # Rime Crown needs simultaneous movement, a turn and an aerial flap.
    prev = -1
    jumped = None
    captured = False
    fallen = False
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        s = sample()
        if s['stage'] != stage:
            raise ValueError(s)
        if s['mode'] >= 3:
            change()
            print('clear', s, flush=True)
            shot('perfect' if stage == 5 else 'clear%d' % stage)
            if s['gems'] != s['last'] - 1 or s['falls'] != int(checkpoint):
                raise ValueError(s)
            if not s['clears'] & (1 << (stage - 1)):
                raise ValueError('clear not banked')
            return
        if s['falls'] > int(checkpoint):
            raise ValueError(s)
        if stop_at is not None and s['floor']==stop_at and s['gems']==stop_at:
            change()
            return expect('launch pad',lambda r:r['floor']==stop_at and not (r['mask'] or r['vx'] or r['vz']))
        if checkpoint and not fallen and s['home'] > 0:
            if s['falls'] == 1:
                change()
                if s['last'] != s['home'] or s['gems'] != s['home']:
                    raise ValueError(s)
                print('recovered', s, flush=True)
                shot('checkpoint')
                fallen = True
                continue
            if s['gems'] == s['home']:
                change('right')
                continue
        i = s['last']
        if i != prev:
            print('land', s, flush=True)
            prev = i
            jumped = None
        x, z = s['x'], s['z']
        # The two grassy ramps in Aerie have no crystals. The serial
        # target is the next storage slot, not the ramp's destination.
        # Walk both ramps on the recovery run, and keep moving if a
        # normal approach happens to step onto one between observations.
        if stage == 1 and (i in (14, 15) or (checkpoint and i in (0, 1))):
            if i in (0, 14) or s['gems'] == 0:
                change(*steer(-x, 1960-z))
            else:
                change(*steer(-290-x, 4180-z))
            continue
        dx, dz = s['gx'] - x, s['gz'] - z
        cx, cz = x - s['tx'], z - s['tz']
        if s['floor'] >= 0 and s['gems'] < i:
            change(*steer(-cx, -cz))
            continue
        if stage == 2 and i == 10 and s['floor'] >= 0:
            ridge_crossing(s)
            continue
        keys = steer(dx, dz)
        if s['floor'] >= 0:
            if cx*dx + cz*dz > 340000 and 'spc' not in HELD:
                keys.add('spc')
                jumped = s['tick']
        elif s['air'] and jumped is not None and s['tick'] - jumped >= (19 if stage == 1 else 23):
            if 'spc' not in HELD:
                keys.add('spc')
        change(*keys)
        if not captured and i == 2 and not s['air'] and sys.argv[3] == 'flight':
            captured = True
            capture('crossing%d' % stage)
    raise TimeoutError('flight')




def throughput(label, mask=0):
    # Count the game's frame and simulation counters between two serial
    # observations. Use the host clock so slow emulation stays visible.
    global OFFSET
    time.sleep(0.4)
    OFFSET = len(log())
    first = sample()
    start = time.monotonic()
    history = []
    while True:
        latest = sample()
        elapsed = time.monotonic() - start
        history.append(latest)
        if elapsed >= 5:
            break
    if any(r['stage'] != first['stage'] or r['mask'] != mask or r['mode'] != 1 for r in history):
        raise ValueError('unexpected input during timing trial')
    if mask and len({r['orbit'] for r in history}) < 8:
        raise ValueError('camera did not move')
    if mask == 512 and any((r['x'],r['z']) != (0,-2500) for r in history):
        raise ValueError('left court entrance')
    if mask & 4 and len({r['x'] for r in history}) < 8:
        raise ValueError('character did not move')
    nf = latest['frame'] - first['frame']
    nt = latest['tick'] - first['tick']
    if not (nf > 0 and nt > 0):
        raise ValueError('no new animation frames')
    print('timing', label, first['frame'], latest['frame'], first['tick'],
          latest['tick'], 'seconds %.6f frames/s %.2f ticks/s %.2f' %
          (elapsed, nf/elapsed, nt/elapsed), flush=True)


def grade():
    # Compare the desktop bytes after each native → maximized →
    # native cycle on a frozen world. The pointer is outside the client.
    press('p', 64)
    expect('paused', lambda s: s['mode'] == 2 and not s['mask'])
    shot('packed')
    with Image.open(work/'packed.png') as initial:
        # Ignore the independent desktop clock in the top bar.
        def below_bar(pic):
            return pic.crop((0,66,*pic.size)).tobytes()
        pixels = below_bar(initial)
        if display == '1280x800':
            native = initial.crop((296,232,936,592))
            expected = native.resize((1280,720),Image.Resampling.NEAREST).tobytes()
    for i in range(3):
        tap('meta_l','up')
        shot('zoomed')
        with Image.open(work/'zoomed.png') as current:
            if below_bar(current) == pixels:
                raise ValueError('failed to maximize')
            if display == '1280x800':
                if current.crop((0,72,1280,792)).tobytes() != expected:
                    raise ValueError('doubled pixels differ')
        tap('meta_l','down')
        shot('repacked')
        with Image.open(work/'repacked.png') as current:
            if below_bar(current) != pixels:
                raise ValueError('native desktop changed')
    print('PASS three pixel-exact round trips at', display)


def bench():
    throughput('court-1x')
    change('e')
    throughput('court-standing-orbit-1x', 512)
    change()
    reset_hub()
    change('w', 'e')
    throughput('court-running-orbit-1x', 516)
    change()
    expect('stopped running', lambda s: not s['mask'])
    reset_hub()
    tap('meta_l', 'up')
    throughput('court-2x')
    change('w', 'e')
    throughput('court-running-orbit-2x', 516)
    change()
    expect('stopped running', lambda s: not s['mask'])
    reset_hub()
    tap('meta_l', 'down')
    painting(1)
    throughput('pass-1x')
    change('q')
    throughput('pass-orbit-1x', 256)
    change()
    time.sleep(0.8)


def again():
    # Close just the application. Reopen it from the same live desktop.
    offset = len(log())
    tap('esc')
    wait('SUNSKIP exit', offset)
    time.sleep(0.55)
    tap('meta_l')
    time.sleep(0.45)
    for k in 'sunskip':
        tap(k)
    time.sleep(0.4)
    tap('ret')
    wait('SUNSKIP ready', offset)
    if 'SUNSKIP slot=1' not in log()[offset:]:
        raise ValueError('valid slot missing')
    tap('meta_l', 'up')
    time.sleep(0.5)


def slot():
    if 'SUNSKIP slot=0' not in log():
        raise ValueError('expected blank launch')
    press('f', 4096)
    if press('l', 8192)['mode'] != 0 or 'SUNSKIP no checkpoint' not in log():
        raise ValueError('L started a new game')
    press('ret', 128)
    expect('start', lambda s: s['stage'] == 4 and s['mode'] == 1)
    press('p', 64)
    press('f', 4096)
    press('ret', 128)
    press('f', 4096)
    wait('SUNSKIP saved clears=0 gems=0')
    shot('saved-empty')
    painting(1)
    press('f', 4096)
    flight(1, False)
    press('ret', 128)
    expect('cleared', lambda s: s['stage'] == 4 and s['clears'] == 1)
    press('c', 1024)
    press('f', 4096)
    wait('SUNSKIP saved clears=1 gems=9')
    shot('saved')
    again()
    capture('continue')
    new = press('ret', 128)
    if new['clears'] or new['zoom']:
        raise ValueError('Enter must start fresh')
    again()
    change('l')
    resumed = expect('title load',lambda s: s['mask'] == 8192 and s['mode'] == 1)
    while True:
        held = sample()
        if held['orbit'] or held['pan'] or held['mask']:
            raise ValueError(('held load became a turn', held))
        if held['tick'] > resumed['tick']+24:
            break
    change()
    print('PASS held L suppressed after load',held,flush=True)
    if (resumed['stage'], resumed['mode'], resumed['clears'], resumed['zoom']) != (4, 1, 1, 1):
        raise ValueError(resumed)
    shot('continued')
    painting(2)
    press('ret', 128)
    expect('face crown target', lambda s: s['orbit'] == 768 and not s['mask'])
    saved = re.findall(r'SUNSKIP saved (.*)', log())
    loaded = re.findall(r'SUNSKIP loaded (.*)', log())
    if len(saved) != 2 or loaded != saved[-1:]:
        raise ValueError((saved, loaded))
    print('PASS two explicit writes and one exact restore', loaded, flush=True)




def bells(delivery=False):
    # Reach both side balconies in one session. Walk under the lowest
    # one and jump in place. The last step needs an airborne wing beat.
    for side, key in enumerate(('a', 'd')):
        if side:
            reset_hub()
        first = 25 + side*3
        change(key)
        expect('balcony line', lambda s: abs(s['x']) >= 4040)
        change('w')
        expect('below', lambda s: s['z'] >= -1970)
        change()
        expect('on pavement', lambda s: not s['mask'] and s['y'] == 0 and not s['vz'])
        press('spc', 16)
        expect('first ledge', lambda s: s['floor'] == first)
        for step, target in enumerate((0, 1800), 1):
            change('w')
            expect('run-up', lambda s: s['z'] >= target - 1650)
            jump = press('spc', 16)
            expect('apex', lambda s: s['tick'] - jump['tick'] >= 22)
            press('z', 16)
            expect('brake', lambda s: s['z'] >= target - 285)
            change()
            state = expect('perch', lambda s: s['floor'] == first + step and not s['mask'])
        if state['bells'] != (1 if side == 0 else 3):
            raise ValueError(state)
        shot('west' if side == 0 else 'east')
        sign = 1 if side else -1
        send_jump(2320*sign,2540,31 if side else 35,True)
        send_jump(1740*sign,470,32 if side else 34,True)
        roof = send_jump(0,-1180,33,True)
        if not roof['seals'] & 32:
            raise ValueError(('missing rooftop award',roof))
        if delivery:
            if roof['seals']!=59:
                raise ValueError(('postmaster award',roof))
            shot('postmaster')
            print('PASS four postmarks and rooftop award together',flush=True)
            return
        shot('roof-east' if side else 'roof')
    print('PASS both bell approaches to the rooftop',flush=True)



def arrive(x,z):
    """Walk to a point on the court, settling before a vertical leap."""
    start = s = sample()
    while True:
        if s['tick']-start['tick']>240 or s['falls']:
            raise ValueError(('walk to swift',s))
        keys = steer(x-s['x'],z-s['z'])
        change(*keys)
        if not keys and not (s['vx'] or s['vz'] or s['mask']):
            return s
        s = sample()


def send_jump(x,z,landing,flap,s=None):
    """Jump toward a marked shelf, optionally adding a wingbeat."""
    if s is None:
        s = sample()
    keys = steer(x-s['x'],z-s['z'])
    change(*keys)
    run = expect('run to swift',lambda r:r['mask']&15 and r['floor']>=0)
    expect('moving',lambda r:r['tick']>=run['tick']+6)
    change(*keys,'spc')
    start = expect('post takeoff',lambda r:r['mask']&16 and r['floor']<0)
    change(*keys)
    while True:
        s = sample()
        elapsed = s['tick']-start['tick']
        if s['falls'] or elapsed>115:
            raise ValueError(('lost parcel',s))
        if s['floor']>=0:
            change()
            print('roost',s,flush=True)
            if s['floor']!=landing:
                raise ValueError(('missed roost',s))
            return expect('settled',lambda r:not (r['vx'] or r['vz'] or r['mask']))
        keys = steer(x-s['x'],z-s['z'])
        if flap and elapsed>=24 and s['air']:
            keys.add('spc')
        change(*keys)


def mail():
    """Four different deliveries in one guest, with independent restarts."""
    for i,(x,z) in enumerate([(1880,-550),(-650,1390),(-2900,-1280),(280,-2490)]):
        arrive(x,z)
        if i:
            start = press('spc',16)
            if i==3:
                expect('reach crest',lambda r:r['tick']>=start['tick']+21)
                press('spc',16)
        expect('paper swift',lambda r:r['leg']==i+1 or r['seals']==8)
        if i:
            expect('on court',lambda r:r['floor']>=0)
    expect('Paper Chase',lambda s:s['seals']==8)
    shot('paper')
    reset_hub()
    painting(1)
    state = flight(1,False,2)
    for x,z,landing in [(-2290,4520,11),(-3230,2580,12),(-2270,330,13)]:
        state = send_jump(x,z,landing,False,state)
    expect('Wind Express',lambda s:s['seals']==9)
    shot('express')
    reset_hub()
    painting(1)
    flight(1,False)
    press('ret',128)
    expect('back for snow',lambda s:s['stage']==4 and s['mode']==1)
    painting(2)
    for x,z,landing in [(-2040,2670,13),(-4720,3160,3),(-3740,5410,4)]:
        send_jump(x,z,landing,True)
    expect('Snow Patrol',lambda s:s['seals']==11)
    shot('snow')
    reset_hub()
    for course in (2,3):
        painting(course)
        flight(course,False)
        press('ret',128)
        expect('return with seal',lambda s:s['stage']==4 and s['mode']==1 and s['seals']==11)
    painting(5)
    s = flight(5,False,7)
    deadline = s['tick']+160
    while s['seals']!=27:
        if s['falls'] or s['last'] not in (7,3) or s['tick']>deadline:
            raise ValueError(('missed dive',s))
        change('v',*steer(4800-s['x'],2390-s['z']))
        s = sample()
        if s['floor']==3 and s['seals']!=27:
            raise ValueError(('missed swift',s))
    change()
    print('Meteor Drop',s,flush=True)
    shot('delivered')
    print('PASS all four postmarks in one session',flush=True)
    reset_hub()
    bells(True)


def residency():
    """Two 1,800-frame windows in one desktop, with time for warm-up."""
    for name,start,mask in (('standing',180,0),('yaw',2100,262144)):
        if mask:
            change('l')
        first = expect(name, lambda s: s['frame'] >= start and s['mask']==mask)
        last = first
        while last['frame'] < start+1800:
            if last['mask'] != mask or last['stage'] != 4 or last['mode'] != 1:
                raise ValueError(('control interrupted',last))
            if mask and last['pan'] != 8:
                raise ValueError(('pan interrupted',last))
            last = sample()
        wait('SUNSKIP sample=%d freepages='%(start+1800))
        readings = {int(i):int(n) for i,n in re.findall(r'SUNSKIP sample=(\d+) freepages=(\d+)',log())}
        values = [readings[i] for i in range(start,start+1801,60)]
        print('pages',name,start,start+1800,values[0],values[-1], 'used',values[0]-values[-1],
              'range',max(values)-min(values),flush=True)
        if max(values)-min(values)>32:
            raise ValueError(('system page range above 32',name,values))
    change()
    expect('stop rotating',lambda s: not s['mask'] and not s['pan'])
    print('PASS two 1800-frame free-page windows',flush=True)


def endurance():
    # Exercise camera cache invalidation with motion, orbiting, button
    # releases, repeated room entry and a final explicit readback.
    offset = len(log())
    for cycle in range(3):
        change('w', 'e')
        for i in range(3):
            throughput('run-%d-%d' % (cycle, i), 516)
        change()
        expect('stopped', lambda s: not s['mask'])
        reset_hub()
        painting(1)
        change('q')
        for i in range(2):
            throughput('orbit-%d-%d' % (cycle, i), 256)
        change()
        expect('stopped', lambda s: not s['mask'])
        reset_hub()
    press('f', 4096)
    wait('SUNSKIP saved clears=0 gems=0')
    samples = [int(x) for x in re.findall(r'freepages=(\d+)', log()[offset:])]
    if len(samples) < 10:
        raise ValueError('missing resource telemetry')
    print('guest free pages', len(samples), 'first', samples[0], 'last', samples[-1],
          'min', min(samples), 'max', max(samples), flush=True)
    again()
    loaded = press('l', 8192)
    if loaded['stage'] != 4 or loaded['mode'] != 1:
        raise ValueError(loaded)
    wait('SUNSKIP loaded clears=0 gems=0')



def repeat():
    # Repeatedly cross both scene boundaries. Measure only the guest's
    # aggregate free pages. Do not request per-process inspection rights.
    count = int(os.environ.get('SUNSKIP_VISITS', '40'))
    if count < 1 or count > 100:
        raise ValueError('SUNSKIP_VISITS must be 1 through 100')
    for i in range(count):
        change('a', 'w')
        expect('align', lambda s: s['x'] <= -2990)
        change('w')
        expect('frame', lambda s: s['z'] >= 3620)
        change()
        expect('grounded', lambda s: not s['mask'] and s['stage'] == 4)
        press('spc', 16)
        expect('visit', lambda s: s['stage'] == 1 and s['mode'] == 1)
        reset_hub()
        pages = re.findall(r'freepages=(\d+)', log())
        print('visit', i+1, 'latest guest free pages', pages[-1], flush=True)
    change()
    press('f', 4096)
    wait('SUNSKIP saved clears=0 gems=0')
    again()
    press('l', 8192)
    wait('SUNSKIP loaded clears=0 gems=0')



def lab():
    # Exercise two native clients of the Heliograph Hall. Keys delivered
    # to the laboratory must not move a character on the inactive side.
    tap('meta_l', 'left')
    time.sleep(0.5)
    offset = len(log())
    change('w')
    expect('held on switch', lambda s: s['mask'] == 4 and s['vz'] > 0)
    tap('meta_l')
    wait('SUNSKIP focus=0', offset)
    change()
    time.sleep(0.45)
    for k in 'heliograph':
        tap(k)
    time.sleep(0.4)
    tap('ret')
    wait('HELIOGRAPH ready', offset)
    tap('meta_l', 'right')
    time.sleep(0.45)
    tap('2')
    wait('HELIOGRAPH scene=2 ', offset)
    tap('right')
    time.sleep(0.35)
    capture('laboratory')
    if 'SUNSKIP mask=' in log().split('HELIOGRAPH ready')[-1]:
        raise ValueError('game advanced during laboratory focus')
    global OFFSET
    OFFSET = len(log())
    tap('esc')
    wait('HELIOGRAPH exit', OFFSET)
    expect('game focus without stale W', lambda s: s['mask'] == 0 and s['vz'] == 0)
    tap('meta_l', 'up')
    time.sleep(0.45)
    press('spc', 16)
    expect('jump after lab', lambda s: s['floor'] < 0 and s['y'] > 140)
    capture('return-from-lab')


def showcase():
    # A single session from the launcher to a restored court.
    time.sleep(0.8)
    press('ret', 128)
    expect('opening', lambda s: s['stage'] == 4 and s['mode'] == 1)
    shot('hub')
    change('w','e')
    a = expect('moving orbit',lambda s:s['mask']==516)
    expect('full turn', lambda s:s['tick']-a['tick']>=132)
    reset_hub()
    camera()
    actions()
    press('e', 512)
    expect('look right', lambda s: s['orbit'] == 128 and not s['mask'])
    time.sleep(0.32)
    press('q', 256)
    expect('look forward', lambda s: s['orbit'] == 0 and not s['mask'])
    painting(1)
    night_nest()
    time.sleep(0.5)
    frozen = press('p', 64)
    for key, bit in [('e', 512), ('c', 1024), ('c', 1024)]:
        time.sleep(0.55)
        if press(key, bit)['tick'] != frozen['tick']:
            raise ValueError('atlas advanced clock')
    time.sleep(0.6)
    press('p', 64)
    flight(1, False)
    time.sleep(0.85)
    press('ret', 128)
    expect('back home', lambda s: s['stage'] == 4 and s['clears'] == 1)
    time.sleep(0.45)
    press('f', 4096)
    wait('SUNSKIP saved clears=1 gems=9')
    time.sleep(1.0)
    again()
    time.sleep(0.75)
    press('l', 8192)
    wait('SUNSKIP loaded clears=1 gems=9')
    time.sleep(1.3)
    painting(3)
    slalom()
    time.sleep(1.6)


recording = None
try:
    print('image', hashlib.sha256(image.read_bytes()).hexdigest(), 'desktop', display, flush=True)
    receive()
    send('qmp_capabilities')
    wait('ready after')
    time.sleep(3)
    # Park the desktop pointer in the bottom-right corner, away from play.
    for step in range(10):
        send('input-send-event', events=[
            {'type': 'rel', 'data': {'axis': axis, 'value': 100}}
            for axis in ('x', 'y')])
        time.sleep(0.01)
    if sys.argv[3] == 'film':
        from recording import Recording
        recording = Recording(send, work / 'sunskip.mp4')
        recording.start()
        time.sleep(0.5)
    tap('meta_l')
    time.sleep(0.45)
    for k in 'sunskip':
        tap(k)
    time.sleep(0.4)
    capture('launcher')
    tap('ret')
    wait('SUNSKIP ready')
    time.sleep(0.48)
    capture('start')
    if sys.argv[3] not in ('bells','mail','residency','orbit','slide','act','flight','bench','gutter','nest','camera','diagonal','airtime'):
        tap('meta_l', 'up')
    shot('title')
    if sys.argv[3] == 'idle':
        # Each 30-step idle report covers half a simulated second.
        for index in range(29):
            s = sample()
            if (s['mask'], s['mode'], s['tick'], s['x'], s['z']) != (0, 0, 0, 0, -2500):
                raise ValueError(('title progressed', s))
        time.sleep(0.09)
        capture('title-dome')
        with Image.open(work/'title.png') as a, Image.open(work/'title-dome.png') as b:
            def pixels(im):
                if hasattr(im, "get_flattened_data"):
                    return im.get_flattened_data()
                return im.getdata()
            changed = sum(x != y for x, y in zip(pixels(a), pixels(b)))
            if changed < a.width*a.height//4:
                raise ValueError(('no wide view', changed))
        print('idle reports', index+1, 'changed desktop pixels', changed)
        press('ret', 128)
        expect('fresh start', lambda s: s['mode'] == 1 and s['stage'] == 4 and s['tick'] < 20)
    elif sys.argv[3] == 'slot':
        slot()
    elif sys.argv[3] == 'film':
        showcase()
    else:
        press('ret', 128)
        expect('start', lambda s: s['stage'] == 4 and s['mode'] == 1)
        shot('hub')
        if sys.argv[3] == 'controls':
            controls()
        elif sys.argv[3] == 'slide':
            painting(3)
            chute_camera()
            slalom()
            finish_capture('slide-pan')
            press('ret',128)
            expect('back from slide',lambda s:s['stage'] == 4 and s['clears'] == 4)
            press('f',4096)
            wait('SUNSKIP saved clears=4 gems=13')
            again()
            restored = press('l',8192)
            wait('SUNSKIP loaded clears=4 gems=13')
            if restored['stage'] != 4 or restored['clears'] != 4:
                raise ValueError('wrong slide progression')
            shot('slide-restored')
        elif sys.argv[3] == 'orbit':
            change('w','e')
            for index in range(3):
                throughput('court-native-%d' % index,516)
            time.sleep(0.8)
            change()
        elif sys.argv[3] == 'camera':
            camera()
        elif sys.argv[3] in ('diagonal', 'airtime'):
            diagonal()
        elif sys.argv[3] == 'nest':
            painting(1)
            night_nest()
        elif sys.argv[3] == 'act':
            actions()
        elif sys.argv[3] == 'gutter':
            grade()
        elif sys.argv[3] == 'lab':
            lab()
        elif sys.argv[3] == 'mail':
            mail()
        elif sys.argv[3] == 'residency':
            residency()
        elif sys.argv[3] == 'repeat':
            repeat()
        elif sys.argv[3] == 'endurance':
            endurance()
        elif sys.argv[3] == 'bells':
            bells()
        elif sys.argv[3] == 'bench':
            bench()
        else:
            checkpoint = sys.argv[3] == 'checkpoint'
            for course in ((1,) if checkpoint else (1, 2, 3, 5)):
                painting(course)
                flight(course, checkpoint)
                if course < 5 and not checkpoint:
                    press('ret', 128)
                    expect('back in court', lambda s: s['stage'] == 4 and s['mode'] == 1 and not s['mask'])
                    shot('return%d' % course)
    end = len(log())
    tap('esc')
    wait('SUNSKIP exit', end)
    print('PASS', sys.argv[3])
finally:
    try:
        if recording:
            recording.close()
    finally:
        if p.poll() is None:
            send('quit')
        p.wait(10)
