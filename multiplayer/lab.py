"""Start one Palace Duet world and give each browser its own emulated connection."""
import argparse,os,sys,webbrowser,asyncio,signal
from contextlib import AsyncExitStack,asynccontextmanager
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'tests'),str(ROOT/'game'),str(ROOT/'net')]
from link import Link,Plan,Log,Faults,SEGMENT,WINDOW,LOOPBACK
from scenarios import SCENARIOS

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gold',choices=list(SCENARIOS),default='fixed')
    p.add_argument('--teal',choices=list(SCENARIOS),default='lossy')
    p.add_argument('--seed',type=int,default=610)
    p.add_argument('--record',type=Path,help='Create a new folder for room controls, hashes and transport logs')
    p.add_argument('--no-browser',action='store_true',help='Print both addresses without opening windows')
    o=p.parse_args()
    try:import aiohttp
    except ImportError:p.error('Install the package in game/requirements.txt in your Python environment.')
    if not os.access(ROOT/'game/server/duet',os.X_OK):
        p.error('Linux needs executable bits. Run chmod +x game/server/duet game/server/sim')
    asyncio.run(play(o))

@asynccontextmanager
async def connection(target,tag,seed,path):
    r,j,l,extra=SCENARIOS[tag]
    plan=Plan(r,j,l,seed)
    fields={k[2:].replace('-','_'):v for k,v in zip(extra[::2],extra[1::2])}
    faults=Faults(**fields) if fields else None
    log=Log(path)
    link=Link(target,plan,log,faults)
    server=await asyncio.start_server(link.handle,LOOPBACK,0)
    try:
        log('start',profile='clean',**vars(plan),timeout_ms=plan.timeout,segment=SEGMENT,window=WINDOW,
              **(dict(faults=vars(faults)) if faults else {}))
        yield f'http://{LOOPBACK}:{server.sockets[0].getsockname()[1]}/'
    finally:
        server.close()
        await link.stop()
        await server.wait_closed()
        log('stop',flows=link.flows)
        log.close()

async def play(o):
    from aiohttp import web
    from serve import create_app
    stop=asyncio.Event()
    for sig in (signal.SIGINT,signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(sig,stop.set)
    if o.record:o.record.mkdir(parents=True,exist_ok=False)
    async with AsyncExitStack() as stack:
        host=web.AppRunner(create_app(record=o.record/'rooms' if o.record else None),shutdown_timeout=2)
        await host.setup()
        stack.push_async_callback(host.cleanup)
        await web.TCPSite(host,LOOPBACK,0).start()
        target=host.addresses[0][1]
        urls=[]
        for i,(name,tag) in enumerate([('Gold',o.gold),('Teal',o.teal)]):
            path=o.record/(name+'.jsonl') if o.record else None
            url=await stack.enter_async_context(connection(target,tag,o.seed+i,path))
            urls.append(url)
            r,j,l,_=SCENARIOS[tag]
            print(f'{name}  {url}  {tag}  ·  {r} ms RTT  ±{j} ms one way  ·  {l}% random loss',flush=True)
        print('Create a room on Gold. Type the six-character code on Teal. Keep the two addresses separate.\nCtrl+C stops both links and the world.',flush=True)
        if not o.no_browser:
            for url in urls:await asyncio.to_thread(webbrowser.open_new,url)
        await stop.wait()
if __name__=='__main__':main()
