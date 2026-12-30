"""X44 #2995. Return to the dispatcher after X1402 and the N16 Advance pair."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakecut as prev, wait_rxjoin as join

cut,v = prev.cut,prev.v
AT = 4398221
PIN = '5bbd160be83fb2861c3e51d34490a5ea6bea39c8b2929b9427b2062084df8f5d'
PRIOR = '4024e0cbf36091ca68f6582343938f06faa9c503ad6f1c17472975d31485a644'
META = (v.C+AT,0x36304,cut.wake.state.move.eq.SP,45,1014,0,3)
B = join.s.B
TOP = 15281


def read(mem):
    if (len(mem)!=8704 or mem[0x4d0:0x4d2]!=bytes(2) or mem[0x4f5:0x4f7]!=b'\xc8\0'
            or mem[0x277] or mem[0x42b]!=128 or mem[0x431] or mem[0x89a:0x89c]!=b'\xa1\x02'
            or struct.unpack_from('<ff',mem,0x2c4)!=(190.0,210.0)):
        raise ValueError('Expected settled dispatcher after B27957')
    cut.scale.fields(mem)
    active = join.motion(mem[B+65:B+130],mem[B+130:B+195])
    old = bytearray(prev.descriptor(prev.K))
    old[3],old[60:] = 0x0e,bytes(5)
    if (mem[B:B+65]!=old or struct.unpack_from('<HBBB',mem,0x168b)!=(B+65,21,18,37)
            or mem[0x672:0x674]!=b'\x0f\x0f' or any(mem[0x466:0x472]) or any(mem[0x4ff:0x503])
            or mem[0x31]&2 or mem[0x22]&16 or mem[0x6e:0x70]!=b'\x05\x02'
            or mem[0xa35:0xa46]!=bytes.fromhex('0000020046240000000000000001000100')
            or any(mem[0x7da:0x7e2]) or any(mem[0xa66:0xa6a]) or mem[0x809]
            or struct.unpack_from('<I4xI',mem,0xa46)!=(active['x'],)*2
            or struct.unpack_from('<IIII',mem,0x688)!=(15,15,15,0)):
        raise ValueError('Expected N16 before its first step with settled E lead')
    if (struct.unpack_from('<H',mem,0x88)!=(TOP,) or mem[0x78f]
            or struct.unpack_from('<H',mem,0x78c)!=(active['entry'],)
            or struct.unpack_from('<IHI',mem,0x792)!=(active['reserved'],3037,active['remaining'])
            or struct.unpack_from('<IIH',mem,0x6a3)!=(active['energy'],21,active['rate'])
            or struct.unpack_from('<I',mem,0x221)!=(active['delay'],)):
        raise ValueError('Different N16 cadence')
    row = dict(at=AT,memory=PIN,feature=0,high=128,unused=0,samples=0,current=190,target=210)
    return dict(cut=row,motion=active,head=21,queued=37,phase=0,pending=0,off=True)


def sample(meta,mem,regs):
    if tuple(meta)!=META or sha256(mem+regs).hexdigest()!=PIN:
        raise ValueError('Expected the checked N16 dispatcher observation')
    return read(mem)


def points():
    return prev.points()|{AT:sample}


def clock(cpu):
    """Check the live counter epoch and completed E pulses, absent from the SRAM dump."""
    assert cpu.cy==v.C+AT and cpu.xyz[0]==30 and not cpu.sticky
    assert len(cpu.received)==len(cpu.reads)==1014 and not cpu.fifo
    assert cpu.reads[-1][0]==v.C+4364786
    last = cpu.t1epoch-v.C
    assert last==4389064 and cpu.t==cpu.t1epoch+TOP+1 and cpu.t-v.C==4404346
    assert [t-v.C for t in cpu.rows[17][-1]]==[last,4389065,4393637]
    steps = [[t-v.C for t in r] for r in cpu.rows[21][-3:]]
    assert steps==[[4391002,4391002,4391233],[4393562,4393639,4393870],[4396250,4396250,4396395]]
    assert cpu.nete==6 and [(t-v.C,s,rise) for t,s,rise,_ in cpu.e_edges[-4:]]==[
        (4391117,1,True),(4391148,1,False),(4393754,1,True),(4393785,1,False)]
    assert cpu.b-v.C==cut.date(27962) and cpu.o-v.C==4407962
    return dict(last=last,top=TOP,timer1=cpu.t-v.C,compa=steps,netE=cpu.nete,
                nextB=cpu.b-v.C,nextO=cpu.o-v.C)


def observe(args):
    watch = cut.wake.state.x.win.watch
    seen = []
    class Capture(watch.Pause):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            seen.append(self)
    with patch.object(watch,'Pause',Capture):
        report = cut.observe(args,points())
    cpu, = seen
    return report,clock(cpu)


def finish(report,stamp):
    prior = prev.finish(report)
    raw = ('WAIT_RXBRAKECUT '+json.dumps(prior,sort_keys=True)+'\n').encode()
    assert sha256(raw).hexdigest()==PRIOR
    record = report[AT]
    assert record['cut']==prior['cut']|dict(at=AT,memory=PIN)
    assert prior['nextFeature']==cut.date(27957)<cut.date(27961)<=AT<cut.date(27962)
    assert 27961%v.tick.EVERY==200 and prev.fg.first.stop.bound(200,28151-27961)==390
    assert cut.date(28152)==prior['nextTemperature']==5178074
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=PRIOR,previous=27961,through=cut.date(28152)-1,curve=prior['curve'],
                clock=stamp,**record)


if __name__=='__main__':
    args = tuple(Path(f).resolve() for f in sys.argv[1:])
    report,stamp = observe(args)
    print('WAIT_RXBRAKECUT',json.dumps(prev.finish(report),sort_keys=True))
    print('WAIT_RXJOINCUT',json.dumps(finish(report,stamp),sort_keys=True))
