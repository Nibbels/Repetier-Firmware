"""Attribute backlogs in a checked RF2000 capture to actual foreground spans.

Run on the unmodified output of an already verified sweep. Only successful
captures carry call spans. A loss prefix stops before the failing store.
"""
from bisect import bisect_left
from pathlib import Path
import json
import sys
import zlib


def analyze(path):
    doc = json.loads(zlib.decompress(path.read_bytes()))
    row, = doc['rows']
    assert doc['board'] == 'RF2000' and doc['kind'] == 'sweep'
    success = row['status'] == 'completed'
    if success:
        wire = row['actualRx']['byteReads']
        foreground = row['actualForeground']
        tail = foreground['rxCommittedReads']
        assert len(wire) == len(tail) == 10108
    else:
        assert row['status'] == 'rx-loss'
        loss = row['loss']
        wire, tail = loss['reads'], loss['consumed']
        assert loss['flags'] == 1 and not loss['drops'] and len(wire)-len(tail) in (128, 256)
    arrival = [b['readComplete'] for b in wire]
    freed = [v['cycle'] for v in tail]
    for sequence in (arrival, freed):
        assert all(x < y for x, y in zip(sequence, sequence[1:]))
    assert all(t > a for a, t in zip(arrival, freed))
    assert all(b['start'] == 122*16000 + i//4*3200 + i%4*640
               for i, b in enumerate(wire[108:]))
    levels = [i+1-bisect_left(freed, t) for i, t in enumerate(arrival)]
    peak = max(range(108, len(wire)), key=levels.__getitem__)
    last = max((i for i in range(108, peak+1) if levels[i] == 1), default=None)
    summary = dict(source=str(path), status=row['status'], peak=levels[peak],
                   comment=peak-107, at=arrival[peak],
                   busyCycles=None if last is None else arrival[peak]-arrival[last],
                   bins25ms=[max(levels[i:i+500]) for i in range(108, len(wire), 500)])
    if last is not None:
        upper = bisect_left(freed, arrival[peak])
        stamps = [arrival[last], *freed[last:upper], arrival[peak]]
        summary.update(arrivals=peak-last+1, commits=upper-last,
                       longestGap=max(b-a for a, b in zip(stamps, stamps[1:])))
        assert summary['arrivals']-summary['commits'] == summary['peak']
    if doc.get('modelOnly'):
        summary.update(modelOnly=True, simulatedVisit=doc['simulatedVisit'])
    if not success:
        assert levels[-1] == len(wire)-len(tail)
        return summary
    calls = foreground['completedCalls']['Extruder::manageTemperatures()']
    summary['thermal'] = []
    for call in calls:
        if not arrival[108] <= call['start'] < arrival[-1]:
            continue
        slot = bisect_left(freed, call['start'])
        a, b = freed[slot-1], freed[slot]
        assert a <= call['start'] < call['end'] <= b
        pos = bisect_left(arrival, b)-1
        summary['thermal'].append(dict(start=call['start'], end=call['end'],
                                       gap=b-a, beforeFree=levels[pos]))
    return summary


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    for name in sys.argv[1:]:
        print(json.dumps(analyze(Path(name))), flush=True)
