"""Isolated experimental server for movement freshness. Direct button API only.
A four-byte observed tick tags each live command. Only pure movement is leased.
This fixture is for cooperative clients, and the echo is a hint, never a position or time authority."""
from pathlib import Path
import sys,json,struct
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'game'))
from aiohttp import web
import serve,rooms
LIMIT=24
class Leased(rooms.Player):
    deadline=None
    def receive(self,payload,active,tick):
        if len(payload)!=12:return
        seq,mask,seen=struct.unpack('<III',payload)
        if not active or seen>tick or seq<=self.sequence or mask&~rooms.VALID:return
        walk=bool(mask) and mask&~15==0
        stale=walk and tick-seen>=LIMIT
        log.write(json.dumps([tick,seq,mask,seen,stale])+'\n')
        if stale:return
        super().receive(payload[:8],active,tick)
        self.deadline=seen+LIMIT if walk else None
    def consume(self,now,tick):
        if self.deadline is not None and tick>self.deadline:
            self.clear()
            self.deadline=None
        return super().consume(now,tick)
if __name__=='__main__':
    rooms.Player=Leased
    with open(sys.argv[3],'x',buffering=1) as log:
        web.run_app(serve.create_app(record=Path(sys.argv[2])),host='127.0.0.1',port=int(sys.argv[1]),access_log=None)
