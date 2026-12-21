"""Measure equal-distance speed changes in warm, initially empty G1 replays.

Pass ROOT (with Repetier/) and optionally --fixture CHECKOUT for fixed
tests and research/task0044-lookahead. Ideal service, no wire, parser, CPU
contention or hardware qualification. The first G1 is available immediately,
later delays start at the last successful admission. Full queues can stall
a producer. All strokes use E=X/25 and one unchanged F. Output is JSONL.

By default compare 70 constant-distance paths and 10 established controls.
Use --phases separately to shift the 16-short, 16-long X-block sequence
by every starting offset. The seventh case field is the left rotation
in G1. Only the alignment of the short and long commands changes.

Window metrics exclude the first and last fifth of X distance. At each
interior X edge compare the preceding and following k equal X intervals.
Relative change is abs(vLeft-vRight)/max(vLeft,vRight), equivalently the
absolute difference of the two durations divided by the greater duration.
Here rms, p99 and max are fractions. Compare like cases across runs. Keep
the independent duration, gap, zero-target, premature drain and E checks.
"""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import accumulate
import json
from math import ceil, sqrt
from pathlib import Path
import random
import sys
import tempfile
from unittest.mock import patch


HZ = 16_000_000
XY = 152.38
MM_PER_STEP = .0065625


def cases():
    # Equal count and equal distance. Vary only the distribution of lengths.
    shuffled = [8,32]*96
    random.Random(32).shuffle(shuffled)
    shapes = dict(uniform=[20]*192, alternating=[8,32]*96,
                  blocks=([8]*16+[32]*16)*6, sparse=[8,8,8,56]*48,
                  scattered=shuffled)
    schedules = [(3600,1100,0,0), (3600,4000,0,0), (3600,12000,0,0),
                 (600,20000,8,150000), (3600,4000,2,64000),
                 (3600,4000,2,80000), (6000,2500,16,150000)]
    for adv in (0,20):
        for feed,delay,every,pause in schedules:
            for name,deltas in shapes.items():
                assert len(deltas)==192 and sum(deltas)==3840
                yield (name,adv,feed,delay,every,pause), deltas
        for n,feed,delay,every,pause in [(16,3600,4000,2,64000),
                                         (16,3600,4000,2,80000),
                                         (38,600,20000,8,150000),
                                         (48,3600,1100,5,100000),
                                         (64,3600,1100,3,120000)]:
            yield (f'control{n}',adv,feed,delay,every,pause), [n]*96


def phases():
    period = [8]*16+[32]*16
    for advance in (0,20):
        for gap in (0,64000,80000):
            for rotation in range(32):
                key=('blocks',advance,3600,4000,2 if gap else 0,gap,rotation)
                lengths=(period[rotation:]+period[:rotation])*6
                assert len(lengths)==192 and sum(lengths)==3840
                yield key,lengths


def stimulus(key,deltas):
    _,adv,feed,delay,every,pause = key[:6]
    fields = [1,len(deltas),0,adv,10,10,0,0,0,0]
    for i,steps in enumerate(accumulate(deltas)):
        if i:
            fields.append(delay + (pause if every and not i%every else 0))
        x = steps*MM_PER_STEP
        # Absolute positions in the stock, calibrated host fixture.
        fields.extend((10+x,10,x/25,feed,steps))
    return ' '.join(map(str,fields))+'\n'


def instrument(text):
    # Remove synthetic queue occupiers. Retain all executor checks and
    # compare the requested X positions to the rounded primary steps.
    def replace(src,after):
        nonlocal text
        assert text.count(src)==1,src
        text=text.replace(src,after)
    replace('for (unsigned i=0;i<MOVE_CACHE_LOW;++i) ring.publishTask(QueueTask::Pause);','')
    replace('if (!i) leadX=x-x0step;',r'''
        unsigned expected;
        assert(std::scanf("%u",&expected)==1 && x-x0step==int(expected));
        if (!i) leadX=x-x0step;''')
    replace('assert(xyPulseRise[X_AXIS]==rises+1);',r'''
            assert(xyPulseRise[X_AXIS]==rises+1);
            std::printf("edge %u %llu %u\n",rises+1,
                        (unsigned long long)elapsedCpu,unsigned(StepExecutor::queuedRate));''')
    return text


