"""Foreground startTimer in the existing no-rearm class, X44 #2995.
Same inputs and assumptions as solo_tx_timer_state.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_timer_state as state

chain, dms = state.chain, state.dms
ARM, CLEAR, DRAIN = (0x2edac,0), (0x2ee78,0), (0x2eeb0,0)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    # The only direct calls to the closed body, and the inlined tail
    # jump from CLEAR, test OCIE0A clear before entry.
    assert {(u[0][0],child) for c in contexts.values() for u,child in c['calls'].items()
            if child in (ARM,CLEAR)} == {(0xa998,ARM),(0x2eede,ARM),(0x2eeb8,CLEAR)}
    assert [op(p) for p in (0x2edac,0x2ee70,0x2ee72,0x2ee76)] == [
        ('mov','r19, r22'),('ori','r19, 0x02'),('sts','0x006e, r19'),('ret','')]
    def pred(h,pc):
        group = [u for u in h if u[0][0] == pc]
        assert group and not any(u[1] for u in group)
        return {v[0][0] for u in group for v in h.pred[u]}
    for key,load,skip,jump in (((0xa7b6,1),0xa992,0xa996,0xa998),
                               (CLEAR,0x2eea4,0x2eea8,0x2eeaa),
                               (DRAIN,0x2eed4,0x2eed8,0x2eede)):
        h = contexts[key]['graph']
        assert op(load) == ('lds','r22, 0x006e') and pred(h,skip) == {load}
        if key == DRAIN:
            assert op(skip) == ('sbrc','r22, 1') and target(ins[0x2eeda][2]) == 0x2eee2
            assert pred(h,jump) == {0x2eedc} and pred(h,0x2eedc) == {skip}
            assert op(0x2eedc) == ('movw','r24, r28')
        else:
            assert op(skip) == ('sbrs','r22, 1') and pred(h,jump) == {skip}
        assert target(ins[jump][2]) == ARM[0]
    assert pred(contexts[CLEAR]['graph'],ARM[0]) == {0x2eeaa}
    for key in (ARM,CLEAR):
        h = contexts[key]['graph']
        assert pred(h,0x2ee72) == {0x2ee70}
        assert not any(u[1] for u in h)
        assert not any(op(u[0][0])[0] in ('st','std','xch','lac','las','lat') for u in h)
        assert {u[0][0] for u in h if op(u[0][0])[0] == 'sts' and
                op(u[0][0])[1].startswith('0x006e,')} == {0x2ee72}
    assert [closed[k] for k in (ARM,CLEAR,DRAIN)] == [120,151,323]
    def bodies(restrict,exact=True):
        new = {}
        for key in (ARM,CLEAR,DRAIN):
            c = contexts[key]
            h = c['graph']
            @cache
            def walk(u):
                pc = u[0][0]
                if restrict and pc == 0x2ee72:
                    return None
                if not h[u]:
                    assert ins[pc][1] == 'ret'
                    return cost('ret')
                tails = [(edge_cycles(ins,cost,target,u[0],v[0]) if exact else cost(ins[pc][1]))+t
                         for v in h[u] if (t:=walk(v)) is not None]
                if tails:
                    return max(tails) + 4*(pc in sites) + (new[c['calls'][u]] if u in c['calls'] else 0)
            new[key] = walk(c['entry'])
        return new
    assert bodies(False,False) == {k:closed[k] for k in (ARM,CLEAR,DRAIN)}
    assert bodies(False) == {ARM:109,CLEAR:137,DRAIN:294}
    shorter = bodies(True)
    assert shorter == {ARM:58,CLEAR:86,DRAIN:192}
    print('FG_START_BODIES',shorter,flush=True)
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    result = []
    def observe(edges,blocked,charge,limit):
        assert len(edges) == len(nodes) == 107545 and limit == 7
        def gaps(prices):
            @cache
            def step(i,k):
                if not k and not blocked[i]:
                    return 0
                pc,child,on = nodes[i]
                return prices.get(child,0) + 4*(pc in sites) + max((
                    edge_cycles(ins,cost,target,(pc,),(nodes[j][0],)) + step(j,k-int(not blocked[i]))
                    for j in edges[i]),default=cost(ins[pc][1]))
            data = {}
            for i,(p,child,on) in enumerate(nodes):
                if not on:
                    continue
                row = tuple(step(i,k) for k in range(1,8))
                data[p] = tuple(map(max,zip(data[p],row,strict=True))) if p in data else row
            return data
        original = gaps(closed)
        reduced = gaps(closed | shorter)
        result.append({p:v for p,v in reduced.items() if v != original[p]})
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    caps, = result
    assert len(caps) == 48
    print('FG_START_CURVES',len(caps),[(hex(p),caps.get(p)) for p in (0xa95a,0x13ace,0x28262)],flush=True)
    return caps


def qualify(caps,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    reduced = {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in caps.items()}
    active = {p for p in reduced if tuple(table[p]) != reduced[p]}
    assert active.isdisjoint(adjusted)
    rest = {k:b for k,b in remaining.items() if k[1] not in active}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        group = {k:b for k,b in remaining.items() if (k[0] in dms.NULL)==empty and k[1] in active}
        result = chain.check(group,rows,prices,reduced,*entry,costs,gap,pending,
                             allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        rest.update({k:b & group[k] for k,b in result.items() if b & group[k]})
    if first == 1:
        assert len(rest) == {('broad',84):548,('broad',74):509,
                             ('recent',84):423,('recent',74):390}[name,tx]
    print('FG_START',name,tx,first,len(remaining),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table|reduced,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)


def run(root,observer,archive,*,follow=None):
    old = dms.moving.foreground
    proofs = []
    def inspect(curves,*args):
        proofs.append(foreground(*args))
        return old(curves,*args)
    def check(*args):
        caps, = proofs
        qualify(caps,*args,follow=follow)
    with patch.object(dms.moving,'foreground',inspect):
        state.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
