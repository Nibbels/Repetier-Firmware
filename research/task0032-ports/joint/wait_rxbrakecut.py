"""X44 #2995. Bind the N15 dispatcher after X1263, following B27761."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlatercuts as later, wait_rxcruisefg as fg, wait_rxbrakefg as brake

cut,v = later.cut,later.v
AT,K,LEFT,EXIT = 3798920,1263,139,987
PIN = '3c024f0b429d5d1c279a781c37cbbdec6d057af4b801ab2cb33fa3edad82590a'
PRIOR = '5dd361a7728a66852aec0dc7feaa2db3a9675b258d195d39972a33a914809208'
META = (v.C+AT,0x36304,cut.wake.state.move.eq.SP,38,860,0,3)
QUEUE = bytes.fromhex('7711140b1f')
ORIGINAL = cut.descriptor


def descriptor(k):
    if type(k) is not int or k!=K:
        raise ValueError('Expected the X1263 descriptor')
    slot = ORIGINAL(986)
    assert len(slot)==65 and struct.unpack_from('<HHIB',slot,56)==(EXIT,3,416,0)
    return slot[:60]+struct.pack('<IB',LEFT,0)


def read(mem):
    if (len(mem)!=8704 or mem[0x4d0:0x4d2]!=bytes(2) or mem[0x4f5:0x4f7]!=b'\x36\0'
            or mem[0x277] or mem[0x42b]!=128 or mem[0x431] or mem[0x89a:0x89c]!=b'\xa1\x02'
            or struct.unpack_from('<ff',mem,0x2c4)!=(190.0,210.0)):
        raise ValueError('Expected settled feature, temperature and E0 state')
    # Reuse the full position and cadence checks, changing only the descriptor at this step.
    with patch.object(cut,'descriptor',descriptor):
        motion = later.profile(mem,K,QUEUE)
    assert K+LEFT==1402 and motion['remaining']==LEFT
    assert motion['energy']==EXIT**2+(LEFT-1)*cut.x.D==64059489 and motion['period']==1996
    row = dict(at=AT,memory=PIN,feature=0,high=128,unused=0,samples=0,current=190,target=210)
    return dict(cut=row,exitRate=EXIT,**motion)


def sample(meta,mem,regs):
    if tuple(meta)!=META or sha256(mem+regs).hexdigest()!=PIN:
        raise ValueError('Expected the checked X1263 dispatcher observation')
    return read(mem)


def points():
    return later.points()|{AT:sample}


def finish(report):
    previous = later.finish(report)
    raw = ('WAIT_RXLATERCUTS '+json.dumps(previous,sort_keys=True)+'\n').encode()
    assert sha256(raw).hexdigest()==PRIOR
    record = report[AT]
    assert record['cut']['memory']==PIN and record['cut']['at']==AT
    b = v.B+1+(AT-v.BP)//v.poll.GRID
    assert b==27815 and b%v.tick.EVERY==54 and cut.date(b)<=AT<cut.date(b+1)
    assert fg.first.stop.bound(54,27956-b)==195
    assert [n for n in range(b+1,28153) if n%391 in (196,0)]==[27957,28152]
    assert cut.date(27957)==brake.END+1 and cut.date(28152)==5178074
    assert fg.CURVE==(170,171,173,175,177,179,203)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=PRIOR,foreground=brake.PIN,previous=b,through=brake.END,
                nextFeature=cut.date(27957),nextTemperature=cut.date(28152),curve=fg.CURVE,**record)


if __name__=='__main__':
    args = tuple(Path(f).resolve() for f in sys.argv[1:])
    report = cut.observe(args,points())
    print('WAIT_RXCRUISECUT',json.dumps(cut.finish(report),sort_keys=True))
    print('WAIT_RXLATERCUTS',json.dumps(later.finish(report),sort_keys=True))
    print('WAIT_RXBRAKECUT',json.dumps(finish(report),sort_keys=True))
