"""Bounds for recurring same-sign pure-E demand and the two RF2000 168-step strokes."""
from math import isqrt
import json

CLOCK = 16_000_000
SCALE = 1 << 23
RATIO_MAX = 419430
WAIT = 64 * (36 + 2)
OWN = 283
POST_GATE_PREFIX = 401
POST_ARM_PREFIX = 134
GROUPS = 20
assert GROUPS * RATIO_MAX < SCALE


def jump(response):
    return ((WAIT + response + OWN) // 64) * 64


def earned(gap, response):
    """Aligned physical STEPs, or empty, after the effective previous base."""
    return max(0, 1 + (gap + POST_ARM_PREFIX - WAIT - 1) // jump(response))


def eligible_thresholds(response):
    j = jump(response)
    return dict(
        sampleGridJump=j,
        minimumConstantPeriodForTwenty=j + WAIT // GROUPS + 1 - POST_GATE_PREFIX,
        minimumConstantPeriodFromFirstArm=j + (WAIT + POST_GATE_PREFIX - POST_ARM_PREFIX) // GROUPS
                                             + 1 - POST_GATE_PREFIX,
        singleLongPeriodInTwenty=j + WAIT + 1 - POST_GATE_PREFIX,
        minimumPostBasePeriodForTwo=j + WAIT + 1 - POST_ARM_PREFIX,
        minimumPostBasePeriodForThree=2 * j + WAIT + 1 - POST_ARM_PREFIX,
    )


def stationary_intervals():
    # Independently reconstruct the pinned aggregate profile. Any integer cap
    # yielding its 2,305-clock plateau gives the very same 168 periods.
    acc = 1_680_000
    count = 168
    cap_min = (CLOCK + 2305 - 1) // 2305
    cap_max = (CLOCK - 1) // 2304
    all_periods = set()
    for cap in range(cap_min, cap_max + 1):
        roots = [isqrt(min(cap * cap, 2 * acc * i, 2 * acc * (count - i)))
                 for i in range(count + 1)]
        denoms = [max(isqrt(acc), a + b) for a, b in zip(roots, roots[1:])]
        all_periods.add(tuple((2 * CLOCK + d - 1) // d for d in denoms))
    profile, = all_periods
    assert sum(profile) == 453392 and min(profile) == 2305
    assert profile[:2] == (17458, 7232) and profile[-1] == 17458
    return profile[1:]


def stroke(gaps, response, startup_gate, compensation):
    # The independently qualified five-group startup bounds y minus C by
    # startup_gate (3 or 2) at H6. At most one extra has occurred. Track its
    # age explicitly; age 20 allows the next group to have an extra.
    states = {20: startup_gate}
    if compensation:
        states.update({age: startup_gate + 1 for age in range(1, 6)})
    peak = startup_gate + 1 + int(compensation)
    for i in range(5, len(gaps) + 1):
        next_states = {}
        for age, before in states.items():
            for extra in range(1 + int(compensation and age == 20)):
                end = before + 1 + extra
                peak = max(peak, end)
                if i < len(gaps):
                    end = max(0, end - earned(gaps[i], response))
                new_age = 1 if extra else min(20, age + 1)
                # Aligned service and arrivals are monotone in debt. Keep the
                # highest debt for each age, including optional earlier service.
                next_states[new_age] = max(next_states.get(new_age, 0), end)
        states = next_states
    return dict(peak=peak, lastPublication=max(states.values()))


def fast_control(length):
    residual = 0
    debt = 2
    for i in range(length):
        gate = 3072 * i
        sample = gate + 128
        after = gate + 220
        base = gate + 470
        next_gate = gate + 3072
        flag = sample - sample % 64 + WAIT
        assert 0 <= next_gate - flag == 512 <= 3933
        assert next_gate - after >= 2305 + POST_GATE_PREFIX
        assert next_gate - base >= 2305 + POST_ARM_PREFIX
        extra, residual = divmod(residual + RATIO_MAX, SCALE)
        debt += (1 + extra) - 1
    return debt


def main():
    gaps = stationary_intervals()
    assert all(p + POST_ARM_PREFIX > 2688 for p in gaps[:5])
    assert all(p + POST_ARM_PREFIX > WAIT for p in gaps[5:])
    results = {}
    for response in (5804, 4121, 3933):
        data = eligible_thresholds(response)
        data['lastIntervalPulseCredits'] = earned(gaps[-1], response)
        data['stroke'] = {}
        for ratio in (0, RATIO_MAX):
            reverse = stroke(gaps, response, 3, bool(ratio))
            forward = stroke(gaps, response, 2, bool(ratio))
            data['stroke'][ratio] = dict(
                retract=reverse, recovery=forward,
                combinedPressureError=[-reverse['peak'],
                    max(3, forward['peak'], forward['lastPublication'] + 1)])
        results[response] = data
    for key, limit in [(0, [-4, 3]), (RATIO_MAX, [-13, 12])]:
        assert all(v['stroke'][key]['combinedPressureError'] == limit for v in results.values())
    for response, last in [(5804, (12, 11)), (4121, (11, 10)), (3933, (11, 10))]:
        case = results[response]['stroke'][RATIO_MAX]
        assert (case['retract']['lastPublication'], case['recovery']['lastPublication']) == last
    return dict(prescaler=64, shortVisibleWait=WAIT, ownInvocationUpper=OWN,
                gated168ProfileMinMax=[min(gaps), max(gaps)], retainedGapsPerStroke=len(gaps),
                rf2000ByPendingResponse=results,
                fastContractDebtAfter400And4000=[fast_control(400), fast_control(4000)],
                releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(main(), indent=2))
