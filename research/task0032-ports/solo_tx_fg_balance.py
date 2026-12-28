"""X44 #2995, foreground before the first COMPA. Inputs of solo_tx_combined.

Under the existing no-rearm and valid-object hypotheses. In particular
unrelated indirect stores must respect ownership of the E state. This
checks the foreground only, not intervening Timer1 work or other vectors.
"""
from functools import cache, partial
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_axes as axes

START = {
    0x70a0, 0x70a2, 0x70f8, 0x70fa, 0x90ee, 0x90f0, 0x91de, 0x91e0,
    0x92a4, 0x92a6, 0x92a8, 0x92aa, 0x9336, 0x9338, 0x93a8, 0x93aa,
    0x9d1c, 0x9d1e, 0x9dde, 0xa70c, 0xa70e, 0xa710, 0xa958, 0xa95a,
    0xb8fe, 0xb900, 0xd852, 0xd854, 0xdc9a, 0xdc9c, 0xe40a, 0xe40c,
    0xe432, 0xe434, 0xe436, 0xe438, 0xef22, 0xef24, 0xef26, 0xf086,
    0xf08a, 0xf08c, 0x11684, 0x11688, 0x1168a, 0x1331c, 0x1331e, 0x13acc,
    0x13ace, 0x15684, 0x15686, 0x16106, 0x16108, 0x164bc, 0x164be, 0x1a0fa,
    0x1a0fc, 0x1e710, 0x1e712, 0x1f40e, 0x1f412, 0x1f414, 0x204dc, 0x2077e,
    0x22b14, 0x22b16, 0x246cc, 0x246ce, 0x246d0, 0x24710, 0x24712, 0x24786,
    0x24788, 0x247b8, 0x247ba, 0x26b4c, 0x26b4e, 0x2715a, 0x2715c, 0x27452,
    0x27458, 0x2745a, 0x2745c, 0x27796, 0x2779e, 0x277a0, 0x277e4, 0x2780e,
    0x27810, 0x27812, 0x28260, 0x28262, 0x29b14, 0x29b16, 0x2b4f4, 0x2b4f6,
    0x2b4f8, 0x32624, 0x32626, 0x32fe0, 0x32fe2, 0x3306c, 0x33070, 0x33072,
    0x33266, 0x33532, 0x33534, 0x376d8, 0x376da, 0x37caa, 0x37cb6, 0x37cb8,
}
DRAIN = {0x13acc, 0x13ace, 0x27452, 0x27458, 0x2745a, 0x2745c, 0x28260, 0x28262}
BALANCE = {0x1ec96, 0x1ec98}
STOP_WAIT = set(range(0x1ec72, 0x1ec82, 4))
ARM_WAIT = set(range(0x2ee56, 0x2ee66, 4))
CHANGE = {0x2ee9c, 0x2eea0}


