"""Send ordinary live buttons through a running local link to Sunskip Palace Duet."""
import argparse
import asyncio
import json
import struct

from websockets.asyncio.client import connect


async def play(sock):
    ticks=[]
    states={}
    while len(ticks)<120:
        data=await sock.recv()
        if isinstance(data,str):
            if json.loads(data).get('type')=='error':
                raise RuntimeError('Local room could not be joined')
            continue
        if data[:4]!=b'DUO1':
            raise ValueError('Expected a Duet recording')
        t=struct.unpack_from('<I',data,36)[0]
        if ticks and t<ticks[-1]:
            raise ValueError('Nonmonotonic tick')
        ticks.append(t)
        states[t]=data[:-8]
        await sock.send(struct.pack('<II',len(ticks),4))
    return states


async def test(port):
    endpoint='ws://127.0.0.1:'+str(port)+'/play'
    async with connect(endpoint,proxy=None,max_queue=128) as a, connect(endpoint,proxy=None,max_queue=128) as b:
        await a.send('{"type":"hello","version":2,"room":"create"}')
        code=json.loads(await a.recv())['room']
        await b.send(json.dumps(dict(type='hello',version=2,room=code)))
        left,right=await asyncio.gather(play(a),play(b))
        common=set(left)&set(right)
        if len(common)<2 or any(left[t]!=right[t] for t in common):
            raise ValueError('Shared state check failed')
        print(json.dumps(dict(messages=[120,120],unique_ticks=[len(left),len(right)],
                              equal_common_ticks=len(common))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('port',type=int)
    asyncio.run(asyncio.wait_for(test(parser.parse_args().port),30))
