"""Loopback-only impairment adapter for Sunskip Palace Duet.

HTTP assets and the upgrade pass directly through. After a successful upgrade,
both directions of the original WebSocket frames traverse local UDP, with
seeded delay, literal datagram discard, ACKs, ordered release and retries.
This models reliable transport effects. It is not a kernel TCP emulator.
"""
import argparse
import asyncio
from contextlib import suppress
from dataclasses import dataclass
import json
import math
from pathlib import Path
import random
import signal
import struct
import time

LOOPBACK = '127.0.0.1'
# Baseline round trip in ms, uniform one-way jitter half-width in ms, percent loss.
PROFILES = dict(clean=(0, 0, 0), home=(40, 5, .5), mobile=(100, 20, 2), rough=(180, 40, 5))
SEGMENT = 1200
WINDOW = 64
MAX_ATTEMPTS = 8
HEADER = struct.Struct('!QBB')  # sequence number, attempt number, impairment decision
ASSETS = {b'/', b'/index.html', b'/style.css', b'/player.js', b'/view.js',
          b'/gl.js', b'/view.wasm', b'/heliograph.pack', b'/palace.png', b'/favicon.ico'}


@dataclass(frozen=True)
class Plan:
    rtt: float
    jitter: float
    loss: float
    seed: int

    @property
    def timeout(self):
        return max(100.0, self.rtt + self.jitter * 4 + 20.0)

    def draw(self, flow, direction, seq, attempt, ack=False):
        # Key by identity rather than order of timer callbacks.
        key = f'{self.seed}-{flow}-{direction}-{seq}-{attempt}-{int(ack)}'
        rng = random.Random(key)
        delay = self.rtt / 2 + rng.uniform(-self.jitter, self.jitter)
        lost = rng.random() < self.loss / 100
        return delay, lost


@dataclass(frozen=True)
class Faults:
    burst_at: int = 1
    burst_count: int = 0
    burst_direction: str = 'down'
    blackout_at: float = 0.0
    blackout_ms: float = 0.0
    blackout_direction: str = 'down'

    def cause(self, direction, seq, attempt, ack, elapsed):
        # ACKs travel opposite to the data direction named by the trace.
        physical = ('down' if direction == 'up' else 'up') if ack else direction
        if (self.blackout_direction in (physical, 'both') and
                self.blackout_at <= elapsed < self.blackout_at + self.blackout_ms):
            return 'blackout'
        if (not ack and attempt == 1 and self.burst_direction in (direction, 'both') and
                self.burst_at <= seq < self.burst_at + self.burst_count):
            return 'burst'
        return None


class Log:
    def __init__(self, path):
        self.start = time.monotonic()
        self.file = path.open('w', buffering=1) if path else None

    def __call__(self, event, **fields):
        if self.file:
            self.file.write(json.dumps(dict(t=round((time.monotonic() - self.start)*1000, 3),
                                             event=event, **fields), separators=(',', ':'))+'\n')

    def close(self):
        if self.file:
            self.file.close()


@dataclass
class Segment:
    data: bytes
    first: float
    message: int
    count: int = 0
    later: int = 0
    timer: object = None
    received: float = 0.0
    arrival_attempt: int = 0


class Port(asyncio.DatagramProtocol):
    def __init__(self, owner, ack):
        self.owner = owner
        self.ack = ack

    def connection_made(self, transport):
        self.transport = transport
        self.address = transport.get_extra_info('sockname')

    def datagram_received(self, data, addr):
        peer = self.owner.outbound if self.ack else self.owner.inbound
        if self.owner.closed or addr != peer.address or len(data) < HEADER.size:
            return
        try:
            self.owner.arrival(data, self.ack)
        except Exception as e:
            self.owner.fail(e)

    def error_received(self, exc):
        if not self.owner.closed:
            self.owner.fail(exc)


