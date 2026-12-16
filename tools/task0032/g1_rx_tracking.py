"""Time-weighted Advance error for the checked load and credit replays."""
from bisect import bisect_right

Q = 65536


def tracking_error(start, times, rates, base, rises, net, *, gain):
    """From the indicated setter (one-based) to the last physical E rise.

    Use the unrounded target of the most recent setter. Base publications
    and signed E rises change the error at their own timestamps. Integrate
    each half-open interval after applying every event at its left edge.
    """
    assert 1 <= start <= len(times) == len(rates) and rates[-1] == 0
    assert len(net) == len(rises) + 1 and net[0] == 0 and net[-1] == len(base)
    assert all(a < b for a, b in zip(times, times[1:]))
    begin, end = times[start-1], rises[-1]
    assert begin < end and times[-1] < end
    points = sorted(set(c for c in times + base + rises if begin <= c <= end))
    area = signed = above = 0
    for a, b in zip(points, points[1:]):
        actual = net[bisect_right(rises, a)] - bisect_right(base, a)
        error = actual * Q - rates[bisect_right(times, a)-1] * gain
        area += abs(error) * (b-a)
        signed += error * (b-a)
        if a == begin:
            low = high = error
        else:
            low, high = min(low, error), max(high, error)
        if abs(error) > Q:
            above += b-a
    return dict(firstSetter=start, beginCycle=begin, endCycle=end, cycles=end-begin,
                absoluteStepCycles=area/Q, meanAbsoluteSteps=area/Q/(end-begin),
                meanSignedSteps=signed/Q/(end-begin), peakAbsoluteSteps=max(abs(low), abs(high))/Q,
                minimumSignedSteps=low/Q, maximumSignedSteps=high/Q, aboveOneCycles=above)
