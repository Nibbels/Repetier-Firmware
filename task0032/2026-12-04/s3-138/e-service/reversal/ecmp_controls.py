"""Enumerate independent finite signed ECMP accumulators, lead and timed service."""
from itertools import product
import json
from ecmp_service import Material, lag_bounds


def test_schedule(signs, gaps, lead, period, constant):
    units, maximum_ratio = 4, 2
    material = Material(signs, maximum_ratio, units, constant)
    times = [0]
    for gap in gaps:
        times.append(times[-1] + gap)
    arrivals = dict(zip(times, signs))
    service = lambda dt: max(0,(dt-1)//period)
    # Full state = material position, remainder, motor position, high-debt
    # direction, ticks since first eligible in this direction or last pulse.
    states = {(0,r,0,0,0) for r in range(units)}
    count = checked = 0
    for t in range(times[-1] + 1):
        lo,hi = lag_bounds(material,count,t,times,lead,service)
        assert all(lo <= b-x <= hi for b,_,x,_,_ in states)
        if t in arrivals:
            sign = arrivals[t]
            next_states = set()
            for b,r,x,d,a in states:
                for ratio in ((maximum_ratio,) if constant else range(maximum_ratio+1)):
                    # The owner separately stores the base and zero/one extra.
                    rem = r + sign*ratio
                    extra = 0
                    if rem < 0:
                        rem += units
                        extra = -1
                    elif rem >= units:
                        rem -= units
                        extra = 1
                    next_states.add((b+sign+extra,rem,x,d,a))
            count += 1
            states = next_states
        blo,bhi = material.interval(0,count)
        lo,hi = lag_bounds(material,count,t,times,lead,service)
        next_states = set()
        for b,r,x,prev,age in states:
            assert blo <= b <= bhi and lo <= b-x <= hi
            for l in range(lead+1):
                debt = b + l - x
                sign = (debt > 0) - (debt < 0)
                if sign:
                    next_states.add((b,r,x+sign,0,0))
                eligible = sign if abs(debt)>=2 else 0
                dt = (age if eligible==prev else 0)+1 if eligible else 0
                if dt < period:
                    next_states.add((b,r,x,eligible,dt))
                checked += 1
        states = next_states
    return checked


if __name__=='__main__':
    paths = checked = 0
    for length in range(1,6):
        for signs in product((-1,1),repeat=length):
            for pair in ((1,2),(3,1)):
                gaps = [pair[i%2] for i in range(length-1)]
                for lead,period,constant in product(range(3),(1,2,3),(True,False)):
                    checked += test_schedule(signs,gaps,lead,period,constant)
                    paths += 1
    print(json.dumps(dict(schedules=paths,leadAndMotorTransitions=checked,
                          allInitialRemainders=True,oppositeSingletonMayRemainHeld=True),indent=2))
