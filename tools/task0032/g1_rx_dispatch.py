#!/usr/bin/env python3
"""Decompose observed delays on already verified, complete G1 captures.

Pass a phase, credit or joint motion .z, optionally followed by more of
these files. All times in CPU cycles. A UDR read still in the ISR handoff
is included in the backlog. The ledger counts innermost service only.
"""
from argparse import ArgumentParser
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import zlib


def costs(row, a, b):
    # Clip only after resolving nesting. A preempting ISR can cover the
    # whole requested interval and have the same clipped span as Timer1.
    intervals = [(s['start'],s['end'],s['vector']) for s in row['irqSpans']
                 if s['start'] < b and s['end'] > a]
    foreground = row['actualForeground']
    intervals.extend((s,e,0) for s,e in foreground['foregroundSlices'] if s < b and e > a)
    points = sorted({a,b} | {t for s,e,_ in intervals for t in (s,e) if a < t < b})
    result = Counter()
    for left,right in zip(points,points[1:]):
        spans = [(s,e,k) for s,e,k in intervals if s <= left and e >= right]
        assert spans
        start,end,owner = min(spans, key=lambda x:x[1]-x[0])
        assert all(s <= start < end <= e for s,e,_ in spans)
        if len(spans)>1:
            assert len(spans)==2 and all(x[2] for x in spans) and any(x[2]==17 for x in spans)
        result[str(owner)] += right-left
    assert sum(result.values()) == b-a
    return dict(result)


def inspect(row):
    rx = row['actualRx']
    fg = row['actualForeground']
    wire = rx['byteReads']
    commits = fg['rxCommittedReads']
    assert row['status']=='completed' and not rx['dorEvents'] and not rx['softwareRingRemainingBytes']
    assert len(wire)==len(commits)==rx['udrReads']==rx['offeredFrames']
    reads = [r['readComplete'] for r in wire]
    times = [r['cycle'] for r in commits]
    assert all(a < b for seq in (times,reads) for a,b in zip(seq,seq[1:]))
    assert all(r['id']==i and not r['status'] and r['value']==commits[i]['value']
               and r['complete'] < reads[i] < times[i] for i,r in enumerate(wire))
    minimum = min(w['complete']-r for r,w in zip(reads,wire[2:]))
    assert minimum>0
    worst = []
    for i, r in enumerate(reads[:-2]):
        if wire[i+2]['complete']-r != minimum:
            continue
        a = wire[i]['complete']
        worst.append(dict(index=i, complete=a, read=r, third=wire[i+2]['complete'],
                          irq=costs(row,a,r), mask=[(s,e) for s,e in fg['observedIclearIntervals'] if s<=a<e]))
    peak,negativeIndex = max((i+1-bisect_left(times,t),-i) for i,t in enumerate(reads))
    assert 0 < peak <= 255
    def outstanding(t):
        return bisect_left(reads,t)-bisect_left(times,t)
    heating = []
    for call in fg['completedCalls']['Extruder::manageTemperatures()']:
        a,b = call['start'],call['end']
        if a > times[-1]:
            continue
        left,right = bisect_left(times,a),bisect_left(times,b)
        assert left==right
        heating.append(dict(start=a,end=b,own=costs(row,a,b).get('0',0),
                            incoming=bisect_left(reads,b)-bisect_left(reads,a),
                            before=outstanding(a),after=outstanding(b),
                            peakWindow=(not left or times[left-1]<reads[-negativeIndex]) and
                                       (right==len(times) or reads[-negativeIndex]<=times[right])))
    return dict(minimum=minimum,worst=worst,peak=peak,peakAt=-negativeIndex,
                thermal=heating,bytes=len(wire),inputSha256=row['inputFrameSha256'])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('files',nargs='+',type=Path)
    a = parser.parse_args()
    for p in a.files:
        data = p.read_bytes()
        doc = json.loads(zlib.decompress(data))
        assert doc['releaseProof'] is False and len(doc['rows']) in (1,2)
        results = list(map(inspect,doc['rows']))
        print(json.dumps(dict(file=p.name,sha256=sha256(data).hexdigest(),elf=doc['elf'],
                              tested=doc['testedMerge'],results=results,releaseProof=False)), flush=True)
        del doc


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
