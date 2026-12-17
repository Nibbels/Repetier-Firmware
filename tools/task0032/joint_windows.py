"""Partition warm AVR epochs into foreground and disjoint interrupt intervals.

Each interval is half-open. These are measurements of declared inputs only.
Timer3 expiry is a separate path. No extrapolation to arbitrary IRQ arrivals.
"""
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import sys
from irq_pending import coverage, BOARDS

WINDOWS = (640,4096,16384,160000)
CASES = ('wire','pair','partial-up','slope','flat','slope64','flat64')


def busy(spans, end, size):
    """Exact maximum busy clocks over all starts, including carry-in."""
    # The integral of the indicator is piecewise linear. The extrema of
    # F(t+size)-F(t) include an endpoint or a breakpoint of either term.
    assert 0 < size <= end
    starts = [u for u,v in spans]
    prefix = [0]
    for u,v in spans:
        prefix.append(prefix[-1]+v-u)

    def integral(t):
        j=bisect_right(starts,t)-1
        return 0 if j<0 else prefix[j]+min(t,spans[j][1])-starts[j]

    peak = integral(size)
    for u,v in spans:
        for t in (u,v,u-size,v-size):
            if 0<=t<=end-size:
                peak=max(peak,integral(t+size)-integral(t))
    return max(peak,integral(end)-integral(end-size))


def analyze(row, board, case, *, pwm_target=64):
    fg=row['actualForeground']
    per=row['actualPeripherals']
    rx=row['actualRx']
    t0=per['timer0']
    assert pwm_target in (64, 95)
    assert per['initialState']['timer0Ocr']==[0, pwm_target]
    end=row['elapsedCycles']
    spans=fg['jointSpans']
    if 'irqSpans' in row:
        assert row['irqSpans']==spans
    assert spans and not row['releaseProof']
    assert [s['start'] for s in spans if not s['nested']]==sorted(s['start'] for s in spans if not s['nested'])
    split=coverage(row)
    count=Counter()
    own=Counter()
    worst=Counter()
    top=[]
    pos=0
    peak_t1=0
    admits=fg['interruptAdmissions']
    slices=fg['foregroundSlices']
    assert len(slices)==len(admits)+1
    while pos<len(spans):
        s=spans[pos]
        a,b,v=s['start'],s['end'],s['vector']
        assert not s['nested'] and 0<=a<b<=end
        k=len(top)
        assert slices[k]==[top[-1][1] if top else 0,a]
        assert (admits[k]['cycle'],admits[k]['vector'])==(a,v)
        top.append((a,b))
        count[v]+=1
        clocks=b-a
        pos+=1
        children=[]
        while pos<len(spans) and spans[pos]['nested']:
            m=spans[pos]
            assert v==17 and m['vector']!=17
            lo,hi,c=m['start'],m['end'],m['vector']
            assert a<=lo<hi<=b
            children.append((lo,hi))
            count[c]+=1
            clocks-=hi-lo
            own[c]+=hi-lo
            worst[c]=max(worst[c],hi-lo)
            pos+=1
        children.sort()
        assert all(y<=u for (x,y),(u,z) in zip(children,children[1:]))
        assert clocks>0
        own[v]+=clocks
        worst[v]=max(worst[v],clocks)
        if v==17:
            peak_t1=max(peak_t1,b-a)
    assert slices[-1]==[top[-1][1],end] and all(x<=y for x,y in slices)
    assert sum(own.values())+sum(y-x for x,y in slices)==end
    assert fg['ownCycles']+sum(own.values())==end
    assert set(count)=={17,21,22,23,25,26} and count[25]==rx['udrReads']==rx['offeredFrames']
    assert not rx['dorEvents'] and not rx['firmwareLossFlags'] and not rx['lostByteIds']
    assert rx['softwareRingConsumedBytes']==rx['udrReads']
    assert rx['fifo2Certificate']['sufficient']
    if case=='wire':
        assert row['receiveSchedule']['nominalOfferedBytesPerSecond']==20000
        assert row['receiveSchedule']['commentBytes']==1600 and rx['udrReads']==1728
    for bit,vec,label,first,spacing in ((1,23,'actualOverflowServices',16384,16384),
                                         (4,22,'actualPwmServices',64*(pwm_target+1),4096)):
        z=str(bit)
        calls=per[label]
        assert len(calls)==count[vec]==t0['occurrences'][z]
        assert t0['coalesced'][z]==0 and z not in t0['pending']
        assert [x['due'] for x in calls]==list(range(first,end+1,spacing))
        assert [(x['start'],x['end']) for x in calls]==[(x['start'],x['end']) for x in spans if x['vector']==vec]
        assert all(x['acknowledge']==x['start']+5 and x['due']<=x['start'] for x in calls)
    for v in (21,22,23):
        clears=[c for c in t0['clears'] if c['reason']=='vector-'+str(v)]
        assert len(clears)==count[v]
        assert [c['cycle'] for c in clears]==[x['start']+5 for x in spans if x['vector']==v]
    # COMPA is often deliberately masked while idle. Count only selected
    # instances and leave old matches/discards to the existing E clock model.
    assert per['elapsedMs']*125+per['fractionalRemainder']==count[23]*128
    assert len(per['watchdogResetInstructions'])==fg['thermalCompletions']
    assert per['stopCycle']==end
    windows=[busy(top,end,w) for w in WINDOWS]
    assert all(0<=c<=w for c,w in zip(windows,WINDOWS))
    return dict(wraps=split[0],pwm=split[1],split=split[2],bytes=rx['udrReads'],
                ovfAck=max(o['acknowledge']-o['due'] for o in per['actualOverflowServices']),
                pwmRearm=max(o['rearm']-o['due'] for o in per['actualPwmServices']),
                fifoSlack=rx['fifo2Certificate']['minimumObservedPairSlackCycles'],
                udr=rx['maximumFrameCompleteToUdrCycles'],mask=fg['maximumObservedIclearCycles'],
                peakStack=fg['stackObserved'], interruptedStack=max(r['stackBytes'] for r in admits),
                longestOwn=[worst[v] for v in sorted(worst)],inclusive17=peak_t1,
                observedBusy=windows,total=end,irq=sum(own.values()))


def summary(board,rows):
    maxima=('ovfAck','pwmRearm','mask','peakStack','interruptedStack','inclusive17','udr')
    sums=('wraps','pwm','split','bytes','irq','total')
    result={k:max(r[k] for r in rows) for k in maxima}
    result.update({k:sum(r[k] for r in rows) for k in sums})
    result.update({k:list(map(max,zip(*(r[k] for r in rows)))) for k in ('longestOwn','observedBusy')})
    result['fifoSlack']=min(r['fifoSlack'] for r in rows)
    print(board,len(rows),json.dumps(result,sort_keys=True),flush=True)


def self_test():
    for mask in range(256):
        active=[i for i in range(8) if mask>>i&1]
        parts=[(i,i+1) for i in active]
        for width in range(1,9):
            assert busy(parts,8,width)==max(sum(i<=t<i+width for t in active) for i in range(9-width))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    self_test()
    path=Path(sys.argv[1])
    for board in (sys.argv[2:] or BOARDS):
        assert board in BOARDS
        rows=[]
        for case in CASES:
            group=json.loads((path/(board+'.'+case+'.json')).read_bytes())
            assert len(group)==(2 if case=='wire' or (board=='RF2000-X44' and case=='pair') else 1)
            for row in group:
                observed=analyze(row,board,case)
                print(board,case,json.dumps(observed,sort_keys=True),flush=True)
                rows.append(observed)
        summary(board,rows)
