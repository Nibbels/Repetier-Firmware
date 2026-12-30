"""X44 #2995. Bind the dispatcher after B27370 and the first pair of E pulses."""
from hashlib import sha256
from math import isqrt
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwakecut as prev, wait_rxcruisex as x, wait_rxfirstscale as scale

v,wake = prev.v,prev.wake
AT = 2245911
PIN = 'c4268432637e9344b761b1299f17498147af657260f87966e92aad68dc406f95'
META = (v.C+AT,0x36304,wake.state.move.eq.SP,32,728,0,3)
MASKED = bytes.fromhex('0000000046240000000000000001000100')


def date(n):
    return v.BP+(n-v.B-1)*v.poll.GRID


def descriptor(k):
    if type(k) is not int or not 351<=k<1052:
        raise ValueError('Expected an active N15 after the second booking')
    return b'\x8f'+x.s.SLOT[1:56]+struct.pack('<HHIB',987,3,1402-k,0)


def position(mem,k,queue):
    b = wake.SLOT
    if (len(mem)!=8704 or mem[b:b+65]!=descriptor(k) or mem[0x168b:0x1690]!=queue
            or mem[0x672:0x674]!=b'\x0f\x0f' or any(mem[0x466:0x472]) or any(mem[0x4ff:0x503])
            or mem[0x6e]!=5 or mem[0xa35:0xa46]!=MASKED or any(mem[0x7da:0x7e2])
            or any(mem[0xa66:0xa6a]) or mem[0x809] or mem[0x694:0x698]!=struct.pack('<I',(-4*k)%1402)):
        raise ValueError('Expected the active X segment with COMPA off and no open E credit')
    if struct.unpack_from('<IHI',mem,0x792)!=(987**2,x.MAX,1402):
        raise ValueError('Different active exit reservation, target, or initial distance')
    scale.fields(mem)
    return 1402-k


def read(mem):
    position(mem,457,bytes.fromhex('7711140519'))
    energy = 458*x.D
    if (mem[0x4d0:0x4d2]!=bytes(2) or mem[0x4f5:0x4f7]!=b'\x42\0' or mem[0x277]
            or mem[0x42b]!=128 or mem[0x431] or mem[0x89a:0x89c]!=b'\xa1\x02'
            or struct.unpack_from('<ff',mem,0x2c4)!=(190.0,210.0)
            or struct.unpack_from('<III',mem,0x6a3)!=(energy,489,isqrt(energy))
            or struct.unpack_from('<I',mem,0x221)!=(x.p.period(457),)):
        raise ValueError('Expected completed feature and temperature work after X457')
    return dict(at=AT,memory=PIN,feature=0,high=128,unused=0,samples=0,current=190,target=210)


def sample(meta,mem,regs):
    if tuple(meta)!=META or sha256(mem+regs).hexdigest()!=PIN:
        raise ValueError('Expected the linked X457 dispatcher observation')
    return read(mem)


def finish(report):
    assert prev.finish(dict(published=report[wake.CUT],counter=report[prev.AT]))['nextPost']==27370
    cut = report[AT]
    assert cut['at']==AT and cut['memory']==PIN
    n = v.B+1+(AT-v.BP)//v.poll.GRID
    assert n==27436 and n%v.tick.EVERY==66 and date(n)<=AT<date(n+1)
    ticks = [j for j in range(n+1,n+v.tick.EVERY+1) if j%v.tick.EVERY in (196,0)]
    assert ticks==[27566,27761] and date(27370)==1975002
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                cut=cut,previous=n,nextFeature=date(ticks[0]),nextTemperature=date(ticks[1]),
                steps=457,remaining=945,exitRate=987,off=True)


def points():
    return {wake.CUT:wake.sample,prev.AT:prev.sample,AT:sample}


def observe(args,checks):
    if not __debug__:
        raise ValueError('Assertions required')
    source = wake.state.x
    report = {}
    class Observe(source.win.watch.Pause):
        def boundary(self,pc):
            t = self.cy-v.C
            if t in checks:
                meta = (self.cy,pc,self.sp,len(self.commands),len(self.reads),len(self.irq),self.idx)
                report[t] = checks[t](meta,bytes(self.mem),bytes(self.r))
                if t==max(checks):
                    raise source.Finished
            return super().boundary(pc)
    try:
        source.win.simulate(*args,None,Observe)
    except source.Finished:
        if report.keys()==checks.keys():
            return report
    raise AssertionError('Missing dispatcher observation')


if __name__=='__main__':
    args = tuple(Path(f).resolve() for f in sys.argv[1:])
    print('WAIT_RXCRUISECUT',json.dumps(finish(observe(args,points())),sort_keys=True))