def execute(root,fixture,inputs):
    # No capacity substitution, planner overlay or source writes.
    folder=fixture/'research/task0044-lookahead'
    sys.path.insert(0,str(folder))
    import trace_replay
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for directory in ('tests','research'):
            (tmp/directory).symlink_to(fixture/directory)
        (tmp/'Repetier').symlink_to(root/'Repetier')
        (tmp/'trace_replay.inc').write_text(instrument((folder/'trace_replay.inc').read_text()))
        with patch.multiple(trace_replay,ROOT=tmp,HERE=tmp):
            return trace_replay.replay((),schedules=inputs)


def windows(edges,k):
    comparisons=[]
    for i in range(k,len(edges)-k):
        left=edges[i]-edges[i-k]
        right=edges[i+k]-edges[i]
        comparisons.append(abs(left-right)/max(left,right))
    comparisons.sort()
    size=len(comparisons)
    assert size==len(edges)-2*k and size>0
    return dict(rms=sqrt(sum(v*v for v in comparisons)/size),
                p99=comparisons[ceil(.99*size)-1],maximum=comparisons[-1])


def audit(key,deltas,edges,rates,timed):
    n,net,reverse,drains,zeros,worst,duration=timed
    assert n==sum(deltas)==len(edges)==len(rates)
    assert net==round(n*MM_PER_STEP*256/25)
    assert reverse>=0 and drains>=0 and (key[1] or reverse==0)
    assert edges[-1]<=duration and rates[-1]==0
    assert zeros==rates[deltas[0]:-1].count(0)
    gaps=[b-a for a,b in zip(edges,edges[1:])]
    assert min(gaps)>0 and max(gaps[deltas[0]-1:])==worst
    # Explicit, one-based X edge positions. Both ends are included.
    lo,hi=ceil(n/5)-1,4*n//5-1
    inner=edges[lo:hi+1]
    return dict(case=key,x=n,net=net,reverse=reverse,drains=drains,
                zeros=zeros,innerZeros=rates[lo:hi+1].count(0),
                duration=duration,postFirstGap=worst,
                innerSpan=inner[-1]-inner[0],innerGap=max(gaps[lo:hi]),
                innerMmPerS=(hi-lo)*HZ/(XY*(inner[-1]-inner[0])),
                w8=windows(inner,8),w16=windows(inner,16))


def replay(root,fixture,phase_sweep):
    profiles=list(phases() if phase_sweep else cases())
    inputs=[stimulus(*p) for p in profiles]
    assert len(profiles)==len({key for key,_ in profiles})==len(set(inputs))==(192 if phase_sweep else 80)
    raw=execute(root,fixture,inputs)
    edges,rates,rows=[],[],[]
    for line in raw.splitlines():
        if line.startswith('edge '):
            seq,cycles,rate=map(int,line.split()[1:])
            assert seq==len(edges)+1
            edges.append(cycles)
            rates.append(rate)
        elif line.startswith('timed '):
            record=tuple(map(int,line.split()[1:]))
            rows.append(audit(*profiles[len(rows)],edges,rates,record))
            edges,rates=[],[]
    assert len(rows)==len(profiles) and not edges and not rates
    print(json.dumps(dict(planner=sha256((root/'Repetier/MotionPlanner.cpp').read_bytes()).hexdigest(),
                          schedules=sha256(''.join(inputs).encode()).hexdigest(),
                          cases=len(rows),releaseProof=False),sort_keys=True))
    for row in rows:
        print(json.dumps(row,sort_keys=True))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--fixture',type=Path)
    parser.add_argument('--phases',action='store_true')
    args=parser.parse_args()
    sys.dont_write_bytecode=True
    replay(args.root.resolve(),(args.fixture or args.root).resolve(),args.phases)
