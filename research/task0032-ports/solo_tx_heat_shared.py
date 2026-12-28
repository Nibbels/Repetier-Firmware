"""X44 #2995, one Timer3 clock for the foreground and COMPB.
Use the same inputs and conditions as solo_tx_heat_clock.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_heat_clock as prior

chain,dms,wrap = prior.chain,prior.dms,prior.wrap
grid = chain.grid


def restricted(solve,merge,common,one,failed):
    # A COMPB synchronization in this history leaves at most one more
    # TOV3. That foreground synchronization must reject continuity.
    # Otherwise its active lease would postdate the earlier overflow.
    late = {0xd17c:0xd180,0xd1a8:0xd1aa,0xe48c:0xe48e,0x1f47a:0x1f47c}
    no = {0xde54:0xde5a,0xde66:0xde6a}
    # Keep every fault exit before the snapshot. Without an age check
    # failure, the e510 arm is impossible. Otherwise e4c4 must reject.
    sensor = solve(common|no,True)
    clean = [solve(one|no|age,False) for age in ({0xe4c4:0xe454},{0xe50e:0xe4a6})]
    grant = merge([failed,*clean])
    discontinuous = [solve(common|late|test,True) for test in ({0xde54:0xde5a},{0xde66:0xde6a})]
    free = {p:sensor[p] if p>=0x1f40e else grant[p] for p in wrap.START}
    bound = merge([free,*discontinuous])
    assert (free[0xe438][0],free[0x1f414][0])==(392,167)
    assert (bound[0xe438][0],bound[0x1f414][0])==(392,206)
    print('HEAT_SHARED_CURVE',bound[0xe438],bound[0x1f414],flush=True)
    return bound


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    caps,plain = proof
    assert adjusted.keys().isdisjoint(caps)
    rest = {k:b for k,b in remaining.items() if k[1] not in caps}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        group = {k:b for k,b in remaining.items() if (k[0] in dms.NULL)==empty and k[1] in caps}
        for charge,curves in ((plain,table),(prices,caps)):
            result = chain.check(group,rows,charge,curves,*entry,costs,gap,pending,
                allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
            for k,b in result.items():
                if group[k]&b:
                    rest[k] = rest.get(k,0) | (group[k]&b)
    print('HEAT_SHARED',name,tx,first,chain.counts(rest),sum(b.bit_count() for b in rest.values()),
          [(hex(p),hex(q)) for p,q in sorted(remaining.keys()-rest.keys())],'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old,profile = prior.refine,grid.profile
    limits,charges = [],[]
    def collect(*args):
        limits.append(restricted(*args))
        return old(*args)
    def watch(*args):
        extra = profile(*args)
        # Without a synchronization there cannot be a retry. The flag
        # at de66 persists through de72, which then dispatches de74.
        costs = grid.prices(extra,sync=0)
        assert costs == (584,695,653,653)
        charges.append(costs)
        assert 691+(12500+1)*256+2*4096 < 65536*256
        print('HEAT_SHARED_COMPB',costs,flush=True)
        return extra
    def check(*args):
        caps, = limits
        plain, = charges
        qualify((caps,plain),*args,follow=follow)
    with patch.object(prior,'refine',collect),patch.object(grid,'profile',watch):
        prior.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
