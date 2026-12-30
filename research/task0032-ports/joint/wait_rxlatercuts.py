"""X44 #2995. Optional post-COMPA and braking observations of the N15 dispatcher."""
from hashlib import sha256
from math import isqrt
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcruisecut as cut

x,v = cut.x,cut.v
EARLY = '201201c58ced979795de6481c4225fafee3a0a9774f0c2f6ca30926c110d7541'
ROWS = {
    2689012:(705,34,772,174,0,'61801cb253aaa0af6bcc57b2ee9143b014e3282bbbd3c3fb233294195c7d7af4'),
    3195133:(986,36,816,297,1,'20c99080d6d24b7f5060d0f2a5ca8a925b16e81dd89b778a91db1e60abfe8d63'),
}


def profile(mem,k,queue):
    left = cut.position(mem,k,queue)
    energy = min(x.MAX**2,987**2+(left-1)*x.D)
    period = x.period(k) if k<=x.LAST else x.tail_period(k,987)
    if (struct.unpack_from('<III',mem,0x6a3)!=(energy,489,isqrt(energy))
            or struct.unpack_from('<I',mem,0x221)!=(period,)):
        raise ValueError('Different queued cadence')
    return dict(steps=k,remaining=left,energy=energy,period=period,off=True)


def sample(meta,mem,regs):
    t = meta[0]-v.C
    if t not in ROWS:
        raise ValueError('Unknown dispatcher time')
    k,n,reads,count,samples,pin = ROWS[t]
    if (tuple(meta)!=(v.C+t,0x36304,cut.wake.state.move.eq.SP,n,reads,0,3)
            or sha256(mem+regs).hexdigest()!=pin):
        raise ValueError('Expected the checked later dispatcher observation')
    b = 27370+count
    assert cut.date(b)<=t<cut.date(b+1)
    assert mem[0x4d0:0x4d2]==bytes(2) and mem[0x4f5:0x4f7]==struct.pack('<H',count)
    assert mem[0x277]==samples and struct.unpack_from('<ff',mem,0x2c4)==(190.0,210.0)
    return dict(at=t,memory=pin,previous=b,samples=samples,
                **profile(mem,k,bytes([0x77,0x11,20,n-27,n-7])))


def points():
    return cut.points()|dict.fromkeys(ROWS,sample)


def finish(report):
    first = cut.finish(report)
    raw = ('WAIT_RXCRUISECUT '+json.dumps(first,sort_keys=True)+'\n').encode()
    assert sha256(raw).hexdigest()==EARLY
    a,b = [report[t] for t in ROWS]
    assert first['cut']['at']<a['at']<first['nextFeature']<b['at']<first['nextTemperature']
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=EARLY,cruise=a,brake=b)


if __name__=='__main__':
    args = tuple(Path(f).resolve() for f in sys.argv[1:])
    report = cut.observe(args,points())
    print('WAIT_RXCRUISECUT',json.dumps(cut.finish(report),sort_keys=True))
    print('WAIT_RXLATERCUTS',json.dumps(finish(report),sort_keys=True))
