#!/usr/bin/env python3
"""Check overflow, PWM, USART and IRQ timing in the verified mixed XE captures.

Report observed sliding windows, including partially overlapping interrupts.
The capture covers a warm epoch with a known prescaler phase. It gives no
arbitrary-phase bound. Compare A matches can accumulate while E is disarmed.
"""
import argparse
from bisect import bisect_right
from collections import Counter
import hashlib
import json
from pathlib import Path
from g1_ratio_matrix import BOARDS,DIGEST,SHA


def peak(spans,limit,width):
    # For piecewise constant occupancy the right boundary can be moved to
    # an IRQ end or the left boundary to an IRQ start without losing time.
    starts=[]
    sums=[]
    total=0
    for a,b in spans:
        starts.append(a)
        sums.append(total)
        total+=b-a

    def before(t):
        k=bisect_right(starts,t)-1
        if k<0:
            return 0
        return sums[k]+min(t,spans[k][1])-spans[k][0]

    candidates={0,limit-width}
    for a,b in spans:
        candidates.add(a)
        candidates.add(b-width)
    return max(before(t+width)-before(t) for t in candidates if 0<=t<=limit-width)


def check(r,rx_count=2304):
    per=r['actualPeripherals']
    end=r['elapsedCycles']
    assert per['initialState']['timer0Counter']==per['initialState']['sharedTimerPrescalerPhase']==0
    assert not any(per['pendingTicks'].values()) and not per['releaseProof']
    timer=per['timer0']
    spans=r['irqSpans']
    top=sorted((s['start'],s['end']) for s in spans if not s['nested'])
    assert all(0<=a<b<=end for a,b in top)
    assert all(b<=c for (_,b),(c,_) in zip(top,top[1:]))
    assert sum(b-a for a,b in top)+r['actualForeground']['ownCycles']==end
    def validate(entries,vector,bit):
        assert len(entries)==timer['occurrences'][str(bit)]
        assert timer['coalesced'][str(bit)]==0
        assert [(a['start'],a['end']) for a in entries]==sorted(
            (v['start'],v['end']) for v in spans if v['vector']==vector)
        assert [(e['due'],e['acknowledge'],'vector-'+str(vector)) for e in entries]==[
            (e['firstPending'],e['cycle'],e['reason']) for e in timer['clears'] if e['bit']==bit]
        assert all(e['vector']==vector and e['due']<=e['start']<e['acknowledge']<e['end']
                   for e in entries)
    ovf=per['actualOverflowServices']
    pwm=per['actualPwmServices']
    validate(ovf,23,1)
    validate(pwm,22,4)
    assert [v['due'] for v in ovf]==list(range(16384,end+1,16384))
    assert [v['due'] for v in pwm]==list(range(4160,end+1,4096))
    delay=max(v['acknowledge']-v['due'] for v in ovf)
    rearm=max(v['rearm']-v['due'] for v in pwm)
    assert delay<16384 and rearm==per['maximumObservedPwmRearmCycles']<4032
    assert all(v['acknowledge']<v['rearm']<v['end'] for v in pwm)
    a=[s for s in timer['clears'] if s['bit']==2]
    action=Counter(v['reason'] for v in a)
    assert set(action)=={'vector-21','W1C'}
    assert action['vector-21']==len(r['extrusion']['timer0'])
    assert timer['occurrences']['2']==len(a)+timer['coalesced']['2']+int('2' in timer['pending'])
    rx=r['actualRx']['byteReads']
    assert len(rx)==rx_count
    slack=min(rx[i+2]['complete']-b['readComplete'] for i,b in enumerate(rx[:-2]))
    assert slack==r['actualRx']['fifo2Certificate']['minimumObservedPairSlackCycles']>0
    assert not r['actualRx']['lostByteIds']
    return dict(case=r['case'],board=r['board'],overflows=len(ovf),wrapToAck=delay,
                pwm=len(pwm),pwmToRearm=rearm,slack=slack,compareA=dict(
                    activeServices=action['vector-21'],writeToClear=action['W1C'],
                    coalesced=timer['coalesced']['2']),
                irqBusy={str(n):peak(top,end,n) for n in (640,4096,16384,160000)})


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert peak([(0,3),(5,11),(12,13)],15,9)==7
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args()
    out=args.work/'services.json'
    out.unlink(missing_ok=True)
    root=json.loads((args.work/'summary.json').read_bytes())
    assert root['testedMerge']==SHA and root['archiveSha256']==DIGEST and not root['releaseProof']
    assert len(root['cases'])==16
    assert {(c['board'],c['timing'],c['mode']) for c in root['cases']}=={
        (b,t,m) for b in BOARDS for t in ('ratios','bursts') for m in ('on','off')}
    results=[]
    for case in root['cases']:
        suffix=case['timing']+'-'+case['mode']
        path=args.work/(case['board']+'-'+suffix+'.json')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==case['captureSha256']
        doc=json.loads(path.read_bytes())
        assert doc['testedMerge']==SHA and doc['archiveSha256']==DIGEST and not doc['releaseProof']
        assert len(doc['rows'])==case['orders']
        for row in doc['rows']:
            assert row['board']==case['board'] and row['case']=='xe-eight-128-'+suffix
            result=check(row)
            result['tie']=row['actualTx'].get('emptyCompletionStore')
            results.append(result)
            print(result,flush=True)
        del row,doc
    assert len(results)==17
    out.write_text(json.dumps(dict(testedMerge=SHA,releaseProof=False,rows=results),indent=2)+'\n')


if __name__=='__main__':
    main()