class Direction:
    """Single selective-repeat stream. Two bound UDP endpoints carry data and ACKs."""
    def __init__(self, plan, flow, name, log, writer, failed, faults=None, opened=None):
        self.plan, self.flow, self.name = plan, flow, name
        self.log, self.writer, self.failed = log, writer, failed
        self.loop = asyncio.get_running_loop()
        self.opened = self.loop.time() if opened is None else opened
        self.faults = faults
        self.closed = False
        self.inbound, self.outbound = Port(self, True), Port(self, False)
        self.waiting, self.reorder = {}, {}
        self.outstanding = set()
        self.available = asyncio.Event()
        self.issued = self.delivered = self.messages = 0
        self.sent = [0, 0]
        self.dropped = [0, 0]
        self.arrived = [0, 0]
        self.retries = self.fast = self.duplicates = self.byte_count = 0
        self.max_delay = self.max_wait = 0.0

    def emit(self, event, **fields):
        self.log(event, flow=self.flow, direction=self.name, **fields)

    def fail(self, exc):
        if not self.failed.done():
            self.failed.set_result(exc)

    async def open(self):
        for endpoint in (self.inbound, self.outbound):
            await self.loop.create_datagram_endpoint(lambda: endpoint, local_addr=(LOOPBACK, 0))

    def schedule(self, seq, attempt, payload, ack=False):
        delay, discard = self.plan.draw(self.flow, self.name, seq, attempt, ack)
        src, dst = (self.outbound, self.inbound) if ack else (self.inbound, self.outbound)
        frame = HEADER.pack(seq, attempt, discard) + payload
        self.emit('send', seq=seq, attempt=attempt, ack=ack, bytes=len(payload),
                  delay_ms=round(delay, 3), selected=discard)
        def dispatch():
            self.outstanding.discard(timer)
            if not self.closed:
                self.sent[ack] += 1
                src.transport.sendto(frame, dst.address)
        timer = self.loop.call_later(delay/1000, dispatch)
        self.outstanding.add(timer)

    def transmit(self, seq, reason):
        seg = self.waiting.get(seq)
        if seg is None or self.closed:
            return
        if seg.timer:
            seg.timer.cancel()
        if seg.count >= MAX_ATTEMPTS:
            self.fail(TimeoutError('Local impairment retry limit'))
            return
        seg.count += 1
        if seg.count > 1:
            self.retries += 1
            self.fast += reason == 'gap'
            self.emit('retry', seq=seq, attempt=seg.count, reason=reason)
        self.schedule(seq, seg.count, seg.data)
        delay = self.plan.timeout / 1000 * (2 ** min(3, seg.count-1))
        seg.timer = self.loop.call_later(delay, self.transmit, seq, 'timeout')

    def arrival(self, frame, ack):
        now = self.loop.time()
        seq, attempt, discard = HEADER.unpack_from(frame)
        self.arrived[ack] += 1
        elapsed = (now - self.opened) * 1000
        cause = self.faults.cause(self.name, seq, attempt, ack, elapsed) if self.faults else None
        if discard or cause:
            # The real local datagram has arrived. Discard before protocol processing.
            self.dropped[ack] += 1
            extra = dict(cause=cause, elapsed_ms=round(elapsed, 3)) if cause else {}
            self.emit('drop', seq=seq, attempt=attempt, ack=ack, **extra)
            return
        if ack:
            seg = self.waiting.pop(seq, None)
            if seg is None:
                return
            seg.timer.cancel()
            self.emit('ack', seq=seq, attempt=attempt, ms=round((now-seg.first)*1000, 3))
            for earlier, item in self.waiting.items():
                if earlier >= seq:
                    break
                item.later += 1
                if item.later == 3 and item.count == 1:
                    self.transmit(earlier, 'gap')
            self.available.set()
            return
        self.schedule(seq, attempt, b'', ack=True)
        if seq <= self.delivered or seq in self.reorder:
            self.duplicates += 1
            self.emit('duplicate', seq=seq, attempt=attempt)
            return
        seg = self.waiting[seq]
        payload = frame[HEADER.size:]
        if payload != seg.data:
            raise ValueError('Local datagram corruption')
        seg.received = now
        seg.arrival_attempt = attempt
        # Forward the received datagram payload, never the sender's copy.
        self.reorder[seq] = (seg, payload)
        self.emit('receive', seq=seq, attempt=attempt, out_of_order=seq != self.delivered+1)
        while self.delivered+1 in self.reorder:
            self.delivered += 1
            item, data = self.reorder.pop(self.delivered)
            self.writer.write(data)
            released = self.loop.time()
            duration, wait = (released-item.first)*1000, (released-item.received)*1000
            self.max_delay = max(self.max_delay, duration)
            self.max_wait = max(self.max_wait, wait)
            self.byte_count += len(data)
            self.emit('deliver', seq=self.delivered, attempt=item.arrival_attempt,
                      message=item.message, bytes=len(data), ms=round(duration, 3),
                      wait_ms=round(wait, 3))
        self.available.set()

    async def send(self, data):
        self.messages += 1
        for k in range(0, len(data), SEGMENT):
            # Cap both unacknowledged data and out-of-order receiver storage.
            while len(self.waiting) >= WINDOW or self.issued-self.delivered >= WINDOW:
                self.available.clear()
                await self.available.wait()
            await self.writer.drain()
            self.issued += 1
            self.waiting[self.issued] = Segment(data[k:k+SEGMENT], self.loop.time(), self.messages)
            self.transmit(self.issued, 'first')

    async def drain(self):
        while self.delivered < self.issued:
            self.available.clear()
            await self.available.wait()
        await self.writer.drain()

    def close(self):
        if self.closed:
            return
        self.closed = True
        for seg in self.waiting.values():
            seg.timer.cancel()
        for timer in self.outstanding:
            timer.cancel()
        for endpoint in (self.inbound, self.outbound):
            if hasattr(endpoint, 'transport'):
                endpoint.transport.close()
        self.emit('summary', messages=self.messages, issued=self.issued, delivered=self.delivered,
                  bytes=self.byte_count, sent_data=self.sent[0], sent_ack=self.sent[1],
                  received_data=self.arrived[0], received_ack=self.arrived[1],
                  data_drops=self.dropped[0], ack_drops=self.dropped[1], retries=self.retries,
                  fast=self.fast, duplicates=self.duplicates, unacked=len(self.waiting),
                  max_ms=round(self.max_delay,3), max_wait_ms=round(self.max_wait,3))


