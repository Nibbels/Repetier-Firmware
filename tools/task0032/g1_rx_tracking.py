"""Time-weighted Advance error for the checked load and credit replays."""
from bisect import bisect_right

Q = 65536


def tracking_error(start, times, rates, base, rises, net, *, gain, leads):
    """From the indicated setter (one-based) to the last physical E rise.

    Use the unrounded target of the most recent setter. Base publications
    and signed E rises change the error at their own timestamps. Integrate
    each half-open interval after applying every event at its left edge.
    """
    assert 1 <= start <= len(times) == len(rates) and rates[-1] == 0
    assert len(net) == len(rises) + 1 and net[0] == 0 and net[-1] == len(base)
    assert all(a < b for a, b in zip(times, times[1:]))
    assert len(leads) == len(times) and leads[-1] == 0
    begin, end = times[start-1], rises[-1]
    assert begin < end and times[-1] < end
    points = sorted(set(c for c in times + base + rises if begin <= c <= end))
    area = signed = above = 0
    rounded = quantization = integer_peak = above_rounded = 0
    for a, b in zip(points, points[1:]):
        actual = net[bisect_right(rises, a)] - bisect_right(base, a)
        i = bisect_right(times, a)-1
        target = rates[i]*gain
        error = actual * Q - target
        # Use the actual hysteretic result at the same setter. Differences
        # from the continuous target and from this integer target need not
        # have the same sign, so integrate each magnitude independently.
        delta = abs(actual - leads[i])
        rounding = abs(leads[i] * Q - target)
        assert rounding < Q
        rounded += delta*(b-a)
        quantization += rounding*(b-a)
        integer_peak = max(integer_peak, delta)
        if delta > 1:
            above_rounded += b-a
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
                meanAbsoluteVsLead=rounded/(end-begin), peakAbsoluteVsLead=integer_peak,
                meanQuantization=quantization/Q/(end-begin), aboveOneVsLeadCycles=above_rounded,
                minimumSignedSteps=low/Q, maximumSignedSteps=high/Q, aboveOneCycles=above)
