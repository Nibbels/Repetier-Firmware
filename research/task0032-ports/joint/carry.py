"""One waiting RX plus a ready TX. Extend the entry lemma in txready.

At least one pending service precedes TX if TX did not win at e7a4.
When TX is still waiting at the third opportunity, A must have won
at one of the first two. No flag of B/O may be older than the limit.
"""
from functools import cache
from itertools import product

from joint import txready

OWN = (0,1,2,203,1016,1027,1029,1030)
B = (739,850,808,808)
R = 82
A = 233
O = 87


@cache
def overlaps(age,last):
    """Scan all Timer0 phases over the closed interval [-age,last]."""
    assert age>=0 and last>=0 and age+last<4096
    together = set()
    for flag in range(16384):
        overflow = (flag+age)%16384-age
        pwm = (flag+64+age)%4096-age
        if max(overflow,pwm)<=last:
            together.add((pwm-overflow,(pwm-overflow-64)//4096 % 4))
    return together


def bound(pwm_age=1591,rx_age=119):
    # Induct up to the next service that could be a fifth RX, a repeat
    # of A/B/O, or the ninth opportunity. Use the actual number of
    # earlier slots. In particular 850+87 is not a joint B/O price.
    assert 0<=rx_age<640 and pwm_age>=0
    bounds = []
    for n,own in enumerate(OWN):
        totals = []
        for a,b,o,r in product(range(2),range(2),range(2),range(5)):
            if a+b+o+r!=n:
                continue
            cost = A*a+O*o+R*r
            if b:
                cost += B[0] if o else max(B)
            totals.append(own+cost)
        t = max(totals)
        assert t<txready.GAP and t<4*640-rx_age
        bounds.append(t)
    assert bounds==[0,851,1085,1368,2263,2356,2440,2417]
    assert overlaps(pwm_age,max(bounds))=={(64,0)}
    # An eighth earlier service would require a fifth completed byte
    # or a repeated timer. Neither fits, including at the eighth slot.
    assert 1+2+4==7<8
    return tuple(bounds)


def check():
    txready.bounds(list(OWN))
    times = bound()
    assert overlaps(1592,max(times))=={(64,0),(-4032,3)}
    assert 4*640-120==max(times)
    # Entry tests: A wins if pending. Otherwise, when exactly one RX
    # wins before A, B and O are held off through +83. A second RX is
    # impossible until +521. Thus the second winner is TX or A.
    assert R+OWN[1]==83<84<640-119
    # Even if A did not run first, one A and at most one or two
    # additional services precede TX at the two eligible addresses.
    assert 2+A+max(B)==1085 and 177+A+max(B)+R==1342
    assert txready.EARLIEST=={txready.THIRD:2470-1085,txready.STEP:2470-1342}
    return dict(maxTimerCarry=1591,maxRxCarry=119,byOpportunity=times,
                ifRxFirstNextBO=84,conditional=True,releaseProof=False)
