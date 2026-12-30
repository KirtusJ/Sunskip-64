"""Tailorbird network lab. Fetch one trusted local Blender export over a private
QEMU link. Compare the guest's SHA-256 and the entire returned mesh with the
source. The normal player has no fixture or return channel. Linux host only.
"""
import hashlib
import json
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import tempfile
import time

from PIL import Image

if len(sys.argv) not in (3, 4) or sys.argv[3:] not in ([], ['--blender']):
    sys.exit("Usage: python3 -B os/network/transfer.py Sunskip-64.iso NEW_DIRECTORY [--blender]")
disk, work = (Path(name).resolve() for name in sys.argv[1:3])
rebake = len(sys.argv) == 4
root = Path(__file__).resolve().parents[2]
mesh = root/'art'/'sun-1.hg'
if disk.suffix != '.iso' or not 0 < mesh.stat().st_size <= 1_048_576:
    sys.exit("Use the expanded .iso and the included mesh.")
asset = mesh.read_bytes()
image_hash = hashlib.sha256(disk.read_bytes()).hexdigest()
asset_hash = hashlib.sha256(asset).digest()
fw = Path(os.environ.get('OVMF', root/'firmware')).resolve()
work.mkdir()
serial = work/'serial.log'


def name(path):
    return str(path).replace(',', ',,')


def receipt(text):
    print(text, flush=True)
    with (work/'receipt.txt').open('a', encoding='utf-8') as log:
        print(text, file=log)


def read_qmp():
    while select.select([vm.stdout], [], [], 20)[0]:
        line = vm.stdout.readline()
        if not line:
            raise RuntimeError('QEMU stopped')
        msg = json.loads(line)
        if 'error' in msg:
            raise RuntimeError(msg)
        if 'event' not in msg:
            return msg
    raise TimeoutError('No QEMU reply')


def command(cmd, **args):
    vm.stdin.write(json.dumps({'execute': cmd, 'arguments': args}).encode()+b'\n')
    vm.stdin.flush()
    return read_qmp()


def tap(*keys):
    for down, events in [(True, keys), (False, reversed(keys))]:
        command('input-send-event', events=[
            {'type': 'key', 'data': {'down': down, 'key': {'type': 'qcode','data': key}}}
            for key in events
        ])
        time.sleep(.033)


def enter(line):
    plain = {' ':'spc', '/':'slash', '.':'dot', '-':'minus', '=':'equal',
             '[':'bracket_left', ']':'bracket_right', ',':'comma'}
    shifted = {':':'semicolon', '(':'9', ')':'0', '{':'bracket_left',
               '}':'bracket_right', '+':'equal', '_':'minus'}
    for char in line:
        if char in shifted:
            tap('shift', shifted[char])
        else:
            tap(plain.get(char, char))
    tap('ret')


def capture(label):
    time.sleep(.4)
    raw = work/(label+'.ppm')
    command('screendump', filename=str(raw))
    with Image.open(raw) as pic:
        pic.save(work/(label+'.png'))
    raw.unlink()


def response_body():
    # No guest input selects a command, file or export setting.
    if not rebake:
        receipt('serving packaged export')
        return asset
    began = time.monotonic()
    with tempfile.TemporaryDirectory() as directory:
        out = Path(directory).resolve()/'sun-1.hg'
        command_line = [
            'blender', '--background', '--factory-startup', '--disable-autoexec',
            '--threads', '2', str(root/'art'/'Concert.blend'),
            '--python-exit-code', '1', '--python', str(root/'art'/'export.py'),
            '--', '--one', 'sun-1.hg', str(out),
        ]
        with (work/'blender.log').open('xb') as log:
            subprocess.run(command_line, check=True, timeout=23, stdout=log, stderr=subprocess.STDOUT)
        body = out.read_bytes()
    if body != asset:
        raise ValueError('Fresh host export differs from packaged mesh')
    receipt(f'host Blender export matched in {time.monotonic()-began:.3f} s including startup')
    return body


