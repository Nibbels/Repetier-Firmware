"""X44 #2995, preserve the publication branch through all seven openings.
Use the three inputs and operating conditions of solo_tx_fg_transport.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_fg_transport as prior

dms,chain = prior.dms,prior.chain
DECIDE,SKIP,PUBLISH = 0x92a4,0x92a6,0x92a8


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    assert op(DECIDE)==('sbrs','r4, 1') and op(SKIP)[0]=='rjmp'
    assert target(ins[SKIP][2])==0x93a8 and op(PUBLISH)==('in','r17, 0x3f')
    assert set(sites).isdisjoint((DECIDE,SKIP,PUBLISH))
    found = []
    for key,c in contexts.items():
        h = c['graph']
        for u in h:
            if u[0][0]!=DECIDE:
                continue
            assert u[1] and not u[2] and u not in c['calls']
            assert all(v[1] and not v[2] for v in h[u])
            ticks = {v[0][0]:edge_cycles(ins,cost,target,u[0],v[0]) for v in h[u]}
            assert ticks=={SKIP:1,PUBLISH:2} and len(h[u])==2
            found.append(key)
    assert sorted(found)==[(0x9034,1),(0x1f5e2,1)]
    print('DMS_PUBLISH_SITES',len(found),ticks,flush=True)
    return ticks


def qualify(ticks,name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    group = {k:b for k,b in pairs.items() if k[1]==DECIDE}
    assert {p for p,q in group}<={0xe7f6,0xe802} and not ({p for p,q in group} & dms.NULL)
    # Both successors are themselves open. Include the first instruction
    # once, then use six bounds for that successor on the very same path.
    profiles = {p:(t,)+tuple(t+x for x in table[p][:6]) for p,t in ticks.items()}
    assert profiles=={SKIP:(1,3,4,381,382,386,388),PUBLISH:(2,3,300,301,316,321,336)}
    merged = tuple(map(max,zip(*profiles.values(),strict=True)))
    assert merged==tuple(table[DECIDE])
    def missing(curve):
        result = chain.check(group,rows,prices,{DECIDE:curve},*fresh,costs,gap,pending,
            allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        return {k:b&group[k] for k,b in result.items() if b&group[k]}
    if group:
        assert missing(merged)==group
        assert all(not missing(curve) for curve in profiles.values())
    rest = {k:b for k,b in pairs.items() if k not in group}
    print('DMS_PUBLISH',name,tx,first,[(hex(p),b.bit_count()) for (p,q),b in group.items()],
          chain.counts(rest),sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old = dms.moving.foreground
    proofs = []
    def capture(curves,*args):
        proofs.append(foreground(*args))
        return old(curves,*args)
    def check(*args):
        ticks, = proofs
        qualify(ticks,*args,follow=follow)
    with patch.object(dms.moving,'foreground',capture):
        prior.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
