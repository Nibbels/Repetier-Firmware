"""Independent finite-state check of arbitrary lead changes around positive base groups."""
from collections import deque
from itertools import product
import json

# State is (base minus motor position, direction, service countdown,
# remaining reset wait as visits, ticks since last batch). Translate all
# absolute positions by B. Arbitrarily change L at every tick. A service
# opportunity occurs every 1..period ticks and allows one owner action.
def service(base, direction, lead, cooldown):
    pending = base+lead
    sign = (pending>0)-(pending<0)
    if cooldown:
        return base, direction, 0
    if not sign:
        return base, direction, 0
    if sign == direction:
        return base-sign, direction, 0
    if abs(pending) >= 2:
        return base, sign, 0
    return base, direction, 0


def explore(cap, batch, period, gap):
    states = {(0, d, 0, cool, gap) for d in (-1,0,1) for cool in (0,1)}
    todo = deque(states)
    peak = low = 0
    withhold = False
    while todo:
        base, direction, due, cool, age = todo.popleft()
        for lead in range(cap+1):
            for additions in ([0,*range(1,batch+1)] if age==gap else [0]):
                age2 = min(gap,1+(0 if additions else age))
                branches = []
                if due:
                    branches.append((base+additions, direction, cool, [due-1]))
                # Both orders for a base group coincident with service.
                before, d, c = service(base, direction, lead, cool)
                branches.append((before+additions,d,c,range(period)))
                after, d, c = service(base+additions,direction,lead,cool)
                branches.append((after,d,c,range(period)))
                withhold |= bool(abs(base+lead)==1 and direction!=base+lead and not cool
                                 and before==base)
                for error in (base+additions, before, after, before+additions):
                    peak, low = max(peak,error), min(low,error)
                    if peak > batch+1:
                        return len(states), low, peak, withhold
                    assert -cap <= error
                    assert -cap <= error+lead <= batch+1+cap
                for e,d,c,phases in branches:
                    for phase in phases:
                        row = (e,d,phase,c,age2)
                        if row not in states:
                            states.add(row)
                            todo.append(row)
    return len(states), low, peak, withhold


def check():
    total = cases = 0
    for cap,batch,period in product(range(1,5), (1,2), (1,2,3)):
        # First visit can consume the old cooldown; next can align. All
        # continuously eligible later visits emit toward the positive base.
        gap=(batch+2)*period+1
        states,low,high,held = explore(cap,batch,period,gap)
        assert -cap <= low and high <= batch+1 and held
        total += states
        cases += 1
    # A compressed pair and an insufficient service deadline really can
    # violate both bounds. Retain opposite-direction singleton as a witness.
    assert explore(3,1,3,1)[2]>2 and explore(3,2,3,1)[2]>3
    # Starting B=X=0, unaligned singleton at L=0 stays pending forever.
    assert service(1,-1,0,0) == (1,-1,0)
    assert service(1,0,0,0) == (1,0,0)
    assert service(1,1,0,0) == (0,1,0)
    # Reversing base is outside the monotone theorem: a subsequent backwards
    # batch can make X exceed the new B+cap while all prior pulses are valid.
    cap=3
    base,physical=4,4+cap
    assert (base-1)-physical < -cap
    return dict(exhaustiveSmallDomains=cases,translationStates=total,
                insufficientSpacingCasesRejected=2,oppositeSingletonObserved=True,
                backwardBaseCounterexample=True)


if __name__=='__main__':
    print(json.dumps(check(),indent=2))
