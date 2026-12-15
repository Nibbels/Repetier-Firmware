#!/usr/bin/env python3
"""Independent capacity observer versus tagged-ID deadlines, including ties."""
from collections import deque
from itertools import combinations, combinations_with_replacement
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/task0032'))
from uart_fifo2 import certify_fifo2
from g1_hot_dor import frozen_witness


def observer(initial, arrivals, releases):
    # Unlimited queue: never discard an excess ID or grant a wrong read credit.
    # Arrival events sort before release events at a shared cycle.
    queue=deque(initial)
    safe=len(queue)<=2
    events=[(t,0,n,i) for n,(t,i) in enumerate(arrivals)]
    events += [(t,1,n,i) for n,(t,i) in enumerate(releases)]
    for _,kind,_,i in sorted(events):
        if kind==0:
            queue.append(i)
            safe=safe and len(queue)<=2
        elif not queue or queue.popleft()!=i:
            return False
    return safe


def check(initial, arrivals, releases, expected=None):
    result=certify_fifo2(initial,arrivals,releases)
    assert result['sufficient']==observer(initial,arrivals,releases),(initial,arrivals,releases)
    if expected is not None:assert result['sufficient']==expected
    assert result['releaseProof'] is False
    return result


# Replay the 200 C DMS/Timer1/COMPB/OVF overrun against both observers.
hot_arrivals,hot_reads=frozen_witness()
assert check([],hot_arrivals,hot_reads,False)['firstFailedConstraint']['slackCycles']==-75

exhaustive=0
for q in range(3):
    initial=list(range(-q,0))
    for n in range(5):
        for times in combinations(range(6),n):
            arrivals=list(zip(times,range(n)))
            ids=initial+list(range(n))
            for m in range(len(ids)+1):
                for reads in combinations(range(8),m):
                    releases=list(zip(reads,ids[:m]))
                    if any(t<times[i] for t,i in releases if i>=0):continue
                    check(initial,arrivals,releases);exhaustive+=1
assert exhaustive==22327

# Repeated instants, unsafe initial capacity, invalid order and early reads.
ties=0
for q in range(4):
    initial=list(range(-q,0))
    for n in range(4):
        for times in combinations_with_replacement(range(3),n):
            arrivals=list(zip(times,range(n)))
            ids=initial+list(range(n))
            for m in range(len(ids)+1):
                for reads in combinations_with_replacement(range(4),m):
                    for sequence in (ids[:m],list(reversed(ids[:m]))):
                        check(initial,arrivals,list(zip(reads,sequence)));ties+=1

examples=[
    ('strict-before-third',[],[(0,0),(10,1),(20,2)],[(19,0),(21,1),(22,2)],True),
    ('equal-third',[],[(0,0),(10,1),(20,2)],[(20,0),(21,1),(22,2)],False),
    ('carry-two-late',[-2,-1],[(1,0),(11,1)],[(2,-2),(3,-1),(4,0),(12,1)],False),
    ('carry-two-valid',[-2,-1],[(2,0),(12,1)],[(1,-2),(3,-1),(4,0),(13,1)],True),
    ('carry-one-second-tie',[-1],[(1,0),(11,1)],[(11,-1),(12,0),(13,1)],False),
    ('next-read-not-tagged-read',[],[(0,0),(10,1),(20,2),(30,3)],[(19,0),(31,1),(32,2),(33,3)],False),
    ('completion-jitter',[],[(1,0),(11,1),(20,2)],[(20,0),(21,1),(22,2)],False),
    ('lost-id',[],[(0,0),(10,1),(20,2),(30,3)],[(25,0),(26,1),(31,3)],False),
    ('duplicate-read',[],[(0,0),(10,1),(20,2)],[(9,0),(19,0),(21,1)],False),
    ('unread-tail',[],[(0,0),(10,1)],[],True),
    ('initial-third',[-3,-2,-1],[],[],False),
    ('three-simultaneous',[],[(1,0),(1,1),(1,2)],[(1,0),(2,1),(3,2)],False),
    ('carry-release-before-two-ties',[-1],[(1,0),(1,1)],[(0,-1),(2,0),(3,1)],True),
    ('release-before-completion',[],[(2,0)],[(1,0)],False),
    ('unknown-read',[],[(1,0)],[(2,3)],False),
    ('too-many-reads',[],[(1,0)],[(2,0),(3,1)],False),
]
for name,initial,arrivals,releases,expected in examples:
    result=check(initial,arrivals,releases,expected)
    if name=='unread-tail':assert not result['allOfferedIdsRead']
    if name=='equal-third':assert result['firstFailedConstraint']['slackCycles']==0

invalid=[([],[(1,0),(0,1)],[]),([],[(0,0)],[(2,0),(1,1)]),
         ([0],[(1,0)],[]),([],[(True,0)],[]),([],[],[(-1,0)]),
         ([],[(1,'not-an-id')],[])]
for args in invalid:
    try:certify_fifo2(*args)
    except AssertionError:pass
    else:raise AssertionError(('accepted invalid trace contract',args))
print(f'FIFO2: {exhaustive} distinct-time, {ties} tied/invalid-ID histories, '
      f'{len(examples)} directed cases and {len(invalid)} contract guards PASS')
