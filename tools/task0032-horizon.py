"""Probe the queue brake at a known number of remaining X steps.

Pass the production checkout at 4e487094 (or its input equivalent).
A temporary copy uses the real planner and the Task0044 ideal timer host.
No interrupt races, delivery costs, serial parser or mechanical model.
The gate changes only paceShortMove. Mode 0 is the existing policy,
1 skips that brake for 1/64 s, 2 adds up to two places for 1/32 s
after six fast arrivals, 3 uses a raw 32768-step threshold.
"""
from collections import Counter
from itertools import product
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(sys.argv[1]).resolve()
HERE = ROOT / 'research/task0044-lookahead'
sys.path.insert(0,str(HERE))
import trace_replay

# Ideal host only. No interrupts during this query. Exclude the pending
# interval and stop at any barrier. Only one long move can qualify.
RESERVE = """
static unsigned policyForTest, hitsForTest;
static bool longSlotForTest(MoveQueue& q) {
    uint8_t i=q.readIndex();
    for (unsigned j=0; j<q.count(); ++j,MoveQueue::nextIndex(i)) {
        const auto& m=q.slot(i);
        if ((m.flags&(FLAG_WARMUP|FLAG_BLOCKED|FLAG_QUEUE_TASK|FLAG_ABORT_AT_ENDSTOPS)) ||
            m.queueTaskId()!=QueueTask::None || !m.isStepProfileReady() ||
            !(m.joinFlags&FLAG_JOIN_HOST) || !m.stepProfile.vMax) return false;
        const int32_t n=m.delta[m.primaryAxis];
        if (n<=64) continue;
        const int32_t remaining=j ? n : m.stepsRemaining-(q.active()?1:0);
        const int32_t need=policyForTest==3 ? 32768 :
            1+((m.stepProfile.vMax-1)>>(policyForTest==2 ? 5 : 6));
        if (remaining>=need) return true;
        if (remaining>=0 && (m.flags&FLAG_REPEAT) && (j || !(m.flags&FLAG_REPEAT_DONE)) &&
            n>=need-remaining) return true;
    }
    return false;
}
"""

ADMISSION = """
    uint8_t pacedDepth=queuedEntries;
    if (policyForTest && queuedEntries && queuedEntries<MOVE_CACHE_LOW &&
        ordinaryHost && move.primaryAxis<=Y_AXIS && !move.isZMove() &&
        ShortRun::accepts(primarySteps) &&
        (policyForTest!=2 || (supply.count>=6 &&
          HAL::timeInMilliseconds()-supply.windowStart<=4U*supply.count)) &&
        longSlotForTest(PrintLine::queue)) {
        ++hitsForTest;
        pacedDepth=policyForTest==2 ? std::min(unsigned(MOVE_CACHE_LOW),queuedEntries+2U) :
            unsigned(MOVE_CACHE_LOW);
    }
"""

def sub(body, old, new):
    assert body.count(old)==1,old
    return body.replace(old,new)


def planner(body):
    key = 'static float paceShortMove('
    body = sub(body,key,RESERVE+key)
    key = '    uint16_t refill=0;'
    body = sub(body,key,ADMISSION+key)
    return sub(body,' / feedrate, queuedEntries);',' / feedrate, pacedDepth);')


def fixture(body):
    key = '    unsigned slots=0'
    body = sub(body,key,"""
    unsigned prefix,rest;
    assert(std::scanf("%u%u%u",&prefix,&rest,&policyForTest)==3);
    if (x0==1.f) {
        // Single-extruder travel for the two long stimuli.
        Printer::axisLengthMM[X_AXIS]=rest>33000 ? 245.f : 230.f;
        Printer::maxSoftEndstopSteps_[X_AXIS]=std::lround(Printer::axisLengthMM[X_AXIS]*XYAXIS_STEPS_PER_MM);
    }
    uint64_t leadEnd=0,previousX=0,maxGap=0,admit=0;
    unsigned risesAtStart=0;
""" + key)
    body = sub(body,'            if (distance>=5.f && distance<=45.f) {',"""
            (void)distance;
            if (risesAtStart && xyPulseRise[X_AXIS]==risesAtStart) leadEnd=elapsedCpu;
            if (risesAtStart && xyPulseRise[X_AXIS]>=risesAtStart) {
                if (previousX) maxGap=std::max(maxGap,elapsedCpu-previousX);
                previousX=elapsedCpu;
            }
            if (risesAtStart && xyPulseRise[X_AXIS]>risesAtStart) {""")
    body = sub(body,'|| (paced && i>=20)','|| (paced && i>=prefix)')
    body = sub(body,'        if (paced && i>=20) {',"""
        if (i==prefix) {
            assert(ring.count()==prefix);
            while (!ring.active() || ring.active()->stepsRemaining>int(rest)) tick();
            assert(ring.count()==prefix && ring.active()->stepsRemaining==int(rest));
            risesAtStart=x-x0step;
            admit=elapsedCpu;
        }
        if (paced && i>prefix) {""")
    body = sub(body,'i%burst','(i-prefix)%burst')
    body = sub(body,'n==1000','n==prefix+96')
    return sub(body,'        if (!limit) assert(xyPulseRise',r"""
        assert(leadEnd>admit && policyForTest<=3);
        std::printf("reserve %u %u %llu %llu %llu %u %u %u %u %u %u\n",
            policyForTest,hitsForTest,(unsigned long long)(leadEnd-admit),
            (unsigned long long)(motionTicks-leadEnd),(unsigned long long)maxGap,
            xyPulseRise[X_AXIS],unsigned(e),tool.reversePulses,empty-1,stops,valleys);
        if (!limit) assert(xyPulseRise""")


