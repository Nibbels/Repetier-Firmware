"""Timer3 in the linked Solo ADC queue. Arguments as for solo_adc_grid.py."""
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_adc_queue as queue
import solo_tx_grid as grid
from solo_short import order

SNAP = (0xde4e, 0)
SYNC = (0xd13e, 0)
PERIOD = 65536*256


def witness(g, root, ins, target, q):
    """Every publication has a preceding TOV3 observation in this B."""
    grid.carry.adc(g, root, ins, target, q['eventCostDiagnostic'])
    assert target(ins[0xe054][2]) == SNAP[0]
    visited = {root: {0}}
    for u in nx.topological_sort(g):
        count = visited.pop(u)
        if u[0] == 0xe102:
            assert count == {1}
        for v in g[u]:
            visited.setdefault(v,set()).update(n+(u[0] == 0xde54) for n in count)
    assert not visited


def foreground(ins, labels, contexts, closed, sites, cost, target, cumulative, *, extended=False):
    from pwm_sample_state import edge_cycles

    def op(pc):
        return ins[pc][1], ins[pc][2].split(';')[0].strip().lower()

    assert [op(pc) for pc in (0x3611e,0x36120,0x36122,0x36124)] == [
        ('ldi','r25, 0x0f'),('out','0x18, r25'),('ldi','r25, 0x04'),('sts','0x0091, r25')]
    snap = contexts[SNAP]
    assert set(snap['calls'].values()) == {SYNC}
    assert {u[0][0] for u in snap['calls']} == {0xde56,0xde74,0xde8a}
    for u in snap['calls']:
        test = u[0][0]-2
        assert op(test) == ('sbic','0x18, 0')
        assert {p[0][0] for p in snap['graph'].pred[u]} == {test}
    assert op(0xd1f8) == ('ldi','r24, 0x01') and op(0xd1fa) == ('out','0x18, r24')
    sync = contexts[SYNC]
    assert not sync['calls']
    graph = sync['graph']
    clear, = (u for u in graph if u[0][0] == 0xd1fa)
    assert {p[0][0] for p in graph.pred[clear]} == {0xd1f8}
    before = graph.subgraph(set(graph)-{clear})
    assert all(graph[u] for u in nx.descendants(before,sync['entry']) | {sync['entry']})
    assert {u[0][0] for c in contexts.values() for u,child in c['calls'].items()
            if child == SNAP} == {0xe478,0x1f46a}

    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    result, curves = [], {}
    length = 7 if extended else 2
    def observe(edges, blocked, charges, limit):
        opened, masked = order(edges,blocked)
        assert len(edges) == len(nodes) == 107545
        cut = {0x2ee72,0x116a0,0x246e6,0x246f2,0x27830,0x3307e,0x27466}
        for cap in (0,1,2):
            # A global cap implies the same cap per masked invocation.
            price = {}
            for key in closed:
                c = contexts[key]
                g = c['graph']
                table = {}
                for u in reversed(list(nx.topological_sort(g))):
                    pc = u[0][0]
                    if pc == 0xdc16:
                        continue
                    child = c['calls'].get(u)
                    body = (price[child] if child else 0)+4*(pc in sites)
                    consume = int(child == SYNC)
                    for left in range(consume,cap+1):
                        tails = [edge_cycles(ins,cost,target,u[0],v[0])+table[v,left-consume]
                                 for v in g[u] if (v,left-consume) in table]
                        if not g[u]:
                            tails = [cost(ins[pc][1])]
                        if tails:
                            table[u,left] = body+max(tails)
                price[key] = table[c['entry'],cap]
            assert price[SNAP] == 47+140*cap

            def step(i, tail):
                pc, child, enabled = nodes[i]
                if pc in cut:
                    return 0
                body = price.get(child,0)+4*(pc in sites)
                return body+max((edge_cycles(ins,cost,target,(pc,),(nodes[j][0],))+tail[j]
                                 for j in edges[i]),default=cost(ins[pc][1]))

            previous = [0]*len(edges)
            rows = {}
            for k in range(1+length if cap < 2 else 3):
                now = [0]*len(edges)
                if k:
                    for i in opened:
                        now[i] = step(i,previous)
                for i in masked:
                    now[i] = step(i,now)
                previous = now
                if k == 2:
                    result.append(max(v for v,(_,_,flag) in zip(now,nodes,strict=True) if flag))
                if extended and cap < 2 and k:
                    for (pc,_,flag),v in zip(nodes,now,strict=True):
                        if flag:
                            row = rows.setdefault(pc,[0]*length)
                            row[k-1] = max(v,row[k-1])
            if rows:
                curves[cap] = {p:tuple(row) for p,row in rows.items()}
        return []

    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=length)
    assert result == [456,557,697]
    print('ADC_WRAP_FG',result,flush=True)
    if extended:
        assert len(curves[0]) == len(curves[1]) == 84515
        return curves
    return result


def run(root,observer,archive):
    fg = []
    old = queue.refine
    def review(*args):
        old(*args)
        fg.extend(foreground(*args))
    with patch.object(queue,'refine',review):
        queue.run(root,archive)

    prior = grid.pwm
    def inspect(*args):
        prior(*args)
        witness(*args)
    with patch.object(grid,'pwm',inspect):
        extra = grid.profile(root,observer,archive)
    excluded = grid.pair.KEYS | grid.pair.FAN | grid.pair.LOW_MUX
    assert grid.prices(extra,sync=0)[0] == 584 and grid.prices(extra,sync=1)[0] == 724
    b = [max(t for (m,n),t in extra.items() if not m & (excluded | 9) and n == count)
         for count in (0,1,2)]
    assert b == [599,739,879] and max(grid.prices(extra,adc=False)) == 467
    report(fg,b)


def report(fg,b):
    # All prior 64 warm B services finished by the current flag.
    # A previous success starts a conversion ready before the second next flag.
    assert 4032+1567+1792 < 2*4096
    assert 64//2 == 32 and 64*4096+4032+1567 < PERIOD
    stay = 111+1140+2*236
    base = 111+681+236+206
    plain = 111+236+1006+206
    for name,total,prices,bound in (('entry',2,[584,724],2515),('running',1,b[:2],2462)):
        leave = [base+fg[total-n]+t for n,t in enumerate(prices)]
        other = max(stay,plain)+max(prices)
        assert max(leave+[other]) == bound
        assert max(stay,plain,base+fg[total])+236 < 2470
        print('ADC_WRAP',name,leave,other,bound,2529-bound,flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
