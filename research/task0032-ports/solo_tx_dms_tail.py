"""X44 #2995, bound two old Timer1 tails before the null-pointer DMS case.

Same three inputs as solo_tx_dms_null. Preserve both retry alternatives.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_tx_dms_null as dms

axes, chain = dms.axes, dms.chain


def bounds(g,start,ins,irq,slots):
    from pwm_sample_state import edge_cycles

    view = nx.subgraph_view(g,filter_edge=lambda u,v: axes.adc.MOVING.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
    mask = irq['admission_blocked_states'](g,ins)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1] != 'sei' for v in h.pred[u])}

    def ops(seq):
        return [axes.op(ins,p) for p in seq]

    # The CMP wait writes 3000 into r12..15. correctionDeadline
    # preserves these four registers across its entire function body.
    assert ops(range(0xecda,0xece6,2)) == [
        ('ldi','r19, 0xb8'), ('mov','r12, r19'), ('ldi','r19, 0x0b'),
        ('mov','r13, r19'), ('mov','r14, r1'), ('mov','r15, r1')]
    assert ops(range(0x30f5e,0x30f66,2)) == [('push',f'r{i}') for i in range(12,16)]
    assert ops(range(0x30f96,0x30f9e,2)) == [('pop',f'r{i}') for i in range(15,11,-1)]
    assert ins[0xece6][1] == 'rjmp' and irq['target'](ins[0xece6][2]) == 0xe802
    assert ops([0xe802]) == [('cli','')]
    # solo_tx_slots.bounds has already checked the call and the full
    # compare against 0xff00 at 0xe80c..0xe816, as well as dispatch.
    assert 0x0bb8 == 3000 < 0xff00
    assert ops([0x30fb0,0x30fb4,0x30f0a,0x30f24]) == [
        ('lds','r24, 0x168b'), ('lds','r25, 0x168c'),
        ('movw','r30, r24'), ('sbiw','r30, 0x00')]
    assert ins[0x30f26][1] == 'breq' and irq['target'](ins[0x30f26][2]) == 0x30f4a
    writes = {p for p in ins if ins[p][1] == 'sts' and
              axes.op(ins,p)[1].split(',')[0] in ('0x168b','0x168c')}
    wait = dms.retire.node(h,0xec26)
    warm, = (u for u in sites if u[0] == 0x28454 and 0x31468 in u[1])
    # Isolate wait exactly as in solo_tx_slots. Other contexts of
    # retireFront already have a lower cap in its after_warmup case.
    idle = nx.subgraph_view(h,filter_node=lambda u:u[0] != 0xebf0)
    def span(graph,a,stop,via):
        nodes = nx.descendants(graph,a)
        end, = (u for u in nodes if u[0] == stop)
        between = (nodes & nx.ancestors(graph,end)) | {a,end}
        sub = graph.subgraph(between)
        for pc in via:
            remove = [u for u in sub if u[0] == pc]
            assert remove and not nx.has_path(nx.restricted_view(sub,remove,[]),a,end)
        return between

    path = span(idle,wait,0xe816,[
        *range(0xecda,0xece8,2),0xe802,0xe804,*range(0x30f5e,0x30f66,2),
        *range(0x30f96,0x30f9e,2),0x30fae,*range(0xe808,0xe816,2)])
    assert not any(u not in mask for u in path if u != wait)
    path = span(h,warm,0x30f26,[0x28472,0x28476,0x30fb0,0x30fb4,0x30fb8,0x30f0a,0x30f24])
    assert {u[0] for u in path} & writes == {0x28472,0x28476}
    high, = (u for u in path if u[0] == 0x28472)
    path = path & nx.descendants(h,high)
    assert not any(ins[u[0]][1] in ('st','std','xch','lac','las','lat') for u in path)

    def cost(graph,origin,choices):
        @cache
        def walk(u):
            if not h[u]:
                assert ins[u[0]][1] == 'reti'
                return 5
            values = []
            for v in graph[u]:
                if choices.get(u[0],v[0]) != v[0] or v not in mask:
                    continue
                tail = walk(v)
                if tail is not None:
                    values.append(edge_cycles(ins,irq['cost'],irq['target'],u,v)+tail)
            return max(values,default=None)
        return walk(origin)

    null = {0x30f26:0x30f4a}
    assert cost(idle,wait,null) == 639 and cost(h,warm,{}) == 562
    a = cost(idle,wait,null | {0xe816:0xe822})
    b = cost(h,warm,null)
    assert (a,b) == (635,552)
    assert slots['dispatch'][0xec26][1] == {0:522}
    assert slots['after_warmup'][0x28454][1] == {0:281}
    # The preceding NOP and CALL contribute one selection each.
    for entry,site,clocks in ((0xec24,wait,1),(0x31464,warm,5)):
        u = dms.retire.node(h,entry)
        assert list(h[u]) == [site] and site not in mask
        assert edge_cycles(ins,irq['cost'],irq['target'],u,site) == clocks
    print('DMS_TAIL_TIMER',a,b,flush=True)
    return {0xec24:{1:a+1},0xec26:{0:a},0x31464:{1:b+5},0x28454:{0:b}}


def run(root,observer,archive,*,follow=None):
    old = dms.moving.timer
    clocks,values = [],[]
    def inspect(*args):
        data = old(*args)
        clocks.append(bounds(*args,data[0]))
        return data

    def check(name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
              costs,inside,gap,pending):
        extra, = clocks
        group = {k:b for k,b in remaining.items() if k[0] in extra}
        assert extra.keys() <= dms.NULL
        assert all(t <= costs[p][j] for p,paths in extra.items() for j,t in paths.items())
        current = costs | extra
        result = chain.check(group,rows,prices,table | adjusted,short,{},current,gap,pending,
                 allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        assert all(b & ~group[k] == 0 for k,b in result.items())
        rest = {k:b for k,b in remaining.items() if k not in group} | result
        values.append(chain.counts(rest))
        print('DMS_TAIL',name,tx,first,values[-1],sum(b.bit_count() for b in rest.values()),
              'releaseProof=False',flush=True)
        if follow:
            follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,
                   current,inside,gap,pending)
    with patch.object(dms.moving,'timer',inspect):
        dms.run(root,observer,archive,follow=check)
    assert values == [
        (721,75,528,58),(671,71,500,58),(95,0,65,0),(90,0,60,0),(87,0,53,0),(84,0,50,0),
        (511,75,365,58),(460,71,340,58),(24,0,14,0),(19,0,11,0),(17,0,14,0),(12,0,11,0)]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
