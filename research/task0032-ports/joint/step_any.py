"""X44 #2995, arbitrary TX at THIRD or STEP with a warm preceding timer grid.

No first-offer assumption. Use the linked evidence of step_coverage and the
original masks for these pairs. Never apply the first-ready masks here.
"""
from functools import reduce
from operator import or_
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_peers as n, step_third as h

s,f = n.s,n.f
OTHER = 111
SHORT = 1263
NORMAL = 1806
STEP = 1549


def clock():
    """Q immediately before the last instruction, then two or three NOPs."""
    assert s.B==(728,837,797,797) and n.gate.QUIET==(582,691,651,651)
    assert (s.A,s.R,s.O,s.later.AFTER)==(231,82,85,2321)
    assert max(84,85,87,90,86,111)==OTHER
    assert h.limits()['clock']==1780
    # General THIRD. Between the first B selection and the third,
    # two new matches must have occurred at least 4096 clocks apart.
    fixed = 4+3+198+2
    assert fixed+2*max(s.B)<4096
    pair = max(costs[q]+other[(q+1)%4] for q in range(4)
               for costs,other in ((s.B,n.gate.QUIET),(n.gate.QUIET,s.B)))
    assert pair==1488
    # After an A even allowing a B at both remaining opportunities
    # under the unshared prices, no new A can win early enough.
    after = s.later.AFTER-fixed-2*max(s.B)
    assert after==440>259
    assert fixed+max(pair+OTHER,max(s.B)+2*OTHER)==NORMAL
    # The five STEP peers and their corresponding THIRD addresses have
    # two earlier mandatory openings before Q. Even if A at Q displaces
    # a waiting B, another B cannot win by the third NOP.
    costs = n.gate.c.limits(196)
    age = costs['priorSuffix']+4+max(s.B)+s.A
    assert age==2364
    span = age+2+196+2+max(s.B)+s.A+OTHER+4
    assert span==3747<4096
    # At most one A up to the NOPs. The additional opening at e7ba
    # requires A and cannot extend the no-A prefix.
    assert 2+196+9+max(s.B)+2*OTHER<s.later.AFTER
    common = 4+2+196+max(s.B)
    assert common+2+2*OTHER==SHORT
    assert common+177+3*OTHER==STEP
    # If e7ba was used, A itself ran there. Otherwise only Q and the
    # three NOPs are in play. Charge the three remaining slots.
    assert s.later.AFTER-STEP>472
    assert STEP+1407+4<3000 and STEP+84+52+4+512<3000
    assert NORMAL+84+177+s.A+s.R+52+4+512<3000
    return dict(third=NORMAL,short=SHORT,step=STEP,span=span,
                nextA=after,nextAShort=s.later.AFTER-STEP)


def steps(proof,case,split,q,*,verify=True):
    """Individual price check without the special mixed-Z STEP credit."""
    assert q in n.PEERS and case[10][s.STEP]=={0:386} and case[12]==13
    assert q not in case[5] and q not in split
    tx = case[1]
    result = {}
    for row in proof.timelines(case,(s.STEP,q),split):
        prices,times,(i,t),slots,a,o = row
        bad = n.failures(row,tx,n.g.COMMON,verify)
        if not bad:
            continue
        assert 1<=i<=(3 if q<=n.PRE else 1) and (a,o)==(231,85)
        assert all(x<=472 and y<=1407 and STEP+y+4<3000 for x,y in bad)
        # No long re-entry, and a marked short return would have won
        # immediately. Reprice the remaining unmarked branches at 271.
        if times[i]-t==198:
            continue
        left = n.failures(n.short(row,271),tx,n.g.COMMON,verify)
        for key,bits in left.items():
            assert q==n.PRE
            result[key] = result.get(key,0)|bits
    return result


def refine(proof,plain,case,split,prior,*,verify=True):
    """Keep earlier masks on every site outside the two proved sets."""
    assert case[2]==1 and case[12]==13
    clock()
    case = h.grant_clock.restrict(case)
    pairs = {(s.THIRD,q) for q in h.SITES}|{(s.STEP,q) for q in n.PEERS}
    assert pairs<=prior.keys()
    result = {}
    for key in sorted(pairs):
        pc,q = key
        before = prior[key]
        old = reduce(or_,before.values(),0)
        if pc==s.THIRD:
            assert max(a for a,t in before)<=259
            bound = SHORT if q in n.PEERS else NORMAL
            branches = h.requirements(plain,case,key,split,verify=verify,clock=bound)
            new = reduce(or_,(b for bad in branches.values() for b in bad.values()),0)
        else:
            assert max(a for a,t in before)<=472
            new = reduce(or_,steps(proof,case,split,q,verify=verify).values(),0)
        result[key] = old&new
    return result
