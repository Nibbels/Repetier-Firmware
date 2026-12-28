"""X44 #2995, foreground at the last G1. See solo_tx_wait.md.

Call foreground with the same arguments as solo_tx_foreground.foreground.
Return the normal table first, then the table with zero cooldown.
"""
from functools import cache
from unittest.mock import patch

import solo_adc_idle as idle
import solo_tx_foreground as fg

rearm = idle.rearm


def foreground(ins, labels, contexts, closed, sites, cost, target, cumulative):
    from pwm_sample_state import edge_cycles

    idle.last_slot(ins, target)
    assert idle.first_a(ins, {"cost": cost, "target": target}) == 170
    assert idle.foreground(ins, labels, contexts, closed, sites, cost, target, cumulative) == [337, 314]
    nodes = [(u[0][0], c["calls"].get(u), u[1], key)
             for key, c in contexts.items() for u in c["graph"]]
    assert len(nodes) == 107545 and len(closed) == 60 and len(sites) == 5
    assert target(ins[rearm.WAIT][2]) == rearm.DRAIN
    results = []

    def observe(edges, blocked, charge, limit):
        assert len(edges) == len(nodes) and limit == 5
        # The seven-opening predecessor set is shared with the TX proof.
        _, possible = fg.calls(edges, blocked, nodes, closed)
        starts = {pc: i for i, (pc, _, on, _) in enumerate(nodes) if on and pc in possible}
        assert len(starts) == sum(on and pc in possible for pc, _, on, _ in nodes) == 11

        for pair in (False, True):
            gates = {0x2ee86: 0x2eeae}
            if pair:
                gates[0x2ee36] = 0x2ee68

            @cache
            def body(key):
                if key not in closed:
                    # An enabled child is already expanded by cumulative.
                    assert key is None or key[1]
                    return 0, set(), 0
                c = contexts[key]
                seen = set()

                @cache
                def visit(u):
                    pc = u[0][0]
                    t, pcs, count = body(c["calls"].get(u))
                    seen.add(pc)
                    seen.update(pcs)
                    after = [(edge_cycles(ins, cost, target, u[0], v[0]), visit(v))
                             for v in c["graph"][u] if gates.get(pc, v[0][0]) == v[0][0]]
                    if not after:
                        assert not c["graph"][u] and ins[pc][1] == "ret"
                    t += 4*(pc in sites) + max((w+a for w, (a, _) in after), default=cost(ins[pc][1]))
                    count += (pc == rearm.ARM) + max((b for _, (_, b) in after), default=0)
                    return t, count

                t, count = visit(c["entry"])
                return t, seen, count

            @cache
            def walk(i, k):
                # For each possible number of drain calls retain the worst
                # time and all instructions, including shorter branches.
                if not k and not blocked[i]:
                    return {0: (0, set())}
                p, child, _, _ = nodes[i]
                assert charge[i] == cost(ins[p][1]) + closed.get(child, 0)
                t, pcs, arms = body(child)
                assert arms == int(p == rearm.WAIT) and p != rearm.ARM
                assert edges[i]
                out = {}
                for j in edges[i]:
                    dt = t + 4*(p in sites) + edge_cycles(ins, cost, target, (p,), (nodes[j][0],))
                    for hits, (tail, visited) in walk(j, k-int(not blocked[i])).items():
                        key = hits + int(p == rearm.WAIT)
                        assert key <= 1
                        old, used = out.get(key, (0, set()))
                        out[key] = max(old, dt+tail), used | {p} | pcs | visited
                return out

            paths, row, bypass = set(), {}, {}
            for pc, i in starts.items():
                samples = [walk(i, k) for k in range(1, limit+1)]
                for k, sample in enumerate(samples, 1):
                    assert (1 in sample) == (possible[pc] <= k)
                    if 1 in sample:
                        paths.update(sample[1][1])
                row[pc] = tuple(max(t for t, _ in s.values()) for s in samples)
                bypass[pc] = tuple(s[0][0] for s in samples)
            assert body((rearm.LEAD, 0))[0] == 14 and body((0x24784, 0))[0] == 119
            assert body((rearm.DRAIN, 0))[0] == (148 if pair else 171)
            assert len(paths) == (231 if pair else 251)
            assert idle.stores(ins, paths) == ({rearm.ARM} if pair else
                                               {rearm.ARM, 0x2ee56, 0x2ee5a, 0x2ee5e, 0x2ee62})
            assert bypass[0x9fe0] == (150, 152, 154, 155, 157)
            assert row[0x9fe0] == tuple(t+(153 if pair else 176) for t in bypass[0x9fe0])
            assert tuple(map(max, zip(*row.values(), strict=True))) == (
                (303, 305, 307, 308, 312) if pair else (326, 328, 330, 331, 335))
            print("TX_WAIT", pair, len(row), len(paths), row[0x9fe0], "releaseProof=False", flush=True)
            results.append(row)
        return []

    with patch.dict(cumulative.__globals__, bounds=observe):
        cumulative(ins, contexts, cost, closed, limit=5)
    normal, pair = results
    return normal, pair
