"""Independent reduced-clock model with sticky pending flags at compulsory gates."""
import json
from itertools import product
from gated_stroke import advance

SHORT=3
LONG=5


def hardware(case,normal_ticks,gate,publication,extra,force=True):
    # Real state: y, direction, remaining chunk, clock class, ticks to flag.
    # -1 represents a masked clock. Model zero-cycle service (including its
    # new compare) on either side of the base; the analytic mark consumes
    # the nested ISR before renewing the next gate gap.
    start_y,d,r,long,left=case
    states={(start_y,d,r,long,left)}
    for tick in range(1,gate+1):
        next_states=set()
        for y,d,r,long,left in states:
            due=max(0,left-1) if left>=0 else -1
            before={(y,d,r,long,due)}
            if publication==tick:
                y+=1+extra
                eligible=y!=0 and (abs(y)>=2 or d==(1 if y>0 else -1))
                if due==-1 and eligible:
                    # Retain the near match (possibly with an outstanding
                    # old cooldown) or replace OCR and consume that chunk.
                    before={(y,d,r,long,1),(y,d,0,long,(LONG if long else SHORT) if r else 1)}
                else:
                    before={(y,d,r,long,due)}
            for y,d,r,long,due in before:
                if due!=0 or tick!=gate or not force:
                    next_states.add((y,d,r,long,due))
                if due!=0:
                    continue
                if r:
                    next_states.add((y,d,0,True,LONG))
                elif not y:
                    next_states.add((y,d,0,long,-1))
                else:
                    sign=1 if y>0 else -1
                    if d==sign:
                        next_states.add((y-sign,d,0,False,normal_ticks))
                    else:
                        if abs(y)==1:
                            next_states.add((y,d,0,long,-1))
                        # A drain can permit either singleton alignment.
                        next_states.add((y,sign,0,True,LONG))
        states=next_states
    return states


def check():
    cases=outcomes=0
    for y,d,r,long in product(range(-2,5),(-1,0,1),(0,1),(False,True)):
        # A positively eligible masked owner before an already-committed
        # group is unreachable. A retained remaining chunk must mature
        # on an existing short wake or an outstanding long compare.
        may_mask=y==0 or (abs(y)==1 and d!=(1 if y>0 else -1))
        for left in range(-int(may_mask),(LONG if long or r else SHORT)+1):
            for gate,publication,extra in product((3,4,5,6,7),(1,2),(0,1)):
                state=(y,d,r,long)
                end,_,_=advance({(state,20 if extra else 2)},0,extra,
                                 gate,gate-publication,SHORT,LONG)
                true=hardware((*state,left),SHORT,gate,publication,extra)
                for yy,dd,rr,ll,_ in true:
                    # long is an upper-duration class, so a possibly-long
                    # shadow safely includes a definitely-short real state.
                    assert any(s[0]==yy and s[1]==dd and s[2]==rr and (s[3] or not ll)
                               for s,_ in end),(state,left,gate,publication,extra,(yy,dd,rr,ll),end)
                cases+=1
                outcomes+=len(true)
    # No mandatory gate: a sticky pending event can stay unserved.
    missed=hardware((2,1,0,False,1),SHORT,7,2,0,False)
    assert any(row[0]==3 for row in missed)
    # An eligible but unaligned preexisting clock may only align on a gate.
    first=hardware((2,-1,0,False,1),SHORT,7,2,0,True)
    assert any(row[0]==3 and row[1]==1 for row in first)
    return dict(concreteGateCases=cases,reachableOutcomes=outcomes,
                missingGateCounterexample=True,directionOnlyGateCounterexample=True)


if __name__=='__main__':
    print(json.dumps(check(),indent=2))
