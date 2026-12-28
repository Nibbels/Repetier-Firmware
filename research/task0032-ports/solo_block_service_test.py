"""Cross-check the mixed-block service envelope independently of the Q16 solver."""
from bisect import bisect_right
from itertools import product
from pathlib import Path
import sys
import solo_block_service as model
from solo_block_finish import records
from solo_block_jitter import traces, inputs
from solo_block_visibility import squared

from math import isqrt


def endpoints():
    # Exhaust all placements of joins and base requests on short paths.
    pairs = count = 0
    for n in range(1,7):
        for bits in product(range(2),repeat=2*n-1):
            base = [i for i in range(n) if bits[i]]
            ends = [i for i in range(1,n) if bits[n+i-1]]+[n]
            for d,m,plus,minus in model.spans(n,base,ends):
                rows = []
                for i in range(n-d+1):
                    j = i+d
                    # Count the actual spaces and the two independent
                    # end conventions, without prefix sums or slicing.
                    rows.append((sum(x not in ends for x in range(i+1,j)),
                                 sum(i<=x<=j for x in base),sum(i<x<j for x in base)))
                    pairs += 1
                a,b,c = zip(*rows)
                assert (m,plus,minus) == (min(a),max(b),min(c))
            count += 1
    print('short paths',count,'index pairs',pairs)


def projection():
    # The two sides of each positive lead threshold and all gains.
    count = 0
    for g,v in product((147,150,152),range(model.V_MAX+1)):
        lo,part = divmod(g*v,65536)
        for h in {lo,min(model.CAP,lo+bool(part))}:
            limit = model.ceil(65536*(h+1),147)**2-1
            assert v*v+2*v <= limit and h <= model.CAP
            count += 1
    # Every old and new difference allowed by the two projections,
    # including a transition reached below its nominal rate. With r
    # equal to the old nominal, the same formula returns new exactly.
    n = 0
    jump = model.transfer()
    for old in range(1,3767):
        for delta in range(-2,3):
            new = old+delta
            if not 1<=new<=3766:
                continue
            # The difference floor(delta*r/old) is monotone. Compare
            # both ends, including the extreme of the fractional energy.
            for r in (0,1,old-1,old):
                v = new*r//old
                assert v-r == delta*r//old and abs(v-r)<=2
                assert max(abs(v*v-e) for e in (r*r,r*r+2*r)) <= jump-model.G
                n += 1
    print('lead checks',count,'transfers',n)


def validate(d):
    x,grid = squared(d)
    assert all(r[4]==0x2d660 for r in d['pulses']
               if r[0]>d['commands'][7] and r[1:4]==[0,True,True])
    assert len(x)==model.N and d['blockFeed']==5880
    assert grid[0][-1]==grid[-1][-1]==0
    energy = {}
    for (pos,slot,g,e),(t,v,ptr,gain) in zip(grid,d['rates'],strict=True):
        assert (v,gain,pos) == (isqrt(e),g,bisect_right(x,t))
        assert not pos or abs(e-energy[pos-1])<=model.G
        assert e<=model.V_MAX**2
        if pos in energy:
            assert e==energy[pos]==0
        energy[pos] = e
    assert len(energy)==model.N+1
    end = {r[0] for r in model.PROFILES}
    for i in range(1,model.N):
        if i not in end:
            denom = isqrt(energy[i])+isqrt(energy[i+1])
            assert x[i]-x[i-1] >= 338+model.ceil(32_000_000,denom)
    updates,drain = inputs(d)
    assert [bisect_right(x,t) for t,q,state in updates if q is None]==model.BASE
    assert [bisect_right(x,t) for t,q,state in updates if q is not None]==[r[0] for r in grid]
    assert drain>updates[-1][0]>x[-1]
    return len(updates)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply block, gap, supply and phase roots')
    endpoints()
    projection()
    root,gap,supply,phase = map(Path,sys.argv[1:])
    count = checked = 0
    for source in (traces('reference',root/'reference',gap/'reference',supply/'reference'),records(phase)):
        for name,d in source:
            if d['blockFeed']==5880:
                checked += validate(d)
                count += 1
    assert count==23 and checked==23*7127+3
    print(count,'F5880 linked traces,',checked,'events, releaseProof=False')
