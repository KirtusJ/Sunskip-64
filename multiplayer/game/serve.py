#!/usr/bin/env python3
"""Sunskip · fixed-clock authoritative sessions with self-contained view snapshots."""
import argparse
import asyncio
from collections import deque
from contextlib import suppress
from pathlib import Path
import json
import os
import secrets
import struct
import sys
import time
from aiohttp import web, WSMsgType
import rooms

BASE = Path(__file__).resolve().parent
CLIENT = BASE / 'client'
SIM = BASE / 'server' / ('sim.exe' if os.name=='nt' else 'sim')
FILES = ('index.html','style.css','player.js','view.js','gl.js','view.wasm','heliograph.pack','palace.png')
TICK = 1.0/60
GRACE = 120
MASK = 511999  # original control bits, excluding host save/load flags
U32 = struct.Struct('<I')
INPUT = struct.Struct('<II')
clock = time.monotonic

def demonstration():
    # Read the same held-key schedule as the Palace test. No poses, scores
    # or outcomes are read. Step it through the live game one input at a time.
    rows=(BASE/'upstream/tests/route.tsv').read_text().splitlines()[1:]
    controls=[tuple(map(int,row.split()[:2])) for row in rows]
    assert controls[0][0]==1 and controls[-1]==(4205,-1)
    result=[]
    for (first,mask),(end,_) in zip(controls,controls[1:]):
        assert 0<=mask<=MASK and not mask&~MASK and first<end
        result.extend([mask]*(end-first))
    return tuple(result)

DEMO=demonstration()

