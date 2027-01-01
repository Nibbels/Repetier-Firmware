"""X44 #3006 and #1442. Compare loaded bytes, and check timer and hold writes."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile
from parallel.d import floor15, solo6_fg, wrap_early as e

w=e.w


def image(z,tables):
    raw=z.read(w.ROOT+'Repetier.ino.elf')
    size=247704
    assert unpack_from('<8I',raw,52)==(1,148,0,0,size,size,5,2)
    assert unpack_from('<8I',raw,84)==(1,148+size,0x800200,size,688,688,6,1)
    data=bytearray(raw[148:148+size+688])
    assert len(data)==248392
    targets={}
    for p in w.STUBS:
        op,low=unpack_from('<HH',data,p)
        assert op in (0x940c,0x940d)
        targets[p]=2*(low+((op&1)<<16))
        assert 0x5094<=targets[p]<size
    points=[]
    for lo,hi in tables+[[0x5092,0x5094]]:
        for p in range(lo,hi,2):
            addr=2*unpack_from('<H',data,p)[0]
            dest=targets.get(addr,addr)
            assert 0x5094<=dest<size
            points.append((p,int(addr in targets),dest))
            data[p:p+2]=bytes(2)
    assert {t for _,_,t in points if t>=0x20000}<=set(targets.values())
    assert len(set(targets.values()))==len(targets)
    assert set(targets.values())=={t for _,_,t in points}
    data[w.STUBS.start:w.STUBS.stop]=bytes(w.STUBS.stop-w.STUBS.start)
    return data,points


def writes(code,tables):
    """Walk raw text, excluding only the verified switch tables."""
    flat={}
    skip=dict(tables)
    pc=0x5094
    while pc<len(code):
        pc=skip.get(pc,pc)
        word=unpack_from('<H',code,pc)[0]
        if word&0xfe0f==0x9200:
            flat[pc]=unpack_from('<H',code,pc+2)[0]
        elif word&0xf800==0xb800:
            flat[pc]=32+((word>>5)&48)+(word&15)
        elif word&0xff00 in (0x9800,0x9a00):
            flat[pc]=32+((word>>3)&31)
        pc+=4 if word&0xfe0f in (0x9000,0x9200) or word&0xfe0e in (0x940c,0x940e) else 2
    assert pc==len(code)
    return flat


def verify(pc,a,b,tables):
    direct=writes(b.code,tables)
    job=a.ram.translate(0xaa2,b.ram)
    ready=a.ram.translate(0x88f,b.ram)
    t0={p for p,reg in direct.items() if reg in w.words.REGISTERS}
    def mapped(n):
        return pc(n if n<0x2d1f8 else n-0x66)
    assert len(t0)==25
    for start,block in w.words.BLOCKS.items():
        dest=mapped(start)
        raw=bytes.fromhex(block.replace('8f08',ready.to_bytes(2,'little').hex()))
        assert b.code[dest:dest+len(raw)]==raw,hex(dest)
        t0.difference_update(range(dest,dest+len(raw)))
    assert not t0
    assert {p for p,reg in direct.items() if reg in (128,129,130,132,133,136,137)}==set(map(mapped,(
        0xe65a,0xe65e,0xe78e,0xe792,0xe850,0xe854,0xe90e,0xe912,0x359f6,0x359fa,0x359fe,
        0x35a02,0x35a06,0x35a10,0x35a16,0x36154,0x36158,0x36162,0x3616a,0x3616e)))
    assert {p for p,reg in direct.items() if reg==0x6f}==set(map(mapped,(
        0xe618,0xe786,0x359f2,0x3615c,0x36178,0x36e7e)))
    assert {p for p,reg in direct.items() if reg==job}==set(map(mapped,(
        0x7132,0x116a0,0x246e6,0x246f2,0x27754,0x27782,0x27830,0x3264e,0x32872,0x3307e)))
    for start,text in {
        0x360ee:'109280001092820010926f0089e080938100',
        0x2ed78:'2091a20a211148c0',0xe632:'8091a20a882309f461c08091a20a893009f457c0',
        0x33016:'88e08093a20a',0x1169e:'87e08093a20a',0x3280a:'89e08093a20a',
        0xe608:'8091a20a8150863030f480916f008d7f80936f0024c0',
        0xe656:'88eb9be09093890080938800'}.items():
        raw=bytes.fromhex(text.replace('a20a',job.to_bytes(2,'little').hex()))
        assert b.code[pc(start):pc(start)+len(raw)]==raw,hex(start)
    wait=a.ram.translate(0xa3e,b.ram)
    assert sum(1 for reg in direct.values() if wait<=reg<wait+4)==28
    return wait


def run(source,ref,arduino,native,report):
    data=solo6_fg.inputs(ref,arduino,native,report)
    with ZipFile(ref) as old,ZipFile(arduino) as z,ZipFile(native) as n:
        pc,a,b=solo6_fg.identify(old,z)
        ci=json.loads(z.read('a73-linked.json'))
        tables=ci['boards'][w.BOARD]['verifiedSwitchTableRanges']
        assert len(tables)==13 and sum(hi-lo for lo,hi in tables)==538
        assert ci['merge']==data['sha'] and not ci['archiveFailures']
        left,points=image(z,tables)
        assert (left,points)==image(n,tables)
        for name in ('PrintJob.h','RF.cpp','HAL.cpp','Printer.cpp','ExtrusionOutput.h','PhysicalEClock.h'):
            path=w.ROOT+'sketch/'+name
            assert old.read(path).split(b'\n',1)[1]==z.read(path).split(b'\n',1)[1]
        for name in ('Motion.cpp','HAL.cpp','PhysicalEClock.h','ExtrusionOutput.h'):
            assert (source/'Repetier'/name).read_bytes()==z.read(w.ROOT+'sketch/'+name).split(b'\n',1)[1]
        wait=verify(pc,a,b,tables)
        for archive in (z,n):
            code=archive.read(w.ROOT+'Repetier.ino.elf')[148:]
            listing=archive.read(w.BOARD+'/disassembly.txt').decode()
            floor15.check_stores(code,listing,loc=pc,wait=wait)
        return dict(sha=data['sha'],conditional=True,releaseProof=False,wait=hex(wait),
                    normalized=sha256(left).hexdigest(),pointers=len(points),stubs=len(w.STUBS))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('SOURCE 3002.zip 3006.zip 1442.zip x_pair.json')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
