"""Measure the stock 500-G1 offset matrix and independent hold-outs on RFx.

Run on the source under test. Output is intended for paired comparisons
between revisions. The last four speed columns use nanometres/second.
"""
import argparse
import csv
import math
import sys
from trace_replay import ROOT, replay


def cases():
    for shape in ('exact', 'abs3', 'tilt05', 'tilt15', 'delta3'):
        for offset in (0., .001, .002, .003, .005, .01, .1, .2, .5, 50., 100.):
            for level in (20, 24, 32, 40):
                yield shape, .05, offset, level, 0, 0, 0
    for length in (.01, .025, .04, .045, .05, .055, .06, .075, .1, .15):
        for offset in (0., .001, .003):
            for level in (0, 20, 32, 40):
                yield 'length', length, offset, level, .375, 0, 0
    for shape in ('exact', 'abs3', 'tilt15'):
        for us, pause in ((1100, 0), (1850, 0), (2600, 0), (3800, 0),
                          (6250, 0), (1100, 20000)):
            for offset in (0., .001, .003):
                for level in (0, 20, 32, 40):
                    yield shape, .05, offset, level, .375, us, pause
    for shape in ('arc', '3:4', 'rounded-arc', 'pitch-up', 'pitch-down'):
        for offset in (0., .001):
            for level in (0, 20, 32, 40):
                yield shape, .05, offset, level, 0, 0, 0

    for length in (.037, .05, .08, .105):
        for deg in (1, 5, 10, 15, 20, 25, 30, 35, 38, 40, 42, 44, 44.9, 45,
                    45.1, 46, 48, 50, 54, 60, 65, 68, 71, 77, 80, 85, 89):
            for level in (0, 20, 32, 40):
                yield f'angle-{deg}', length, .00271, level, .125, 0, 0
    for radius in (2, 5, 10, 20, 50):
        for length in (.025, .05, .1):
            for level in (0, 20, 32, 40):
                yield f'radius-{radius}', length, 0, level, .125, 0, 0


def line(tag, case, commands=500):
    shape, length, offset, level, carry, interval, pause = case
    x0, y0 = 10., 10.+offset
    if shape.startswith('radius-'):
        x0, y0 = 85., 20.
    data = [tag, commands, carry, level, x0, y0, 0, interval, 50, pause]
    for i in range(1, commands+1):
        d = length*i
        dx = d/math.sqrt(2)
        x, y = x0+dx, y0+dx*{'tilt05': 1.0005, 'tilt15': 1.0015}.get(shape, 1)
        e = .002*i if length == .05 else d*.04
        if shape.startswith('angle-'):
            angle = math.radians(float(shape.split('-')[1]))
            x = round(x0 + d*math.cos(angle), 3)
            y = round(y0 + d*math.sin(angle), 3)
            e = round(d*.04, 5)
        elif shape.startswith('radius-'):
            radius = float(shape.split('-')[1])
            x = round(x0 + radius*math.sin(d/radius), 3)
            y = round(y0 + radius*(1-math.cos(d/radius)), 3)
            e = round(d*.04, 5)
        elif shape == '3:4':
            x, y = x0+.6*d, y0+.8*d
        elif shape in ('arc', 'rounded-arc'):
            # Radius 50 mm, crossing 45 degrees at the midpoint.
            start = math.pi/4-.25
            x = x0+50*(math.sin(start+d/50)-math.sin(start))
            y = y0+50*(math.cos(start)-math.cos(start+d/50))
        elif shape in ('pitch-up', 'pitch-down'):
            y = y0+dx*(1.025 if shape == 'pitch-up' else .975)
        if shape in ('abs3', 'rounded-arc'):
            x, y = round(x, 3), round(y, 3)
        elif shape == 'delta3':
            x, y, e = x0+round(dx, 3), y0+round(dx, 3), round(.00198*i, 5)
        data.extend((x, y, e, 3600))
    return ' '.join(map(str, data))+'\n'


