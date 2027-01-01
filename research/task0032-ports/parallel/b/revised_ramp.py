"""X44 #3001/#1437. Use the actual acceleration caps even across block boundaries."""
from math import isqrt
import json
from pathlib import Path
import sys

from .density import AUTO, FIRST, MIXED, Booking, ceil, bounds
from .revised_mix import DENSE

CAP = 7726


def cuts(dense):
    rows, ends, rates, observations = [], [], [], []
    old = 0
    for i, (n, e, vmax, gain) in enumerate(DENSE if dense else MIXED):
        a = 1680000 if i in (2,4) else 228570
        entry, exit_rate = 987*(i == 6), 987*(i == 5)
        r = [min(vmax, isqrt(min(entry**2 + 2*a*j, exit_rate**2 + 2*a*(n-j))))
             for j in range(n+1)]
        h = [ceil(x*gain, 65536) for x in r]
        rates.append(max(r))
        # Also bound the special period if two actual adjacent roots vanish.
        assert all(x+y >= min(vmax, isqrt(a)) for x,y in zip(r, r[1:]))
        delays = [min(CAP, ceil(32000000, x+y)) for x,y in zip(r, r[1:])]
        if not e:
            assert not gain
            observations.extend([len(rows)-1]*2)
            continue
        indices = [j*n//abs(e) for j in range(abs(e))]
        observations.extend([len(rows), len(rows)+abs(e)-1])
        for begin, end in zip(indices, indices[1:] + [n-1], strict=True):
            gap = sum(delays[begin+1:end+1])
            rows.append(Booking(1 if e>0 else -1, gap, 0, max(old, h[begin]),
                                AUTO if i in (0,1,5,6) else 0))
            old = max(h[begin:end+1])
        old = max(old, h[n])
        ends.append(len(rows)-1)
    rows[0] = rows[0]._replace(high=max(old, rows[0].high))
    rows.append(Booking(0, 0, 0, old, 0))
    return rows, ends, rates, observations


def threshold(rows, selection):
    fixed = selection + 262 + 9
    b = 42*64 + fixed
    f = 1378 + 128 + fixed + 2*b + 1
    series = bounds(rows, f+CAP, b, repeat=True)
    before, after = max(0, series[34][1]), -series[104][0]
    return before, after, 70-before-after, f+(after-1)*b


def check_trace(path, dense, series, rows, obs):
    # Compare emitted observations. Image validation belongs to revised_mix.
    trace = {3001: [], 1437: []}
    for line in Path(path).read_text().splitlines():
        board, payload = line.split(' ', 1)
        result = json.loads(payload)
        trace[int(board)].append(result)
        assert result['events'][1]-result['events'][0] >= 430162
        for position, (checkpoint, j) in enumerate(zip(result['checkpoints'], obs, strict=True)):
            index, _, _, (p,h,_,_,_), units, base, motor, _ = checkpoint
            assert index == 1+position//2 and p-h == base-motor
            assert 0 <= h <= rows[j+1].high
            if result['advance']:
                lo, hi = series[j]
                assert min(lo, -rows[j+1].high) <= p-h <= max(0, hi)
                if position == 13:
                    assert series[-1][0] <= p-h <= series[-1][1]
            if 3 <= position <= 9:
                assert units == (result['carry'] + 35*result['rho']) % (1 << 23)
    assert trace[3001] == trace[1437] and len(trace[3001]) == (3 if dense else 6)
    return 2*len(trace[3001])


def run(dense, path=None):
    rows, ends, rates, obs = cuts(dense)
    assert rates == [2071, 3638, 4480, 2947, 6734, 4222, 4222]
    assert max(r.high for r in rows) == (78 if dense else 20)
    assert ends[:4] == [17,34,104,174]
    assert sum(r.gap for r in rows) > FIRST + CAP
    limits = (-78,74,-29,71) if dense else (-44,47,-10,2)
    for ticks in range(36,41):
        period = (ticks+2)*64 + 4234
        series = bounds(rows, FIRST+CAP, period, repeat=True)
        low = min(min(-r.high,a) for (a,_),r in zip(series,rows,strict=True))
        high = max(b for _,b in series)
        assert low >= limits[0] and high <= limits[1]
        assert series[-1][0] >= limits[2] and series[-1][1] <= limits[3]
        assert series[34][1] <= 3 and series[104][0] >= -44
        assert series[174][1] <= 46
        print('dense', dense, ticks, low, high, [series[i] for i in ends], series[-1])
        if path and ticks == 36:
            print('traces', check_trace(path, dense, series, rows, obs))
        if ticks == 40:
            from .density import direct
            scans = [direct(rows*3, s, FIRST+CAP, period) for s in (-1,1)]
            exact = [(-a,b) for a,b in zip(*scans, strict=True)]
            assert exact[-len(rows):] == series
            print('drain', 18530+(max(map(abs,series[-1]))-1)*period)
    assert threshold(rows, 3963) == (3,44,23,317231)
    for selection in (5336,5337):
        a,b,count,off = threshold(rows, selection)
        assert a <= 14 and b == 50 and count >= 6
        assert off == (430159 if selection == 5336 else 430211)
        print('selection', selection, a, b, count, off)


if __name__ == '__main__':
    if len(sys.argv) not in (1,3) or not __debug__:
        raise SystemExit('Use -m parallel.b.revised_ramp [mixed.log dense.log] with assertions')
    for i in (0,1):
        run(bool(i), sys.argv[i+1] if len(sys.argv)==3 else None)
