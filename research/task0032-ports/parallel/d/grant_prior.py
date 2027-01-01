"""Timer1 arrivals measured in executed foreground cycles, X44 idle grant."""
import json
from parallel.d import grant_grid

# Include a cut instruction and a resumed instruction, even when only one applies.
BLACKOUT = 994+6+6
PHASE = 4
LOWER = 1567
ACK = 10


def foreground(period=3001,*,first='idle',second_top=3000):
    """Requires an unmissed first period and a continuously enabled pending flag."""
    if (type(period) is not int or not 1<=period<=65536 or
            type(second_top) is not int or not 0<=second_top<=3000 or
            first not in ('idle','regular')):
        raise ValueError('bad Timer1 assumptions')
    one = period+PHASE+BLACKOUT
    sticky = one+BLACKOUT
    clamped = sticky+128+32+PHASE
    nominal = period+PHASE+second_top+1+PHASE-grant_grid.MIN[first]+BLACKOUT
    return dict(firstBy=one,stickyBy=sticky,clampedBy=clamped,nominalBy=nominal,
                secondBy=max(sticky,clamped,nominal),
                distinctByPriority=period-PHASE>LOWER+BLACKOUT+ACK)


def split():
    """Limit total pauses and the final one separately for a pending B."""
    # The 13th completion either forces B2, or bounds the 14th from above.
    early = grant_grid.bound(16,3,regular=1,idle=1,clear=False)
    shorter = grant_grid.bound(16,4,regular=1,idle=1,clear=False)
    assert early['k']==13
    total = min(early['through']+grant_grid.MIN['pwm'],shorter['through'])
    last = early['work']-2*4096-640
    return dict(phaseAndGaps=total,lastGap=last,work=early['work'])


def check():
    if not __debug__:
        raise ValueError('assertions required')
    d = foreground()
    assert d['distinctByPriority'] and d['secondBy']==6619<6698
    # Second handler could be a correction-only continuation.
    both = [grant_grid.bound(16,3,regular=1,idle=1,clear=b)['through']
            for b in (True,False)]
    assert both==[809,577]
    assert split()==dict(phaseAndGaps=809,lastGap=65,work=8897)
    return dict(foreground=d,split=split(),margin=6698-d['secondBy'],wireWithClearB=both[0],
                wireWithoutClearB=both[1],runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(),sort_keys=True))
