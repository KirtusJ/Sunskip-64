"""Optional wall-clock recording of the QEMU desktop via QMP screendump."""
import subprocess
import tempfile
import threading
import time
from pathlib import Path


class Recording(threading.Thread):
    def __init__(self, send, dest, rate=30):
        super().__init__()
        self.send = send
        self.dest = dest
        self.rate = rate
        self.ending = threading.Event()
        self.error = None

    def run(self):
        try:
            self.capture()
        except Exception as exc:
            self.error = exc

    def close(self):
        self.ending.set()
        self.join(30)
        if self.is_alive():
            raise TimeoutError('video capture')
        if self.error:
            raise self.error

    def capture(self):
        # A repeated frame holds its last observed image. Never accelerate
        # gameplay to compensate for capture latency or emulator stalls.
        with tempfile.TemporaryDirectory() as scratch:
            frame = Path(scratch).resolve() / 'screen.ppm'
            cmd = ['ffmpeg', '-loglevel', 'error', '-nostdin', '-n',
                   '-f', 'image2pipe', '-framerate', str(self.rate),
                   '-c:v', 'ppm', '-i', '-', '-an', '-c:v', 'libx264',
                   '-pix_fmt', 'yuv420p', '-preset', 'veryfast', '-crf', '17',
                   '-threads', '3', '-movflags', '+faststart',
                   '-metadata', 'title=Sunskip 64 | Tailorbird OS guest',
                   str(self.dest)]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            start = time.monotonic()
            due, reads, longest = 0, 0, 0
            last = start
            previous = None
            try:
                while not self.ending.is_set():
                    self.send('screendump', filename=str(frame))
                    now = time.monotonic()
                    longest = max(longest, now - last)
                    last = now
                    current = frame.read_bytes()
                    reads += 1
                    target = int((now - start)*self.rate)
                    while due < target:
                        proc.stdin.write(previous or current)
                        due += 1
                    proc.stdin.write(current)
                    previous = current
                    due += 1
                    self.ending.wait(max(0, start + due/self.rate - time.monotonic()))
                elapsed = time.monotonic() - start
            finally:
                proc.stdin.close()
                if proc.wait(30):
                    raise RuntimeError('ffmpeg could not encode desktop capture')
            print('capture seconds %.3f frames %d samples %d rate %d longest interval %.3f' %
                  (elapsed, due, reads, self.rate, longest), flush=True)
