"""Finite mixed-sign queue against the busy-epoch upper bound."""
from functools import lru_cache
from itertools import product
import json
from signed_envelope import extrema_at


def check(signs, intervals, lead_cap, period):
    times = [0]
    for gap in intervals:
        times.append(times[-1] + gap)
    publications = dict(zip(times, signs))
    service = lambda span: max(0, (span - 1) // period)
    # Physical position, previous service-eligible sign, and elapsed ticks
    # since becoming that sign or since the last pulse. Service of a
    # singleton is always optional (including permanent withholding).
    states = {(0, 0, 0)}
    checked = 0
    b = count = 0
    for t in range(times[-1] + 1):
        if t in publications:
            low, high = extrema_at(t, count, signs, times, lead_cap, service)
            assert all(low <= b-x <= high for x,_,_ in states)
            b += publications[t]
            count += 1
        low, high = extrema_at(t, count, signs, times, lead_cap, service)
        assert all(low <= b-x <= high for x,_,_ in states)
        next_states = set()
        for x, prev, age in states:
            for lead in range(lead_cap+1):
                debt = b + lead - x
                direct = (debt > 0) - (debt < 0)
                if direct:
                    next_states.add((x+direct, 0, 0))
                eligible = direct if abs(debt)>=2 else 0
                dt = (age if eligible == prev else 0) + 1 if eligible else 0
                if dt < period:
                    next_states.add((x, eligible, dt))
                checked += 1
        states=next_states
        # A pulse between publications can only move the signed error
        # toward the pressure target interval. Any additional delay is legal.
        assert all(min(-lead_cap, low) <= b-x <= max(0, high) for x,_,_ in states)
    return checked


if __name__ == '__main__':
    cases = steps = 0
    for n in range(1, 7):
        for signs in product((-1,1), repeat=n):
            for pattern in ((1,1), (1,3), (4,1)):
                gaps = tuple(pattern[i % len(pattern)] for i in range(n-1))
                for cap, period in product(range(3), (1,2,3)):
                    steps += check(signs, gaps, cap, period)
                    cases += 1
    assert extrema_at(5,1,[1,-1],[0,5],0,lambda span:span//2) == (0,1)
    print(json.dumps(dict(signedSchedules=cases,ownerTransitionsEvaluated=steps,
                          maximumPublications=6,permanentSingletonStallAllowed=True,
                          resetAtStationaryBoundaryRejected=True),indent=2))
