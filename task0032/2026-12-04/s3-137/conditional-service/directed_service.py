"""Fixed-publication debt bounds with explicit tool direction and two service deadlines."""
from pathlib import Path
import json
import sys


def interval(debt, direction, span, aligned, reversing):
    if not debt:
        return {(0, direction)}
    sign = 1 if debt > 0 else -1
    magnitude = abs(debt)
    first = aligned if sign == direction else reversing
    minimum = 0
    if (sign == direction or magnitude >= 2) and span > first:
        minimum = min(magnitude, 1 + (span - first - 1) // aligned)
    following = set()
    if not minimum:
        following.add((debt, direction))
        following.add((debt, sign))
    for pulses in range(max(1, minimum), magnitude + 1):
        following.add((debt - sign * pulses, sign))
    return following


def envelope(events, aligned, reversing):
    # At an arrival take either order on a coincident pulse by charging only
    # strictly earlier deadlines. Between publications all edges move debt
    # toward zero. Every pulse leaves the direction equal to the debt sign.
    # Permitting arbitrarily early pulses and even a direction change on a
    # singleton enlarges the reachable set. Restart deadlines at each input.
    assert 0 < aligned <= reversing
    states = {(0, 0)}
    low = high = 0
    for i, (when, delta) in enumerate(events):
        following = set()
        span = events[i + 1][0] - when if i + 1 < len(events) else 0
        assert span >= 0
        for before, direction in states:
            debt = before + delta
            low, high = min(low, debt), max(high, debt)
            following.update(interval(debt, direction, span, aligned, reversing))
        states = following
    return [low, high]


def checked_small_timers():
    # Tick-by-tick comparison. Track a due time independently, including a
    # pending direction flip, early service, and an allowed last-instant tie.
    from itertools import product
    n = 0
    for aligned, reversing, debt, direction, span in product(
            range(1, 5), range(1, 6), range(-4, 5), (-1, 0, 1), range(12)):
        if reversing < aligned: continue
        sign = (debt > 0) - (debt < 0)
        first = None
        if debt and (sign == direction or abs(debt) >= 2):
            first = aligned if direction == sign else reversing
        states = {(debt, direction, first)}
        for tick in range(span):
            following = set()
            for q, d, due in states:
                if due is None or due > tick:
                    following.add((q, d, due))
                    if q and sign != d:
                        deadline = tick + aligned
                        if due is not None: deadline = min(deadline, due)
                        following.add((q, sign, deadline))
                if q:
                    left = q - sign
                    following.add((left, sign, tick + aligned if left else None))
            states = following
        actual = {(q, d) for q, d, due in states}
        assert actual <= interval(debt, direction, span, aligned, reversing)
        n += 1
    assert (2,-1) in interval(2,-1,5,2,5) and (2,-1) not in interval(2,-1,6,2,5)
    assert (1,-1) in interval(1,-1,100,2,5) and (1,1) not in interval(1,1,3,2,5)
    return n


if __name__ == '__main__':
    print("exhaustive one-interval timer cases", checked_small_timers())
    for path in map(Path, sys.argv[1:]):
        raw = json.loads(path.read_text())['signedEvents']
        events = [(t, d) for t, kind, d in raw if kind != 'pulse']
        for aligned, reversing in ((29000, 29000), (40000, 40000), (50000, 50000), (100000, 100000)):
            print(path.stem, aligned, reversing, envelope(events, aligned, reversing))
