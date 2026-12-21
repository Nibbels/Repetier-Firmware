"""Measure short-run rise limits with real repeat admission, no frozen pairs.

Pass a 4e487094 production checkout. Uses the Task0044 host, ideal timers,
no CPU or transport costs. A single foreground admission cannot overlap a tick.
Mode 0 with nonzero divisor limits the output per G1. Mode 1 keeps the prior
supply ceiling for the deep reset comparison. Mode 2 limits the upward
filter update once per sample window, with no change to publication.
Mode 3 eases the filter limit when the new sample is at least twice the
old estimate. Mode 4 eases it at 1.5 times (a control equal to fixed
1/4). Mode 5 raises the limit gradually above double the estimate.
Rate and sample are <=31250.
Each input has one 10 mm lead and 255 short positive X moves with extrusion.
"""

import sys
import tempfile
from itertools import product
from pathlib import Path
from unittest.mock import patch

ROOT=Path(sys.argv[1]).resolve()
HERE=ROOT/'research/task0044-lookahead'
sys.path.insert(0,str(HERE))
import trace_replay

# Probe only straight X. Predict the geometry, never force a pair. The real
# junction/packing check runs afterwards. Reset history at any ineligible G1.
LIMIT = """
    const uint16_t original=stepProfile.vMax;
    rawForTest=original;
    if (queuedEntries>=MoveQueue::capacity-8 && refill && refill==original &&
        supply.rate>primarySteps*8 && original==supply.rate+supply.rate/8) {
        ++deepForTest;
        if (methodForTest<2 && previousForTest && divisorForTest && original>previousForTest) {
            uint8_t idx=PrintLine::queue.writeIndex();
            MoveQueue::previousIndex(idx);
            const auto& a=PrintLine::queue.slot(idx);
            assert(a.stepProfile.vMax==previousForTest);
            const bool hold=holdForTest && !a.flags && a.dir==move.dir &&
                !memcmp(a.delta,move.delta,sizeof(a.delta));
            const uint16_t increment=hold ? 0 : std::max(1U,unsigned(previousForTest/divisorForTest));
            if (previousForTest+increment<original) {
                ++limitedForTest;
                stepProfile.vMax=previousForTest+increment;
            }
            heldForTest+=hold;
        }
        previousForTest=stepProfile.vMax;
    } else previousForTest=0;
    assert(stepProfile.vMax && stepProfile.vMax<=original);
"""

def sub(body, token, replacement):
    assert body.count(token)==1, token
    return body.replace(token,replacement)


def planner(body):
    key='struct ShortRun {'
    body=sub(body,key,'''
static unsigned divisorForTest,holdForTest,deepForTest,limitedForTest,heldForTest;
static uint16_t previousForTest,rawForTest;
static unsigned methodForTest,resetsForTest;
''' + key)
    key='        if (sample>rate) return rate+(sample-rate)/8;'
    body=sub(body,key,"""
        if (methodForTest>=2 && sample>rate && queued>=MoveQueue::capacity-8) {
            // Fixed filters use 1/4 to 1/128. Adaptive modes allow at
            // most a 1/4 increase during fast recovery, 1/16 otherwise.
            const bool recover=(methodForTest==3 && sample>=2U*rate) ||
                (methodForTest==4 && sample>=rate+(rate+1U)/2);
            const unsigned divisor=recover ? 4 : divisorForTest/8;
            unsigned cap=std::max(1U,unsigned(rate/divisor));
            if (methodForTest==5 && sample>2U*rate)
                cap=std::min(std::max(1U,unsigned(rate/4)),cap+(sample-2U*rate)/8);
            const unsigned change=std::min(unsigned((sample-rate)/8),cap);
            limitedForTest+=(change<unsigned((sample-rate)/8));
            return rate+change;
        }
""" + key)
    # For either output cap retain the original rate filter. Count when the
    # reduced maximum alone would invalidate the sample at high occupancy.
    key='    const bool deep=queued>=MoveQueue::capacity-8;'
    body=sub(body,key,key+"""
    assert(move.stepProfile.vMax<=rawForTest);
    if (deep && supply.count && supply.rate && supply.rate<rawForTest &&
        move.stepProfile.vMax<=supply.rate) ++resetsForTest;
    const auto admissionRate=methodForTest==1 ? rawForTest : move.stepProfile.vMax;""")
    body=sub(body,'supply.rate>=move.stepProfile.vMax','supply.rate>=admissionRate')
    key='    if (refill && refill<stepProfile.vMax) stepProfile.vMax=refill;'
    return sub(body,key,key+LIMIT)


