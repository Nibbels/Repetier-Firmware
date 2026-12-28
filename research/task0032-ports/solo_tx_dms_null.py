"""X44 #2995, null active pointer after old Timer1 and before seven selections.

Use the three inputs of solo_tx_occupied. Keep its ownership, queue,
host, timing and first RX gap assumptions. No physical qualification.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_tx_occupied as occupied

pref = occupied.pref
handoff = pref.capacity.handoff
moving, retire = handoff.moving, handoff.retire
chain, axes = pref.chain, retire.axes
NULL = {0xec24, 0xec26, 0x28454, 0x2ca4e, 0x31464, 0x31478, 0x3147c}


def timer(g, start, ins, irq):
    """Prove the two bytes are zero on all early returns at these TX sites."""
    from pwm_sample_state import edge_cycles

    view = nx.subgraph_view(g, filter_edge=lambda u, v: axes.adc.MOVING.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    mask = irq['admission_blocked_states'](g, ins)
    axes.slots.z.nested(ins, irq)
    axes.slots.slot(h, retire.node(h, axes.adc.OPEN), ins, irq)
    # Both the NOP and its successor are inside the null interval.
    test, later = (retire.node(h, pc) for pc in (0xec0e, 0x313d8))
    middle = nx.descendants(h, test) & nx.ancestors(h, later)
    for pc in (0xec24, 0xec26):
        site = retire.node(h, pc)
        assert site in middle and not nx.has_path(nx.restricted_view(h, [test], []), start, site)

    # Bit 0/1 records a known zero low/high byte. Any other direct write
    # to either invalidates both. Keep the existing valid objects premise.
    writes = {pc for pc in ins if ins[pc][1] == 'sts' and
              axes.op(ins, pc)[1].split(',')[0] in ('0x168b', '0x168c')}
    clears = {0x28472: 2, 0x28476: 1, 0x31426: 2, 0x3142a: 1}
    for pc, bit in clears.items():
        assert axes.op(ins, pc) == ('sts', ('0x168b' if bit == 1 else '0x168c') + ', r1')
    setters = {p for p in writes if not axes.op(ins, p)[1].endswith(', r1')}
    assert setters == {0x2d1a4, 0x2d1a8, 0x31404, 0x31408}

    @cache
    def returns(u, k, zero):
        if not h[u]:
            assert ins[u[0]][1] == 'reti'
            return {(k, zero)}
        pc = u[0]
        if pc in writes:
            zero = (zero | clears[pc]) if pc in clears else 0
        reached = set()
        for v in h[u]:
            n = k + int(v not in mask)
            if n < 7:
                reached.update(returns(v, n, zero))
        return reached

    reached = {p: set() for p in NULL}
    for u in h:
        if u[0] in NULL and u[-1] and any(ins[v[0]][1] != 'sei' for v in h.pred[u]):
            reached[u[0]].update(returns(u, 0, 3 if u[0] in (0xec24, 0xec26) else 0))
    assert reached == {0xec24: {(1,3),(2,3)}, 0xec26: {(0,3),(1,3)}, 0x28454: {(0,3)},
                       0x2ca4e: {(1,3)}, 0x31464: {(1,3)}, 0x31478: {(1,3)}, 0x3147c: {(0,3)}}
    # Recompute the zero-wait entry without excluding warmup or idle
    # retirement. Its first seven selections are all before RETI.
    def cost(u, v):
        return edge_cycles(ins, irq['cost'], irq['target'], u, v)
    short = retire.fresh(h, start, ins, irq, mask, cost, skip=False)
    assert short == (172, 173, 174, 239, 240, 861, 862)
    print('DMS_NULL_TIMER', sorted(map(hex, reached)), short, flush=True)
    return short, setters


def foreground(curves, ins, labels, contexts, closed, sites, cost, target, cumulative):
    """No foreground setter. queuedMotionMoving is false until the next Timer1."""
    from pwm_sample_state import edge_cycles

    op = lambda pc: axes.op(ins, pc)
    assert [op(p) for p in (0x30eb4, 0x30eb8, 0x30ebc, 0x30ed4)] == [
        ('lds','r18, 0x168b'), ('lds','r19, 0x168c'), ('or','r18, r19'), ('ldi','r24, 0x00')]
    assert ins[0x30ebe][1] == 'breq' and target(ins[0x30ebe][2]) == 0x30ed4
    for key, path in ((moving.sense.MOVING, (0x30eb0,0x30eb2,0x30eb4,0x30eb8,0x30ebc,0x30ebe)),
                      (moving.sense.CONTEXT, (0x206b2,0x206b6,0x206b8))):
        assert key in closed
        graph = contexts[key]['graph']
        for p,q in zip(path, path[1:]):
            node, = (u for u in graph if u[0][0] == q)
            assert {u[0][0] for u in graph.pred[node]} == {p}
    assert op(0x206b6) == ('and','r24, r24')
    assert op(0x30ed4) == ('ldi','r24, 0x00')
    assert op(0x30ed6) == ('out','0x3f, r25') and ins[0x30ed8][1] == 'ret'
    # solo_tx_sense validates all the corresponding result tests. The
    # earlier result checks outside a selected DMS continuation are not
    # restricted unless their calls also lie on that continuation.
    nodes = [(u[0][0], ctx['calls'].get(u), u[1]) for ctx in contexts.values() for u in ctx['graph']]
    selected = {p for p,r in curves.items() if 0x9034 <= p < 0x9df2 and any(
        x > y for x,y in zip(r, moving.sense.LIMITS, strict=True))}
    assert len(selected) == 31
    entries = {p:[] for p in selected}
    for i,(p,_,on) in enumerate(nodes):
        if on and p in entries:
            entries[p].append(i)
    assert all(len(indices) == 2 for indices in entries.values())
    source = []
    def observe(edges, blocked, charges, limit):
        assert len(edges) == len(nodes) == 107545 and limit == 7
        source.append((edges, blocked))
        return []
    with patch.dict(cumulative.__globals__, bounds=observe):
        cumulative(ins, contexts, cost, closed, limit=7)
    (edges, blocked), = source

    # Only use a forced test with the matching call on this same path.
    gates = {0x30ebe: 0x30ed4, 0x206b8: 0x2065e}
    tests = {call:(test, dest) for call,test,dest in moving.sense.FIRST.values()}

    def solve(still):
        @cache
        def body(key):
            if key not in closed:
                return 0
            ctx = contexts[key]
            graph = ctx['graph']
            @cache
            def walk(u):
                pc = u[0][0]
                if not graph[u]:
                    return cost(ins[pc][1])
                assert pc not in sites
                return body(ctx['calls'].get(u)) + max(
                    edge_cycles(ins, cost, target, u[0], v[0]) + walk(v) for v in graph[u]
                    if not still or gates.get(pc, v[0][0]) == v[0][0])
            return walk(ctx['entry'])

        @cache
        def step(i,k,mark):
            if not k and not blocked[i]:
                return 0
            pc,child,_ = nodes[i]
            if still and pc in tests:
                assert child in (moving.sense.CONTEXT, moving.sense.MOVING) and blocked[i]
                mark = tests[pc]
            forced = mark[1] if mark and mark[0] == pc else None
            if mark:
                assert blocked[i]
            return body(child) + 4*(pc in sites) + max(
                edge_cycles(ins,cost,target,(pc,),(nodes[j][0],)) +
                step(j,k-int(not blocked[i]),None if forced else mark)
                for j in edges[i] if forced is None or nodes[j][0] == forced)

        return {p:tuple(max(step(i,k,None) for i in indices) for k in range(1,8))
                for p,indices in entries.items()}

    raw, still = solve(False), solve(True)
    assert all(raw[p] == tuple(curves[p]) for p in raw)
    assert [still[p][0] for p in moving.sense.FIRST] == [151,164,139,153,162]
    assert still[0x9d1e][2] == 316
    print('DMS_NULL_FG', [(hex(p),still[p]) for p in moving.sense.FIRST], flush=True)
    return still, {p for p,_,_ in nodes}


def qualify(timer_data, fg_data, cuts, heater, result, residual, null, heating, results,
            times, tables, rows, prices, lower, curves, possible, active, returns, endings,
            gap, pending, *, follow=None):
    short, setters = timer_data
    still, foreground_pcs = fg_data
    assert setters.isdisjoint(foreground_pcs)
    assert short == null[0] and pending == retire.PENDING
    broad,warm,_ = result
    merged,steady = tables
    base,fresh = times
    inside,costs = pref.combine(base,endings,'base')

    def check(pairs, table, entry, tx, first):
        missing = chain.check(pairs, rows, prices, table, *entry, costs, gap, pending,
                    allowed=partial(pref.allowed,tx=tx,earliest=first), prefixes=inside)
        assert all(bits & ~pairs[key] == 0 for key,bits in missing.items())
        return missing

    values = []
    for name,pairs,table in (('broad',broad,merged | cuts),
                             ('recent',warm,steady[1] | heating[2] | heater[1] | cuts)):
        adjusted = {p:tuple(map(min, zip(r, table[p], strict=True))) for p,r in still.items()}
        for tx,first in ((84,1),(74,1),(84,1450),(74,1450),(84,2531),(74,2531)):
            initial = check(pairs, table, fresh, tx, first)
            affected = {k:b for k,b in initial.items() if k[0] in NULL}
            # No new Timer1 can return before the seventh selection. The
            # pending branch remains possible even immediately after RETI.
            mid = check(affected, table, (short,{}), tx, first)
            final = check(mid, table | adjusted, (short,{}), tx, first)
            remaining = {k:b for k,b in initial.items() if k not in affected} | final
            if (name,tx,first) == ('broad',84,1):
                assert tuple(map(chain.counts,(initial,affected,mid,final))) == (
                    (819,114,556,74),(471,59,315,35),(428,57,315,35),(395,24,303,23))
            values.append(chain.counts(remaining))
            print('DMS_NULL',name,tx,first,values[-1],sum(b.bit_count() for b in remaining.values()),
                  'releaseProof=False',flush=True)
            if follow:
                follow(name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
                       costs,inside,gap,pending)
    assert values == [
        (743,79,544,62),(689,71,518,58),(95,0,65,0),(91,0,62,0),(87,0,53,0),(85,0,51,0),
        (535,79,379,62),(478,71,355,58),(24,0,14,0),(22,0,12,0),(18,0,14,0),(13,0,12,0)]


def run(root,observer,archive,*,follow=None):
    previous, base_timer, base_fg = occupied.qualify, moving.timer, moving.foreground
    clocks, foregrounds = [], []

    def inspect_timer(*args):
        data = base_timer(*args)
        clocks.append(timer(*args))
        return data

    def inspect_foreground(*args):
        data = base_fg(*args)
        foregrounds.append(foreground(*args))
        return data

    def verify(*args):
        previous(*args)
        clock, = clocks
        fg, = foregrounds
        qualify(clock,fg,*args,follow=follow)

    with patch.object(moving,'timer',inspect_timer), patch.object(moving,'foreground',inspect_foreground), \
         patch.object(occupied,'qualify',verify):
        occupied.run(root,observer,archive)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
