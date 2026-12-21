"""Read the last 25 X steps of the RF1000 burst +500 us rise window.

Arguments: ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT raw|full. Same
validated inputs and full frame path as task0032-rise-window.py. Add
observations of X, physical E STEP/DIR, Timer0 A, signed base and lead.
Absolute times are CPU cycles. X counts denote completed rising edges.
The tail reports X [rate, gain, maximum, remaining, depth] and base/lead/E
[base, lead, net, pending]. Keep the last 40 admission profiles and the
preceding changes to lead to explain the final pressure state. The split
window covers entry into N233. Depth is the prepare snapshot used for the
move cap. RecordDepth is read later by recordSupply.
"""
import argparse
from bisect import bisect_left
from itertools import accumulate
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch


def trace(clock, pl):
    class Timer(clock):
        def __init__(self, c):
            self.events = []
            self.pressure = []
            super().__init__(c)

        def write(self, address, value):
            c = self.cpu
            if address == self.output + 2:
                p = c.get(self.queue, 2)
                assert p
                self.pressure.append(dict(cycle=c.cy, x=len(self.x_edges),
                    rate=c.get(self.queued_peak, 2), gain=c.get(p+pl.ADVANCE, 2),
                    maximum=c.get(p+pl.V_MAX, 2), remaining=c.get(p+pl.REMAINING, 4),
                    pending=c.symget('Printer::extrusionOutput', 2, signed=True)))
            if address == 0x22:
                if (value ^ c.get(address)) & 0x40:
                    self.events.append((c.cy, 'DIR', 1 if value & 0x40 else -1))
                if (value ^ c.get(address)) & 0x10:
                    self.events.append((c.cy, 'STEP', int(bool(value & 0x10))))
            if address == 0x47:
                self.events.append((c.cy, 'OCR0A', value))
            if address == 0x31 and value & 1 and not c.get(address) & 1:
                slot = c.get(self.queue, 2)
                self.events.append((c.cy, 'X', [c.get(self.queued_peak, 2),
                    c.get(slot + pl.ADVANCE, 2), c.get(slot + pl.V_MAX, 2),
                    c.get(slot + pl.REMAINING, 4), self.depth]))
            return super().write(address, value)

        def begin(self, vector, pc):
            if vector == 21:
                self.events.append((self.cpu.cy, 'COMPA', int(self.in_irq)))
            return super().begin(vector, pc)
    return Timer


def replay(args):
    tools = Path(__file__).resolve().parent
    window = runpy.run_path(str(tools/'task0032-rise-window.py'))
    probe = window['probe']
    native = runpy.run_path(str(tools/'task0032-refill-trace.py'))
    timed, img, identity = native['load'](args)
    assert timed['CPU_HZ'] == 16_000_000
    ledger = runpy.run_path(str(tools/'task0032-e-distance.py'))
    observers = []

    def make(c):
        timer = trace(ledger['observe'](timed['MotionTimer']), timed['pl'])(c)
        observers.append(timer)
        return timer

    def observe(clock):
        assert clock is timed['MotionTimer']
        return make

    admissions = []
    def record(c, old, policy):
        n = len(admissions)+1
        recorded = None
        if n >= 217:
            assert c.reads[0][0] == c.count_address and c.reads[1][0] == c.clock_ms
            recorded = c.reads[0][1]
        admissions.append(dict(n=n, depth=c.estimate['depth'], recordDepth=recorded,
            rate=c.estimate['rate'], maximum=c.estimate['maximum'], published=c.publication))
        return probe['observe'](c, old, policy)

    initial, *rest = probe['CASES']['burst']
    assert [initial, *rest] == [10000, 950, 150000, 25]
    with patch.object(sys, 'argv', [sys.argv[0], 'burst']), \
         patch.dict(probe['CASES'], burst=(initial + 500, *rest)), \
         patch.dict(probe['replay'].__globals__, measurements=window['measure'], observe=record):
        def audit(moves, stores, xs, es):
            result = ledger['audit'](moves, stores, xs, es)
            observers[0].accounting = result[-1]
            observers[0].moves = moves
            return result
        data = probe['replay'](timed, img, dict(observe=observe, audit=audit), 'burst', args.policy)
    timer, = observers
    xs = timer.x_edges
    assert (len(xs), data['eNet']) == (3466, 398)
    pins = [(t, s) for t, kind, s in timer.events if kind == 'STEP']
    assert [s for _, s in pins] == [1, 0] * len(timer.e_edges)
    assert [t for t, _ in pins[::2]] == [t for t, _ in timer.e_edges]
    assert [t for t, kind, _ in timer.events if kind == 'X'] == xs
    events = timer.events + [(t, 'enable', int(x)) for t, x in timer.compare]
    events += [(t, 'direction', d) for t, d in timer.direction]
    for v in timer.accounting:
        assert v['x'] == bisect_left(xs, v['cycle'])
        events.append((v['cycle'], v['kind'], [v[k] for k in ('base','lead','net','pending')]))
    tail, split = [], []
    assert len(timer.moves) == 256
    border = sum(dx for dx, _ in timer.moves[:232])
    assert border == 3284
    for t, kind, values in sorted(events):
        x = bisect_left(xs, t) + int(kind == 'X')
        if xs[border-2] <= t < xs[border+2]:
            split.append([t, x, kind, values])
        if t >= xs[-25]:
            tail.append([t, x, kind, values])
    ends = list(accumulate(dx for dx, de in timer.moves))
    assert len(ends) == len(admissions) == 256
    for a, end, (dx, de) in zip(admissions, ends, timer.moves):
        a.update(xEnd=end, dx=dx, de=de)
    changes = [r for r in timer.accounting if r['kind'] == 'lead']
    prior = 0
    for info, event in zip(timer.pressure, changes, strict=True):
        assert info['x'] == event['x'] and info['cycle'] < event['cycle']
        assert info['pending'] + event['lead'] - prior == event['pending']
        requested = info['rate'] * info['gain']
        whole, fraction = divmod(requested, 65536)
        if fraction and whole < prior and info['pending'] <= 0:
            whole += 1
        assert whole == event['lead']
        prior = whole
        info.update(lead=event['lead'], net=event['net'], base=event['base'],
                    after=event['pending'])
    yield identity
    yield data
    yield dict(tail=tail, split=split, admissions=admissions[-40:], pressure=timer.pressure[-12:],
               explicitDrain=timer.held_e,
               queueEmpty=timer.empty_at[-1], end=timer.cpu.cy)


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('sha256')
    p.add_argument('commit')
    p.add_argument('policy', choices=['raw', 'full'])
    for row in replay(p.parse_args()):
        print(json.dumps(row, sort_keys=True))


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main()
