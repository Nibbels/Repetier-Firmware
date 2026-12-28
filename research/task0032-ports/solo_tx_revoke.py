"""X44 #2995, refine the two common heater revocation paths of solo_tx_drain.
Same three arguments and inherited conditions, with active assertions.
"""
from functools import cache
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_drain as drain

PAIRS = ((0x2ca4e, 0xf08c), (0x2ca4e, 0x2b4f8))


def foreground(ins, labels, contexts, closed, sites, cost, target, cumulative):
    from pwm_sample_state import edge_cycles
    op = lambda pc: drain.idle.operation(ins, pc)
    for p, q in ((0xf098, 0x2b444), (0x2b504, 0x2b444), (0xdca0, 0xdc1e),
                 (0xdca6, 0xdc1e), (0xdc3e, 0xdbba)):
        assert ins[p][1] == "call" and target(ins[p][2]) == q
    assert ins[0x2b44e][1] == "jmp" and target(ins[0x2b44e][2]) == 0xdc98
    assert [op(p) for p in (0xdc9c, 0xdc9e, 0xdca4)] == [
        ("cli", ""), ("ldi", "r24, 0x00"), ("ldi", "r24, 0x01")]
    assert op(0xdc26) == ("mov", "r29, r24")
    assert [op(p) for p in (0xdc42, 0xdc44, 0xdc76, 0xdc78, 0xdc7a, 0xdc7c)] == [
        ("mov", "r24, r29"), ("ldi", "r25, 0x00"), ("subi", "r24, 0x14"),
        ("sbci", "r25, 0xf8"), ("movw", "r30, r24"), ("st", "z, r1")]
    assert [op(p) for p in (0xdbd2, 0xdbd6)] == [("lds", "r25, 0x07ec"), ("and", "r25, r25")]
    assert ins[0xdbd8][1] == "breq" and target(ins[0xdbd8][2]) == 0xdbf4
    # The first revoke always publishes zero at requestedDuty[0]. The
    # second lease check follows in the very same masked transaction.
    for key, order in (((0x2b444, 0), (0xdc9c, 0xdc9e, 0xdca0, 0xdca4, 0xdca6)),
                       ((0xdc1e, 0), (0xdc26, 0xdc3e, 0xdc42, 0xdc44, 0xdc76, 0xdc78, 0xdc7a, 0xdc7c))):
        c = contexts[key]
        h = c["graph"]
        seq = {c["entry"]: ()}
        for u in nx.topological_sort(h):
            p = u[0][0]
            assert not u[1]
            path = seq[u]+((p,) if p in order else ())
            if not h[u]:
                assert path == order
            for v in h[u]:
                assert seq.setdefault(v, path) == path
    nodes = [(u[0][0], c["calls"].get(u), u[1]) for c in contexts.values() for u in c["graph"]]
    result = []

    def observe(edges, blocked, charge, limit):
        for refine in (False, True):
            @cache
            def body(key, second=False):
                if key not in closed:
                    return 0
                c = contexts[key]
                graph = c["graph"]

                @cache
                def visit(u):
                    pc = u[0][0]
                    if pc == 0xdc16:
                        return None
                    if not graph[u]:
                        return cost(ins[pc][1])
                    dest = 0xdbf4 if refine and second and pc == 0xdbd8 else None
                    tails = [edge_cycles(ins, cost, target, u[0], v[0]) + t
                             for v in graph[u] if dest is None or v[0][0] == dest
                             if (t := visit(v)) is not None]
                    if tails:
                        return body(c["calls"].get(u), second or pc == 0xdca6) + 4*(pc in sites) + max(tails)
                    return None

                t = visit(c["entry"])
                assert t is not None
                return t

            @cache
            def walk(i, k):
                if not k and not blocked[i]:
                    return 0
                pc, child, _ = nodes[i]
                return body(child) + 4*(pc in sites) + max(
                    edge_cycles(ins, cost, target, (pc,), (nodes[j][0],)) + walk(j, k-int(not blocked[i]))
                    for j in edges[i])

            rows = {}
            for _, p in PAIRS:
                i, = (i for i, (pc, _, on) in enumerate(nodes) if on and pc == p)
                rows[p] = tuple(walk(i, k) for k in range(1, 8))
            result.append(rows)
        return []

    with patch.dict(cumulative.__globals__, bounds=observe):
        cumulative(ins, contexts, cost, closed, limit=7)
    return result


def sequences(model, p, row):
    (_, prefixes, ends), _, zero, skip = model
    j = len(prefixes[p])
    for (marked, wait), old in ends.items():
        fresh = (skip if marked else drain.retire.PENDING) if wait else zero
        for seq in drain.chain.maximal(drain.chain.walks(row, fresh, {}, fresh, 13)):
            yield prefixes[p]+tuple(old[p][j]+x for x in seq[:7-j])


def qualify(model, checks, prices, tables):
    control, refined = checks
    assert prices == (739, 850, 808, 808)
    for p, q in PAIRS:
        assert tables[1][1][q] == control[q] == (447, 448, 449, 454, 456, 458, 459)
        assert refined[q] == tuple(t-12 for t in control[q])
        for table, count, bound in ((control, 10380, 1281), (refined, 0, 1269)):
            bad, read = 0, 0
            for seq in sequences(model, p, table[q]):
                assert len(seq) == 7
                bad |= drain.PHASES & ~drain.inside.cover(seq, 0, prices, tx=84, earliest=1)
                # No B or O before the first read, even after charging A.
                read = max(read, 84+seq[1]+233+33)
            assert bad.bit_count() == count and read == bound < 1486
            print("TX_REVOKE", hex(q), table[q], read, count, "releaseProof=False", flush=True)


def run(root, observer, archive, *, follow=None):
    moving = drain.pref.capacity.handoff.moving
    old_timer, old_fg = drain.timer, moving.foreground
    models, checks = [], []

    def inspect_timer(*args):
        model = old_timer(*args)
        models.append(model)
        return model

    def inspect_fg(curves, *args):
        checks.append(foreground(*args))
        return old_fg(curves, *args)

    def collect(offsets, result, residual, null, heating, results, times, tables, rows, prices, *args):
        model, = models
        checks_fg, = checks
        qualify(model, checks_fg, prices, tables)
        if follow is not None:
            follow(model, heating, prices, tables)

    with patch.object(drain, "timer", inspect_timer), patch.object(moving, "foreground", inspect_fg):
        drain.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
