"""Compile the control viewer's indexed timeline from the two companion traces."""
from pathlib import Path
import json, sys
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
frames=[]
previous=-1
for file in ('flight.tsv','slide.tsv'):
    rows=(base/file).read_text().splitlines()
    assert rows.pop(0)=='frame buttonmask stage x y z yaw pitch vx vy vz floor label'
    for i,row in enumerate(rows):
        t,k,stage,x,y,z,yaw,pitch,vx,vy,vz,floor,label=row.split()
        index=['ORBIT','AERIE','RIME','VAULT','ECLIPSE','SOLSTICE'].index(label)
        assert int(t)==i and previous<=index<=previous+1
        previous=index
        frames.append([int(k),int(yaw),int(pitch),int(floor),int(vy),index])
assert previous==5
print("const T="+json.dumps(frames,separators=(',',':'))+";")
