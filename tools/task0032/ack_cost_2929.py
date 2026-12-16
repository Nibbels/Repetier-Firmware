"""Disjoint G1 execution, foreground and interrupt time in each ACK window.

The budget column prices the same payload at 20,000 B/s. Only the recorded
schedule is measured. There is no counterfactual rescheduling or WCET here.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys

# Identify nested observed helpers by their entry/return events. No parent
# can be charged a second time for work already attributed to a child.
TOKENS = {
    'queue':'PrintLine::prepareQueueMove(',
    'checked':'MotionPlanner::prepareCheckedMove(',
    'look':'MotionPlanner::updateLookahead(',
    'extend':'MoveQueue::extendLookahead(',
    'geometry':'PrintLine::setSegmentGeometry(',
    'wait':'PrintLine::waitForFreeLine(',
    'xyz':'Printer::prepareDestinationSteps(',
    'modal':'stageModalCoordinate(',
    'extruder':'ExtrusionPlanner::prepareSteps(',
    'display':'UIDisplay::serviceDisplay(',
    'keys':'UIDisplay::slowAction(',
}


def cost(row):
    info=row['observedCostPartition']
    costs=info['exclusiveObservedCycles']
    start,end=info['firstWireStart'],info['lastAckReceived']
    n=len(row['commandExecutionCosts'])
    assert row['plannedOfferedBytesPerSecond']==20000 and row['inputBytes']==18*n
    assert n in (32,64)
    assert not row['actualPlanner']['coverage']['sawFull']
    marks=defaultdict(list)
    def mark(name,a,b,depth=0):
        if a<end and b>start:
            assert a<b
            marks[max(a,start)].append((name,depth,1))
            marks[min(b,end)].append((name,depth,-1))
    for k in row['irqSpans']:
        if not k['nested']:
            mark('irq',k['start'],k['end'])
    for k in row['commandExecutionCosts']:
        mark('g1',k['start'],k['end'])
    for cat,token in TOKENS.items():
        found=[v for k,v in row['actualForeground']['completedCalls'].items() if token in k]
        assert len(found)==1, token
        if cat not in ('display','keys'):
            assert len(found[0])==n*dict(xyz=3,modal=2).get(cat,1),cat
        for k in found[0]:
            mark(cat,k['start'],k['end'],k['depth'])
    marks.setdefault(start,[])
    marks.setdefault(end,[])
    tally=Counter()
    active={}
    last=start
    for t,events in sorted(marks.items()):
        if 'irq' in active:
            cat='irq'
        elif 'g1' in active:
            cat=max(active,key=active.get)
            assert cat not in ('display','keys')
        else:
            assert set(active)<=set(('display','keys'))
            cat=max(active,key=active.get) if active else 'other'
        tally[cat]+=t-last
        last=t
        for name,depth,d in sorted(events,key=lambda e:e[-1]):
            if d==1:
                assert name not in active
                active[name]=depth
            else:
                assert active.pop(name)==depth
    assert not active and sum(tally.values())==end-start==info['windowCycles']
    assert tally['irq']==costs['irq'] and tally['display']==costs['lcd'] and tally['keys']==costs['keys']
    work=sum(v for k,v in tally.items() if k not in ('irq','display','keys','other'))
    assert work==costs['g1Execution']
    budget=row['inputBytes']*800
    return dict(n=n,window=end-start,budget=budget,g1Total=work,
                maxQueue=row['actualPlanner']['coverage']['maximumCount'],**tally)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    for f in sys.argv[1:]:
        data,=json.loads(Path(f).read_bytes())
        out=cost(data)
        print(Path(f).name,json.dumps(out,sort_keys=True))
