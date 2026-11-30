"""Conservative full-width E compare arrival bound.

A cooldown chunk consumes one invocation even if no pulse is due.
For K = ceil(maximum calibrated period/254), charge the potential
K*abs(pending) + ceil(remaining/254) + mismatch + armed.
A pulse reduces the first term by K and schedules at most K-1 further
chunks. A chunk, alignment or disarm reduces the potential by >=1.
Every external mutation (including resets/calibration, drains and policy
changes) can raise the latter terms by at most K+2. This deliberately
overcharges arbitrary cancellation/rearm and includes the carry-in.
A numerical count is conditional on a complete mutation and period envelope.
"""
MAX_INTERVAL = 0xffffffff

def service_budget(carry, magnitude, mutations, maximum_interval=MAX_INTERVAL):
    assert 0 <= carry <= 32768 and min(magnitude, mutations) >= 0
    assert 1 <= maximum_interval <= MAX_INTERVAL
    k = (maximum_interval+253)//254
    return k*(carry+magnitude)+k+2+(k+2)*mutations

def ordered_budget(events, carry, maximum_interval=MAX_INTERVAL):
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
        magnitude += abs(value)
        mutations += count
        sign = 1 if value > 0 else -1
        if sign != previous:
            runs += 1
        previous = sign
    potential = service_budget(carry,magnitude,mutations+controls,maximum_interval)
    return dict(carryPending=carry,absAdditions=magnitude,
        atomicAdditions=mutations,controlTransitions=controls,signRuns=runs,
        maximumIntervalTicks=maximum_interval,potentialServices=potential,
        upperServices=potential,releaseProof=False)

def self_test():
    assert ordered_budget([],0,36)["upperServices"] == 3
    assert ordered_budget([(100,100)],0,36)["upperServices"] == 403
    assert ordered_budget([(100,100)],0,255)["upperServices"] == 604
    changed = ordered_budget([(10,10),(-1,1),None,(-2,1)],5,36)
    assert changed["signRuns"] == 3 and changed["controlTransitions"] == 1
    assert changed["absAdditions"] == 13 and changed["atomicAdditions"] == 12
    assert ordered_budget([(4,4),(1,1)],0) == ordered_budget([(5,5)],0)
    assert service_budget(32768,0,0,MAX_INTERVAL)>32768

if __name__ == "__main__":
    self_test()
