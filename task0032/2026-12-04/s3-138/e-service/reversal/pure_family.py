"""Bound all lengths of a unidirectional zero-lead stroke with one base per slot."""
from itertools import product
import json

from gated_stroke import optional_visits


def startup(initial):
    # The first five slot intervals permit even the 40-tick wait from
    # effective arm to the following gate. Overapproximate ECMP by
    # independently allowing zero or one extra for every nominal group.
    # c is a ghost sum of extras. Bounding y-c avoids spending the same
    # fractional remainder twice at an artificial prefix division.
    states={(s,0) for s in initial}
    peak=0
    for _ in range(5):
        next_states=set()
        for s,total in states:
            for pre in optional_visits(s):
                for extra in (0,1):
                    y,d,r,long=pre
                    updated=(y+1+extra,d,r,long)
                    count=total+extra
                    peak=max(peak,y-total,updated[0]-count)
                    eligible=updated[0]>0 and (d==1 or updated[0]>=2)
                    for visits,end in enumerate(optional_visits(updated)):
                        if not eligible or visits:
                            next_states.add((end,count))
        states=next_states
    assert all(s[0]>=0 and s[1]==1 and s[2]==0 and not s[3] for s,c in states)
    excess=max(s[0]-c for s,c in states)
    # For every following same-sign group a positive y+a is aligned and
    # the short 36-tick compare matures before the next gate. At least one
    # physical STEP is required. Thus (y+a-1)-(c+extra) <= y-c forever.
    return dict(numberOfStartupGroups=5,statesAtFirstStableGate=len(states),
                largestMaterialMinusExtraAtPublication=max(peak,excess+1),
                largestMaterialMinusExtraAtStableGate=excess)


if __name__=='__main__':
    any_start=product(range(-1,2),(-1,0,1),(0,1),(False,True))
    unknown=startup(any_start)
    settled=startup([(0,-1,0,False)])
    assert unknown['largestMaterialMinusExtraAtPublication']==4
    assert settled['largestMaterialMinusExtraAtPublication']==3
    print(json.dumps(dict(unknownEntryWithinOneStep=unknown,
                          settledOppositeDirection=settled),indent=2))
