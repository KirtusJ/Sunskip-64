"""Read-only audit of this release's Lattice citations and evidence bytes."""
from pathlib import Path
from graphlib import TopologicalSorter
from hashlib import sha256
import json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def require(ok,msg):
    if not ok: raise ValueError(msg)
def validate(work):
    require(work['format']=='lattice/v1','unsupported schema')
    require(not work['unsettled'],'unsettled records')
    index={}
    for v in work['revisions']:
        key=(v['id'],v['version'])
        require(key not in index,'duplicate record')
        index[key]=v
    heads={name:index[name,n] for name,n in work['heads'].items()}
    edges={}
    for name,record in heads.items():
        edges[name]=set()
        for dep in record['links']:
            target=dep['to']
            require(work['heads'][target]==dep['version'],name+' needs review of '+target)
            edges[name].add(target)
    order=list(TopologicalSorter(edges).static_order())
    covered={'release'}
    for name in reversed(order):
        if name in covered: covered.update(edges[name])
    require(covered==set(order),'unconnected findings')
    files=heads['release']['payload']['evidence']
    require({'Sunskip-64.iso.gz','review/game.sha256','review/Review.md','review/Blender.md',
             'os/evidence/SHA256SUMS','review/measure/costs.csv'}<=files.keys(),'missing evidence')
    for file,digest in files.items():
        path=(ROOT/file).resolve()
        require(ROOT in path.parents and sha256(path.read_bytes()).hexdigest()==digest,'changed evidence '+file)
    print('PASS',len(order),'connected Lattice records,',len(index),'revisions,',len(files),'evidence files')
if __name__=='__main__':
    validate(json.loads((HERE/'Sunskip.json').read_text()))