async def pump(reader, channel):
    while True:
        # Keep WS frame boundaries stable across different local TCP read sizes.
        prefix = await reader.read(1)
        if not prefix:
            await channel.drain()
            return
        prefix += await reader.readexactly(1)
        size = prefix[1] & 127
        if size in (126,127):
            extra = await reader.readexactly(2 if size == 126 else 8)
            prefix += extra
            size = int.from_bytes(extra, 'big')
        if size > 65535:
            raise ValueError('Expected Sunskip-sized messages')
        rest = await reader.readexactly(size + (4 if prefix[1]&128 else 0))
        await channel.send(prefix + rest)


class Link:
    def __init__(self, target, plan, log, faults=None):
        self.faults = faults
        self.target, self.plan, self.log = target, plan, log
        self.flows = 0
        self.handlers = set()

    async def handle(self, reader, writer):
        task = asyncio.current_task()
        self.handlers.add(task)
        server = None
        flow = None
        try:
            async with asyncio.timeout(15):
                request = await reader.readuntil(b'\r\n\r\n')
                fields = request.split(b'\r\n')
                method, path, _ = fields[0].split(b' ')
                path = path.split(b'?',1)[0]
                if method != b'GET' or (path != b'/play' and path not in ASSETS):
                    writer.write(b'HTTP/1.1 404 Not Found\r\nConnection: close\r\nContent-Length: 0\r\n\r\n')
                    await writer.drain()
                    return
                upstream, server = await asyncio.open_connection(LOOPBACK, self.target)
                if path != b'/play':
                    lines = [s for s in fields if s and not s.lower().startswith(b'connection:')]
                    request = b'\r\n'.join(lines + [b'Connection: close', b'', b''])
                server.write(request)
                await server.drain()
                response = await upstream.readuntil(b'\r\n\r\n')
                writer.write(response)
                await writer.drain()
                if path != b'/play' or not response.startswith(b'HTTP/1.1 101 '):
                    if path != b'/play':
                        while chunk := await upstream.read(65536):
                            writer.write(chunk)
                            await writer.drain()
                    return
            self.flows += 1
            flow = self.flows
            self.log('open',flow=flow)
            await self.session(reader, writer, upstream, server, flow)
        except (ConnectionError, asyncio.IncompleteReadError, TimeoutError, ValueError, OSError) as exc:
            self.log('end',flow=flow,reason=type(exc).__name__)
        finally:
            self.handlers.discard(task)
            for w in (writer,server):
                if w is not None:
                    w.close()
            if flow is not None:
                self.log('close',flow=flow)

    async def session(self, reader, writer, upstream, server, flow):
        failed = asyncio.get_running_loop().create_future()
        opened = asyncio.get_running_loop().time()
        up = Direction(self.plan,flow,'up',self.log,server,failed,self.faults,opened)
        down = Direction(self.plan,flow,'down',self.log,writer,failed,self.faults,opened)
        tasks = []
        try:
            await up.open()
            await down.open()
            tasks = [asyncio.create_task(pump(reader, up)),asyncio.create_task(pump(upstream, down))]
            done,_ = await asyncio.wait([*tasks, failed], return_when=asyncio.FIRST_COMPLETED)
            if failed in done:
                raise failed.result()
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            up.close()
            down.close()

    async def stop(self):
        tasks = list(self.handlers)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)


