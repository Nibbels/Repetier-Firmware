"""Mixed-sign material and pressure envelope with variable regular-fade compensation."""
import argparse
import json
from functools import lru_cache
from pathlib import Path

from signed_envelope import CLOCK, PERIOD, deadlines, digest, envelope, stationary_times, supply


class Material:
    def __init__(self, signs, ratio=419430, units=1 << 23, constant=False):
        self.forward = [0]
        self.signs = signs
        self.ratio = ratio
        self.units = units
        self.constant = constant
        for sign in signs:
            assert sign in (-1, 1)
            self.forward.append(self.forward[-1] + (sign == 1))

    def interval(self, start, stop):
        positive = self.forward[stop] - self.forward[start]
        negative = stop - start - positive
        base = positive - negative
        # Extra steps telescope to floor((entry remainder + signed ratio sum) / units).
        if self.constant:
            signed = base * self.ratio
            return base + signed // self.units, base - (-signed) // self.units
        lower = base + (-negative * self.ratio) // self.units
        upper = base - (-positive * self.ratio) // self.units
        return lower, upper


def lag_bounds(material, count, t, times, lead, service):
    # Minimum/maximum of B_now - B_historical, including the starting position
    # and the current base. Combine the physical-target hull and busy epochs.
    hull_low = hull_high = 0
    forward = reverse = 1
    for j in range(count):
        low, high = material.interval(j, count)
        hull_low = min(hull_low, low)
        hull_high = max(hull_high, high)
        earned = service(t - times[j])
        if material.signs[j] > 0:
            forward = max(forward, (1 if j else 0) + high - earned)
        else:
            reverse = max(reverse, (1 if j else -lead) - low - earned)
    return max(hull_low - lead, -lead - reverse), min(hull_high, forward)


def analyze(source, archive, trace, probes, constant=False):
    zero = envelope(source, archive, trace, probes)
    assert digest((source/'Repetier/ExtrusionCompensation.h').read_bytes()) == '6c4eca6eb0c8350ed7065e5ee14661c1dac0c8062671cdcea632ebfc9b40f11c'
    from advance_service import response_limited_lower_bound
    own, latency, arm = supply(archive, trace)

    @lru_cache(None)
    def service(span):
        window = span - arm - 1
        if window <= 0:
            return 0
        return response_limited_lower_bound(window, PERIOD, own, latency, 1)['completePulseLower']

    rows = [p for p in trace['queue'] if 'flags' in p and not p['flags'] & 1]
    times, _ = stationary_times(source, rows, probes, trace)
    signs = [direction for row in rows for direction in [1 if row['direction'] & 8 else -1] * row['e']]
    material = Material(signs, constant=constant)
    lead = zero['maximumAdmittedLead']
    before = [lag_bounds(material, i, t, times, lead, service) for i, t in enumerate(times)]
    after = [lag_bounds(material, i+1, t, times, lead, service) for i, t in enumerate(times)]
    low = min([-lead] + [a for a, _ in before + after])
    high = max([0] + [b for _, b in before + after])
    first_reverse = signs.index(-1)
    first_recover = signs.index(1, first_reverse)
    last_reverse = first_recover - 1
    assert signs == [1] + [-1]*168 + [1]*168
    retract_base = material.interval(0, first_recover)
    last_lag = after[last_reverse]
    # X reached before the first negative publication stays nonnegative owing
    # to positive B+L. At last reverse publication even its largest possible
    # position is negative, so an aligned negative pulse already occurred.
    min_reverse = -(retract_base[1] - last_lag[0])
    assert min_reverse > 0 and last_lag[1] <= 0
    coast = times[first_recover] - times[last_reverse]
    assert service(coast) >= -last_lag[0]
    # Actual lag is zero before recovery. Thus its positive additions all
    # contribute to the final signed displacement measured from this point.
    min_forward = material.interval(first_recover, len(signs))[0]
    final_steps = material.interval(0, len(signs))
    terminal_debt = max(abs(after[-1][0]), abs(after[-1][1]), lead)
    return dict(testedSha=zero['testedSha'], elfSha256=zero['elfSha256'],
                firstSourceLine=zero['firstLine'], lastSourceLine=zero['lastLine'],
                board=trace['board'], physicalStepsPerMm=trace['calibration'][3],
                clockHz=CLOCK, constantRatio=constant, maximumRatioQ23=material.ratio, unitsPerStep=material.units,
                occupancyProbes=zero['occupancyProbes'], leadCap=lead,
                signedNominalByMove=zero['signedBaseSteps'],
                baseMinusPhysical=[low,high], targetMinusPhysical=[low,high+lead],
                lastRetractBaseRange=retract_base, lastRetractLagRange=last_lag,
                reversePulsesRequiredByLastRetractBase=min_reverse,
                coastClocks=coast, coastSameSignPulseGuarantee=service(coast),
                settledBeforeUnretract=True, minimumGrossReverseBySettledRetract=-retract_base[1],
                minimumGrossForwardThroughSettledDrain=min_forward,
                netStepsThroughSettledDrain=final_steps, terminalDebtMax=terminal_debt,
                effectiveFinalDrainUpperClocks=deadlines(terminal_debt,own,latency),
                releaseProof=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'archive', 'zero_trace', 'probes', 'out'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    zero_trace = json.loads(args.zero_trace.read_bytes())
    probes = json.loads(args.probes.read_bytes())
    result = {name:analyze(args.source, args.archive, zero_trace, probes, fixed)
              for name,fixed in [('variableRatio',False),('constantMaximumRatio',True)]}
    args.out.write_text(json.dumps(result, indent=2) + '\n')
