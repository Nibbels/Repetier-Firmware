"""Check the shared scan catalogue in the four linked AVR images.

The independent panel test supplies the expected two-line texts. Require
the same physical strings and 16-bit pointers in ELF and recovery binary.
The separate host decoder test checks the wire code and line formatting.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import struct
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
elf_text = runpy.run_path(str(ROOT/'tools/task0034/startup-stack.py'))['elf_text']
GOLD = re.findall(r'check\(ScanAbort::(\w+),"([^"]+)"(?:,"([^"]+)")?\);',
                  (ROOT/'tests/task0034-error-consolidation.py').read_text())
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')


def check(flash, symbols):
    assert [r[0] for r in GOLD[:2]] == ['None','Canceled'] and len(GOLD)==22
    address,size = symbols['descriptions']
    assert size==80 and 0<address<=65536-size
    count=0
    for i,(name,first,second) in enumerate(GOLD[2:]):
        ports = struct.unpack_from('<HH',flash,address+i*4)
        for ptr,word,suffix in zip(ports,(first,second),('_text','_hint')):
            if not word:
                assert not ptr and suffix=='_hint'
                continue
            raw=word.encode('ascii')+b'\x00'
            assert (ptr,len(raw))==symbols[name+suffix]
            assert 0<ptr<=65536-len(raw) and flash[ptr:ptr+len(raw)]==raw
            count+=len(raw)
    assert count==404 and len(symbols)==31
    return dict(address=hex(address),pointerBytes=size,textBytes=count)


def audit(archive, expected):
    digest=sha256(archive.read_bytes()).hexdigest()
    assert digest==expected
    with ZipFile(archive) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        meta=json.loads(z.read('summary.json'))
        assert not meta['failures'] and set(meta['targets'])==set(BOARDS)
        for board in BOARDS:
            elf=z.read(board+'/build/Repetier.ino.elf')
            assert sha256(elf).hexdigest()==meta['targets'][board]['elf_sha256']
            flash=elf_text(elf)
            assert flash==z.read(board+'/recovery-text.bin')
            rows=re.findall(r'^([0-9a-f]+) ([0-9a-f]+) [tT] scanFaultText\(unsigned char\)::(\w+)$',
                            z.read(board+'/symbols.txt').decode(),re.M)
            symbols={key:(int(a,16),int(b,16)) for a,b,key in rows}
            assert len(symbols)==len(rows)
            out=check(flash,symbols)
            # Corrupt each pointer byte, including absent hints, and each
            # character and terminator individually in a disposable copy.
            altered=bytearray(flash)
            rejected=0
            for addr,n in symbols.values():
                for j in range(addr,addr+n):
                    altered[j]^=1
                    try: check(altered,symbols)
                    except AssertionError: rejected+=1
                    else: raise AssertionError(('undetected scan fault alteration',board,j))
                    altered[j]^=1
            assert rejected==484 and bytes(altered)==flash
            print(json.dumps(dict(**out,board=board,rejected=rejected,sha=meta['sha'],
                                  archive=digest,releaseProof=False)))


if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    audit(Path(sys.argv[1]),sys.argv[2])
