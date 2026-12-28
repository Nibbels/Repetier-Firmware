"""One delayed byte, X44 #2995, from TX via old RETI to the next COMPA.
Use the same inputs as solo_tx_fg_stop and the hypotheses of solo_tx_joint_gap.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_fg_stop as stop
import solo_tx_fg_terminal as terminal
import solo_tx_second_byte as second

chain,dms = stop.chain,stop.dms


def retry(g,start,ins,irq):
    """The one-opening retry has no earlier, optional COMPA service."""
    gates = dms.axes.adc.MOVING
    mask = irq['admission_blocked_states'](g,ins)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    a,b = (dms.retire.node(h,p) for p in (0xe7a8,0x2d216))
    # solo_tx_retry proves that every early return goes through b and
    # either has b alone or the additional selection at 0xe7ba.
    cut = nx.restricted_view(h,[u for u in h if u not in mask and u not in (a,b)],[])
    span = nx.descendants(cut,a) & nx.ancestors(cut,b)
    assert len(span)==104 and a not in mask and b not in mask
    assert {u[0] for u in span if u[-1]}=={0x2d214}
    assert {v[0] for u in span if u[0]==0x2d214 for v in h.pred[u]}=={0x2d212}
    assert [ins[p][1] for p in (0xe7a8,0x2d212,0x2d214,0x2d216)]==['cli','sei','nop','cli']
    print('DELAY_RETRY',len(span),flush=True)


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending):
    if first!=1:
        return
    assert 64*4096 + second.END + 874 < 65536*256
    assert prices==(739,850,808,808) and chain.COMMON.bit_count()==10196
    assert all(not (0x2d30e<=p<=0x2d32c or 0x312b6<=p<=0x312c8) for p,q in remaining)
    assert set(terminal.LEVEL).isdisjoint(adjusted)
    no_terminal,_ = proof
    caps = {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in no_terminal.items()}

    def left(pairs,delay,shift=True):
        out = {}
        for pc in sorted({p for p,q in pairs}):
            entry = (short,{}) if pc in dms.NULL else fresh
            group = {k:b for k,b in pairs.items() if k[0]==pc}
            origin = 0
            if shift and pc in terminal.DIRECT and costs[pc].keys()=={0}:
                # The resumed instruction is CLI, and there is no
                # selection (even a delayed one) until the old RETI.
                # chain.check adds this one cost to EVERY suffix slot.
                origin = costs[pc][0]
                assert min(rows[pc])>=origin
            def check(keys,curves):
                if not keys:
                    return
                options = ((costs,origin),)
                if shift and pc==0xe7a8:
                    assert costs[pc]=={1:561,2:563} and inside[pc]==(175,177)
                    assert costs[pc][1]==175+costs[0x2d216][0]
                    options = (({pc:{1:561}},175),({pc:{2:563}},0))
                for endings,tail in options:
                    # chain.check also checks the previous, still active
                    # Timer1 profile. Never credit an early RETI there.
                    def allow(times,b):
                        common = 0 if times==rows[pc] else tail
                        return second.allowed(times,b,tx=tx,delay=delay,tail=common)
                    result = chain.check(keys,rows,prices,curves,*entry,endings,gap,pending,
                                         allowed=allow,prefixes=inside)
                    for k,v in result.items():
                        if v & group[k]:
                            out[k] = out.get(k,0) | (v & group[k])
            check([k for k in group if k[1] not in terminal.LEVEL],
                  table | adjusted if pc in dms.NULL else table)
            check([k for k in group if k[1] in caps],caps)
            for n in range(3):
                with patch.object(chain,'walks',partial(terminal.limited,limit=n)):
                    check([k for k in group if terminal.LEVEL.get(k[1])==n],table)
        return out

    baseline = 2372 if name=='broad' else 1841
    old = baseline+tx-84
    prior = left(remaining,old-1,False)
    print('DELAY_PRIOR',name,tx,old,[(hex(p),hex(q),b.bit_count()) for (p,q),b in prior.items()],flush=True)
    assert prior and not left(remaining,old,False)
    lo,hi = 0,old
    active = remaining
    for s in (0,320,640,1280,1600,1920):
        if s>hi:
            break
        trial = left(active,s)
        print('DELAY_CUT',name,tx,s,chain.counts(trial),flush=True)
        if not trial:
            hi = s
            break
        active,lo = trial,s
    while lo+1<hi:
        mid = (lo+hi)//2
        if left(active,mid):
            lo = mid
        else:
            hi = mid
    bad = left(remaining,lo)
    assert bad and not left(remaining,hi)
    print('DELAY_RESULT',name,tx,hi,[(hex(p),hex(q),b.bit_count()) for (p,q),b in bad.items()],
          'releaseProof=False',flush=True)
    second.allowed.cache_clear()
    return hi


def run(root,observer,archive):
    old = dms.moving.timer
    def timer(*args):
        retry(*args)
        return old(*args)
    original = terminal.foreground
    proofs,results = [],{}
    def capture(*args):
        proofs.append(original(*args))
        return proofs[-1]
    def check(*args):
        proof, = proofs
        bound = qualify(proof,*args)
        if bound is not None:
            results[args[:2]]=bound
    with patch.object(terminal,'foreground',capture),patch.object(dms.moving,'timer',timer):
        stop.run(root,observer,archive,follow=check)
    assert results == {('broad',84):1958,('broad',74):1948,('recent',84):1647,('recent',74):1637}
    print('DELAY_FINAL',results,flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
