"""X44 #2995. First foreground openings after the first E base pulse of N17 to N19."""
from hashlib import sha256
from math import isqrt
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxjoincut as j, wait_rxjoinz as z, wait_rxrasterz as grid

C = j.v.C
# Step, completed COMPA, last and next T1, next B and O, reads, commands, net E, lead, E phase.
SPEC = {
    17:(1434,4634475,4630832,4636666,4637402,4637338,1102,49,15,7,26),
    18:(1464,4799084,4795661,4801232,4801242,4801178,1124,50,19,7,28),
    19:(1495,4964075,4960322,4966085,4965082,4965018,1168,52,23,8,27),
}
STOP = 4966086


PINS = {
    17:(4634476,0x7128,8594,'6c1b3ffd244909e6615814bd1995de2fd1f3f9abb3df6898a4ae818e99a05265'),
    18:(4799086,0x6686,8604,'2f2b7a3b36251f8aedb24b67bb45c8f3c1de96057aa410e6d4676a31107a9f8e'),
    19:(4964076,0x3bafc,8603,'b3d541fbbd39f7c59d37470ee5b872f9a39920c5d73258449cf3f6fe8a4c6c5c'),
}

slot = grid.slot


def snapshot(cpu,pc,n,reference):
    mem = bytes(cpu.mem)
    b = slot(n)
    old = reference[b:b+65]
    current = mem[b:b+65]
    def u(a,k=4):
        return int.from_bytes(mem[a:a+k],'little')
    return dict(n=n,at=cpu.cy-C,pc=pc,sp=cpu.sp,irq=len(cpu.irq),enabled=int(cpu.flag(7)),
        skip=bool(cpu.skip),memory=sha256(mem+bytes(cpu.r)).hexdigest(),
        received=len(cpu.received),reads=len(cpu.reads),fifo=len(cpu.fifo),commands=len(cpu.commands),
        xyz=cpu.xyz.copy(),netE=cpu.nete,last=cpu.t1epoch-C,nextT=cpu.t-C,top=u(0x88,2),
        nextB=cpu.b-C,nextO=cpu.o-C,compa=[[t-C for t in s] for s in cpu.rows[21][-2:]],
        counter=u(0x4f5,2),ticks=u(0x4d0,2),samples=u(0x277,1),high=u(0x42b,1),unused=u(0x431,1),
        tool=u(0x89a,2),temperature=list(struct.unpack_from('<ff',mem,0x2c4)),
        mask=u(0x6e,2),pending=u(0xa35,2),lead=u(0xa37,2),drive=mem[0xa39:0xa46].hex(),
        phase=u(0x694),energy=u(0x6a3),horizon=u(0x6a7),rate=u(0x6ab,2),completed=u(0x78c,2),
        reserve=u(0x792),delay=u(0x221),braking=u(0x78f,1),remaining=u(b+60),
        unchanged=current[:60]+current[64:]==old[:60]+old[64:] and u(b+60)+1==old[4],
        descriptor=sha256(old).hexdigest(),
        nextSame=mem[b+65:b+130]==reference[b+65:b+130],queue=list(struct.unpack_from('<HBBB',mem,0x168b)),
        xy=list(struct.unpack_from('<iiii',mem,0xa46)),z=list(struct.unpack_from('<iiiii',mem,0x45e)),
        neutral=not (u(0x346,1) or u(0x356,2) or u(0x790,2) or u(0x7da,8) or u(0xa66)) and u(0x352)==0x3f800000)


def observe(args):
    watch = j.cut.wake.state.x.win.watch
    stamps,rows = [],[]
    class Capture(watch.Pause):
        def boundary(self,pc):
            t = self.cy-C
            if t==j.AT:
                stamps.append(j.clock(self))
                self.reference = bytes(self.mem)
            if t>=SPEC[17][1] and len(rows)<len(SPEC):
                n = len(rows)+17
                if t>SPEC[n][1] and not self.irq:
                    rows.append(snapshot(self,pc,n,self.reference))
            return super().boundary(pc)
    with patch.object(watch,'Pause',Capture):
        report = j.cut.observe(args,j.points()|{STOP:lambda *a:True})
    stamp, = stamps
    return j.finish(report,stamp),rows


def cadence(n):
    if type(n) is not int or n not in SPEC:
        raise ValueError('Expected the first internal step of N17, N18 or N19')
    p = grid.plan(n)
    bound = p['exitEnergy']
    a = min(bound,grid.plan(n-1)['exitEnergy']+grid.DROP)
    b = min(bound,a+grid.DROP)
    completed,rate = isqrt(a),isqrt(b)
    assert p['stable'] and p['first']==SPEC[n][0]
    return dict(remaining=p['dx']-1,phase=p['dx']-p['de'],reserve=bound,
                horizon=(p['vmax']**2-1)//grid.DROP+1,energy=b,rate=rate,
                completed=completed,delay=31999999//(completed+rate)+1)


def verify(record):
    n = record['n']
    k,end,last,t,b,o,reads,commands,net,lead,phase = SPEC[n]
    if tuple(record[key] for key in ('at','pc','sp','memory'))!=PINS[n]:
        raise ValueError('Different post-COMPA foreground state')
    if not end<record['at']<=end+5:
        raise ValueError('Missing post-COMPA opening')
    for key,value in dict(last=last,nextT=t,top=t-last-1,nextB=b,nextO=o,reads=reads,received=reads,
            commands=commands,netE=net,lead=lead,phase=phase,pending=0,mask=0x205,
            enabled=1,skip=False,irq=0,fifo=0,ticks=0,high=128,unused=0,tool=0x2a1,
            braking=0,samples=0,drive='46240000000000000001000100',
            temperature=[190.,210.],neutral=True,z=[256,256,0,0,0],unchanged=True,nextSame=True).items():
        if record[key]!=value:
            raise ValueError(f'Unexpected N{n} field {key}')
    for key,value in cadence(n).items():
        if record[key]!=value:
            raise ValueError(f'Unexpected N{n} cadence field {key}')
    pulse,off = record['compa']
    assert last<pulse[0]<=pulse[1] and pulse[1]+231==pulse[2]<off[0]<=off[1]
    assert off[1]+145==off[2]==end and off[1]-pulse[1]>=2470
    assert min(t,b,o)>record['at']
    x = k-1372
    assert record['xyz']==[x,0,256] and record['xy']==[x,0,x,0]
    assert record['queue']==[slot(n),n+5,n+4,39]
    assert record['queue'][2]==(n+5+record['queue'][-1])%40
    i = j.v.B+1+(b-j.v.BP)//j.v.poll.GRID
    assert j.cut.date(i)==b and record['counter']==(i-1)%391
    assert j.prev.fg.first.stop.bound(record['counter'],28152-i)==390
    return dict(step=k,**record)


def finish(prior,rows):
    raw = ('WAIT_RXJOINCUT '+json.dumps(prior,sort_keys=True)+'\n').encode()
    assert sha256(raw).hexdigest()==z.CUT
    assert [r['n'] for r in rows]==list(SPEC)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=z.CUT,through=prior['through'],curve=prior['curve'],cuts=list(map(verify,rows)))


if __name__=='__main__':
    args = tuple(Path(f).resolve() for f in sys.argv[1:])
    prior,rows = observe(args)
    print('WAIT_RXJOINCUT',json.dumps(prior,sort_keys=True))
    print('WAIT_RXRASTERCUT',json.dumps(finish(prior,rows),sort_keys=True))
