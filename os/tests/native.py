"""Inspect the actual release image and the four-byte E9 entry displacement.

This complements the source-to-catalogue comparisons. Instruction decoding
does not prove the game is correct. The QEMU checks exercise the executable.
"""
import hashlib
import gzip
from pathlib import Path
from struct import unpack_from
import sys

import re
import subprocess
from tempfile import TemporaryDirectory


def decode_gnu(code, entry):
    """Read every instruction in order and compare all printed bytes."""
    with TemporaryDirectory() as tmp:
        raw = Path(tmp)/'game.eh'
        raw.write_bytes(code)
        listing = subprocess.check_output(['objdump', '-D', '-z', '-b', 'binary',
                                            '-m', 'i386:x86-64', '--insn-width=16', raw], text=True)
    cursor = count = 0
    seen = False
    for line in listing.splitlines():
        if not re.match(r'^\s*[0-9a-f]+:', line):
            continue
        pos, encoded, operation = line.split('\t', 2)
        require(int(pos.strip()[:-1], 16) == cursor, 'noncontiguous listing')
        require('(bad)' not in operation and '.byte' not in operation, 'invalid x86-64 instruction')
        piece = bytes.fromhex(encoded)
        require(piece and code[cursor:cursor+len(piece)] == piece, 'bytes differ')
        seen |= cursor == entry
        count += 1
        cursor += len(piece)
    require(cursor == len(code) and seen, 'native entry or incomplete listing')
    print('PASS Sunskip EH02,', len(code), 'bytes,', count, 'instructions using GNU objdump in x86-64 mode')
    print('EH02 SHA256', hashlib.sha256(code).hexdigest())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inspect(path):
    with (gzip.open if Path(path).suffix=='.gz' else open)(path,'rb') as stream:
        raw = stream.read(128*1024*1024)
    print('Image SHA256', hashlib.sha256(raw).hexdigest())
    name = raw.index(b'\rBOOTX64.EFI;1', 16*2048, 512*2048)
    at = unpack_from('<I', raw, name-30)[0]*2048
    length = unpack_from('<I', raw, name-22)[0]
    e = memoryview(raw)[at:at+length]
    require(e[:2] == b'MZ' and len(e) == length, 'EFI image')
    pe = unpack_from('<I', e, 60)[0]
    signature, machine, sections = unpack_from('<4sHH', e, pe)
    opt = pe + 24
    require(signature == b'PE\0\0' and machine == 0x8664, 'expected x86-64')
    require(unpack_from('<H', e, opt)[0] == 0x20B, 'expected PE32+')
    require(unpack_from('<H', e, opt+68)[0] == 10, 'expected EFI application')
    print('PASS BOOTX64.EFI, PE32+, machine 0x8664, EFI application')
    directory = opt + unpack_from('<H', e, pe+20)[0]
    entries = {}
    for i in range(sections):
        label, _, _, size, pos = unpack_from('<8sIIII', e, directory+i*40)
        entries[label.rstrip(b'\0')] = e[pos:pos+size]
    blob = entries[b'.rdata']
    sig, count, total = unpack_from('<8sQQ', blob)
    require(sig == b'TAIRBOS1' and 1 <= count <= 400 and 25664 <= total <= len(blob), 'catalogue')
    games = []
    for i in range(count):
        label, data, length, code, size = unpack_from('<32sQQQQ', blob, 64+i*64)
        if label.rstrip(b'\0') == b'sunskip':
            require(code >= 25664 and size > 5 and code+size <= total, 'Sunskip code extent')
            games.append(bytes(blob[code:code+size]))
    require(len(games) == 1, 'one Sunskip entry')
    code = games[0]
    entry = 5 + unpack_from('<i', code, 1)[0]
    require(code[0] == 0xE9 and 0 < entry < len(code), 'EH02 entry branch')
    try:
        from iced_x86 import Decoder, Register
    except ModuleNotFoundError:
        return decode_gnu(code, entry)
    decoder = Decoder(64, code)
    seen = False
    count = 0
    wide = 0
    for instruction in decoder:
        require(not instruction.is_invalid, 'invalid x86-64 instruction')
        count += 1
        seen |= instruction.ip == entry
        if Register.RAX <= instruction.op0_register <= Register.R15:
            wide += 1
    require(seen and wide > 0 and decoder.position == len(code), 'native entry or operands')
    print('PASS Sunskip EH02,', len(code), 'bytes,', count,
          'decoded instructions,', wide, 'with a 64-bit first register operand')
    print('EH02 SHA256', hashlib.sha256(code).hexdigest())


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: native.py Sunskip-64.iso.gz')
    inspect(sys.argv[1])
