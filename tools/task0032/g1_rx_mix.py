"""Charge the complete 500 ms RF2000 comment window in verified sweeps.

Use the bound meter and its successful capture. Include each IRQ once
and exclude those intervals from all foreground scopes. Compare absolute
costs, not hypothetical savings from deleting a service.
"""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import sys
import zlib


def charge(r):
    from g1_rx_cost import ServiceClock
    lo = 122 * 16000
    hi = lo + 8000000
    assert r['status'] == 'completed' and r['elapsedCycles'] >= hi
    wire = r['actualRx']['byteReads'][108:]
    assert len(wire) == 10000 and bytes(x['value'] for x in wire) == b';xxxxxx\n'*1250
    assert all(x['start'] == lo + i//4*3200 + i%4*640 for i,x in enumerate(wire))
    costs = Counter()
    for irq in r['irqSpans']:
        duration = max(0, min(hi, irq['end']) - max(lo, irq['start']))
        costs[irq['vector']] += duration
        if irq['nested']:
            assert irq['vector'] != 17
            costs[17] -= duration
    fg = r['actualForeground']
    clock = ServiceClock(fg['foregroundSlices'])
    assert clock.elapsed(r['elapsedCycles']) == fg['ownCycles']
    front = clock.elapsed(hi) - clock.elapsed(lo)
    assert sum(costs.values()) + front == hi-lo and min(costs.values()) >= 0
    scopes = {'GCodeInput::readFromSerial(':'read', 'GCodeInput::serviceEmergencyInput(':'preview',
              'serviceTransportFailure(':'transport', 'Commands::serviceStrainGauge(':'gauge',
              'Extruder::manageTemperatures(':'temperature', 'UIDisplay::slowAction(':'panel'}
    events = []
    for name, calls in fg['completedCalls'].items():
        for prefix, label in scopes.items():
            if name.startswith(prefix):
                events.extend((max(lo,c['start']),min(hi,c['end']),label) for c in calls
                              if c['end']>lo and c['start']<hi)
    totals, count = Counter(), Counter()
    prev = lo
    for start, end, label in sorted(events):
        assert prev <= start < end, (prev,start,end,label)
        prev = end
        count[label] += 1
        totals[label] += clock.elapsed(end)-clock.elapsed(start)
    totals['other'] = front - sum(totals.values())
    assert min(totals.values()) >= 0 and set(scopes.values()) <= set(count)
    return dict(front=front, irq=costs, foreground=totals, calls=count)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    arg.add_argument('meter', type=Path)
    arg.add_argument('capture', type=Path)
    a = arg.parse_args()
    sys.path.insert(0, str((a.meter/'tools/task0032').resolve()))
    from g1_combined_matrix import SHA, DIGEST
    doc = json.loads(zlib.decompress(a.capture.read_bytes()))
    assert doc['testedMerge'] == SHA and doc['archiveSha256'] == DIGEST
    assert doc['board'] == 'RF2000' and doc['kind'] == 'sweep' and not doc['releaseProof']
    row, = doc['rows']
    print(json.dumps(dict(sha=SHA, elf=doc['elf'], releaseProof=False, **charge(row))))
