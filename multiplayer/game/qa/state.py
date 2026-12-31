"""Compare each server snapshot to the native records from native.py."""
from native import HERE,ROOT,SHA,SHOTS,STATE
from pathlib import Path
import argparse,json,statistics,struct,subprocess
HEAD=struct.Struct('<4sBBBBIIiiiHh')
UINT=struct.Struct('<I')
SIM=ROOT/'server/sim'

def frames(stream):
    i=0
    while i<len(stream):
        size=UINT.unpack_from(stream,i)[0]
        i+=4
        assert size and i+size<=len(stream)
        yield stream[i:i+size]
        i+=size

def word(frame,offset):
    n=0
    shift=0
    while True:
        b=frame[offset]
        offset+=1
        n|=(b&127)<<shift
        if b<128:return (n>>1)^-(n&1),offset
        shift+=7
        assert shift<70

def compare(i,frame,s):
    expected=(b'S3D1',s[9],s[8],s[160],s[14],s[161],i,s[0],s[1],s[2],s[30],s[83])
    actual=HEAD.unpack_from(frame)
    errors=[]
    if actual!=expected:errors.append(f'header {actual!r} != {expected!r}')
    offset=HEAD.size
    fields=[j for j in range(127) if j not in (16,37,42,51)]+list(range(128,128+s[127]))+[162]
    for j in fields:
        n,offset=word(frame,offset)
        if n!=s[j]:errors.append(f'field[{j}] {n} != {s[j]}')
    if frame[offset:]!=s[163][:min(32,s[162])*12]:errors.append('trail bytes or length')
    return errors

def run(scratch):
    oracle=json.loads((scratch/'oracle.json').read_text())
    out={'simulation':SHA(SIM.read_bytes()),'oracle':SHA((scratch/'oracle.json').read_bytes()),'traces':{}}
    for name in SHOTS:
        d=scratch/name
        records=(d/'states').read_bytes()
        masks=(d/'masks').read_bytes()
        assert SHA(records)==oracle['traces'][name]['native_records_sha256']
        assert SHA(masks)==oracle['traces'][name]['sequence_sha256']
        stream=subprocess.check_output([str(SIM)],input=masks)
        (d/'stream').write_bytes(stream)
        packets=list(frames(stream))
        assert len(packets)==len(masks)//4+1
        examples={};failures=0
        for i,(frame,state) in enumerate(zip(packets,STATE.iter_unpack(records),strict=True)):
            errors=compare(i,frame,state)
            if errors:
                failures+=1
                if len(examples)<5:examples[i]=errors[:5]
        # Test sensitivity against offline copies with changed tick or coordinates.
        for pos in (12,16,32):
            altered=bytearray(packets[1])
            altered[pos]^=1
            assert compare(1,altered,STATE.unpack_from(records,STATE.size))
        sizes=sorted(map(len,packets))
        out['traces'][name]={'records':len(packets),'stream':SHA(stream),'different':failures,
            'bytes_min_mean_p95_max':[sizes[0],round(statistics.mean(sizes),3),sizes[int(.95*len(sizes))],sizes[-1]],
            'first_differences':examples}
        print(name,len(packets),failures,next(iter(examples.items()),'OK'))
    (scratch/'state.json').write_text(json.dumps(out,indent=2)+'\n')
    assert not any(v['different'] for v in out['traces'].values())
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch',type=Path)
    run(parser.parse_args().scratch.resolve())
