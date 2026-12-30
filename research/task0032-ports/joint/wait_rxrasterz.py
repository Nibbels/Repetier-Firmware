"""X44 #2995. Published grid, fixed exit energies, and the zero-correction interval."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxjoinz as prior

j,z = prior.j,prior.z
PIN = '4dc3b23b0418ff011bada54fa5f1bfa29802cab4b0d2f433aae3366a6f71be58'
BLOCK = 'a16b8a0f0d0c6a6628808a5f1853cf07e5657bbc34e01777590dc039468cf218'
DROP = 457140
# dx, de, vmax, vStart, vEnd, stored grid exit energy. Only a fixed prefix is immutable.
ROWS = (
    (31,3,3037,987,3037,9223369),  # N16
    (30,4,3402,3036,3402,11573604),  # N17
    (31,3,3503,3402,3503,12271009),  # N18
    (30,3,3825,3502,3703,14630625),  # N19
    (31,4,3933,3704,3704,15468489),  # N20
    (30,3,4217,3703,3703,17783089),  # N21
    (31,4,4703,3704,3704,20985561),  # N22
    (30,3,4581,3703,3703,20985561),  # N23
    (31,4,5048,3703,3704,25482304),  # N24
    (30,4,8875,3703,3703,78765625),  # N25
    (31,3,8875,3704,3704,78765625),  # N26
    (30,3,8875,3703,3703,78765625),  # N27
    (31,4,8875,3704,3704,78765625),  # N28
    (30,4,10142,3703,3703,102343440),  # N29
    (31,3,10142,3704,3704,88172100),  # N30
    (30,4,9390,3703,3703,88172100),  # N31
    (31,3,9390,3704,3704,88172100),  # N32
    (30,4,9390,3703,3703,88172100),  # N33
    (31,3,9390,3704,3704,88172100),  # N34
    (30,3,9390,3703,3703,88172100),  # N35
    (30,4,9390,3703,3703,86795824),  # N36
    (31,3,9390,3704,3704,72624484),  # N37
    (30,4,8522,3703,3703,72624484),  # N38
    (31,4,8522,3704,3704,72624484),  # N39
    (30,3,8522,3703,3703,72624484),  # N40
    (31,4,8522,3704,3704,72624484),  # N41
    (30,3,8522,3703,3703,72624484),  # N42
    (31,4,8522,3704,3704,60240241),  # N43
    (30,3,8522,3703,3703,46526041),  # N44
    (31,3,6821,3704,3704,46526041),  # N45
    (30,4,6821,3703,3703,46526041),  # N46
    (31,3,7673,3704,3704,58874929),  # N47
    (30,4,7673,3703,3703,55771080),  # N48
    (31,4,7673,3704,3704,41599740),  # N49
    (30,3,7673,3703,3703,27885540),  # N50
    (31,4,7673,3704,3704,13714200),  # N51
)


def slot(n):
    if type(n) is not int or not 16<=n<=52:
        raise ValueError('Expected a published entry at the N16 dispatcher')
    return j.B+65*((n+5)%40-20)


def descriptor(mem,n):
    b = slot(n)
    if len(mem)!=8704:
        raise ValueError('Expected the complete observer memory')
    return bytes(mem[b:b+65])


def ceiling(n):
    if type(n) is not int or not 16<=n<=51:
        raise ValueError('Expected a grid entry N16 to N51')
    return min(ROWS[n-16][2],ROWS[n-15][2] if n<51 else 7673)**2


def plan(n):
    upper = ceiling(n)
    dx,de,vmax,start,end,energy = ROWS[n-16]
    first = 1403+sum(r[0] for r in ROWS[:n-16])
    successor = ROWS[n-15][0] if n<51 else 30
    return dict(first=first,last=first+dx-1,dx=dx,de=de,vmax=vmax,start=start,end=end,
                advance=147 if dx==31 else 152,exitEnergy=energy,gain=DROP*successor,
                ceiling=upper,stable=n<=47)


def checked(mem):
    slots = [descriptor(mem,n) for n in range(16,53)]
    if sha256(b''.join(slots)).hexdigest()!=BLOCK:
        raise ValueError('Different published grid')
    assert slots[:2]==[j.join.N16,j.join.N17]
    assert struct.unpack_from('<HBBB',mem,0x168b)==(slot(16),21,18,37)
    assert slots[-1][:4]==bytes.fromhex('8d00009f')
    assert struct.unpack_from('<IIII',slots[-1],4)==(30,0,0,3)
    assert struct.unpack_from('<HHHHIB',slots[-1],52)==(7673,3703,0,152,30,0)
    for n,a in enumerate(slots[:-1],16):
        p = plan(n)
        assert a[:4]==bytes.fromhex('cf00009f') and not a[0]&z.FIRST
        assert struct.unpack_from('<IIII',a,4)==(p['dx'],0,0,p['de'])
        assert struct.unpack_from('<IIIHHHHIB',a,40)==(p['exitEnergy'],p['gain'],DROP//2,
                p['vmax'],p['start'],p['end'],p['advance'],p['dx'],0)
        assert p['gain']==DROP*slots[n-15][4]
        assert 0<p['exitEnergy']<=p['ceiling']
    assert not slots[-1][0]&z.FIRST and not any((mem[0x431],mem[0x42b]^128))
    return max(n for n in range(16,52) if plan(n)['exitEnergy']==ceiling(n))


def initial(args):
    if len(args)==2:
        mem,regs = [p.read_bytes() for p in args]
        j.sample(j.META,mem,regs)
        return checked(mem)
    if len(args)!=6:
        raise ValueError('Expected the private observation or six simulation inputs')
    seen = []
    check = j.sample
    def capture(meta,mem,regs):
        record = check(meta,mem,regs)
        seen.append(checked(mem))
        return record
    with patch.object(j,'sample',capture):
        j.observe(args)
    row, = seen
    return row


def geometry():
    p = z.job.profile()
    xs = z.job.moves()
    assert p.reference==p.manual==0 and z.job.Z==256 and xs[1]==30
    for n in range(16,52):
        a,b = xs[n-15:n-13]
        row = plan(n)
        assert (a,b)==(row['first']-1373,row['last']-1372)
    assert xs[38]==1158 and xs[86:89]==(2621,2651,2682)
    assert z.job.local.targets(p,(30,2665),(0,0),(256,256),live=(0,0))==(0,0)
    assert list(z.job.heights(p,(30,2666)))==[0]*2636+[-1]
    return dict(lastPublished=52,lastFull=101,lastZero=2665,firstNonzero=2666)


def writers(files):
    order = z.job.mesh.ordered
    order(files,'MoveQueue.cpp','bool MoveQueue::storeRepeat()', 'uint8_t index=writeIndex_;',
          'previousIndex(index);','PrintLine& a=slot(index);','a.flags=FLAG_REPEAT;',
          'void MoveQueue::extendLookahead()', 'uint8_t right=writeIndex_;', 'previousIndex(right);',
          'uint8_t left=right;', 'previousIndex(left);','uint16_t speed=tail.stepProfile.vMax;',
          'for (uint8_t need=4; ; ++need)', 'PrintLine& a=slot(left);',
          'const uint16_t limit=a.stepProfile.vMax;',
          'const uint32_t ceiling=HAL::U16SquaredToU32(speed<limit ? speed : limit);',
          'const uint32_t exit=suffix<ceiling ? suffix : ceiling;',
          'if ((a.joinFlags & FLAG_JOIN_GRID) && a.lookahead.gridExit()>=exit) break;',
          'if (count_<need) break;','if (need==4) a.lookahead.setSuccessorGain(suffix);',
          'a.lookahead.setGridExit(exit);','a.joinFlags |= FLAG_JOIN_GRID;',
          'speed=limit;', 'previousIndex(left);')
    order(files,'MotionPlanner.cpp','uint8_t index=queue.writeIndex();',
          'MoveQueue::previousIndex(index);','!tail.isEndSpeedFixed()', 'previous=&tail;',
          'if (queue.count()>=3)', 'previous->stepProfile.vEnd=exit;')
    order(files,'StepExecutor.cpp','uint32_t StepExecutor::finishQueuedSegment(',
          'uint16_t entry=queuedRate;', 'if (!(move.joinFlags & FLAG_JOIN_GRID))',
          'entry=PreparedQueuedProfile::continuationRate(', 'finishMove(move,true);',
          'initializeQueuedPath(*next);', 'return initializeQueuedEnergy(*next,entry)+anchor;')
    order(files,'SenseOffsetMinimum.h','bool publish(', 'move.joinFlags&=~FLAG_JOIN_FIRST_LAYER;',
          'if(unused_)', 'if(minimum_<0||', 'move.joinFlags|=FLAG_JOIN_FIRST_LAYER;')
    for key in ('.setGridExit(','.setSuccessorGain('):
        assert {k:s.count(key) for k,s in files.items() if key in s}=={'MoveQueue.cpp':1}
    z.writers(files)


def run(sources,report,*args):
    if not __debug__:
        raise ValueError('Enable assertions')
    a = prior.proof.load('JOINZ',report.read_bytes(),PIN)
    assert a['prior']==prior.CUT and a['scaleProof']==prior.SCALE
    assert a['at']==j.AT and a['start']==dict(x=30,y=0,z=256,correction=0,scale=0,cache=0)
    fixed = initial(args)
    assert fixed==47 and plan(fixed)['last']==2378 and plan(51)['last']==2500
    files = z.job.sense.sources(sources)
    writers(files)
    j.cut.scale.source(files)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=PIN,block=BLOCK,stableThrough=fixed,range=geometry(),
                grid=36,scale=0,first={n:plan(n) for n in (17,18,19)})


if __name__=='__main__':
    args = [Path(s).resolve() for s in sys.argv[1:]]
    print('WAIT_RXRASTERZ',json.dumps(run(*args),sort_keys=True))
