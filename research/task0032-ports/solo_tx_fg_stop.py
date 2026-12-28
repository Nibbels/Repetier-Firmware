"""X44 #2995, repeat stopBraking while the foreground is locked.
Same inputs and assumptions as solo_tx_fg_drain.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_fg_drain as prior

chain,dms = prior.chain,prior.dms
TX,CLI = 0xe7f6,0x2745c


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    c = contexts[0x27430,1]
    h = c['graph']
    def node(pc):
        u, = (u for u in h if u[0][0] == pc)
        return u
    first,test,cut,again,off = map(node,(CLI,0x27464,0x2747e,0x2748a,0x274e8))
    # Both calls use the same print phase and terminal byte.
    assert c['calls'][node(0x2745e)] == c['calls'][node(0x27486)] == (0x2ed92,0)
    assert c['calls'][off] == (0x1ec84,0)
    assert op(0x27462)==('and','r24, r24') and op(0x2748a)==('cpse','r24, r1')
    assert op(0x27464)[0]=='breq' and target(ins[0x27464][2])==0x2748e
    assert {v[0][0] for v in h[again]} == {0x2748c,0x2748e}
    span = nx.descendants(h,first) & nx.ancestors(h,again)
    assert test in span and cut in span and not any(u[1] for u in span)
    assert not nx.has_path(nx.restricted_view(h,[],[(test,node(0x27466))]),first,cut)
    pcs = {u[0][0] for u in span}
    calls = {c['calls'][u] for u in span if u in c['calls']}
    seen = set()
    while calls:
        child = calls.pop()
        assert child in closed
        seen.add(child)
        pcs.update(u[0][0] for u in contexts[child]['graph'])
        calls |= set(contexts[child]['calls'].values()) - seen
    assert not {p for p in pcs if ins[p][1]=='sts' and
                int(op(p)[1].split(',')[0],16) in (0xa9d,0xaa2)}
    assert not {ins[p][1] for p in pcs} & {'st','std','xch','lac','las','lat'}
    # The repeated true result leads to 0x2748c and then to the
    # unconditional OCIE0A clear already verified by fg_terminal.
    for a,b in ((cut,again),(node(0x2748c),off)):
        middle = nx.descendants(nx.restricted_view(h,[b],[]),a) | {a}
        assert nx.is_directed_acyclic_graph(h.subgraph(middle))
        assert all(not u[1] and h[u] for u in middle) and not b[1]

    # Recompute only the still-enabled foreground continuation.
    price = prior.bodies(ins,contexts,closed,sites,cost,target)
    assert max(price[ok,True] for ok in (False,True)) == 75
    nodes = [(u[0][0],v['calls'].get(u),u[1]) for v in contexts.values() for u in v['graph']]
    result = []
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        @cache
        def walk(i,k):
            p,child,_ = nodes[i]
            if not k and not blocked[i]:
                return 0
            if p==0x2747e:
                return None
            if child==prior.DRAIN:
                assert p==0x274b8
            tails = [edge_cycles(ins,cost,target,(p,),(nodes[j][0],))+t
                     for j in edges[i] if (t:=walk(j,k-int(not blocked[i]))) is not None]
            assert edges[i]
            if tails:
                return (75 if child==prior.DRAIN else closed.get(child,0))+4*(p in sites)+max(tails)
        i, = (i for i,(p,c,on) in enumerate(nodes) if on and p==CLI)
        result.append(tuple(walk(i,k) for k in range(1,8)))
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    curve, = result
    assert curve == (157,158,159,163,165,167,169)
    print('FG_STOP_ROW',curve,flush=True)
    return curve


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert TX in prior.prior.terminal.DIRECT and TX not in dms.NULL and costs[TX].keys()=={0}
    assert CLI not in adjusted
    selected = {k:b for k,b in remaining.items() if k==(TX,CLI)}
    for curve,a in ((proof,first),(table[CLI],2531)):
        assert not chain.check(selected,rows,prices,{CLI:curve},*fresh,costs,gap,pending,
            allowed=partial(dms.pref.allowed,tx=tx,earliest=a),prefixes=inside)
    rest = {k:b for k,b in remaining.items() if k not in selected}
    print('FG_STOP',name,tx,first,sum(b.bit_count() for b in selected.values()),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_f = dms.moving.foreground
    proofs = []
    def inspect(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'foreground',inspect):
        prior.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
