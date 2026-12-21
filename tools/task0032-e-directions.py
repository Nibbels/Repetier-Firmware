"""Check an asymmetric direction bound for the positive E candidate only.

Usage: python3 -B task0032-e-directions.py PRODUCTION_ROOT
The production bound assumes a two-unit threshold for BOTH signs.
Keep its negative excursion calculation. After at most one arbitrary
initial alignment, new negative alignments require disjoint negative
excursions of at least two units. In an alternating sequence with at
most m such alignments there are at most m+1 positive alignments in
the remainder. Charge the same two boundary vectors as the existing
calculation. This gives 1 + m + (m+1) + 2. Positive eligibility can
now include +1 even at nonzero lead. Requires fixed ownership, no
direction reset, no drain, no change to the negative threshold and the
same signed-event and window assumptions as advance_arrival. This is
a direction count, not a COMPA response or CPU-load certificate.
"""
from functools import lru_cache
from itertools import product
from pathlib import Path
import runpy
import sys


@lru_cache(None)
def service(debt, direction):
    """Allow every number of alignments and pulses before the next addition."""
    states = {(debt,direction,0)}
    if not debt:
        return states
    sign = 1 if debt>0 else -1
    if sign!=direction and debt==-1:
        return states
    turns = int(sign!=direction)
    for count in range(abs(debt)+1):
        states.add((debt-count*sign,sign,turns))
    return states


def advance(states, change):
    # For equal ending state the history with most direction changes dominates.
    end = {}
    for (pending,direction),count in states.items():
        for new,orientation,added in service(pending+change,direction):
            key = (new,orientation)
            end[key] = max(end.get(key,0),count+added)
    return end


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    source=Path(sys.argv[1])/'tools/task0032/advance_arrival.py'
    arrival=runpy.run_path(str(source))

    def bounds(events):
        weights=arrival['signed_excursion_weights']([[(v,False)] for v in events])
        original=arrival['signed_excursion_window']([100]*len(events),weights,10000)
        return original['directionServicesUpper'],2*original['negativeExcursionsUpper']+4

    witness=(-2,1)*3
    states={(0,0):0}
    for v in witness:
        states=advance(states,v)
    old,new=bounds(witness)
    assert states[0,1]==6 and old==4 and new==10
    print('three -2/+1 cycles, six alignments, original',old,'candidate',new)

    count=0
    seed=advance({(debt,direction):0 for debt,direction in product(range(-5,6),(-1,0,1))},0)
    def visit(prefix,states):
        nonlocal count
        if len(prefix)==6:
            return
        for change in (-2,-1,0,1,2):
            events=prefix+(change,)
            result=advance(states,change)
            _,upper=bounds(events)
            assert max(result.values())<=upper-2
            count+=1
            visit(events,result)
    visit((),seed)
    assert count==19530
    print(count,'ordered signed-event sequences including 33 initial states PASS')


if __name__=='__main__':
    main()
