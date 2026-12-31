"""Room transport. One native authority per room and two independent input streams."""
import asyncio
from collections import deque
from contextlib import suppress
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import secrets
import struct
import time
from aiohttp import WSMsgType, web

DUET=Path(__file__).resolve().parent/'server'/('duet.exe' if os.name=='nt' else 'duet')
ALPHABET='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
PERIOD=1/60
HOLD=30
VALID=511999
HORIZON=8
WORD=struct.Struct('<I')
PAIR=struct.Struct('<II')
HEADER=struct.Struct('<4sIIIII')
HUB=web.AppKey('duo-hub',object)
clock=time.monotonic

class Player:
    """Only the server chooses the seat and consumes masks, at most once per tick."""
    def __init__(self,ws,timed=False):
        self.timed=timed
        self.ws=ws
        self.ack=self.sequence=0
        self.changes=deque()
        self.clear()
        self.outgoing=deque()
        self.latest=None
        self.output=asyncio.Event()
        self.leaving=False

    def clear(self):
        if self.timed:self.sequence=self.ack
        self.held=0
        self.changes.clear()
        self.last=clock()

    def receive(self,payload,active,tick):
        if len(payload)!=PAIR.size:return
        seq,mask=PAIR.unpack(payload)
        if seq<=self.sequence or mask&~VALID:return
        if self.timed:
            # For a controller with known future inputs, the sequence can name
            # an upcoming server tick. Never step, delay or rewind the world.
            if not active or not tick<seq<=tick+HORIZON:return
            self.sequence=seq
            self.last=clock()
            self.changes.append((seq,mask))
            return
        self.sequence=seq
        if not active:return
        self.last=clock()
        if self.changes and self.changes[-1][1]==mask:
            self.changes[-1]=(seq,mask)
        else:
            if len(self.changes)>=12:self.clear()
            self.changes.append((seq,mask))

    def consume(self,now,tick):
        if now-self.last>.75:self.clear()
        if self.timed:
            while self.changes and self.changes[0][0]<tick:self.changes.popleft()
            if not self.changes or self.changes[0][0]>tick:return self.held
        if self.changes:self.ack,self.held=self.changes.popleft()
        return self.held

    def notify(self,msg):
        self.outgoing.append(msg)
        self.output.set()

    def show(self,frame):
        self.latest=frame
        self.output.set()

    async def write(self):
        while True:
            await self.output.wait()
            self.output.clear()
            while self.outgoing:
                await self.ws.send_json(self.outgoing.popleft())
            frame,self.latest=self.latest,None
            if frame is not None:await self.ws.send_bytes(frame)

    async def listen(self,room):
        async for msg in self.ws:
            if msg.type==WSMsgType.BINARY:
                self.receive(msg.data,room.active(),room.tick)
            elif msg.type==WSMsgType.TEXT:
                try:r=json.loads(msg.data)
                except ValueError:continue
                if r=={'type':'leave'}:
                    self.leaving=True
                    return
            elif msg.type==WSMsgType.ERROR:return

    async def serve(self,room):
        tasks=[asyncio.create_task(coro) for coro in (self.listen(room),self.write())]
        try:
            done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            for task in done:task.result()
        finally:
            for task in tasks:task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)

