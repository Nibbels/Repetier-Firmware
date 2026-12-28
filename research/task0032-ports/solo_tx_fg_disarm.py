"""X44 #2995, disarm E before the first post-RETI selection.
Same three inputs and assumptions as solo_tx_cmp_repeat.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_fg_terminal as terminal
import solo_tx_cmp_repeat as prior

chain, dms = prior.chain, prior.dms
CLI = {0xf08c,0x2b4f8,0x32fe2,0xa710}
OFF = {0xf098,0x2b504,0x32ff0,0xa736}
ALLOW = 0x32fde


def timer(g,start,ins,irq):
    op = partial(dms.axes.op,ins)
    gates = {**chain.fresh.solo_adc_idle.FRESH,0xe610:0xe61e,**dms.axes.adc.MOVING}
    blocked = irq['admission_blocked_states'](g,ins)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    dist = nx.single_source_dijkstra_path_length(view,start,weight=lambda a,b,w:int(b not in blocked))
    stores = {u[0] for u in dist if ins[u[0]][1]=='sts' and op(u[0])[1].startswith('0x006e,')}
    assert stores == {0x1ec6e,0x2ee72}
    prices = sorted(n for u,n in dist.items() if u[0]==0x2ee72)
    assert len(prices)==13 and min(prices)==34
    print('FG_DISARM_TIMER',prices,flush=True)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    # terminal.foreground already checks the mandatory 0x1ec6e write
    # inside 0x1ec84. Include the two indirect paths via 0x2b444.
    key = 0x2b444,0
    c = contexts[key]
    h = c['graph']
    gate, = (u for u in h if u[0][0]==0x2b44a)
    assert key in closed and not any(u[1] for u in h)
    assert c['calls'][gate] == (0x1ec84,0)
    assert all(h[u] for u in nx.descendants(nx.restricted_view(h,[gate],[]),c['entry']))
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    for p in OFF:
        assert {k for pc,k,on in nodes if pc==p} == {key if p in (0xf098,0x2b504) else (0x1ec84,0)}
    assert [op(p) for p in range(ALLOW,0x32fe6,2)] == [
        ('ldi','r24, 0x01'),('in','r17, 0x3f'),('cli',''),('cpi','r24, 0x02')]
    assert op(0x32fe6)[0]=='breq' and target(ins[0x32fe6][2])==0x32fea
    result = []
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        def pc(i):
            return nodes[i][0]
        starts = {p:[i for i,(a,child,on) in enumerate(nodes) if on and a==p] for p in CLI|{ALLOW}}
        for p,ii in starts.items():
            assert ii and all(not blocked[i] for i in ii)
            if p in CLI:
                assert op(p)==('cli','')
        for i in starts[ALLOW]:
            for p in range(0x32fe0,0x32fe8,2):
                i, = edges[i]
                assert pc(i)==p
            assert {pc(j) for j in edges[i]}=={0x32fe8,0x32fea}
        touched = set()
        @cache
        def walk(i,k,cut,known):
            if k==0 and not blocked[i]:
                return 0
            p,child,_ = nodes[i]
            if cut and p in OFF:
                touched.add(p)
                return None
            if not edges[i]:
                return cost(ins[p][1])
            tails = []
            for j in edges[i]:
                if known and p==0x32fe6 and pc(j)!=0x32fe8:
                    continue
                t = walk(j,k-int(not blocked[i]),cut and blocked[j],known and p!=0x32fe6)
                if t is not None:
                    tails.append(edge_cycles(ins,cost,target,(p,),(pc(j),))+t)
            if tails:
                return closed.get(child,0)+4*(p in sites)+max(tails)
        caps = {}
        for p,ii in starts.items():
            curve = tuple(max((t for i in ii if (t:=walk(i,k,p in CLI,p==ALLOW)) is not None),
                              default=None) for k in range(1,8))
            if None in curve:
                assert p in (0xf08c,0x2b4f8) and all(t is None for t in curve)
            else:
                caps[p] = curve
        assert touched==OFF
        result.append(caps)
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    caps, = result
    assert caps == {0xa710:(28,30,35,40,42,56,61), ALLOW:(1,2,15,17,18,20,22),
                    0x32fe2:(13,15,16,18,20,22,24)}
    print('FG_DISARM_ROWS',[(hex(p),caps[p]) for p in sorted(caps)],flush=True)
    return caps


def qualify(caps,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert (CLI | {ALLOW}).isdisjoint(adjusted)
    selected = {k:b for k,b in remaining.items() if k[1]==ALLOW or
                (k[1] in CLI and k[0] in terminal.DIRECT and costs[k[0]].keys()=={0})}
    reduced = {q:tuple(map(min,zip(table[q],r,strict=True))) for q,r in caps.items()}
    rest = {k:b for k,b in remaining.items() if k not in selected}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        group = {k:b for k,b in selected.items() if (k[0] in dms.NULL)==empty}
        # Without the clear use the shorter path. With a clear, no
        # COMPA can precede the last RX in a passing seven-slot profile.
        for test,curves,a in ((reduced,reduced,first),(CLI,table,2531)):
            pairs = {k:b for k,b in group.items() if k[1] in test}
            out = chain.check(pairs,rows,prices,curves,*entry,costs,gap,pending,
                              allowed=partial(dms.pref.allowed,tx=tx,earliest=a),prefixes=inside)
            for k,b in out.items():
                if b & selected[k]:
                    rest[k] = rest.get(k,0) | (b & selected[k])
    assert all(b and not b & ~remaining[k] for k,b in rest.items())
    print('FG_DISARM',name,tx,first,len(selected),len(remaining)-len(rest),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    proofs = []
    def capture(*args):
        timer(*args)
        return old_t(*args)
    def fg(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',capture),patch.object(dms.moving,'foreground',fg):
        prior.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
