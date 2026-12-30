"""X44 #2995. Published N15 at the first return to the dispatcher and E0 wake horizon."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxstate as state, wait_rxv2 as v

w,C = v.w,v.C
CUT,FLAG = 77695,471154
PIN = '68957319c03a6795256f010705890561e873a61d8e8b2ed6e7f495e70e7e8811'
SLOT = w.batch.QUEUE+20*65
OVERFLOW = 16384


def clock(n):
    if type(n) is not int or n<0:
        raise ValueError('Expected completed overflows')
    carry,fraction = divmod(3*n,125)
    return (n+carry)&0xffffffff,fraction


def flag(n):
    return v.OP+(n-v.O-1)*OVERFLOW


def read(mem):
    if len(mem)!=8704 or mem[0x168b:0x1690]!=bytes([0,0,17,21,4]):
        raise ValueError('Expected three warmups followed by N15')
    entry = mem[SLOT:SLOT+65]
    delta = [int.from_bytes(entry[p:p+4],'little') for p in (4,8,12,16)]
    if (entry[:4]!=bytes.fromhex('8d00009e') or delta!=[1402,0,0,4]
            or entry[58:]!=bytes.fromhex('03007a05000000')):
        raise ValueError('Unexpected N15 descriptor')
    if (mem[0x672:0x674]!=b'\x07\x07' or mem[0x89a:0x89c]!=b'\xa1\x02'
            or mem[0x2a1] or mem[0xaa2] or mem[0x6e]&2 or any(mem[0xa35:0xa39])
            or any(mem[0x46a:0x472])):
        raise ValueError('Expected awake XYZ only, tool zero, no fault, no E or Z debt')
    n = v.O+1+(CUT-v.OP)//OVERFLOW
    if (int.from_bytes(mem[0x4a9:0x4ad],'little'),mem[0x4a8])!=clock(n):
        raise ValueError('Unexpected Timer0 phase')
    return dict(cut=CUT,overflows=n,slot=20,delta=delta,direction=entry[3],wake=7)


def sample(meta,mem,regs):
    if tuple(meta)!=(C+CUT,0x36304,state.move.eq.SP,8,173,0,3) or sha256(mem+regs).hexdigest()!=PIN:
        raise ValueError('Expected first dispatcher return after N15')
    return read(mem)


def replay(*args):
    x = state.x
    report = {}
    class Observe(x.win.watch.Pause):
        def boundary(self,pc):
            if self.cy>=C+CUT:
                meta = (self.cy,pc,self.sp,len(self.commands),len(self.reads),len(self.irq),self.idx)
                report.update(sample(meta,bytes(self.mem),bytes(self.r)))
                raise x.Finished
            return super().boundary(pc)
    try:
        x.win.simulate(*args,None,Observe)
    except x.Finished:
        return report
    raise AssertionError('No dispatcher return')


def horizon():
    n = v.O+1+(FLAG-v.OP)//OVERFLOW
    assert n==7379 and flag(n)+16384==flag(n+1) and flag(n)+1207<FLAG<flag(n+1)
    first,frac = clock(n)
    assert (first,frac)==(7556,12)
    dates = [[flag(i),clock(i)[0]-first] for i in range(n,n+28)]
    assert [age for _,age in dates]==list(range(28))
    return dict(earliestMillis=first,previous=dates[-2],earliestReady=dates[-1][0])


def profile(files):
    order = w.job.mesh.ordered
    order(files,'AvrClock.cpp','ISR(TIMER0_OVF_vect)','elapsedMs + 1','remainder + 3',
          'if (f >= 125)','f -= 125;','++ms;','remainder = f;','elapsedMs = ms;')
    order(files,'MotorWake.h','settleTicks = 27;','awake_ |= newly;','assertedAt_ = now;',
          'uint32_t(now - assertedAt_) >= settleTicks','ready_ = awake_;')
    order(files,'StepExecutor.cpp','if (motorWake.readyFor(requested))','if (newly)',
          'if (newly & 0x18) Extruder::assertEnable();',
          'motorWake.afterAsserted(newly, HAL::timeInMilliseconds());','return false;',
          'motorWake.service(HAL::timeInMilliseconds());','return motorWake.readyFor(requested);',
          'move.isXMove() ? 1 : 0','drivesExtruder = move.isEMove()','requested |= id == 0 ? 8U : 16U;',
          'if (!ensureMotorsReady(requested))','if (!enableSteppers(*move))',
          'queue.releaseFront();','return 2000;','initializeQueuedPath(*move);')
    order(files,'MotionPlanner.cpp','void MotionPlanner::updateLookahead(',
          'previous->stepProfile.vEnd=exit;','previous->setEndSpeedFixed(true);','newest.unblock();')
    order(files,'MoveQueue.cpp','bool MoveQueue::storeRepeat()','b.stepsRemaining>255',
          'memcmp(a.delta,b.delta,sizeof(a.delta))','a.flags=FLAG_REPEAT;',
          'bool MoveQueue::sameGrid','a.lookahead.setGridExit(exit);','a.joinFlags |= FLAG_JOIN_GRID;')
    order(files,'Motion.h','FLAG_BLOCKED = 128;', 'inline void block()', 'flags |= FLAG_BLOCKED;',
          'inline bool isXMove()', 'dir & 16','inline bool isEMove()', 'dir & 128')
    # No call to block in the pinned sketch. Ignore comments.
    sites = [(name,m.group()) for name,src in files.items()
             for m in re.finditer(r'\bblock\s*\(',re.sub(r'//[^\n]*|/\*.*?\*/','',src,flags=re.S))]
    assert sites==[('Motion.h','block(')],sites
    xs = w.job.moves()
    assert abs(xs[1]-xs[0])==1402 and {abs(b-a) for a,b in zip(xs[1:],xs[2:])}=={30,31}


def slices(img):
    for age in range(28):
        cpu = w.batch.Piece(img)
        for addr,val,width in ((0x672,7,1),(0x673,7,1),(0x89a,0x2a1,2),(0x2a1,0,1),
                               (0xaa2,0,1),(0x4a9,7556,4),(SLOT+3,0x9e,1)):
            cpu.put(addr,val,width)
        for n in (None,age):
            if n is not None:
                cpu.put(0x4a9,7556+n,4)
            cpu.word(24,SLOT,2)
            cpu.pushreturn(0x31478)
            cpu.part(0x31354,0x31478)
            ready = n==27
            assert (0x30d0e in cpu.steps)==(n is None)
            assert (0x30d60 in cpu.steps)==(n is not None)
            assert cpu.get(0x66e,4)==7556 and cpu.get(0x672)==15
            assert cpu.get(0x673)==(15 if ready else 7)
            assert cpu.r[24]==int(ready)
    return 56


def run(archive,sources,raw):
    if not __debug__:
        raise ValueError('Enable assertions')
    if sha256(raw).hexdigest()!=REPORT:
        raise ValueError('Expected bound dispatcher state')
    sample = json.loads(raw.split(b' ',1)[1])
    assert sample['overflows']==7355 and sample['cut']==CUT
    profile(w.job.sense.sources(sources))
    assert OVERFLOW==v.poll.WRAP and v.O==7350 and v.OP==666
    assert state.move.C==C==120474342 and SLOT==0x1177
    if sha256(archive.read_bytes()).hexdigest()!='c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61':
        raise ValueError('Expected Arduino #2995')
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    return dict(build=2995,**sample,**horizon(),slices=slices(img),conditional=True,
                physicalAcceptance=False,releaseProof=False)


REPORT = '14f8c55997268ab59293286ecc705dfe2d017b4027567e01a44a9966a54e2054'

if __name__=='__main__':
    args = [Path(s).resolve() for s in sys.argv[2:]]
    if not __debug__:
        raise ValueError('Enable assertions')
    if sys.argv[1]=='replay':
        print('WAIT_RXWAKECUT',json.dumps(replay(*args),sort_keys=True))
    elif sys.argv[1]=='check':
        print('WAIT_RXWAKEUP',json.dumps(run(args[0],args[1],args[2].read_bytes()),sort_keys=True))
    else:
        raise ValueError('Expected replay or check')
