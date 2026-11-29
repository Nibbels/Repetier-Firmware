"""Advance finite-window arrival bound from ordered atomic publications.

Source contract: serviceTimerCompare emits one pulse toward zero, aligns
direction to nonzero pending, or disarms. Base/lead additions are signed
and representable. Control events partition the stream: any external
direction, draining, enable, inhibit or reset change must be represented.
They cannot increase absolute pending except via an explicit addition.

Within a run of same-sign additions, the pending sign can have at most
two nonzero phases: the opposite carry-in sign, then the addition sign.
Service never crosses zero. Per nonzero sign phase, direction aligns at
most once, and an eligible timer can disarm without a pulse at most once
at a mismatched singleton. After that disarm, a same-sign rearm needs
an eligible pending value; it aligns before any further pulse. A zero
pending disarm without pulse can occur once (carry-in or cancellation).
Ordinary final pulses disarm in the same service, not an extra service.
Thus at most five nonpulse services per sign run, including arbitrary
interleaved timer service. Empty/control-delimited epochs cost at most
the same. Use the independent potential bound too, taking the minimum
of two upper bounds for the same service count.

This bounds own CPU demand given arrivals, not lower service or elapsed
time. Actual planner/queue arrivals and external control counts must be
established independently for any workload admission.
"""

def ordered_budget(events, carry):
    assert type(carry) is int and 0 <= carry <= 32768
    magnitude = mutations = runs = controls = 0
    previous = 0
    for event in events:
        if event is None:
            controls += 1
            previous = 0
            continue
        value, count = event
        assert type(value) is int and value != 0
        assert type(count) is int and 1 <= count <= abs(value)
        # Each summarized event consists exclusively of same-sign additions.
        magnitude += abs(value)
        mutations += count
        sign = 1 if value > 0 else -1
        if sign != previous:
            runs += 1
        previous = sign
    potential = carry + 2 + magnitude + 2*(mutations+controls)
    run_bound = carry + magnitude + 5*(runs+controls+1)
    return dict(carryPending=carry,absAdditions=magnitude,
        atomicAdditions=mutations,controlTransitions=controls,signRuns=runs,
        potentialServices=potential,runServices=run_bound,
        upperServices=min(potential,run_bound),releaseProof=False)

def self_test():
    assert ordered_budget([],0)["upperServices"] == 2
    steady = ordered_budget([(100,100)],0)
    assert steady["potentialServices"] == 302
    assert steady["runServices"] == 110
    assert steady["upperServices"] == 110
    changed = ordered_budget([(10,10),(-1,1),None,(-2,1)],5)
    assert changed["signRuns"] == 3 and changed["controlTransitions"] == 1
    assert changed["absAdditions"] == 13 and changed["atomicAdditions"] == 12
    assert ordered_budget([(4,4),(1,1)],0) == ordered_budget([(5,5)],0)

if __name__ == "__main__":
    self_test()
