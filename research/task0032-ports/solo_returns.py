"""Bound successive RX reads starting inside Timer1 or a nested vector.

This is conditional on the same board, nominal timing and entry assumptions
as solo_pair, except that no restriction is imposed on the old Timer1
suffix. RX is continuously pending until a return before the next possible
byte. Any number of branches, calls and masked regions can occur within the
old Timer1. A fresh Timer1 is allowed only as in joint_prefix, with up to
six clocks of foreground work per opportunity after interrupt return.
"""
from functools import cache
from hashlib import sha256

import networkx as nx

from rx_chain import BYTE, GAP, READ, consecutive
from solo_early import ACTIVE, IDLE, FAST, ORDERS


def resumes(g, ins, irq):
    """Bound time to the next seven interrupt selections on every old path.

    A nested RETI always resumes one instruction. Then charge through all
    masked and delayed successors, or through outer RETI onto foreground.
    Always allow one fresh Timer1 after outer RETI. No use of time estimated
    before the interrupted instruction. No need for the old ISR to be short.
    """
    from pwm_sample_state import edge_cycles

    blocked = irq["admission_blocked_states"](g, ins)
    masked = list(reversed(list(nx.topological_sort(g.subgraph(blocked)))))
    # An I-enabled state can stand for several incoming edges. Even if
    # one predecessor delays admission we keep it as a possible TX site.
    sites = [u for u in g if u[-1]]
    new = [max([FAST[k]] + [FAST[j] + path[k-j]
                            for j in range(k+1) for path in (ACTIVE, IDLE)])
           for k in range(7)]
    costs = {u: [(v, edge_cycles(ins, irq["cost"], irq["target"], u, v)) for v in g[u]]
             for u in g}
    assert {ins[u[0]][1] for u in g if not costs[u]} == {"reti"}
    restore = irq["cost"]("reti")
    assert restore == 5 and GAP == 6
    prefixes = {u: [] for u in g}
    last = dict.fromkeys(g, 0)
    for k in range(7):
        # To pass a real opportunity we must consume one of k services.
        # Overestimating blocked states can only add work at a given k.
        now = {}
        def step(u):
            return max((cycles + now[v] for v, cycles in costs[u]), default=restore + new[k])

        for u in g:
            if u not in blocked:
                now[u] = last[u]
        for u in masked:
            now[u] = step(u)
        assert len(now) == len(g)
        last = {u: step(u) for u in g}
        for u, t in last.items():
            prefixes[u].append(t)
    # A PC with multiple call contexts is charged at the worst for each
    # ordinal. Never use a difference of two upper bounds as a segment.
    def by_pc(contexts):
        rows = {}
        for u in contexts:
            times = prefixes[u]
            assert times == sorted(times) and times[0] > 0
            row = rows.setdefault(u[0], [0]*7)
            for k, clocks in enumerate(times):
                row[k] = max(row[k], clocks)
        return {pc: tuple(row) for pc, row in rows.items()}

    assert (len(g), len(masked), len(sites)) == (38254, 17027, 21357)
    assert new == [178, 184, 190, 355, 438, 865, 871]
    print("RESUME_GRAPH", len(g), len(masked), len(sites), "fresh", new)
    return by_pc(sites), by_pc(g)


def oracle(times, b, mode):
    """Try every interleaving of four RX with the three other services."""
    costs = dict(A=262, O=87, B=b, R=86)
    maximum = [0]*4
    for order in ORDERS:
        used, n = int(mode == "tx")*90, 0
        if mode == "timer0":
            # The first A/B/O is in flight at byte completion, not a
            # competitor at the first opportunity after its own RETI.
            if order[0] == "R":
                continue
            used += costs[order[0]]
            order = order[1:]
        for slot, event in zip(times[:len(order)], order, strict=True):
            if event == 'R':
                read = used + slot + READ
                if read >= (n+2)*BYTE:
                    return None
                maximum[n] = max(maximum[n], read)
                n += 1
                if used + slot + costs[event] < n*BYTE:
                    break
            used += costs[event]
        else:
            return None
    return [t for t in maximum if t]


@cache
def schedule(times, b, mode):
    # At most one A, B and O (each possibly before RX1). No new TX
    # until the chain ends. Spend one opportunity per nested return.
    total = int(mode == "tx")*90 + 262 + b + 87
    k = 2 if mode == "timer0" else 3
    row = consecutive([total + t for t in times[k:k+4]], 86)
    if row and row[-1][1] < 2470:
        exact = oracle(times, b, mode)
        assert exact and len(exact) <= len(row)
        assert all(t <= u[0] for t, u in zip(exact, row))
        assert exact[0] == row[0][0]
        return row
    return None


def check(g, ins, irq, points):
    nested, all_pcs = resumes(g, ins, irq)
    assert (len(nested), len(all_pcs)) == (4070, 7516)
    assert nested.keys() <= all_pcs.keys()
    for pc, expected in zip(points, ((2,7,12,14,16,17), (1,2,4,5,8,9)), strict=True):
        assert nested[pc][:6] == expected
    assert (BYTE, GAP, READ, len(ORDERS)) == (640,6,33,210)
    first = nested[points[0]]
    assert schedule(first, 793, "tx")[0][0] == 1279
    assert schedule(first, 794, "tx") is None and oracle(first, 794, "tx") is None
    # From selection in a full autonomous interval at I=36. When the
    # first A was already running its elapsed portion was charged too.
    assert 101 + 37*64 + 1 == 2470
    assert min(4096 - 1560, 16384 - 13848) > 2470
    checks = (
        ("tx", nested, (3710,3818,3843,3880,3891,3904)),
        ("timer0", nested, (3891,3907,3928,3930,3949,3950)),
        ("timer1", all_pcs, (3474,3757,4009,4146,4308,4527)),
    )
    covered = {}
    for mode, rows, counts in checks:
        previous = set()
        for b, count in zip((793, 724, 653, 588, 461, 324), counts, strict=True):
            passed = {pc: r for pc, t in rows.items() if (r := schedule(t, b, mode))}
            assert len(passed) == count
            assert set(points) <= set(passed)
            assert previous <= set(passed)
            previous = covered[mode,b] = frozenset(passed)
            digest = sha256(b"".join(pc.to_bytes(4,"little") for pc in sorted(passed))).hexdigest()
            print("RESUME_AT", mode, "B", b, "pass", len(passed), "of", len(rows),
                  "first", max(r[0][0] for r in passed.values()),
                  "end", max(r[-1][1] for r in passed.values()), digest, "releaseProof=False")
    return covered