def stimulus(trial, mode):
    prefix,lead,following,rest,us,batch,pause,advance = trial
    x0 = 1 if lead>=216 else 10
    pos = 0
    data = [1,prefix+96,0,advance,x0,10,0,us,batch,pause,prefix,rest,mode]
    for i in range(prefix+96):
        pos += lead if not i else following if i<prefix else .05
        data.extend((x0+pos,10,pos/25,3600))
    return ' '.join(map(str,data))+'\n'


def trials():
    first = [(1,10,0,1520),(1,10,0,300),(2,10,5,1),(3,10,.05,1520)]
    held = first[:1]+[(1,10,0,380),(1,5,0,700),(1,20,0,1400),first[2],
                      (3,10,.05,1100),(2,10,2.5,50),(1,60,0,9000)]
    for lead,rest in [(216,32768),(216,32900),(235,35500)]:
        for us,pause in product([1800,3500,25000,50000],[0,150000,500000]):
            modes = (0,1,3) if rest==35500 else (0,3)
            yield 'raw',(1,lead,0,rest,us,16,pause,20),modes
    for case,us,pause in product([(1,216,0,32769),(1,216,0,1)],
                                 [1800,3500,25000,50000],[0,150000,500000]):
        yield 'long',(*case,us,16,pause,20),(0,1,2,3)
    delays = [(x,16,0) for x in (1800,4000,8000,15000,25000,50000)]
    delays += [(1800,2,150000),(1800,4,80000),(1800,8,150000),
               (15000,4,80000),(25000,2,150000),(4000,4,120000)]
    for case,delay in product(first,delays):
        yield 'initial',(*case,*delay,20),(0,1,2)
    for case,us,batch,gap,advance in product(held,[1300,2250,3500],[5,6,7,8,9,10,12,16],
                                           [40000,80000,120000,150000,200000,250000,500000],[0,20]):
        yield 'held',(*case,us,batch,gap,advance),(0,2)


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    series = list(trials())
    jobs = [stimulus(case,m) for _,case,modes in series for m in modes]
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        for folder in ('research','tests'):
            (tmp/folder).symlink_to(ROOT/folder)
        firmware = tmp/'Repetier'
        firmware.mkdir()
        for src in (ROOT/'Repetier').iterdir():
            dst = firmware/src.name
            if src.name=='MotionPlanner.cpp':
                dst.write_text(planner(src.read_text()))
            else:
                dst.symlink_to(src)
        (tmp/'trace_replay.inc').write_text(fixture((HERE/'trace_replay.inc').read_text()))
        with patch.multiple(trace_replay,ROOT=tmp,HERE=tmp):
            output = trace_replay.replay((),schedules=jobs)
    rows = [list(map(int,l.split()[1:])) for l in output.splitlines() if l.startswith('reserve ')]
    assert len(rows)==len(jobs)
    names = ('elapsed','gap','reverse','drains','zeros','valleys')
    summary = {}
    it = iter(rows)
    for group,case,modes in series:
        original = next(it)
        assert original[:2]==[0,0]
        for mode in modes[1:]:
            row = next(it)
            assert row[0]==mode and row[5:7]==original[5:7]
            if mode==3:
                assert bool(row[1])==(case[3]>32768)
            # A third published move is still eligible for lookahead updates.
            if case[0]<=2:
                assert row[2]==original[2]
            if not row[1]:
                assert row[2:]==original[2:]
            scores = summary.setdefault((group,mode),Counter())
            scores['pairs'] += 1
            scores["touched"] += bool(row[1])
            scores["total+"] += sum(row[2:4])>sum(original[2:4])
            scores["total-"] += sum(row[2:4])<sum(original[2:4])
            for i,name in zip((3,4,7,8,9,10),names):
                scores[name+'+'] += row[i]>original[i]
                scores[name+'-'] += row[i]<original[i]
            print(group,case,original,row)
    for key,scores in summary.items():
        print('pairs',key,dict(scores))


if __name__=='__main__':
    main()
