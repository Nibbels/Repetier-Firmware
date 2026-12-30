"""X44 #2995. UDRE and RX at the last open instruction before CLI."""
from collections import Counter
from bisect import bisect_right
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activequiet as quiet, wait_activewire as wire

FRAME = quiet.STEP


def interval(phase,late=1,tx=84):
    """Possible RX offsets after TX selection for one phase, excluding RX ties."""
    if (type(phase) is not int or not 0<=phase<FRAME or
            type(late) is not int or not 0<=late<=235 or
            type(tx) is not int or not 1<=tx<=84):
        raise ValueError('Bad phase or service window')
    lo,hi = max(1,phase-late),min(tx,phase)
    return (lo,hi) if lo<=hi else None


def last():
    """No earlier TX, B, O or Timer3 at six preceding openings."""
    # Six instructions cost 7. A and RX can win at most once per opening.
    assert (quiet.A,quiet.R,quiet.SPACING,FRAME)==(233,82,2470,640)
    span = 7+6*233
    assert span<2470
    span = 7+233+5*82
    assert span==650
    assert 3+(span+84-1)//FRAME==4
    # After the last free opening no RX is pending. With an RX at all,
    # even the earliest target end would be too late.
    assert (span+84-1)//FRAME==1
    assert 7+233+82+84<1+FRAME
    # Either the jump was free or A won there after a free comparison.
    return (2-1,3+233-1)


def covered():
    """Sufficient offsets for each full cut, retaining the per-row timer floor."""
    assert last()==(1,235)
    table = {}
    for key,row in wire.envelopes().items():
        tx = int(key.split('/')[1])
        outcomes = [interval(k,tx=tx) for k in range(FRAME)]
        possible = [k for k,x in enumerate(outcomes) if x]
        assert possible==list(range(1,tx+2))
        left = [k for k in possible if outcomes[k][0]+2*FRAME<row['lateThird']]
        assert left==list(range(1,len(left)+1))
        table[key] = dict(timer=row['lateTimer'],possible=len(possible),open=len(left))
    return table


def packets(d):
    """Replay the actual max(previous end, credited LF + frame) rule and pauses."""
    credits = dict(d['acknowledgements'])
    start = previous = d['packets'][0][1]
    result = {}
    for n,b,e in d['packets']:
        release = start if n<20 else credits[n-5]+FRAME
        pause = 16000*d['ms'] if n==238 else 0
        assert b==max(previous,release)+pause and e>b and (e-b)%FRAME==0
        if n==15 or b>previous:
            origin = n
        for i,k in enumerate(range(b+FRAME,e+1,FRAME),1):
            result[k] = (n,i,origin,b)
        previous = e
    seen = [r[0] for r in d['reads'] if start<r[0]<=previous]
    assert list(result)==seen and len(seen)==5666
    return result


def compare(d,sent):
    """Scan all continuous shift handoffs, independent of the actual CLI visits."""
    packet = packets(d)
    events = list(packet)
    begin = d['packets'][0][1]
    grouped = Counter()
    hits = []
    for i,((_,c),(write,end)) in enumerate(zip(sent,sent[1:])):
        if not begin<=c<events[-1] or write>=c:
            continue
        assert end==c+FRAME
        j = bisect_right(events,c)
        x = events[j]
        n,k,origin,b = packet[x]
        phase = (b-c)%FRAME
        assert (x-c)%FRAME==phase
        grouped['all'] += 1
        if not phase:
            grouped['same'] += 1
        for late,label in ((1,'jump'),(235,'jumpOrA')):
            if interval(phase,late) is not None:
                grouped[label] += 1
                if x-c<=84+late:
                    grouped[label+'Time'] += 1
                    if late==1:
                        hits.append((n,k,origin,x-c,c))
    return dict(counts=grouped,hits=hits)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    print(json.dumps(dict(bounds=covered(),late=last(),conditional=True,releaseProof=False,
                          runHistory=False,unconditionalPairReduction=0),sort_keys=True))
