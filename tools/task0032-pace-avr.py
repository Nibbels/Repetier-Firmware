"""Measure short X command feed response on a native warm RF1000.

Arguments ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT. Requires the sibling
task0032-refill-trace.py and the matching firmware source and timed fixture.
Each run supplies 0, 1 or 2 same-length F3600 G1 prefixes, then one measured
G1 with the selected F. External probes may instead supply explicit prefix
lengths in X steps. Every G1 carries exactly two base E steps. Use linked
Binary V2, planning, Timer1 and Timer0 A/overflow. No wire or RX interrupt,
real TX service, thermal load or unrelated application work. Times are CPU
cycles. X span measures N-1 observed physical rising edge intervals within
the measured move. Publication to last X includes any unfinished prefix.
The first feed per group is slower than the 250000-cycle threshold.
With --expect legacy, verify the old inverse response below depth 2.
With --expect monotone, verify that faster requests never reduce vMax.
"""
import argparse
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch


def measure(timed, img, n, depth, feed, prefix=None):
    ad, pl = timed['admission'], timed['pl']
    c, x0 = ad['warm'](img, 20, timed['AdmissionCPU'])
    assert c.symget('Printer::extrusionOutput', 1, 4) == 70
    timer = timed['MotionTimer'](c)
    g1 = timed['G1Input'](img)
    encoder = timed['encode_binary_v2_g1']
    foreground = 0

    def frame(line, fields):
        assert fields['f'] == 3600
        return encoder(line, dict(fields, f=feed if line == depth + 1 else 3600))

    profiles = []
    lengths = [n]*depth if prefix is None else list(prefix)
    assert len(lengths)==depth
    lengths.append(n)
    for line in range(1, depth+2):
        x, e = x0 + sum(lengths[:line]) / c.primary_scale, line/128
        with patch.dict(g1.decode.__globals__, encode_binary_v2_g1=frame):
            start, parsed, _ = g1.decode(c, line, x, e, True)
        c.run(g1.execute, limit=1_000_000)
        g1.pop(c)
        c.recording = False
        costs, _ = c.costs(start, parsed, timer.foreground_cycle)
        foreground += sum(costs.values())
        r = c.estimate
        assert r['depth'] == line-1 and r['steps'] == lengths[line-1]
        assert not r['applied'] and not r['rate'], r
        assert c.get(c.prepared_slot + pl.PRINT_LINE[1]['delta'] + 12, 4) == 2
        assert c.get(c.prepared_slot + pl.V_MAX, 2) == r['maximum']
        assert c.symget('Printer::extrusionOutput', 1, 4)
        profiles.append([c.publication, r['maximum']])
    timer.finish()
    assert timer.stopped() and not c.grid.open and not c.grid.expected
    assert c.cy == foreground+timer.irq_cycles+timer.idle_cycles+timer.drain_cycles
    count = sum(lengths)
    assert len(timer.x_edges) == count and len(timer.empty_at) == 1
    assert c.symget('Printer::cartesianPlanner', 4) == 1000 + count
    for i in [0, 8]:
        assert c.symget('Printer::xyMotion', 4, i, signed=True) == 1000+count
    assert sum(s for _,s in timer.e_edges) == 2*(depth+1)
    xs = timer.x_edges[-n:]
    gaps = [b-a for a,b in zip(xs, xs[1:])]
    assert min(gaps) > 0 and xs[0] > c.publication
    rates = timer.x_completed_rates[-n:]
    assert len(rates) == n and max(rates) == r['maximum'] and rates[-1] == 0
    assert min(rates[:-1]) > 0
    return dict(depth=depth, feed=feed, steps=n, vMax=r['maximum'],
                prior=profiles[:-1], published=c.publication,
                firstX=xs[0], lastX=xs[-1], span=xs[-1]-xs[0],
                publicationToLastX=xs[-1]-c.publication,
                enteringGap=xs[0]-timer.x_edges[-n-1] if depth else None,
                retired=timer.empty_at[-1], end=c.cy, gaps=gaps, rates=rates)


def check(rows, expect):
    slow, *short = rows
    n, d = slow['steps'], slow['depth']
    assert all(v['prior'] == slow['prior'] for v in rows)
    # Derive the expected legacy primary rate with rational arithmetic.
    # X-only path at 152.38 steps/mm, two E steps never dominate.
    from fractions import Fraction
    hz = 16_000_000
    ticks = [Fraction(hz*n*60*100, v['feed']*15238) for v in rows]
    assert ticks[0] > 250000 > max(ticks[1:])
    assert slow['vMax'] == hz // int(ticks[0]/n)
    if expect == 'legacy':
        for t, v in zip(ticks[1:], short):
            paced = t + (250000 - t)*3/(d + 1)
            assert v['vMax'] == hz // int(paced/n)
        if d < 2:
            for a, b in zip(short, short[1:]):
                assert a['vMax'] > b['vMax'] and a['span'] < b['span']
    if expect == 'monotone':
        for a, b in zip(rows, rows[1:]):
            assert a['vMax'] <= b['vMax'], (n, d, a['feed'], b['feed'])
    if d == 2:
        assert all(v['vMax'] == hz // (250000 // n) for v in short)
        assert all(v['gaps'] == short[0]['gaps'] for v in short)



def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('sha256')
    p.add_argument('commit')
    p.add_argument('--expect', choices=['legacy', 'monotone'])
    args = p.parse_args()
    native = runpy.run_path(str(Path(__file__).with_name('task0032-refill-trace.py').resolve()))
    timed, img, identity = native['load'](args)
    assert timed['CPU_HZ'] == 16_000_000
    print(json.dumps(identity, sort_keys=True))
    for n in (8, 16):
        for depth in (0, 1, 2):
            rows = []
            for feed in (n*20, n*30, n*75, 3600):
                result = measure(timed, img, n, depth, feed)
                rows.append(result)
                print(json.dumps(result, sort_keys=True), flush=True)
            check(rows, args.expect)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main()
