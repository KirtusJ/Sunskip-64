"""Optional two-stick launcher. Uses only a private pipe to its own QEMU guest.
Windows: python PlayPad.py with an XInput pad.
Linux: python3 PlayPad.py with SDL2 and a mapped game controller.
Open Sunskip using the desktop. Press Start to arm the pad. Back disarms.
"""
import ctypes as C
import ctypes.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
# QEMU keyboard names. Shoulder buttons allow looking and jumping together.
AXES = (('a','d'), ('w','s'), ('j','l'), ('i','k'))
BUTTONS = ('spc','v','c','p','q','spc','ret','r','x','e')
START, BACK = 1 << 10, 1 << 11

def controls(axes, buttons, previous):
    """Hysteresis suppresses repeated steps at a stick's dead-zone boundary."""
    state = set()
    for raw, (minus, plus) in zip(axes, AXES):
        key = minus if raw < 0 else plus
        if abs(raw) >= (7800 if key in previous else 12000):
            state.add(key)
    for bit, key in enumerate(BUTTONS):
        if buttons & (1 << bit):
            state.add(key)
    return state

class XInput:
    class State(C.Structure):
        _fields_ = [('packet',C.c_uint32), ('pressed',C.c_uint16),
                    ('lt',C.c_ubyte), ('rt',C.c_ubyte), ('axis',C.c_int16*4)]
    def __init__(self):
        self.get = C.WinDLL('xinput1_4.dll',winmode=0x800).XInputGetState
        self.get.argtypes = [C.c_uint, C.POINTER(self.State)]
        self.get.restype = C.c_uint
        self.index = None
    def read(self):
        s = self.State()
        for i in (range(4) if self.index is None else [self.index]):
            if self.get(i,C.byref(s)) == 0:
                self.index = i
                axes = (s.axis[0], -s.axis[1], s.axis[2], -s.axis[3])
                bits = (0x1000,0x2000,0x4000,0x8000,256,512,1,2,4,8,16,32)
                mask = sum(1 << n for n, bit in enumerate(bits) if s.pressed & bit)
                if s.rt > 90: mask |= 2
                return axes,mask
        self.index = None
        return None
    def close(self):
        pass

class SDL:
    def __init__(self):
        lib = C.CDLL(ctypes.util.find_library('SDL2-2.0') or 'libSDL2-2.0.so.0')
        self.lib = lib
        ptr = C.c_void_p
        lib.SDL_GameControllerOpen.restype = ptr
        for name in ('GetAxis','GetButton'):
            getattr(lib,'SDL_GameController'+name).argtypes = [ptr,C.c_int]
        lib.SDL_GameControllerGetAxis.restype = C.c_int16
        for name in ('GetAttached','Close'):
            getattr(lib,'SDL_GameController'+name).argtypes = [ptr]
        lib.SDL_SetHint(b'SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS', b'1')
        if lib.SDL_Init(0x2000) != 0:
            raise RuntimeError('SDL2 controller initialization failed')
        self.pad = None
    def read(self):
        l = self.lib
        l.SDL_PumpEvents()
        l.SDL_GameControllerUpdate()
        if self.pad and not l.SDL_GameControllerGetAttached(self.pad):
            l.SDL_GameControllerClose(self.pad)
            self.pad = None
            return None
        if not self.pad:
            for i in range(l.SDL_NumJoysticks()):
                if l.SDL_IsGameController(i):
                    self.pad = l.SDL_GameControllerOpen(i)
                    if self.pad: break
        if not self.pad: return None
        axes = [l.SDL_GameControllerGetAxis(self.pad,i) for i in range(4)]
        ids = (0,1,2,3,9,10,11,12,13,14,6,4)
        mask = sum(1 << n for n,i in enumerate(ids) if l.SDL_GameControllerGetButton(self.pad,i))
        if l.SDL_GameControllerGetAxis(self.pad,5) > 90*128: mask |= 2
        return axes,mask
    def close(self):
        if self.pad: self.lib.SDL_GameControllerClose(self.pad)
        self.lib.SDL_Quit()

class Guest:
    def __init__(self, headless=False, serial='null'):
        from prepare import prepare
        prepare()
        exe = os.environ.get('QEMU') or shutil.which('qemu-system-x86_64')
        if not exe and os.name == 'nt':
            exe = str(Path(os.environ['ProgramFiles'])/'qemu'/'qemu-system-x86_64.exe')
        if not exe: raise SystemExit('Install QEMU or set QEMU to the program path.')
        fw = Path(os.environ.get('OVMF', HERE/'firmware')).resolve()
        def escape(path): return str(path).replace(',',',,')
        args = [exe, '-machine','q35','-m','1024','-smp','2','-accel','tcg,thread=multi','-cpu','max',
                '-drive','if=pflash,format=raw,readonly=on,file='+escape(fw/'OVMF_CODE_4M.fd'),
                '-drive','if=pflash,format=raw,snapshot=on,file='+escape(fw/'OVMF_VARS_4M.fd'),
                '-drive','if=none,id=d0,format=raw,snapshot=on,file=Sunskip-64.iso',
                '-device','virtio-blk-pci,drive=d0,bootindex=0','-vga','none',
                '-device','VGA,edid=on,xres=1280,yres=800,vgamem_mb=64',
                '-netdev','user,id=lan,restrict=on,ipv6=off',
                '-device','virtio-net-pci,netdev=lan,romfile=',
                '-serial',serial,'-qmp','stdio']
        if headless: args += ['-display','none']
        self.p = subprocess.Popen(args, cwd=HERE, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.held = set()
        self.armed = False
        self.prev = 0
        try:
            if 'QMP' not in json.loads(self.p.stdout.readline()): raise RuntimeError('QEMU startup')
            self.send('qmp_capabilities')
        except BaseException:
            self.close()
            raise
    def send(self,cmd,**args):
        self.p.stdin.write(json.dumps(dict(execute=cmd,arguments=args)).encode()+b'\n')
        self.p.stdin.flush()
        while True:
            data = self.p.stdout.readline()
            if not data: raise EOFError
            reply = json.loads(data)
            if 'error' in reply: raise RuntimeError(reply['error'])
            if 'return' in reply: return
    def apply(self, target):
        if self.held == target: return
        events = []
        for k in sorted(self.held ^ target, key=lambda k:(k in target,k)):
            events.append(dict(type='key',data=dict(down=k in target,key=dict(type='qcode',data=k))))
        self.send('input-send-event',events=events)
        self.held = target
    def frame(self,state):
        if state is None:
            self.armed = False
            self.prev = 0
            self.apply(set())
            return
        axes,bits = state
        if bits & START and not self.prev & START and not controls(axes,bits,set()):
            self.armed = True
        if bits & BACK: self.armed = False
        self.prev = bits
        self.apply(controls(axes,bits,self.held) if self.armed else set())
    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
            try: self.p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()

def main():
    print(__doc__,flush=True)
    pad = XInput() if os.name == 'nt' else SDL()
    try:
        if not pad.read(): raise SystemExit('Connect a supported controller first or use the keyboard launcher.')
        game = Guest()
        try:
            while game.p.poll() is None:
                old = game.armed
                game.frame(pad.read())
                if old != game.armed:
                    print('Controller active' if game.armed else 'Controller disarmed',flush=True)
                time.sleep(0.004)
        except (EOFError, BrokenPipeError, KeyboardInterrupt):
            pass
        finally:
            game.close()
    finally:
        pad.close()

if __name__ == '__main__':
    main()