class Session:
    def __init__(self):
        self.resume = secrets.token_urlsafe(24)
        self.process = None
        self.save = None
        self.last = None
        self.attached = True
        self.expiry = None
        self.demo = None

    async def exchange(self, command=None, body=b''):
        if command is not None:
            self.process.stdin.write(U32.pack(command)+body)
            await self.process.stdin.drain()
        reader=self.process.stdout
        length=U32.unpack(await reader.readexactly(4))[0]
        if length>8192:
            raise RuntimeError('Invalid game response')
        return await reader.readexactly(length)

    async def start(self):
        await self.close()
        self.process=await asyncio.create_subprocess_exec(
            str(SIM),stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        self.last=await self.exchange()

    async def close(self):
        if self.process:
            p=self.process
            self.process=None
            if p.returncode is None:
                p.stdin.close()
                try:
                    await asyncio.wait_for(p.wait(),1)
                except asyncio.TimeoutError:
                    p.kill()
                    await p.wait()

    async def expire(self,sessions):
        await asyncio.sleep(GRACE)
        if not self.attached:
            sessions.pop(self.resume,None)
            await self.close()

class Driver:
    """Only this object's tick task talks to the simulation. Inputs never advance time."""
    def __init__(self,session,ws):
        self.session=session
        self.ws=ws
        self.events=deque()
        self.received=0
        self.ack=0
        self.held=0
        self.last_input=clock()
        self.latest=None
        self.output=asyncio.Event()
        self.replies=deque()
        self.late=0
        self.ending=False

    def enqueue(self,msg):
        if msg.type==WSMsgType.BINARY and len(msg.data)==8:
            seq,mask=INPUT.unpack(msg.data)
            if seq<=self.received or mask & ~MASK:
                return
            self.received=seq
            self.last_input=clock()
            # Repeated heartbeats replace one another. A press followed by
            # a release always consumes separate ticks, even in one TCP read.
            if self.events and self.events[-1][0]==mask:
                self.events[-1]=(mask,seq)
                return
            event=(mask,seq)
        elif msg.type==WSMsgType.TEXT:
            try:
                record=json.loads(msg.data)
            except ValueError:
                return
            if not isinstance(record,dict) or record.get('type') not in ('save','load','restart','demo'):
                return
            event=(record['type'],0)
        else:
            return
        if len(self.events)>=12:
            self.events.clear()
            self.held=0
        self.last_input=clock()
        self.events.append(event)

    def publish(self):
        # A blocked TCP writer can hold one older snapshot; replace every
        # unsent snapshot with the newest independently decodable state.
        self.latest=self.session.last+U32.pack(self.ack)
        self.output.set()

    async def write(self):
        while True:
            await self.output.wait()
            self.output.clear()
            while self.replies:
                await self.ws.send_json(self.replies.popleft())
            msg,self.latest=self.latest,None
            if msg is not None:
                await self.ws.send_bytes(msg)

    async def action(self,name):
        game=self.session
        ok=False
        if name=='demo' and game.demo is None and game.last[4]==0:
            game.demo=0
            self.events.clear()
            await game.start()
            ok=True
        elif name=='save' and game.demo is None:
            raw=await game.exchange(0x80000000)
            if len(raw)==32:
                game.save=raw
                ok=True
        elif name=='load' and game.demo is None and game.save is not None:
            ok=await game.exchange(0x40000000,game.save)==b'\x01'
        elif name=='restart':
            game.demo=None
            self.held=0
            self.events.clear()
            await game.start()
            ok=True
        self.replies.append(dict(type=name,ok=ok,demo=game.demo is not None,hasSave=game.save is not None))

    async def run(self):
        deadline=clock()
        self.publish()
        while True:
            deadline+=TICK
            await asyncio.sleep(max(0,deadline-clock()))
            if self.ending:return
            now=clock()
            if now-deadline>TICK*4:
                # Never let a long host stall turn into unbounded catch-up.
                self.late+=1
                deadline=now
            if now-self.last_input>0.75:
                self.held=0
            if self.events:
                event,seq=self.events.popleft()
                if isinstance(event,int):
                    self.held=event
                    self.ack=seq
                else:
                    await self.action(event)
            game=self.session
            mask=self.held
            if game.demo is not None:
                mask=0
                if game.demo<len(DEMO):
                    mask=DEMO[game.demo]
                    game.demo+=1
            game.last=await game.exchange(mask)
            self.publish()

    async def receive(self):
        async for msg in self.ws:
            if msg.type in (WSMsgType.CLOSE,WSMsgType.ERROR):
                break
            self.enqueue(msg)

    async def connect(self):
        tasks=[asyncio.create_task(fn()) for fn in (self.run,self.write,self.receive)]
        try:
            done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            # Finish any in-flight framed IPC exchange before detaching the
            # process. It must remain aligned if this session resumes.
            self.ending=True
            for task in tasks[1:]:
                if not task.done():task.cancel()
            await asyncio.gather(*tasks[1:],return_exceptions=True)
            # A pipe reply still in flight belongs to this tick. Finish it
            # before reattaching; a partial message would corrupt the next tick.
            await tasks[0]

SESSIONS=web.AppKey('sessions',dict)
LIMIT=web.AppKey('limit',int)

ORIGINS=web.AppKey('origins',tuple)

async def play(request):
    origin=request.headers.get('Origin')
    if origin and origin!=f'{request.scheme}://{request.host}' and origin not in request.app[ORIGINS]:
        raise web.HTTPForbidden(text='Set --origin to the exact static client origin.')

    ws=web.WebSocketResponse(heartbeat=12,compress=False,max_msg_size=512)
    await ws.prepare(request)
    game=None
    sessions=request.app[SESSIONS]
    try:
        msg=await asyncio.wait_for(ws.receive(),5)
        if msg.type!=WSMsgType.TEXT:return ws
        try:hello=json.loads(msg.data)
        except ValueError:return ws
        if not isinstance(hello,dict) or hello.get('type')!='hello':return ws
        if hello.get('version')==2:
            await request.app[rooms.HUB].join(ws,hello)
            return ws
        if hello.get('version')!=1:return ws
        key=hello.get('resume')
        found=sessions.get(key) if isinstance(key,str) else None
        restored=bool(found and not found.attached)
        if restored:
            game=found
            game.attached=True
            game.expiry.cancel()
            game.expiry=None
        else:
            if len(sessions)>=request.app[LIMIT]:
                await ws.send_json({'type':'busy'})
                return ws
            game=Session()
            sessions[game.resume]=game
            await game.start()
        await ws.send_json(dict(type='ready',resume=game.resume,restored=restored,
                                hasSave=game.save is not None,hz=60,demo=game.demo is not None))
        await Driver(game,ws).connect()
    except (asyncio.TimeoutError,ConnectionError):
        pass
    except Exception:
        if game:
            sessions.pop(game.resume,None)
            await game.close()
            game=None
        raise
    finally:
        if game and game.resume in sessions:
            game.attached=False
            game.expiry=asyncio.create_task(game.expire(sessions))
        await ws.close()
    return ws

async def serve_asset(request):
    path=request.match_info.get('name','index.html')
    if path not in FILES:raise web.HTTPNotFound()
    return web.FileResponse(CLIENT/path,headers={'Cache-Control':'no-cache'})

async def stop(app):
    sessions=list(app[SESSIONS].values())
    app[SESSIONS].clear()
    for s in sessions:
        if s.expiry:s.expiry.cancel()
    await asyncio.gather(*(s.close() for s in sessions))

def create_app(limit=16,origins=(),static=True,record=None):
    app=web.Application()
    rooms.install(app,limit,record)
    app[ORIGINS]=tuple(origins)
    app[SESSIONS]={}
    app[LIMIT]=limit
    app.router.add_get('/play',play)
    if static:
        app.router.add_get('/',serve_asset)
        app.router.add_get('/{name}',serve_asset)
    app.on_cleanup.append(stop)
    return app

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--limit',type=int,default=16)
    parser.add_argument('--origin',action='append',default=[],help='Allow a separate static client origin, e.g. http://localhost:8080')
    parser.add_argument('--game-only',action='store_true',help='Expose only /play, without serving any client assets')
    parser.add_argument('--record',metavar='DIR',help='Opt in to per-room test logs of controls and native response digests')
    args=parser.parse_args()
    if args.limit<1:parser.error('--limit must be positive')
    if not SIM.exists():sys.exit('Missing native simulation. See README.md to build the server.')
    web.run_app(create_app(args.limit,args.origin,not args.game_only,args.record),host=args.host,port=args.port,access_log=None)