def fixture(body):
    key='    unsigned slots=0'
    body=sub(body,key,r'''
    unsigned initial,offset,matched=0;
    assert(std::scanf("%u%u%u%u%u",&initial,&offset,&divisorForTest,&holdForTest,&methodForTest)==5);
    assert(n==256 && paced);
    unsigned ends[257]={};
    uint64_t edge[12001]={},worst=0;
''' + key)
    body=sub(body,'            if (distance>=5.f && distance<=45.f) {','''
            const auto j=xyPulseRise[X_AXIS];
            assert(j<12001 && elapsedCpu>edge[j-1]);
            edge[j]=elapsedCpu;
            if (j>ends[1] && j>1) worst=std::max(worst,elapsedCpu-edge[j-1]);
            if (distance>=5.f && distance<=45.f) {''')
    body=sub(body,'|| (paced && i>=20)','|| (paced && i>=1)')
    body=sub(body,'        if (paced && i>=20) {','        if (paced && i>=1) {')
    body=sub(body,'uint64_t(interval+(i%burst?0:pause))',
             'uint64_t((i<=16?initial:interval)+(i>16 && !((i+offset)%burst)?pause:0))')
    key='        lastE=c.E;'
    body=sub(body,key,'''        ends[i+1]=x-x0step;
        assert(ends[i+1]>ends[i]);
''' + key)
    key='        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;'
    body=sub(body,key,"""
        const unsigned predicted=heldForTest,slotBefore=ring.writeIndex();
""" + key + """
        if (heldForTest!=predicted && ring.writeIndex()==slotBefore) {
            uint8_t idx=ring.writeIndex();
            MoveQueue::previousIndex(idx);
            assert(ring.slot(idx).flags&FLAG_REPEAT);
            ++matched;
        }""")
    body=sub(body,'n==1000','n==256')
    key='        if (!limit) assert(xyPulseRise'
    return sub(body,key,r'''
        // Commands 64..191 (zero-based), 121 overlapping 8-G1 windows.
        // Compare velocity after one whole window step as well as after one G1.
        assert(ends[n]==xyPulseRise[X_AXIS] && worst>0);
        double speed[121]={},jump=0,jump8=0;
        for (unsigned i=0;i<121;++i) {
            const unsigned a=ends[64+i]+1,b=ends[72+i];
            speed[i]=double(F_CPU)*(b-a)/(double(scale[X_AXIS])*(edge[b]-edge[a]));
            if (i) jump=std::max(jump,std::fabs(speed[i]-speed[i-1]));
            if (i>=8) jump8=std::max(jump8,std::fabs(speed[i]-speed[i-8]));
        }
        std::printf("rise %u %u %u %u %u %u %u %u %u %u %u %llu %llu %.9f %.9f %u %u\n",
            divisorForTest,holdForTest,methodForTest,deepForTest,limitedForTest,heldForTest,packed,
            xyPulseRise[X_AXIS],unsigned(e),tool.reversePulses,empty-1,
            (unsigned long long)motionTicks,(unsigned long long)worst,jump,jump8,resetsForTest,matched);
''' + key)


def stimulus(trial,mode):
    dx,initial,interval,pause,advance,offset=trial
    data=[1,256,0,advance,10,10,0,interval,64,pause,initial,offset,*mode]
    pos=10
    for i in range(256):
        if i:
            if dx=='alternating':
                pos+=.05 if i%2 else .20
            elif dx=='blocks':
                pos+=.05 if ((i-1)//32)%2 else .20
            else:
                pos=10+i*dx
        data.extend((10+pos,10,pos*17.5/256,6000))
    return ' '.join(map(str,data))+'\n'


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    trials=list(product([.0625,.11,.20],[4000,8000],[1300,2500,4000,8000],[0,150000],[0,20],[0]))
    mixed=list(product(['alternating','blocks'],[4000,8000],[1300,2500,4000,8000],
                       [150000],[0,20],[1,17,31]))
    modes=[(0,0,0),*product([128,256,512,1024],[0,1],[0,1])]
    modes.extend((d,0,2) for d in (32,64,128,256,512,1024))
    modes.extend([(128,0,3),(128,0,4),(128,0,5)])
    filters=[m for m in modes if not m[0] or m[2]>=2]
    cases=[(t,modes) for t in trials]+[(t,filters) for t in mixed]
    jobs=[stimulus(t,m) for t,variants in cases for m in variants]
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        for folder in ('research','tests'):
            (tmp/folder).symlink_to(ROOT/folder)
        firmware=tmp/'Repetier'
        firmware.mkdir()
        for src in (ROOT/'Repetier').iterdir():
            dst=firmware/src.name
            if src.name=='MotionPlanner.cpp':
                dst.write_text(planner(src.read_text()))
            else:
                dst.symlink_to(src)
        (tmp/'trace_replay.inc').write_text(fixture((HERE/'trace_replay.inc').read_text()))
        with patch.multiple(trace_replay,ROOT=tmp,HERE=tmp):
            output=trace_replay.replay((),schedules=jobs)
    rows=[line.split()[1:] for line in output.splitlines() if line.startswith('rise ')]
    assert len(rows)==len(jobs)
    assert len(trials)==len(mixed)==96 and len(rows)==3456
    print('mm seed_us next_us pause_us L offset divisor hold method eligible limited held packed X E reverse drains ticks gap jump jump8 resetRisk matched')
    it=iter(rows)
    for trial,variants in cases:
        for mode in variants:
            row=next(it)
            assert len(row)==17 and tuple(map(int,row[:3]))==mode
            if not mode[0]:
                original=row
                assert row[4:6]==['0','0'] and row[-2:] == ['0','0']
            assert row[7:9]==original[7:9]
            if not int(row[4]):
                assert row[6:]==original[6:]
            if not mode[1]:
                assert not int(row[5])
            assert 0<=int(row[-1])<=int(row[5])
            if mode[2]>=2:
                assert not int(row[-2])
                if mode==(32,0,2):
                    quarter=row
                # Below 1.5x, the normal 1/8 update is already <= rate/16.
                # At or above it mode 4 uses the same limit as the 1/4 case.
                if mode[2]==4:
                    assert row[3:]==quarter[3:]
            elif not mode[2]:
                feedback=row
            elif not int(feedback[-2]):
                assert row[3:]==feedback[3:]
            else:
                assert int(row[-2])>0
            print(*trial,*row)


if __name__=='__main__':
    main()
