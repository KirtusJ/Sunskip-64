"""Fail closed on coordinates that would be culled and malformed asset records."""
from pathlib import Path
from struct import pack_into, unpack_from
from tempfile import TemporaryDirectory
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from embed import checked,generate
with TemporaryDirectory() as tmp:
    path=Path(tmp)/'sun-1.hg'
    clean=(root/'art'/path.name).read_bytes()
    path.write_bytes(clean)
    if checked(path)!=clean: raise RuntimeError('bad readback')
    vertices=unpack_from('<I',clean)[0]
    for desc,offset,fmt,value,why in (
      ('sphere',8,'<I',1,'Bad vertex'),
      ('face index',12+vertices*9,'<H',vertices,'Bad index'),
      ('palette',19,'b',-127,'Bad vertex'),
      ('out of box but inside sphere',16,'<h',0,'outside ct_palace'),
      ('vertex count',0,'<I',0,'Bad header')):
        dirty=bytearray(clean)
        pack_into(fmt,dirty,offset,value)
        path.write_bytes(dirty)
        try: checked(path)
        except ValueError as ex:
            if why not in str(ex): raise
        else: raise RuntimeError('accepted '+desc)
        print('PASS rejected',desc)
    for tier in range(3):
        data=generate(root/'art',tier,tier)
        if data.count(b'fn concert')!=1 or data.count(b'if part ==')!=3:
            raise RuntimeError('incorrect single-tier build')