def compare(control, trial, tests, check_xy):
    """Match every input and ledger. Fail on the original phase regression."""
    keys = "shape length offset L carry us pause".split()
    before, after = (list(csv.DictReader(stream)) for stream in (control, trial))
    assert len(before) == len(after) == len(tests)
    for case, a, b in zip(tests, before, after):
        assert [a[k] for k in keys] == [b[k] for k in keys] == list(map(str, case))
        assert a['net'] == b['net'] and a['omitted'] == b['omitted'] == '0'
        for row in (a, b):
            assert int(row['ticks']) > 0
            assert int(row['forward']) - int(row['reverse']) == int(row['net'])
            assert 0 <= int(row['middle_reverse']) <= int(row['reverse'])
    groups = []
    if len(tests) == 1088:
        groups = [('phase', 0, 220), ('length', 220, 340),
                  ('arrival', 340, 556), ('other', 556, 1088)]
    name = {220: 'phase', 162: 'paced'}.get(len(tests), 'all')
    for name, start, end in [*groups, (name, 0, len(tests))]:
        pairs = list(zip(before[start:end], after[start:end]))
        elapsed = [100*(int(b['ticks'])/int(a['ticks'])-1) for a, b in pairs]
        print(name, len(pairs), 'time %', round(min(elapsed), 3), round(max(elapsed), 3))
        for field in ('ticks', 'reverse', 'middle_reverse', 'dips', 'empty'):
            changes = [int(b[field])-int(a[field]) for a, b in pairs]
            print(field, 'lower/same/higher', sum(v < 0 for v in changes),
                  changes.count(0), sum(v > 0 for v in changes), 'worst delta', max(changes))
            if name == 'phase':
                assert max(changes) <= 0
        for window in ('xy1', 'xy8'):
            def spread(row):
                low, high = (int(row[window + k]) for k in ('_min', '_max'))
                assert 0 < low <= high
                return (high-low)/(high+low)
            delta = [spread(b)-spread(a) for a, b in pairs]
            if name == 'phase' and check_xy:
                assert max(delta) < 0, (window, 'XY speed spread regression', max(delta))
            print(window, 'relative range lower/same/higher', sum(v < 0 for v in delta),
                  delta.count(0), sum(v > 0 for v in delta))
        if name == 'phase':
            assert max(elapsed) < 0 and all(int(b['dips']) == 0 for _, b in pairs)


def measure(tests, out, *, root=ROOT, env=None, start_id=0, prefix_lengths=None):
    lengths = [500]*len(tests) if prefix_lengths is None else list(prefix_lengths)
    assert len(lengths) == len(tests)
    rows = replay((), diagonal=True, root=root, env=env,
                  unpaced=(line(i, t, n) for i, (t, n) in enumerate(zip(tests, lengths), start_id)))
    writer = csv.writer(out, lineterminator='\n')
    header = 'shape length offset L carry us pause omitted packed grid pair empty low high dips middle_reverse forward reverse net ticks xy1_min xy1_max xy8_min xy8_max'.split()
    writer.writerow(header if prefix_lengths is None else ['commands', *header])
    count = 0
    for result in rows.splitlines():
        if not result.startswith('diag '):
            continue
        tag, level, interval, *values = map(int, result.split()[1:])
        assert count + start_id == tag and len(values) == 17
        test = tests[count]
        assert (level, interval) == (test[3], test[5])
        middle, forward, reverse, net, ticks = values[8:13]
        assert forward-reverse == net and ticks > 0
        assert middle <= reverse and (level or not reverse)
        assert not values[0]
        record = (*test, *values)
        writer.writerow(record if prefix_lengths is None else (lengths[count], *record))
        count += 1
    assert count == len(tests)


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--matrix-only', action='store_true')
    selection.add_argument('--paced-only', action='store_true',
                           help='the 162 timed diagonal schedules with nonzero Advance')
    parser.add_argument('--compare', nargs=2, type=argparse.FileType('r'),
                        metavar=('CONTROL', 'TRIAL'), help='compare two complete replay outputs')
    parser.add_argument('--check-xy', action='store_true',
                        help='require smaller relative XY speed spread on every phase case')
    args = parser.parse_args()
    if args.check_xy and (not args.compare or args.paced_only):
        parser.error('--check-xy requires --compare including the phase matrix')
    tests = list(cases())
    assert len(tests) == len(set(tests)) == 1088
    if args.matrix_only:
        tests = tests[:220]
    elif args.paced_only:
        tests = [t for t in tests if t[5] and t[3]]
        assert len(tests) == 162
    if args.compare:
        compare(*args.compare, tests, args.check_xy)
        return
    measure(tests, sys.stdout)


if __name__ == '__main__':
    main()
