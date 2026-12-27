"""Replay the increasing-rate branch through its two SRAM writes on both Solo ELFs."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import io
import sys
import zipfile

BOARD='RF2000-X44'
REF='20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d'
NEW='55ccf1f781bbee12c8e2aadf137c3ab4d0dccfbc3c78dc2baa3c32e8a7d6247b'
LOW='17f4ce55b23b6bca522cb0b3db57cd10ad76fdde6ba87fab08ae7fb1cc899f19'


def verify(root,start,stop,digest):
    from linked_motion import Image,CPU
    assert sha256((root/BOARD/'build/Repetier.ino.hex').read_bytes()).hexdigest()==digest
    with io.BytesIO() as data:
        with zipfile.ZipFile(data,'w') as archive:
            for fn in ('symbols.txt','disassembly.txt','build/Repetier.ino.hex'):
                archive.write(root/BOARD/fn,BOARD+'/'+fn)
        img=Image(data,BOARD)
    assert img.code[start][:3]==(2,'cp',('r16','r18'))
    assert img.code[stop-4][:3]==(4,'sts',('0x04C4','r18'))
    class Done(Exception):
        pass
    class Trial(CPU):
        def write(self,a,v):
            if a in (0x4c5,0x4c4):
                self.seen.append((a,v))
                super().write(a,v)
                if a==0x4c4:
                    assert self.pc==stop
                    raise Done
            else:
                super().write(a,v)
    cpu=Trial(img)
    def run(q,n,r,sample):
        cpu.cy=0
        cpu.sreg=128
        cpu.sp=0x21ff
        cpu.return_stack=[]
        cpu.seen=[]
        cpu.r[14]=q
        cpu.r[15]=n
        cpu.setpair(16,r)
        cpu.setpair(18,sample)
        try:
            cpu.run(start,100)
        except Done:
            pass
        else:
            raise AssertionError('missing rate store')
        assert [x for x,v in cpu.seen]==[0x4c5,0x4c4] and cpu.sreg&128
        return cpu.get(0x4c4,2),cpu.cy
    return run


def main(checkout,ref,trial):
    sys.path.insert(0,str(checkout/'tools/avr-motion-diagnostics'))
    a=verify(ref,0x2344a,0x233ae,REF)
    low=sha256((trial/BOARD/'build/Repetier.ino.hex').read_bytes()).hexdigest()==LOW
    b=verify(trial,0x1065c,0x105c0,LOW) if low else verify(trial,0x23540,0x234a4,NEW)
    costs=Counter()
    for r in (*range(1,129),255,256,1023,1600,5405,8191,16384,31242,31249):
        for delta in sorted({1,2,3,4,5,6,7,8,9,15,16,31250-r}):
            s=r+delta
            if s>31250:
                continue
            for q in (2,30,31,32,38,39):
                for n in (4,7,8):
                    before,ta=a(q,n,r,s)
                    after,tb=b(q,n,r,s)
                    rise=delta//8
                    if q>=32 and n==8:
                        rise=min(rise,max(1,3*r//16))
                    assert before==r+rise
                    changed=q==39 and delta<8 and (not low or r<64)
                    assert after==before+changed and after<=s
                    costs[changed,ta,tb]+=1
    assert sum(costs.values())==29322 and sum(n for (c,a,b),n in costs.items() if c)==(1323 if low else 2859)
    print('pairs',sum(costs.values()),'changed',sum(n for (c,a,b),n in costs.items() if c),sorted(costs.items()))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply clean-source-at-1b16d032, reference and trial folders')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
