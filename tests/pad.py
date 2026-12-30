"""Linux test. SDL virtual two-stick controller to the real Tailorbird guest."""
from pathlib import Path
import hashlib, re, sys, tempfile, time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PlayPad import Guest, SDL, START, BACK, controls, HERE, C

def run(pad, game, serial):
    def wait_for(term, maximum=20):
        end = time.monotonic()+maximum
        while time.monotonic()<end:
            if serial.exists() and term in serial.read_bytes(): return
            time.sleep(.03)
        raise RuntimeError(term)
    def tap(k):
        game.apply({k})
        time.sleep(.055)
        game.apply(set())
        time.sleep(.05)
    wait_for(b"ready after")
    time.sleep(3)
    tap("meta_l")
    time.sleep(.48)
    for k in 'sunskip': tap(k)
    time.sleep(.43)
    tap("ret")
    wait_for(b'SUNSKIP ready')
    time.sleep(.4)
    l=pad.lib
    if l.SDL_NumJoysticks(): raise RuntimeError('Disconnect physical controllers for this test')
    index=l.SDL_JoystickAttachVirtual(1,6,16,1)
    assert index>=0
    l.SDL_JoystickOpen.restype=C.c_void_p
    joy=l.SDL_JoystickOpen(index)
    assert joy
    l.SDL_JoystickSetVirtualAxis.argtypes=[C.c_void_p,C.c_int,C.c_int16]
    l.SDL_JoystickSetVirtualButton.argtypes=[C.c_void_p,C.c_int,C.c_ubyte]
    def move(axes,btn,delay):
        for i,a in enumerate(axes):
            assert l.SDL_JoystickSetVirtualAxis(joy,i,a*26000)==0
        for i in (0,6,10):
            assert l.SDL_JoystickSetVirtualButton(joy,i,int(i in btn))==0
        game.frame(pad.read())
        time.sleep(delay)
    flat=(0,0,0,0)
    move(flat,[0],.05)
    assert not game.held
    move(flat,[6],.05)
    assert game.armed
    move((0,-1,0,0),[10],.075)
    move((0,-1,0,0),[],.07)
    move((0,-1,1,-1),[0],.09)
    move((0,-1,1,-1),[],.14)
    move((-1,0,-1,1),[],.31)
    assert game.held=={'a','j','k'}
    l.SDL_JoystickClose(C.c_void_p(joy))
    assert l.SDL_JoystickDetachVirtual(index)==0
    game.frame(pad.read())
    assert not game.held and not game.armed
    time.sleep(.6)
    rows=[dict((k,int(v)) for k,v in re.findall(r'(\w+)=(-?\d+)',line)) for line in serial.read_text(errors='replace').splitlines() if line.startswith('SUNSKIP mask=')]
    def require(mask,criterion):
        for r in rows:
            if r['mask']==mask and criterion(r):
                print('mask',mask,'tick',r['tick'],'floor',r['floor'],'air',r['air'],'yaw',r['yaw'],'angle',r['angle'])
                return
        raise AssertionError((mask, [r['mask'] for r in rows[-25:]]))
    require(20,lambda r:r['floor']<0 and r['air'])
    require(294932,lambda r:r['floor']<0 and not r['air'] and r['pan']>0 and r['tilt']>0)
    require(196609,lambda r:r['floor']<0 and r['pan']<0 and r['tilt']<0)
    assert rows[-1]['mask']==0
    print('PASS virtual SDL controller, jump, two-axis flap, reversal, disconnect')

if __name__=='__main__':
    from prepare import prepare
    prepare()
    print('ISO',hashlib.sha256((HERE/'Sunskip-64.iso').read_bytes()).hexdigest())
    assert controls([10000,0,0,0],0,{'d'})=={'d'}
    assert controls([10000,0,0,0],0,set())==set()
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'serial'
        pad=SDL()
        game=Guest(True,'file:'+str(path))
        try: run(pad,game,path)
        finally:
            game.close()
            pad.close()
