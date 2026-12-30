"""X44 #2995. Bind the dispatcher return after B26979, before any regular motion compare."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwakeup as wake, wait_rxthermal20 as calendar

v = wake.v
AT = 455030
PIN = 'fbef972161815954e3c1f4550eee8386a0fa538ce792a236fcc8ef8fdb44c711'


def read(mem):
    if (len(mem)!=8704 or mem[v.tick.TICK] or mem[v.tick.COUNT:v.tick.COUNT+2]!=b'\x13\0'
            or mem[0x168b:0x1690]!=bytes([0,0,20,29,9]) or mem[0x672:0x674]!=b'\x07\x07'
            or any(mem[0x46a:0x472]) or any(mem[0x4ff:0x503]) or any(mem[0xa35:0xa39])
            or mem[0x6e]&2 or mem[0xaa2]):
        raise ValueError('Not at the settled dispatcher cut')
    slot = mem[wake.SLOT:wake.SLOT+65]
    if (slot[:4]!=bytes.fromhex('8f00009e') or slot[4:20]!=(1402).to_bytes(4,'little')+
            bytes(8)+(4).to_bytes(4,'little') or slot[58:]!=bytes.fromhex('03007a05000000')):
        raise ValueError('Expected the X and E descriptor of N15')
    return mem[v.tick.COUNT]


def sample(meta,mem,regs):
    if tuple(meta)!=(v.C+AT,0x36304,wake.state.move.eq.SP,16,376,0,3) or sha256(mem+regs).hexdigest()!=PIN:
        raise ValueError('Expected the outer dispatcher after the first temperature service')
    return read(mem)


def replay(*args):
    x = wake.state.x
    report = {}
    class Observe(x.win.watch.Pause):
        def boundary(self,pc):
            if self.cy in (v.C+wake.CUT,v.C+AT):
                meta = (self.cy,pc,self.sp,len(self.commands),len(self.reads),len(self.irq),self.idx)
                if self.cy==v.C+wake.CUT:
                    report['published'] = wake.sample(meta,bytes(self.mem),bytes(self.r))
                else:
                    report['counter'] = sample(meta,bytes(self.mem),bytes(self.r))
                    raise x.Finished
            return super().boundary(pc)
    try:
        x.win.simulate(*args,None,Observe)
    except x.Finished:
        return finish(report)
    raise AssertionError('No dispatcher cut')


def finish(report):
    raw = ('WAIT_RXWAKECUT '+json.dumps(report['published'],sort_keys=True)+'\n').encode()
    assert sha256(raw).hexdigest()==wake.REPORT
    previous = v.B+1+(AT-v.BP)//v.poll.GRID
    assert previous==26998 and v.tick.EVERY==391
    first = v.BP+(previous-v.B-1)*v.poll.GRID
    assert first+1117<AT<first+v.poll.GRID
    assert previous%v.tick.EVERY==report['counter']==19
    assert v.BP+(26979-v.B-1)*v.poll.GRID==373466 and 26979%v.tick.EVERY==0
    n = previous+v.tick.EVERY-report['counter']
    at = v.BP+(n-v.B-1)*v.poll.GRID
    assert n==27370 and calendar.END<at
    return dict(build=2995,outer=AT,previous=previous,counter=report['counter'],nextPost=n,
                earliestPost=at,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Enable assertions')
    print('WAIT_RXWAKEHEAD',json.dumps(replay(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
