"""Measure the stock 500-G1 offset matrix and independent hold-outs on RFx.

Run on the source under test. Output is intended for paired comparisons
between revisions, not a hard-coded set of output counts.
"""
import argparse
import csv
import math
import sys
from trace_replay import replay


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


def line(tag, case):
    shape, length, offset, level, carry, interval, pause = case
    x0, y0 = 10., 10.+offset
    data = [tag, 500, carry, level, x0, y0, 0, interval, 50, pause]
    for i in range(1, 501):
        d = length*i
        dx = d/math.sqrt(2)
        x, y = x0+dx, y0+dx*{'tilt05': 1.0005, 'tilt15': 1.0015}.get(shape, 1)
        e = .002*i if length == .05 else d*.04
        if shape == '3:4':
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


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matrix-only', action='store_true')
    args = parser.parse_args()
    tests = list(cases())
    assert len(tests) == len(set(tests)) == 596
    if args.matrix_only:
        tests = tests[:220]
    rows = replay((), diagonal=True, unpaced=(line(i, t) for i, t in enumerate(tests)))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('shape length offset L carry us pause omitted packed grid pair empty low high dips middle_reverse forward reverse net ticks'.split())
    count = 0
    for result in rows.splitlines():
        if not result.startswith('diag '):
            continue
        tag, level, interval, *values = map(int, result.split()[1:])
        assert count == tag and len(values) == 13
        test = tests[tag]
        assert (level, interval) == (test[3], test[5])
        assert values[-4]-values[-3] == values[-2] and values[-1] > 0
        assert values[-5] <= values[-3] and (level or not values[-3])
        assert not values[0]
        out.writerow((*test, *values))
        count += 1
    assert count == len(tests)


if __name__ == '__main__':
    main()
