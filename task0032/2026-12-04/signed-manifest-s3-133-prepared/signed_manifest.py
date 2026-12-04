#!/usr/bin/env python3
"""Conditional signed E tracking for a complete ordered queue manifest.

Uses the existing NominalChainEnvelope lower chronology. No new firmware
owner, rate selection, or absolute compare-demand bound. Input service is
an independently justified lower rate-latency curve during *every* eligible
fixed-sign high-debt epoch, including arm and entry delays. See README.md.
"""
from fractions import Fraction
from advance_arrival import NominalChainEnvelope

U = 1 << 23


def maximum_excursion(chain, segments, ratio, direction, rate):
    """Max of zero and weighted contiguous first-store sum minus rate*span.

    Return an exact Fraction for the compressed LOWER chronology. The caller
    supplies the very same immutable segments used to construct chain.
    Favorable slots have weight 1+ratio/U, unfavorable slots weight -1.
    No loop over steps; at most two prefix queries per boundary/gap.
    """
    assert type(ratio) is int and 0 <= ratio <= U
    assert direction in (-1, 1)
    rate = Fraction(rate)
    assert rate >= 0
    den = rate.denominator
    charge = rate.numerator * U
    first = best = ending = 0
    for _, count, sign, _ in segments:
        if not count:
            continue
        weight = (U + ratio if sign == direction else -U) * den
        if first:
            gap = chain.prefix(first) - chain.prefix(first - 1)
            ending = max(weight, ending + weight - charge * gap)
        else:
            ending = weight
        best = max(best, ending)
        if count > 1:
            gap = chain.prefix(first + 1) - chain.prefix(first)
            # Repeated f(x)=max(w,x+w-charge*gap), starting with x>=w.
            # Monotone within the constant-gap, constant-weight run.
            ending = max(weight, ending + (count - 1) * (weight - charge * gap))
            best = max(best, ending)
        first += count
    assert first == chain.nominal
    return Fraction(best, U * den)


def ceil(x):
    return -(-x.numerator // x.denominator)


def signed_manifest_bound(segments, ratio, rate, latency, maximum_lead, initial_carry):
    """Conditional upper bounds on signed base residual Q=P-L and debt P.

    Nonnegative rate (steps/cycle), latency (cycles) include the complete
    independently bounded initial publication/arming delay and endpoint
    convention. Within an eligible high-debt prefix of length t, completed
    service >= max(0, rate*(t-latency)). Stable calibration/lifecycle, all
    logical slots in order (or a terminal prefix), and complete Q23 owner
    transactions; no other E publications except bounded lead changes.
    A zero rate gives a service-independent finite-manifest fallback.
    """
    assert type(ratio) is int and 0 <= ratio <= U
    assert type(latency) is int and latency >= 0
    assert type(maximum_lead) is int and 0 <= maximum_lead <= 16383
    assert type(initial_carry) is int and 0 <= initial_carry <= 32768
    rate = Fraction(rate)
    assert rate >= 0
    segments = tuple(segments)
    chain = NominalChainEnvelope(segments)
    splits = 2 if ratio and chain.nominal else 0
    carry = max(1, initial_carry)
    rows = {}
    for direction in (1, -1):
        independent = maximum_excursion(chain, segments, ratio, direction, 0)
        slope = maximum_excursion(chain, segments, ratio, direction, rate)
        deficit = min(ceil(independent), ceil(slope + rate * latency)) + splits
        rows[direction] = dict(serviceIndependent=str(independent),
                               slopeExcursion=str(slope), deficitUpper=deficit)
    positive = carry + rows[1]['deficitUpper']
    negative = carry + maximum_lead + rows[-1]['deficitUpper']
    return dict(conditional=True, releaseProof=False,
                completeManifestRequired=True, physicalToleranceSelected=False,
                nominalSlots=chain.nominal, splitExtraUpper=splits,
                serviceRate=str(rate), serviceLatency=latency,
                positive=rows[1], negative=rows[-1],
                baseResidualLowerSteps=-negative, baseResidualUpperSteps=positive,
                pendingLowerSteps=-negative, pendingUpperSteps=positive+maximum_lead,
                absolutePendingUpperSteps=max(negative,positive+maximum_lead),
                conditionalBaseReservationFits=positive<=16382 and negative<=32765,
                heldSingletonWallAgeUpperCycles=None)
