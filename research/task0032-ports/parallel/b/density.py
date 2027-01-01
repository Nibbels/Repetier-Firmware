"""Directed Advance debt at every booking. CPU clocks OR credited work, never a mix."""
from collections import deque
from itertools import product
from math import isqrt
from typing import NamedTuple

UNIT = 1 << 23
AUTO = 419431


class Booking(NamedTuple):
    step: int       # signed base step, zero for an observation only
    gap: int        # guaranteed credit from this booking to the next
    low: int        # lead range FROM the preceding booking THROUGH this one
    high: int
    rho: int = AUTO  # upper ECMP ratio in 2^-23, lower bound zero


def ceil(n, d):
    return -(-n // d)


def stream(rows, sign, first, period):
    """Upper bound on sign * q immediately after each booking, q = pending - lead.

    Start balanced and at zero lead. Between bookings q can move only toward
    minus the current lead. Each candidate j starts after the last interval
    with sign * pending <= 1. Its cost includes all bookings from j through i.
    """
    prefix = now = 0
    waiting = deque()
    recent = deque()
    old = None
    for i, row in enumerate(rows):
        limit = row.low if sign == 1 else -row.high
        seed = prefix + UNIT * limit
        waiting.append((i, now, seed))
        while recent and recent[-1][1] >= seed:
            recent.pop()
        recent.append((i, seed))
        while waiting and waiting[0][1] <= now - first:
            j, t, start = waiting.popleft()
            if recent[0][0] == j:
                recent.popleft()
            v = start * period - t * UNIT
            old = v if old is None else min(old, v)

        prefix += sign * row.step * UNIT + (row.rho if row.step == sign else 0)
        bound = 1 + ceil(prefix - recent[0][1], UNIT)
        if old is not None:
            v = prefix * period - old - (now - first) * UNIT
            bound = max(bound, 1 + ceil(v, UNIT * period))
        yield bound
        now += row.gap


def bounds(rows, first, period, repeat=False):
    """Return pairs (minimum q, maximum q), including all periods if requested."""
    rows = list(rows)
    if not rows or type(repeat) is not bool or any(type(x) is not int or x < 1
                                                  for x in (first, period)):
        raise ValueError('Nonempty series and positive integer service bounds required')
    for r in rows:
        if (not isinstance(r, Booking) or any(type(x) is not int for x in r)
                or abs(r.step) > 1 or r.gap < 0 or not 0 <= r.low <= r.high <= 16383
                or not 0 <= r.rho <= UNIT):
            raise ValueError('Invalid booking, gap, lead or ECMP range')
    if rows[0].low:
        raise ValueError('Initial lead must include zero')
    copies = 1
    if repeat:
        span = sum(r.gap for r in rows)
        for s in (-1, 1):
            net = sum(s*r.step*UNIT + (r.rho if r.step == s else 0) for r in rows)
            if net * period > span * UNIT:
                raise ValueError('Uncovered period, no overload inference')
        # For a longer history delete an initial whole period of any candidate
        # while its remaining age is at least first. At span=0 the net is <=0.
        copies = 2 + (ceil(first, span) if span else 0)
    series = rows * copies
    pairs = [(-a, b) for a, b in zip(stream(series, -1, first, period),
                                     stream(series, 1, first, period), strict=True)]
    return pairs[-len(rows):]


def direct(rows, sign, first, period):
    """Quadratic reference, inspecting every possible initial booking."""
    for i in range(len(rows)):
        age = amount = 0
        candidates = []
        for j in range(i, -1, -1):
            r = rows[j]
            if j < i:
                age += r.gap
            amount += sign * r.step * UNIT + (r.rho if r.step == sign else 0)
            missing = amount * period - max(0, age - first) * UNIT
            candidates.append(1 + (r.high if sign < 0 else -r.low)
                              + ceil(missing, UNIT * period))
        yield max(candidates)


def regression():
    cases = repeated = 0
    values = (Booking(1, 0, 0, 3), Booking(-1, 7, 0, 0, UNIT),
              Booking(0, 3, 0, 2), Booking(1, 4, 0, 0, 0), Booking(-1, 5, 0, 1))
    for rows in product(values, repeat=4):
        for first, period in ((4, 3), (9, 2)):
            for repeat in (False, True):
                try:
                    got = bounds(rows, first, period, repeat)
                except ValueError:
                    assert repeat and any(
                        sum((s*r.step*UNIT + (r.rho if r.step == s else 0))*period
                            - r.gap*UNIT for r in rows) > 0 for s in (-1, 1))
                    continue
                many = rows * (8 if repeat else 1)
                ref = [(-a, b) for a, b in zip(direct(many, -1, first, period),
                                               direct(many, 1, first, period), strict=True)]
                assert got == ref[-len(rows):]
                cases += 1
                repeated += repeat
    assert bounds([Booking(1, 0, 0, 0, 0), Booking(-1, 0, 0, 0, 0)], 5, 3, True)
    # A nonzero lead may persist through a very long idle. Only time AFTER
    # a release can bound the return to nominal. A final singleton can remain.
    for sign in (-1, 1):
        for gap in (0, 1, 10, 52, 200):
            rows = [Booking(1, gap, 0, 60), Booking(sign, gap, 17, 26),
                    Booking(0, 200, 0, 26), Booking(0, 0, 0, 0)]
            got = bounds(rows, 5, 3)
            assert all(-lo == a and hi == b for (lo, hi), a, b in zip(
                got, direct(rows, -1, 5, 3), direct(rows, 1, 5, 3), strict=True))
            assert got[-1] == (-1, 1)
    return cases, repeated


# N, signed quantized E, vMax, Q16 gain. Reproduced by density_linked.py.
MIXED = ((76, 18, 2071, 301), (76, 17, 3638, 301), (70, -70, 4480, 0),
         (38, 0, 3075, 0), (70, 70, 6734, 0), (76, 18, 7339, 301), (76, 17, 7912, 301))
SLOT = 801
FIRST = 19585


def materialize(lines, anchored):
    """Emit one cut per base booking and a final release. E-free lines cost zero."""
    last = max(ceil(speed * gain, 65536) for _, _, speed, gain in lines)
    rows, ends = [], []
    for n, signed, speed, gain in lines:
        current = ceil(speed * gain, 65536)
        if not signed:
            last = max(last, current)
            continue
        indices = [j*n//abs(signed) for j in range(abs(signed))]
        for a, b in zip(indices, indices[1:] + [n], strict=True):
            gap = (min(n-1, b)-a)*ceil(16000000, speed) if anchored else (b-a)*SLOT
            rows.append(Booking(1 if signed > 0 else -1, gap, 0, max(last, current)))
            last = current
        ends.append(len(rows)-1)
    rows.append(Booking(0, 0, 0, last))
    return rows, ends


def examples():
    # A uniform minimum of n consecutive primary slots per booking is
    # preserved across line ends. All histories are dominated per side
    # by the corresponding one-direction periodic sequence.
    # Rest to rest, no usable nonzero join on either side of the travel.
    n, _, limit, _ = MIXED[3]
    rates = [min(limit, isqrt(2*228570*min(j, n-j))) for j in range(n+1)]
    travel = sum(ceil(32000000, a+b) for a, b in zip(rates, rates[1:]))
    start = ceil(32000000, isqrt(2*1680000))
    assert (travel, start) == (412704, 17458)
    for i in range(36, 41):
        first, work = FIRST+SLOT, (i+2)*64+4+216
        wall = (i+2)*64+4234
        uniform = []
        for rho in (AUTO, UNIT):
            n = ceil(work*(UNIT+rho), SLOT*UNIT)
            gap = ceil(wall*(UNIT+rho), UNIT)
            row = Booking(1, n*SLOT, 0, 0, rho)
            upper = bounds([row], first, work, True)[0][1]
            uniform.append((n, upper, gap))
        assert uniform[0][:2] == (4, 9)
        assert uniform[1][:2] == ((7, 11) if i <= 38 else (8, 10))
        print('I', i, 'uniform', uniform)
        for steps in (-280, 280):
            rows, ends = materialize([(280, steps, 1400, 0)], True)
            series = bounds(rows, FIRST+ceil(16000000,1400), wall)
            assert max(max(-a, b) for a, b in series) == 5
        for anchored in (False, True):
            rows, ends = materialize(MIXED, anchored)
            # Pay the last possibly incomplete inter-anchor period once,
            # or discard the first incomplete credited slot once.
            incomplete = max(ceil(16000000, rate) for _, _, rate, _ in MIXED)
            f, b = (FIRST+incomplete, wall) if anchored else (first, work)
            series = bounds(rows, f, b, True)
            low = min(min(a, -r.high) for (a, _), r in zip(series, rows, strict=True))
            high = max(q for _, q in series)
            rate = sum(r.gap for r in rows)*UNIT//sum(
                r.step*UNIT + (r.rho if r.step > 0 else 0) for r in rows)
            assert -32765 <= low <= high <= 16382
            if anchored:
                assert low >= -60 and high <= 56 and rate == 21235
                assert series[-1][1] <= 46 and series[-1][0] >= -38
                before = max(0, series[ends[1]][1])
                after = -series[ends[2]][0]
                assert before <= 4 and after <= 60 and 70-before-after >= 6
                # Negative DIR already known. Include the empty follow-up.
                off = (FIRST-6922) + after*wall
                assert off <= 427983 < travel + start
                assert series[ends[3]][1] <= 55
                assert FIRST + 4*wall < ceil(32000000, isqrt(2*228570))
            else:
                assert low >= -80 and high <= 64 and rate == 4618
                assert series[-1][1] <= 58 and series[-1][0] >= -38
            print('anchor' if anchored else 'work', (low, high), rate,
                  [series[k] for k in ends], series[-1])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions')
    print('window comparisons', regression())
    examples()
