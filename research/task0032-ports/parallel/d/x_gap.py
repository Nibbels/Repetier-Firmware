"""Finite two-end RX window during the X44 heater grant, #3002/#1438."""
import json
from parallel.d import first_e

# See x_work, arm_current, irq_current and wrap_current.
WIDE = (374,375,376,589,724)
REGULAR = (202,203,204,381,516)
TX, TAIL, A, AGAIN = 84, 501, 262, 2470


def openings(k, slots):
    """Own time after first foreground opening up to selection k+1."""
    return max(2*k, *(2*h+slots[k-h] for h in range(k+1)))


def bound(slots=WIDE, grant=537, tail=TAIL):
    if (len(slots)!=5 or any(type(t) is not int or t<0 for t in (*slots,grant,tail))
            or list(slots)!=sorted(slots)):
        raise ValueError('bad opening sequence')
    # A first violation at horizon: at most one B and O and one new A
    # until then, because the old Timer1 is closed after the TX selection.
    horizon = TX+tail+AGAIN
    if horizon+first_e.RX>=4096:
        raise ValueError('new B not excluded')
    prices = {}
    count = 0
    for wrap,b,row in first_e.geometry():
        bucket = (b<=horizon, wrap<=horizon)
        price = first_e.PWM[row]*bucket[0]+first_e.OVF*bucket[1]
        prices[bucket] = max(price,prices.get(bucket,0))
        count += 1
    assert count == 16384
    assert prices == {(False,False):0,(False,True):85,(True,False):837,(True,True):813}
    picks = []
    for j in range(2):
        late = grant+A+j*first_e.RX+max(
            cost+openings(1+j+sum(flags),slots) for flags,cost in prices.items())
        if late >= AGAIN:
            raise ValueError('second autonomous A not excluded')
        picks.append(late)
    # All bounds from TX selection except afterOld and margin.
    absolute = [TX+tail+p for p in picks]
    return dict(afterOld=picks,margin=AGAIN-max(picks),select=absolute,
                read=[p+first_e.READ for p in absolute],
                reti=[p+first_e.RX for p in absolute])


def check():
    if not __debug__:
        raise ValueError('assertions required')
    results = {f'{name}/{g}/{r}':bound(slots,g,r)
               for name,slots in (('wide',WIDE),('regular',REGULAR))
               for g,r in ((537,501),(392,487))}
    assert results['wide/537/501']['select']==[2786,3003]
    assert results['wide/537/501']['margin']==52
    return dict(results=results,conditional=True,releaseProof=False,runHistory=False)


if __name__ == '__main__':
    print(json.dumps(check(),sort_keys=True))
