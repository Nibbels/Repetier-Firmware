#!/usr/bin/env python3
"""Compare RX costs in verified joint runs. All times are 16 MHz CPU cycles.

Read the last wire-to-ACK window for each short G1 load and all full blocks
of the comment train. Neither identifies a sustained rate for real jobs.
For failed trials use the separate first-loss observer.
"""
from argparse import ArgumentParser
from bisect import bisect_left, bisect_right
from collections import Counter
import json
from pathlib import Path
import zlib
import hashlib

from g1_combined_matrix import BOARDS, SHA, DIGEST, name, cases
from g1_service_pair import REFERENCE, REFERENCE_ZIP, ledger


class ServiceClock:
    """Integrate observed foreground slices, excluding whole IRQ spans."""
    def __init__(self, slices):
        self.xy = slices
        self.starts = []
        self.before = []
        total = end = 0
        for a,b in slices:
            assert end <= a <= b
            self.starts.append(a)
            self.before.append(total)
            total += b-a
            end = b

    def elapsed(self, t):
        k = bisect_right(self.starts,t) - 1
        if k < 0:
            return 0
        start,end = self.xy[k]
        return self.before[k] + min(t,end) - start


def intervals(slices, calls, commits):
    """Measure between successive tail publications *inside* the same visit.

    Exclude the first byte per visit. Never pair the previous binary command
    with a comment byte. Record the byte phase and any delayed foreground
    scheduling separately from the receiver's own costs.
    """
    clock = ServiceClock(slices)
    times = [c['cycle'] for c in commits]
    assert all(x < y for x,y in zip(times,times[1:]))
    visits = sorted(calls)
    assert all(x[1] <= y[0] for x,y in zip(visits,visits[1:]))
    slots = [Counter() for _ in range(8)]
    n = 0
    peak = 0
    for start,end in visits:
        i,j = bisect_left(times,start),bisect_left(times,end)
        assert 0 <= j-i <= 127
        n += j-i
        peak = max(peak,j-i)
        for k in range(max(109,i+1),j):
            phase = (k-108)%8
            assert commits[k]['value'] == b';xxxxxx\n'[phase]
            left,right = times[k-1],times[k]
            own = clock.elapsed(right)-clock.elapsed(left)
            assert 0 < own <= right-left
            slots[phase][own] += 1
    assert n == len(times)
    return dict(peakVisit=peak, intervals=sum(sum(c.values()) for c in slots), cyclesByPhase=slots)


def measure(x,r):
    assert x['status']==r['status']=='completed'
    fg = r['actualForeground']
    calls = fg['completedCalls']
    clock = ServiceClock(fg['foregroundSlices'])
    assert clock.elapsed(r['elapsedCycles'])==fg['ownCycles']
    if x['kind']=='load':
        totals = x['transport']
        cost = totals['charges']
        assert totals['binary']==1152 and not totals['comments']
        start = r['hostCredit']['commands'][0]['wireStart']
        end = r['hostCredit']['acknowledgements'][-1]['receivedAt']
        assert end-start==totals['ackCycles']==sum(cost.values())
        assert end-start-(clock.elapsed(end)-clock.elapsed(start))==cost['irq']
        def inside(prefix):
            events = [v for k,events in calls.items() if k.startswith(prefix)
                      for v in events if v['start']<end and v['end']>start]
            return dict(calls=len(events), cycles=sum(clock.elapsed(min(end,v['end']))-
                        clock.elapsed(max(start,v['start'])) for v in events))
        full = inside('pendingEmergency(')
        preview = inside('GCodeInput::serviceEmergencyInput(')
        assert full['cycles'] <= preview['cycles']==cost['emergencyPreview']
        # Final acknowledgement may precede the last command execution.
        # Measure all dispatches separately. Assign exclusive cycles to
        # the innermost observed named scope, including its unlisted callees.
        labels = {'Commands::executeGCode(':'dispatch',
                  'PrintLine::prepareQueueMove(':'queue',
                  'MotionPlanner::prepareCheckedMove(':'planner',
                  'PrintLine::setSegmentGeometry(':'geometry',
                  'PrintLine::waitForFreeLine(':'wait',
                  'MotionPlanner::updateLookahead(':'update',
                  'MoveQueue::extendLookahead(':'extend',
                  'stageModalCoordinate(':'coordinates',
                  'Printer::prepareDestinationSteps(':'destination',
                  'ExtrusionPlanner::prepareSteps(':'extrusion'}
        events = sorted((v['start'],v['end'],label)
                        for k,entries in calls.items() for prefix,label in labels.items()
                        if k.startswith(prefix) for v in entries)
        stack=[]
        own=Counter()
        hits=Counter()
        total=0
        for a,b,label in events:
            while stack and stack[-1][0]<=a:
                stack.pop()
            ticks=clock.elapsed(b)-clock.elapsed(a)
            if stack:
                assert b<=stack[-1][0] and label!='dispatch'
                own[stack[-1][1]]-=ticks
            else:
                assert label=='dispatch'
                total+=ticks
            own[label]+=ticks
            hits[label]+=1
            stack.append((b,label))
        assert sum(own.values())==total and min(own.values())>=0
        assert hits['dispatch']==hits['queue']==hits['planner']==64
        assert inside('Commands::executeGCode(')['cycles']==cost['g1Execution']
        return dict(ack=totals['accepted'],dispatch=totals['dispatch'],cost=cost,
                    allDispatch=total,exclusive=own,counts=hits,
                    full=full,preview=preview,fletcher=inside('BinaryFrame::validChecksum('))
    assert x['kind']=='long' and r['case']=='long'
    visits = [(v['start'],v['end']) for v in calls['GCodeInput::readFromSerial()']]
    t = r['actualRx']['byteReads'][108]['readComplete']
    end = fg['rxCommittedReads'][-1]['cycle']
    stats = intervals(fg['foregroundSlices'],visits,fg['rxCommittedReads'])
    assert stats['intervals']>0
    early = 0
    for h in calls['Extruder::manageTemperatures()']:
        if not t < h['start'] < end:
            continue
        keys = min(v['start'] for k,events in calls.items() if k.startswith('UIDisplay::slowAction(')
                   for v in events if v['start'] >= h['end'])
        between = [(a,b) for a,b in visits if h['end']<=a and b<=keys]
        assert len(between)<=1
        early += len(between)
    return dict(early=early,backlog=x['transport']['udrToCommitBacklog'],**stats)


