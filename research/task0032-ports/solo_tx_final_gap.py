"""X44 #2995, stationary Timer1 return and heater renewals before M400.
Use after solo_tx_final_e and solo_tx_grants. CHECKOUT CI2995_ZIP.
"""
from functools import cache
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

from solo_tx_final_e import PAIRS
import solo_tx_drain as drain

chain, phase = drain.chain, drain.chain.phase


def clock(archive, g, start, ins, irq):
    """Bound the entire old body from first SEI, including nested work."""
    from pwm_sample_state import edge_cycles
    h = drain.last.stationary(g, start, ins, irq)
    op = lambda p: drain.idle.operation(ins, p)
    assert [op(p) for p in (0xe784,0xe786,0xe78a,0xe78c,0xe78e,0xe792,0xe7a0)] == [
        ('andi','r24, 0xfd'), ('sts','0x006f, r24'), ('ldi','r24, 0x48'),
        ('ldi','r25, 0xee'), ('sts','0x0089, r25'), ('sts','0x0088, r24'), ('sei','')]
    assert 0xee48 == 61000
    assert [op(p) for p in (0xe916, 0xe920)] == [('sbis','0x16, 1')]*2
    assert not any(op(u[0])[0] == 'out' and op(u[0])[1].startswith('0x16,') for u in h)
    for p in (0x28454, 0x2ca4e):
        assert drain.retire.node(h, p)[-1]
    origins = {drain.retire.node(h, p) for p in (0x28454, 0x2ca4e)}
    assert chain.spacing.tail(g, origins, ins, irq) == 13
    end = drain.retire.node(h, 0xe6a2)
    assert not h[end]
    # All admitted paths use the temporary TOP up to the final write.
    for u in h:
        p = u[0]
        if op(p)[0] == 'sts' and op(p)[1].split(',')[0] in ('0x0036','0x0084','0x0085','0x0088','0x0089'):
            assert p in (0xe90e,0xe912)
    for p in (0xe8fa,0xe912,0xe916,0xe920):
        assert not nx.has_path(nx.restricted_view(h,[u for u in h if u[0] == p],[]),
                               drain.retire.node(h,0xe7a0),end)
    for sample in range(60001):
        new = max(1000,(sample+160) & 0xffff)
        assert sample+115 < new < 61000
    times, arms = {end: 5}, {end: 0}
    for u in reversed(list(nx.topological_sort(h))):
        if u == end:
            continue
        times[u] = max(edge_cycles(ins, irq['cost'], irq['target'], u, v)+times[v] for v in h[u])
        arms[u] = int(u[0] == 0x2ee72)+max(arms[v] for v in h[u])
    first = drain.retire.node(h, 0xe7a0)
    with ZipFile(archive) as z:
        q = json.loads(z.read('task0032/irq-cpu.json'))['boards'][phase.BOARD]
        for v, charge in [('22',1567), ('23',87)]:
            assert q[v]['ownCpuBodyCycles']+10 == charge and not q[v]['interruptOpenSites']
        assert q['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']['compareSpacingCycles'] == 4096
    drain.inside.prices_check.linked(archive)
    assert phase.BASE == (262,90,2470)
    # One carry plus the first new event and periodic continuations for
    # B/O. RX and TX have separate FIFOs. Allow four initial services
    # each, including one TX empty interrupt. Every short A restart has
    # to be paid for by a separate start in this old Timer1.
    def demand(t):
        return (times[first] + (2+t//4096)*1567 + (2+t//16384)*87
                + (4+t//640)*(82+84) + (2+arms[first]+t//2470)*262)

    horizon = 56000
    print('TX_FINAL_CLOCK', times[first], arms[first], horizon, demand(horizon), flush=True)
    assert (times[first], arms[first], demand(horizon)) == (3373, 3, 49493)
    assert demand(horizon) < horizon and 4000+horizon+160 < 61000


def qualify(model):
    (_, prefixes, ends), _, zero, skip = model
    assert prefixes[0x28454] == () and prefixes[0x2ca4e] == (5,)
    prices = (739, 850, 808, 808)
    assert drain.PHASES.bit_count() == 10380

    @cache
    def paid(seq, tx):
        return drain.inside.cover(seq, 0, prices, tx=tx, earliest=1)

    def rejected(p, q, ticks, tx, flags):
        fg = tuple(range(ticks,ticks+13,2))
        if q == 0xe436:
            fg = (1,) + tuple(t+1 for t in fg[:-1])
        marked, wait = flags
        active = (skip if marked else drain.retire.PENDING) if wait else zero
        j = len(prefixes[p])
        bad = 0
        for seq in chain.maximal(chain.walks(fg, active, {}, active, 13)):
            row = prefixes[p]+tuple(ends[flags][p][j]+x for x in seq[:7-j])
            bad |= drain.PHASES & ~paid(row, tx)
        return bad.bit_count()

    for flags, base in (((False,False), (493,492,489)), ((True,True), (489,488,485)),
                        ((False,True), (449,448,445))):
        for tx in (84,74):
            caps = tuple(f+84-tx for f in base)
            for (p,q), f in zip(PAIRS,caps,strict=True):
                assert rejected(p,q,f,tx,flags) == 0
                assert rejected(p,q,f+1,tx,flags) == 10380
            print('TX_FINAL_CAP', flags, tx, caps, 'releaseProof=False', flush=True)


def run(root, archive):
    def follow(g, start, ins, irq, *_):
        clock(archive, g, start, ins, irq)
        qualify(drain.timer(g, start, ins, irq))
    phase.run(root, archive, follow=follow)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