class Room:
    def __init__(self,hub,code):
        self.hub=hub
        self.code=code
        self.players=[None,None]
        self.keys=[None,None]
        self.until=[0.,0.]
        self.process=self.worker=self.last=self.record=None
        self.changed=asyncio.Event()
        self.tick=0
        self.closed=False

    def active(self):
        return bool(all(self.players) and not self.closed)

    async def start(self):
        self.process=await asyncio.create_subprocess_exec(str(DUET),
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        if self.hub.record:
            # Explicit test recording only. Never store keys or addresses.
            self.record=(self.hub.record/(secrets.token_hex(8)+'.jsonl')).open('x',buffering=1)
        await self.step(None)

    async def step(self,values):
        async with asyncio.timeout(4):
            if values is not None:
                self.process.stdin.write(PAIR.pack(*values))
                self.tick+=1
                await self.process.stdin.drain()
            read=self.process.stdout.readexactly
            n=WORD.unpack(await read(4))[0]
            if not HEADER.size+64<=n<=4096:raise RuntimeError('invalid native frame size')
            frame=await read(n)
        magic,a,b,bits,left,right=HEADER.unpack_from(frame)
        if magic!=b'DUO1' or HEADER.size+a+b!=n or min(a,b)<32:
            raise RuntimeError('invalid pair')
        for offset in [HEADER.size,HEADER.size+a]:
            if frame[offset:offset+4]!=b'S3D1' or WORD.unpack_from(frame,offset+12)[0]!=self.tick:
                raise RuntimeError('inconsistent world tick')
        self.last=frame
        if self.record:
            self.record.write(json.dumps([self.tick,values,sha256(frame).hexdigest()],separators=(',',':'))+'\n')

    def publish(self):
        packet=self.last+PAIR.pack(*(p.ack if p else 0 for p in self.players))
        for p in self.players:
            if p:p.show(packet)

    def announce(self):
        connected=list(map(bool,self.players))
        reserved=[bool(k and not p) for k,p in zip(self.keys,self.players)]
        for p in self.players:
            if p:p.notify(dict(type='seats',connected=connected,reserved=reserved,grace=HOLD))
        self.publish()
        self.changed.set()

    def expire(self):
        now=clock()
        changed=False
        for i,p in enumerate(self.players):
            if not p and self.keys[i] and self.until[i]<=now:
                self.keys[i]=None
                changed=True
        if changed:self.announce()

    def attach(self,p,key):
        self.expire()
        # A join can race the expiry timer or the last explicit departure.
        # Only a newly created room may start with no outstanding seat.
        if self.worker and not any(self.keys):return 'missing'
        restore=bool(key and key in self.keys)
        if restore:
            i=self.keys.index(key)
            if self.players[i]:return 'occupied'
        else:
            if None not in self.keys:return 'full'
            i=self.keys.index(None)
            self.keys[i]=secrets.token_urlsafe(24)
        self.players[i]=p
        p.notify(dict(type='ready',version=2,room=self.code,seat=i,
                      resume=self.keys[i],restored=restore,hz=60,horizon=HORIZON if p.timed else 0))
        self.announce()
        return None

    def detach(self,p):
        if p not in self.players:return
        i=self.players.index(p)
        self.players[i]=None
        self.until[i]=clock()+HOLD
        if p.leaving:self.keys[i]=None
        for other in self.players:
            if other:other.clear()
        self.announce()

    async def run(self):
        deadline=clock()
        try:
            while not self.closed:
                self.expire()
                if not any(self.keys):break
                if not self.active():
                    self.changed.clear()
                    timers=[self.until[i] for i in range(2) if self.keys[i] and not self.players[i]]
                    seconds=max(.001,min(timers)-clock()) if timers else None
                    with suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(self.changed.wait(),seconds)
                    deadline=clock()
                    continue
                deadline+=PERIOD
                await asyncio.sleep(max(0,deadline-clock()))
                if not self.active():continue
                now=clock()
                if now-deadline>4*PERIOD:deadline=now
                masks=[p.consume(now,self.tick+1) for p in self.players]
                await self.step(masks)
                self.publish()
        except Exception:
            logging.exception('Closing interrupted duet')
        finally:
            await self.close()

    async def close(self):
        if self.closed:return
        self.closed=True
        self.hub.rooms.pop(self.code,None)
        if self.record:self.record.close()
        if self.process:
            self.process.stdin.close()
            try:await asyncio.wait_for(self.process.wait(),1)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()
        await asyncio.gather(*(p.ws.close() for p in self.players if p),return_exceptions=True)

class Hub:
    def __init__(self,limit,record=None):
        self.rooms={}
        self.limit=limit
        self.record=Path(record) if record else None
        if self.record:self.record.mkdir(parents=True,exist_ok=True)

    async def join(self,ws,hello):
        name=hello.get('room')
        key=hello.get('resume','')
        async def reject(reason):
            await ws.send_json(dict(type='error',reason=reason))
        if not isinstance(name,str) or not isinstance(key,str):return await reject('missing')
        if name=='create':
            if len(self.rooms)>=self.limit:return await reject('busy')
            if not DUET.exists():return await reject('unavailable')
            while True:
                code=''.join(secrets.choice(ALPHABET) for _ in range(6))
                if code not in self.rooms:break
            game=Room(self,code)
            self.rooms[code]=game
            try:await game.start()
            except BaseException:
                await game.close()
                raise
            key=''
        else:
            game=self.rooms.get(name.upper())
            if not game or game.closed or game.last is None:return await reject('missing')
        p=Player(ws,hello.get("controls")=="timed")
        error=game.attach(p,key)
        if error:return await reject(error)
        if not game.worker:game.worker=asyncio.create_task(game.run())
        try:await p.serve(game)
        finally:game.detach(p)

    async def shutdown(self,app):
        rooms=list(self.rooms.values())
        for game in rooms:
            if game.worker:game.worker.cancel()
        await asyncio.gather(*(game.worker for game in rooms if game.worker),return_exceptions=True)
        await asyncio.gather(*(g.close() for g in rooms))

def install(app,limit,record):
    hub=Hub(limit,record)
    app[HUB]=hub
    app.on_shutdown.append(hub.shutdown)