def masked(ins, contexts, closed, target):
    op = partial(axes.op, ins)
    # This balance clear is indirect. The entire chain through the
    # disable is masked, including the tail entry from 0x246ba.
    assert [op(p) for p in (0x1ec88,0x1ec8a,0x1ec96,0x1ec98)] == [
        ('ldi','r30, 0x35'),('ldi','r31, 0x0a'),('std','z+1, r1'),('st','z, r1')]
    assert [op(p) for p in (0x1ec68,0x1ec6c,0x1ec6e)] == [
        ('lds','r18, 0x006e'),('andi','r18, 0xfd'),('sts','0x006e, r18')]
    assert [op(p) for p in (0x1ec8c,0x1ec8e,0x1ec90,0x1ec92,0x1ec94)] == [
        ('ldd','r25, z+16'),('or','r24, r25'),('std','z+16, r24'),('ld','r28, z'),('ldd','r29, z+1')]
    assert target(ins[0x1eca0][2])==0x1ec1e
    for key in ((0x1ec84,0),(0x246ba,0),(0x1ec1e,0)):
        c = contexts[key]
        h = c['graph']
        assert key in closed and not any(u[1] for u in h)
        if key[0]==0x1ec1e:
            gate, = (u for u in h if u[0][0]==0x1ec6e)
            u = gate
            for p in (0x1ec6c,0x1ec68):
                u, = h.pred[u]
                assert u[0][0]==p
            assert not any(not h[u] for u in nx.descendants(nx.restricted_view(h,[gate],[]),c['entry']))
        else:
            for p in range(0x1ec88,0x1eca0,2):
                u, = (u for u in h if u[0][0]==p)
                v, = h[u]
                assert v[0][0]==p+2 and set(h.pred[v])=={u}
            assert c['calls'][v]==(0x1ec1e,0)
    # The other cooldown writes all lead to a rearm, excluded in
    # solo_tx_fg_start. There is no intervening open instruction.
    for key in ((0x2edac,0),(0x2ee78,0)):
        h = contexts[key]['graph']
        assert key in closed and not any(u[1] for u in h)
        u, = (u for u in h if u[0][0]==0x2ee56)
        for pc in (0x2ee5a,0x2ee5e,0x2ee62,0x2ee66,0x2ee68,0x2ee6a,0x2ee6c,0x2ee6e,0x2ee70,0x2ee72):
            u, = h[u]
            assert u[0][0]==pc
    assert [op(p) for p in (0x2ee70,0x2ee72)] == [('ori','r19, 0x02'),('sts','0x006e, r19')]


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    masked(ins,contexts,closed,target)
    op = partial(axes.op,ins)
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    result = []
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        @cache
        def body(key):
            if key not in closed:
                return set()
            c = contexts[key]
            assert all(not u[1] for u in c['graph'])
            return {u[0][0] for u in c['graph']}.union(*(body(k) for k in c['calls'].values()))
        @cache
        def step(i,k):
            if not k and not blocked[i]:
                return set()
            p,child,on = nodes[i]
            # Do not let a distinct open copy of a masked procedure
            # inherit its disarm argument.
            assert p not in BALANCE|STOP_WAIT|ARM_WAIT
            return {p}.union(body(child),*(step(j,k-int(not blocked[i])) for j in edges[i]))
        paths = {q:set() for q in START}
        for i,(p,child,on) in enumerate(nodes):
            if on and p in START:
                paths[p].update(step(i,7))
        result.append(paths)
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    paths, = result
    assert len(paths)==112 and all(paths.values())
    pcs = set().union(*paths.values())
    def direct(addresses):
        return {p for p in pcs if ins[p][1]=='sts' and int(op(p)[1].split(',')[0],16) in addresses}
    def origins(stores):
        return {q for q,ps in paths.items() if ps&stores}
    assert len(pcs)==4913
    assert direct({0xa35,0xa36})==CHANGE and origins(CHANGE)==DRAIN
    assert direct({0xa42})==set() and direct(range(0xa3e,0xa42))==STOP_WAIT|ARM_WAIT
    assert origins(ARM_WAIT)==DRAIN|{0xa958,0xa95a}
    assert len(origins(BALANCE))==29 and origins(STOP_WAIT)==origins(BALANCE)|{0xa958,0xa95a}
    # Pin every reachable indirect store, including the Z stores above.
    # Other indirect writes retain the object-ownership contract.
    indirect = {p:op(p) for p in sorted(pcs) if ins[p][1] in ('st','std','las','lac','lat','xch')}
    assert len(indirect)==138 and sha256(str(indirect).encode()).hexdigest()==(
        'e0f2d748f70ea7967560171a9b8e0d381b742d11167be652aaab4965ad1395ee')
    for stores, expected in ((BALANCE,{0x1ec84,0x246ba}), (STOP_WAIT,{0x1ec1e}),
                             (ARM_WAIT,{0x2edac,0x2ee78})):
        assert {k[0] for k in closed if any(u[0][0] in stores for u in contexts[k]['graph'])}==expected
    safe = START-origins(CHANGE)
    print('FG_BALANCE',len(pcs),len(safe),list(map(hex,sorted(START-safe))),'releaseProof=False',flush=True)
    return safe


def run(root,observer,archive,*,follow=None):
    """Optionally pass the safe set and the unmodified combined arguments."""
    import solo_tx_combined as prior
    old = prior.dms.moving.foreground
    proofs = []
    def capture(curves,*args):
        proofs.append(foreground(*args))
        return old(curves,*args)
    def check(name,tx,first,pairs,*args):
        safe, = proofs
        if first==1:
            origins = {q for p,q in pairs}
            assert origins<=START
            if (name,tx)==('broad',84):
                assert origins==START and len(pairs)==418
            print('FG_BALANCE_PAIRS',name,tx,sum(q in safe for p,q in pairs),len(pairs),flush=True)
        if follow:
            follow(safe,name,tx,first,pairs,*args)
    with patch.object(prior.dms.moving,'foreground',capture):
        prior.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