def paired(old,new):
    a=ledger(old,REFERENCE,REFERENCE_ZIP)
    b=ledger(new,SHA,DIGEST)
    result=[]
    for job,x,y in zip(cases(),a,b,strict=True):
        if job[1] not in ('load','long'):
            continue
        assert x['transport']['inputSha256']==y['transport']['inputSha256']
        def side(folder,row,sha,expected):
            raw=(folder/name(job)).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==row['captureSha256']
            d=json.loads(zlib.decompress(raw))
            assert (d['testedMerge'],d['archiveSha256'])==(sha,expected)
            assert len(d['rows'])==1+int('alternateOrder' in row)
            costs=[measure(row,r) for r in d['rows']]
            assert costs[0]==costs[-1]
            return costs[0]
        lhs=side(old,x,REFERENCE,REFERENCE_ZIP)
        rhs=side(new,y,SHA,DIGEST)
        if job[1]=='load':
            assert rhs['ack']>lhs['ack'] and rhs['dispatch']>lhs['dispatch']
            assert (lhs['preview']['calls'],rhs['preview']['calls'])==(129,129)
            assert lhs['full']['calls'] in (3,4) and rhs['full']['calls'] in (3,4)
            assert lhs['fletcher']['calls']==rhs['fletcher']['calls']==77
            # Page phase can change the number of LCD visits over these 64 G1.
            # Preserve both directions of the measured change, in CPU cycles.
            lcd_delta={'RF1000':(1508,1691),'RF2000':(-12,48),
                       'RF2000v2':(-12,48),'RF2000-X44':(-12,-12)}
            assert rhs['cost']['lcd']-lhs['cost']['lcd']==lcd_delta[job[0]][job[2]=='off']
            for side_result in (lhs,rhs):
                # 64 * 18 bytes at 20 kB/s, 16 MHz, no IRQ or parsing yet.
                assert side_result['allDispatch']>64*18*800
        else:
            assert (lhs['early'],rhs['early'])==(5,5)
            assert rhs['backlog']<=lhs['backlog']
            for side_result,expected in ((lhs,(137,159)),(rhs,(62,146))):
                cycles=[k for c in side_result['cyclesByPhase'] for k in c]
                assert (min(cycles),max(cycles))==expected
        result.append(dict(job=name(job),before=lhs,after=rhs))
    assert len(result)==len(BOARDS)*4
    return dict(reference=REFERENCE,candidate=SHA,results=result,releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--reference',type=Path,required=True)
    ap.add_argument('--current',type=Path,required=True)
    args=ap.parse_args()
    print(json.dumps(paired(args.reference.resolve(),args.current.resolve()),indent=2))