async def main(args):
    vals = [v if v is not None else default for v,default in zip(
        [args.rtt,args.jitter,args.loss], PROFILES[args.profile])]
    plan = Plan(*vals,args.seed)
    if not all(math.isfinite(v) for v in vals) or not (
            0 <= plan.rtt <= 2000 and 0 <= plan.jitter <= plan.rtt/2 and 0 <= plan.loss <= 100):
        raise SystemExit('Use 0..2000 ms RTT, jitter up to half RTT, and 0..100 percent loss')
    if args.listen==args.target:
        raise SystemExit('Choose two different ports')
    if (args.burst_at < 1 or args.burst_count < 0 or
            not all(math.isfinite(v) and v >= 0 for v in (args.blackout_at,args.blackout_ms))):
        raise SystemExit('Burst IDs start at 1, counts and blackout times must be nonnegative')
    faults = None
    if args.burst_count or args.blackout_ms:
        faults = Faults(**{name: getattr(args, name) for name in vars(Faults())})
    log = Log(args.log)
    link = Link(args.target, plan, log, faults)
    halt = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT,signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(sig, halt.set)
    try:
        async with await asyncio.start_server(link.handle, LOOPBACK, args.listen) as server:
            port = server.sockets[0].getsockname()[1]
            log('start',profile=args.profile,**vars(plan),timeout_ms=plan.timeout,segment=SEGMENT,window=WINDOW,
                **(dict(faults=vars(faults)) if faults else {}))
            print(f'Duet link http://{LOOPBACK}:{port}/  RTT {plan.rtt} ms  jitter +/-{plan.jitter} ms  loss {plan.loss}%',flush=True)
            await halt.wait()
    finally:
        await link.stop()
        log('stop',flows=link.flows)
        log.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--target',type=int,default=8765,help='Local Duet server port')
    p.add_argument('--listen',type=int,default=8790,help='Local test port')
    p.add_argument('--profile',choices=list(PROFILES),default='home')
    p.add_argument('--seed',type=int,default=64)
    p.add_argument('--log',type=Path)
    p.add_argument('--rtt',type=float)
    p.add_argument('--jitter',type=float)
    p.add_argument('--loss',type=float)
    p.add_argument('--burst-at',type=int,default=1,help='First 1-based data segment ID per flow')
    p.add_argument('--burst-count',type=int,default=0,help='Drop first attempt of this many consecutive IDs')
    p.add_argument('--burst-direction',choices=['down','up','both'],default='down')
    p.add_argument('--blackout-at',type=float,default=0,help='Start in ms since each WS upgrade')
    p.add_argument('--blackout-ms',type=float,default=0,help='Discard all data and ACK arrivals for this duration')
    p.add_argument('--blackout-direction',choices=['down','up','both'],default='down')
    asyncio.run(main(p.parse_args()))
