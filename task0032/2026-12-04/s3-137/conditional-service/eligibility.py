"""Debt bounds conditional on a maximum service gap during continuous eligibility."""
import argparse
import json
from pathlib import Path


def directional_bound(events, gap, sign):
    # A directional debt above one starts at a target update, with previous
    # debt <=1 (zero at trace start). Before that epoch ends, every service
    # pulse reduces this debt. At the endpoint a coincident pulse may still
    # be pending, so charge only service deadlines strictly before it.
    assert gap >= 1 and sign in (-1, 1)
    worst = 0
    for start, (first, _) in enumerate(events):
        debt = 0 if start == 0 else 1
        for time, change in events[start:]:
            debt += sign * change
            guaranteed = max(0, (time - first - 1) // gap)
            worst = max(worst, debt - guaranteed)
    return worst


def largest_gap(events, limit, sign):
    # Integer clocks. None means that this target sequence fits the limit
    # with even zero guaranteed service. Zero means even one clock fails.
    lo, hi = 0, events[-1][0] - events[0][0] + 1
    if directional_bound(events, hi, sign) <= limit:
        return None
    while hi - lo > 1:
        mid = (hi + lo) // 2
        if directional_bound(events, mid, sign) <= limit:
            lo = mid
        else:
            hi = mid
    return lo


def trace(d):
    events = []
    base = lead = physical = debt = longest = 0
    negative = positive = 0
    eligible_since = None
    forward = reverse = 0
    last = -1
    for time, kind, change in d['signedEvents']:
        assert time > last, 'ambiguous ordering requires explicit tie handling'
        last = time
        old = debt
        if kind == 'pulse':
            assert abs(change) == 1 and old * change > 0
            physical += change
            forward += change > 0
            reverse += change < 0
        else:
            assert kind in ('base', 'lead')
            events.append((time, change))
            if kind == 'base':
                base += change
            else:
                lead += change
        debt = base + lead - physical
        negative, positive = min(negative, debt), max(positive, debt)
        if eligible_since is not None:
            longest = max(longest, time - eligible_since)
        if abs(debt) < 2:
            eligible_since = None
        elif abs(old) < 2 or old * debt < 0 or kind == 'pulse':
            eligible_since = time
    assert lead == debt == 0 and base == physical == d['nominalE']
    assert [negative, positive] == d['targetSignedLagRange']
    assert (forward, reverse) == (d['physicalForward'], d['physicalReverse'])
    assert eligible_since is None
    result = dict(maximumObservedEligibleIntervalClocks=longest,
                  targetLagSteps=[negative, positive], signedPulses=[forward, reverse], net=base,
                  physicalStepsPerMM=d['calibration'][3], targetPublications=len(events))
    if longest:
        result['conditionalDirectionalBoundsAtObservedGap'] = [
            -directional_bound(events, longest, -1), directional_bound(events, longest, 1)]
        assert result['conditionalDirectionalBoundsAtObservedGap'][0] <= negative
        assert positive <= result['conditionalDirectionalBoundsAtObservedGap'][1]
    result['sufficientMaximumServiceGapClocks'] = {
        str(k): {label: largest_gap(events, k, sign) for label, sign in [('positive', 1), ('negative', -1)]}
        for k in (2, 3, 4)}
    return result


def self_test():
    # Independent small integer-time state enumeration. At each tick check
    # both publication/edge orders. Any eligible episode lasting a full gap
    # must take a pulse or end through cancellation by that deadline.
    from itertools import product
    for arrivals in product((-2, 0, 1, 2), repeat=4):
        events = [(t, change) for t, change in enumerate(arrivals) if change]
        if not events: continue
        for h in (1, 2, 3):
            states = {(0, 0)}
            bounds = {-1: 0, 1: 0}
            for change in arrivals:
                after = set()
                for old, age in states:
                    for before in (True, False):
                        for serve in (True, False):
                            q, a = old, age
                            for op in (('edge', 'change') if before else ('change', 'edge')):
                                prior = q
                                if op == 'edge':
                                    if not serve or not q: continue
                                    q -= 1 if q > 0 else -1
                                    a = 0
                                else:
                                    q += change
                                if abs(q) < 2 or q * prior <= 0: a = 0
                                bounds[1] = max(bounds[1], q)
                                bounds[-1] = max(bounds[-1], -q)
                            if a < h or abs(q) < 2:
                                after.add((q, a + 1 if abs(q) >= 2 else 0))
                states = after
            for sign in (-1, 1):
                assert bounds[sign] <= max(1, directional_bound(events, h, sign)), (arrivals,h,sign,bounds)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', type=Path, nargs='+')
    args = parser.parse_args()
    self_test()
    print(json.dumps({f.stem: trace(json.loads(f.read_text())) for f in args.files}, indent=2))
