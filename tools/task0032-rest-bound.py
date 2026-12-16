"""Cross-check binary32 boundary arithmetic on each actual linked AVR image.

Pass evidence/ archive.zip BOARD. Independent integer multiplication oracle
includes nearest-even ties, gradual underflow and finite operand overflow.
Profile search expected result uses integer bisection and exact binary32
operations. No production code, register, ISR or timing assertion changes.
"""
from pathlib import Path
import math
import os
import struct
import sys
import hashlib
from random import Random

import g1_stream_linked as stream

def raw(x):
    return int.from_bytes(struct.pack('<f',x),'little')

def mul(a,b):
    # Nonnegative finite floating-point values only.
    def mant(x):
        assert 0<=x<0x7f800000
        return (x & 0x7fffff) + ((1<<23) if x>=0x800000 else 0)
    v=mant(a)*mant(b)
    if not v:
        return 0
    e=max(1,a>>23)+max(1,b>>23)-300
    # Value v*2**e. Keep 24 leading bits or place in the subnormal grid.
    shift=max(v.bit_length()-24,-149-e)
    if shift>0:
        q,r=divmod(v,1<<shift)
        v=q+int(r*2>(1<<shift) or (r*2==(1<<shift) and q&1))
    else:
        v <<= -shift
    exponent=e+shift+150
    assert exponent>=1
    return min(0x7f800000,((exponent-1)<<23)+v)

def check(mod,img):
    def execute(entry,a,b,m=None,accel=None,n=None):
        c=mod.CPU(img)
        c.r[22:26]=a.to_bytes(4,'little')
        c.r[18:22]=b.to_bytes(4,'little')
        if m is not None:
            c.setpair(16,m)
        if accel is not None:
            c.r[12:16]=accel.to_bytes(4,'little')
            c.r[8:12]=n.to_bytes(4,'little')
            # Third 32-bit block consumed r8:r11. Final pointer on stack.
            c.push(0x1b); c.push(0x20)
            c.put(0x1b20,0xa55a,2)
        sp=c.sp
        c.run(entry)
        assert not c.return_stack and c.sp==sp and not c.r[1]
        return int.from_bytes(c.r[22:26],'little'),c.get(0x1b20,2),c.cy

    tiny=[0,1,2,3,7,0x100,0x200000,0x3fffff,0x400000,0x400001,
          0x7ffffd,0x7ffffe,0x7fffff,0x800000,0x800001,0x800002]
    scales=[0,1,0x7fffff,0x800000,0x3effffff,0x3f000000,0x3f000001,
            0x3f7fffff,0x3f800000,0x3f800001,0x40000000,0x7e800000,
            0x7effffff,0x7f000000,0x7f7ffffe,0x7f7fffff]
    tiny=sorted(set(tiny+[2**k+d for k in range(23) for d in (-1,0,1)]))
    rng=Random(32)
    pairs={(a,b) for a in tiny for b in scales}
    for _ in range(500):
        pairs.add((rng.randrange(1,0x800000),rng.randrange(0x7f800000)))
        pairs.add((rng.randrange(0x7f800000),rng.randrange(0x7f800000)))
    pairs|={(b,a) for a,b in pairs}
    mp=img.symbols['__mulsf3']
    for a,b in sorted(pairs):
        out,_,_=execute(mp,a,b)
        assert out==mul(a,b),(img.board,'mul',*map(hex,(a,b,out,mul(a,b))))
    print(img.board,'mul',len(pairs),'pairs passed',flush=True)
    rp=img.find('MotionNumericDomain::limitRestProfileSpeed(')
    tests=small_result=small_inv=0
    costs=[]
    for inv in [0x7f7fffff,0x7f000000,0x7e800000,0x7d555555,0x7d000000,
                0x40000000,0x3f800000,0x3c888889,0x02000000,0x800000,0x7fffff,0x400000]:
        req=min(0x7f7fffff,raw(1.0/struct.unpack('<f',inv.to_bytes(4,'little'))[0]))
        for maximum in (512,4095,8192,31250,65535):
            for accel,n in ((62,1),(19000,2),(50000,9),(488250000,1)):
                root=math.isqrt(2*accel*n)
                if root>=maximum-1: continue
                def product(x):
                    return mul(mul(x,inv),raw(maximum))
                lo,hi=0,req
                assert product(hi)>=raw(root+1)
                while hi>lo+1:
                    mid=(lo+hi)//2
                    if product(mid)<raw(root+1):
                        lo=mid
                    else:
                        hi=mid
                assert raw(root)<=product(lo)<raw(root+1)<=product(hi)
                out,rate,cost=execute(rp,req,inv,maximum,accel,n)
                assert (out,rate)==(lo,root),(img.board,'profile',hex(req),hex(inv),maximum,accel,n,hex(out),rate,hex(lo),root)
                small_result+=int(0<lo<0x800000)
                small_inv+=int(inv<0x800000)
                tests+=1
                costs.append(cost)
    print(img.board,'rest',tests,'cases passed','subnormal result / inverse',small_result,small_inv,'cycles',min(costs),max(costs),flush=True)

if __name__=='__main__':
    if not __debug__: raise SystemExit('Python assertions required')
    source,zipname,board=sys.argv[1:]
    archive=Path(zipname)
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==os.environ['ZIP_SHA']
    mod,img,summary,*_=stream.load_inputs(Path(source),archive,board)
    assert summary['sha']==os.environ['TARGET_SHA']
    check(mod,img)
