"""Linked near-unity rate guard vs. the previous two binary32 products.

Arguments: evidence/ archive.zip BOARD [first|steady|short]. Set TARGET_SHA
and ZIP_SHA. No mode runs the standalone boundary matrix. An optional mode
observes every foreground projection in the maintained, unaltered V1 bridge.
Finite diagnostic, not release proof.
"""
from pathlib import Path
import os
import struct
import sys
import hashlib
from random import Random
import importlib.util
from collections import Counter
from unittest.mock import patch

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

def expected(a,b,m):
    # The original contract rejects nonfinite or negative final products.
    # Sign cancels for two negatives. Negative zero also returns zero.
    x,y=a&0x7fffffff,b&0x7fffffff
    if max(x,y)>=0x7f800000 or (a^b)>>31:
        return 0,'invalid'
    factor=mul(x,y)
    if factor>=0x7f800000:
        return 0,'invalid'
    rate=mul(raw(m),factor)
    if rate>=0x7f800000:
        return 0,'overflow'
    label=('below' if 0x3f7fff00<=factor<0x3f800000 else
           'above' if 0x3f800000<=factor<0x40000000 else 'ordinary')
    if rate>=raw(m):
        return m,label
    if rate<0x3f800000:
        return 0,label
    return ((1<<23)|(rate&0x7fffff))>>(150-(rate>>23)),label


SYMBOL='MotionNumericDomain::quantizedProfileRate('


class Witness(stream.Foreground):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        self.rate_pc=self.c.img.find(SYMBOL)
        self.pending_projection=None
        self.observed=Counter()
        self.observed_spans=[]

    def boundary(self,pc):
        super().boundary(pc)
        c=self.c
        if self.pending_projection is not None:
            ret,frames,sp,inputs,start=self.pending_projection
            if pc==ret and len(c.return_stack)==len(frames):
                assert tuple(c.return_stack)==frames and c.sp==sp and c.r[1]==0
                want,label=expected(*inputs)
                assert c.pair(24)==want,(inputs,want,c.pair(24))
                assert c.pair(16)==inputs[2]
                self.observed[label]+=1
                self.observed_spans.append((label,start,self.clock.now()))
                self.pending_projection=None
        if pc==self.rate_pc:
            assert self.pending_projection is None
            args=(int.from_bytes(c.r[22:26],'little'),int.from_bytes(c.r[18:22],'little'),c.pair(16))
            self.pending_projection=(c.return_stack[-1],tuple(c.return_stack[:-1]),c.sp+3,args,self.clock.now())

    def report(self):
        r=super().report()
        assert self.pending_projection is None and self.observed
        measured=Counter()
        for label,start,end in self.observed_spans:
            ticks=stream.own_cycles(self.slices,start,end)
            assert 0<ticks<=end-start
            measured[label]+=ticks
        print(self.c.img.board,'live projections passed',sum(self.observed.values()),dict(self.observed),
              'own body cycles',dict(measured),flush=True)
        return r


def replay(source,archive,board,mode):
    spec=importlib.util.spec_from_file_location('server_xef',Path(__file__).with_name('task0032-v1-bridge.py'))
    bridge=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=bridge
    spec.loader.exec_module(bridge)
    bridge.SHA=os.environ['TARGET_SHA']
    bridge.ARCHIVE=os.environ['ZIP_SHA']
    assert mode==bridge.MODE
    with patch.object(stream,'Foreground',Witness):
        bridge.run(source,archive,board)


def boundary_cases():
    values={0,1,2,3,7,9,10,38,39,511,512,1028,1259,4560,5000,31250,65535}
    values.update((1<<e)+k for e in range(1,16) for k in (-1,0,1))
    edges=[0,1,0x7fffff,0x800000,0x3f000000,0x3f7ffefe,0x3f7ffeff,
           0x3f7fff00,0x3f7fff01,0x3f7fffff,0x3f800000,0x3f800001,
           0x3ffffffe,0x3fffffff,0x40000000,0x40000001,0x7f7fffff,
           0x7f800000,0x7fc00000,0x7f800001]
    for m in sorted(values):
        for x in edges:
            for a,b in ((x,raw(1)),(raw(1),x),(x|1<<31,raw(1)),(x|1<<31,raw(-1))):
                yield a,b,m
    for m in (1,3,512,5000,8192,31250,32769,65535):
        for x in range(0x3f7fff00,0x3f800000):
            yield x,raw(1),m
            yield x+(1<<23),raw(0.5),m
    rng=Random(320044)
    for _ in range(1500):
        yield rng.getrandbits(32),rng.getrandbits(32),rng.getrandbits(16)
    # A finite pair whose product rounds to either side of the guard.
    for e in range(-126,128):
        b=raw(2.**e)
        for x in (0x3f7ffeff,0x3f7fff00,0x3f7fffff,0x3f800000,0x3fffffff,0x40000000):
            v=struct.unpack('<f',x.to_bytes(4,'little'))[0]
            yield raw(v*2.**-e),b,rng.randrange(1,65536)


def check(source,archive,board):
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==os.environ['ZIP_SHA']
    mod,img,summary,*_=stream.load_inputs(source,archive,board)
    assert summary['sha']==os.environ['TARGET_SHA']
    entry=img.find(SYMBOL)
    assert entry in img._helperAuthenticatedCode
    costs=Counter()
    counts=Counter()
    for a,b,m in boundary_cases():
        c=mod.CPU(img)
        c.r[22:26]=a.to_bytes(4,'little')
        c.r[18:22]=b.to_bytes(4,'little')
        c.setpair(16,m)
        c.run(entry)
        want,label=expected(a,b,m)
        assert not c.return_stack and c.sp==0x21ff and c.r[1]==0 and c.pair(16)==m
        assert c.pair(24)==want,(board,hex(a),hex(b),m,c.pair(24),want,label)
        counts[label]+=1
        costs[label]+=c.cy
    print(board,'linked two-product comparison',sum(counts.values()),dict(counts),dict(costs),flush=True)


if __name__=='__main__':
    if not __debug__: raise SystemExit('Python assertions required')
    source,zipname,board,*mode=sys.argv[1:]
    (replay if mode else check)(Path(source),Path(zipname),board,*mode)