def prove():
    if 'QMP' not in read_qmp():
        raise RuntimeError('No QEMU greeting')
    command('qmp_capabilities')
    limit = time.monotonic()+45
    while True:
        boot = serial.read_bytes().decode('latin-1') if serial.exists() else ''
        if 'network address 10.0.2.15\n' in boot and 'ready after' in boot:
            break
        if time.monotonic() > limit:
            raise TimeoutError('Missing guest address or desktop startup')
        time.sleep(.1)
    for line in boot.splitlines():
        if line.startswith('network'):
            receipt(line)
    time.sleep(2)
    # Park the pointer outside the text being recorded.
    for _ in range(9):
        command('input-send-event', events=[
            {'type':'rel', 'data':{'axis': axis, 'value':100}} for axis in ('x','y')
        ])
        time.sleep(.01)
    tap('meta_l')
    time.sleep(.45)
    enter('terminal')
    time.sleep(1)
    enter('version')
    enter('shop list')
    time.sleep(.65)
    capture('catalogue')
    enter('clear')
    enter('net')
    time.sleep(.65)
    enter('get http://10.0.2.4/sun-1.hg sun-1.hg')
    request = b''
    while b'\r\n\r\n' not in request:
        chunk = source.recv(2048)
        if not chunk or len(request)+len(chunk) > 8192:
            raise ValueError('Missing or oversized request')
        request += chunk
    if not request.startswith(b'GET /sun-1.hg HTTP/1.1\r\nHost: 10.0.2.4\r\n'):
        raise ValueError('Unexpected guest request')
    for line in request.split(b'\r\n')[:3]:
        receipt(line.decode('ascii'))
    body = response_body()
    source.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\n'
                   b'Connection: close\r\nContent-Length: '+str(len(body)).encode()+b'\r\n\r\n'+body)
    time.sleep(2)
    capture('download')

    # Build this known helper in Text with ordinary keys. Never execute
    # downloaded content. Terminal supplies the mesh as one read-only input.
    enter('write check.txt fn main(b,a){h=sha256(b) c=connect(a,80,now()+5000000000) '
          'send_all(c,h) send_all(c,b) hang_up(c) for i in 0 .. 32 {put(hex_text(h[i],2))}}')
    time.sleep(.4)
    enter('edit check.txt')
    time.sleep(.8)
    tap('ctrl','home')
    enter('use os,net,sha,words')
    tap('ctrl','s')
    time.sleep(.5)
    tap('alt','f4')
    time.sleep(.6)
    enter('clear')
    enter('cat check.txt')
    time.sleep(.35)
    enter('run check.txt sun-1.hg =10.0.2.5 --allow net')
    expected = len(asset)+32
    payload = bytearray()
    while len(payload) < expected:
        chunk = echo.recv(min(expected-len(payload), 65536))
        if not chunk:
            raise ValueError('Receipt ended early')
        payload.extend(chunk)
    capture('readback')
    receipt('guest SHA256 '+payload[:32].hex())
    if payload[:32] != asset_hash or payload[32:] != asset:
        raise ValueError('Guest hash or returned bytes differ')



receipt('expanded image SHA256 '+image_hash)
receipt(f'host {mesh.name} {len(asset)} bytes SHA256 {asset_hash.hex()}')
# The only two emulated destinations are attached to inherited local sockets.
# No TCP listener, shell command, exposed directory or host port.
source, web = socket.socketpair()
echo, back = socket.socketpair()
with source, web, echo, back:
    source.settimeout(12)
    echo.settimeout(15)
    args = [
        os.environ.get('QEMU', 'qemu-system-x86_64'), '-machine', 'q35',
        '-m', '1024', '-smp', '2', '-accel', 'tcg,thread=multi', '-cpu', 'max',
        '-drive', 'if=pflash,format=raw,readonly=on,file='+name(fw/'OVMF_CODE_4M.fd'),
        '-drive', 'if=pflash,format=raw,snapshot=on,file='+name(fw/'OVMF_VARS_4M.fd'),
        '-drive', 'if=none,id=d0,format=raw,snapshot=on,file='+name(disk),
        '-device', 'virtio-blk-pci,drive=d0,bootindex=0',
        '-display', 'none', '-vga', 'none',
        '-device', 'VGA,edid=on,xres=1280,yres=800,vgamem_mb=64',
        '-chardev', f'socket,id=web,fd={web.fileno()}',
        '-chardev', f'socket,id=back,fd={back.fileno()}',
        '-netdev', 'user,id=lan,restrict=on,ipv6=off,guestfwd=tcp:10.0.2.4:80-chardev:web,'
                   'guestfwd=tcp:10.0.2.5:80-chardev:back',
        '-device', 'virtio-net-pci,netdev=lan,romfile=',
        '-serial', 'file:'+str(serial), '-qmp', 'stdio', '-no-reboot',
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          pass_fds=(web.fileno(),back.fileno()), bufsize=0) as vm:
        web.close()
        back.close()
        try:
            prove()
        except Exception:
            if vm.poll() is None:
                capture('failure')
            raise
        finally:
            if vm.poll() is None:
                try:
                    command('quit')
                    vm.wait(10)
                finally:
                    if vm.poll() is None:
                        vm.kill()
receipt(f'PASS private fetch, guest digest and {len(asset)} returned bytes')
