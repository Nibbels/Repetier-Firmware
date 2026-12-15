"""Reproduce an observed RF2000 RX loss and retain its partial CPU timeline.

Use the same bound sweep observer, archive, evidence and original .z.
The stop is the first loss store, even inside Timer1. Never charge the
unobserved ISR suffix or double count its nested interrupt work.
"""
from bisect import bisect_left
from collections import Counter
import json
from pathlib import Path
import sys
import zlib


def capture(meter, archive, evidence, original, out, mode, feed, offset):
    sys.path.insert(0, str((meter/'tools/task0032').resolve()))
    import g1_combined_sweep as sweep
    assert not out.exists()
    setup = sweep.Sweep.setup
    snapshots = []

    def observe(work, fg, spans, *args):
        setup(work, fg, spans, *args)
        store = fg.mesh_service.store

        def watch(*params):
            try:
                return store(*params)
            except sweep.RxStop as stop:
                clock, end = fg.clock, stop.args[0]['cycle']
                assert clock.vector in (17, 25) and clock.rx_active is not None
                assert fg.slices[-1][1] == clock.entry
                timeline = spans + [dict(vector=clock.vector, start=clock.entry,
                                         end=end, nested=False)]
                if clock.vector == 17:
                    for vector, records in ((21, clock.records), (25, clock.rx_records),
                                            (26, clock.tx_records), (None, clock.peripheral_records)):
                        for r in records:
                            timeline.append(dict(vector=vector or r['vector'], start=r['start'],
                                                 end=r['end'], nested=True))
                    timeline.append(dict(vector=25, start=clock.rx_active['start'], end=end, nested=True))
                calls = [(r['start'], r['end'], v['name']) for v in fg.calls.values()
                         for r in v['completed']]
                calls.extend((r['start'], end, fg.calls[r['function']]['name']) for r in fg.active)
                snapshots.append(dict(foreground=fg.slices, irqs=timeline, calls=calls, end=end))
                raise

        fg.mesh_service.store = watch

    sweep.Sweep.setup = observe
    sys.argv = ['sweep', '--archive', str(archive), '--evidence', str(evidence), '--advance', mode,
                '--feed', feed, '--offset', offset, '--out', str(out)]
    sweep.main()
    assert zlib.decompress(out.read_bytes()) == zlib.decompress(original.read_bytes())
    snap, = snapshots
    doc = json.loads(zlib.decompress(out.read_bytes()))
    loss = doc['rows'][0]['loss']
    assert loss['cycle'] == snap['end'] and loss['flags'] == 1 and not loss['drops']
    print(json.dumps(measure(snap, loss), sort_keys=True))


def measure(snap, loss):
    """Last empty ring to UDR completion of the first rejected byte."""
    wire = [x['readComplete'] for x in loss['reads']]
    freed = [x['cycle'] for x in loss['consumed']]
    assert all(a < b for a, b in zip(wire, freed))
    for seq in (wire, freed):
        assert all(a < b for a, b in zip(seq, seq[1:]))
    before = [i-bisect_left(freed, t) for i, t in enumerate(wire)]
    assert min(before) == 0 and max(before[:-1]) < before[-1] == 255
    empty = max(i for i, n in enumerate(before) if not n)
    assert empty >= 108
    start, end = wire[empty], wire[-1]
    assert end < snap['end'] and freed[-1] < end
    top = [r for r in snap['irqs'] if not r['nested']]
    fg = snap['foreground']
    assert len(top) == len(fg) and top[-1]['end'] == snap['end']
    cursor = fg[0][0]
    assert cursor <= start
    for (a, b), irq in zip(fg, top):
        assert cursor == a <= b == irq['start'] < irq['end']
        cursor = irq['end']

    def clip(a, b):
        return max(0, min(b, end)-max(a, start))

    ticks = Counter()
    parent = None
    children = []
    for r in snap['irqs']:
        a, b = r['start'], r['end']
        if r['nested']:
            assert parent['vector'] == 17 and parent['start'] <= a < b <= parent['end']
            ticks[17] -= clip(a, b)
            children.append((a, b))
        else:
            parent = r
        ticks[r['vector']] += clip(a, b)
    children.sort()
    assert all(x[1] <= y[0] for x, y in zip(children, children[1:]))
    slices = [(a, b) for a, b in fg if clip(a, b)]
    own = sum(clip(a, b) for a, b in slices)
    assert min(ticks.values()) >= 0 and own + sum(ticks.values()) == end-start

    labels = ('GCodeInput::readFromSerial(', 'GCodeInput::serviceEmergencyInput(',
              'Commands::serviceStrainGauge(', 'Extruder::manageTemperatures(')
    spans = sorted((a, b, name) for a, b, name in snap['calls']
                   if clip(a, b) and name.startswith(labels))
    assert all(x[1] <= y[0] for x, y in zip(spans, spans[1:]))
    costs = Counter()
    for a, b, name in spans:
        costs[name] += sum(clip(max(a, x), min(b, y)) for x, y in slices)
    assert sum(costs.values()) <= own
    costs['other'] = own - sum(costs.values())
    return dict(start=start, end=end, elapsed=end-start, arrivals=len(wire)-empty,
                commits=len(freed)-empty, foreground=own, services=costs,
                exclusiveIRQ=ticks, releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    capture(*map(Path, sys.argv[1:6]), *sys.argv[6:])
