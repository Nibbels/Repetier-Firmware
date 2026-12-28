"""X44 #2995, bounded foreground at setHeaterDuty and waitForMotion.

Call rows() with the same linked foreground as solo_adc_wrap.foreground,
omitting labels. Use only under the assumptions in solo_tx_heater.md.
"""
from functools import cache
from unittest.mock import patch


def publication(g, root, ins, target, q):
    """Check all B publication sequences before applying the 64-B condition."""
    from itertools import product
    import networkx as nx
    import solo_adc_wrap as wrap

    wrap.witness(g, root, ins, target, q)

    def op(pc):
        return ins[pc][1], ins[pc][2].split(";")[0].strip().lower()

    assert op(0xe0c8) == op(0x35f1e) == ("sts", "0x04d8, r1")
    assert op(0xd1f4) == ("sts", "0x04d8, r24")
    assert {p for p in ins if op(p)[0] == "sts" and op(p)[1].startswith("0x04d8,")} == {
        0xd1f4, 0xe0c8, 0x35f1e}
    assert op(0xd1e8) == ("lds", "r24, 0x04d8") and op(0xd1ec) == ("cpse", "r24, r1")
    assert {v[0] for u in g if u[0] == 0xd1ec for v in g[u]} == {0xd1ee, 0xd1f0}
    assert all(dict(u[4]).get(1) == 0 for u in g if u[0] in (0xd1ec, 0xe0c8))
    assert {v[0] for u in g if u[0] == 0xde54 for v in g[u]} == {0xde56, 0xde5a}
    calls = (0xde56, 0xde74, 0xde8a)
    assert {p for p, (_, name, args) in ins.items()
            if name in ("call", "rcall") and target(args) == 0xd13e} == set(calls)
    # Include every old flag, retry and batch-state branch in this B.
    prefix, reset = (0xe036, 0xe042, 0xe054, 0xde54), (0xe0c8, 0xe102)
    marks = {*prefix, *calls, 0xd1f4, 0xd1fa, *reset, 0xe34a}
    seen, ends = {root: {()}}, set()
    for u in nx.topological_sort(g):
        active = seen.pop(u)
        if u[0] in marks:
            active = {s + (u[0],) for s in active}
        if not g[u]:
            assert ins[u[0]][1] == "reti"
            ends.update(active)
        for v in g[u]:
            seen.setdefault(v, set()).update(active)
    expected = {(), (0xe036, 0xe34a)}
    for use in product((False, True), repeat=3):
        work = tuple(x for p, take in zip(calls, use, strict=True) if take
                     for x in (p, 0xd1f4, 0xd1fa))
        expected.add(prefix + work + reset)
    assert not seen and ends == expected
    # Warm ADC, valid Timer0 grid. No particular first count or heater epoch.
    assert 4032+1567+1792 < 2*4096
    assert all(any((count+n) % 32 == 0 for n in range(1, 64//2+1)) for count in range(32))
    assert 64*4096 + 2560 + 874 < wrap.PERIOD == 65536*256
    print("TX_HEATER_B", len(ends), "releaseProof=False", flush=True)
    return 0xe0c8


def rows(ins, contexts, closed, sites, cost, target, cumulative, *, warm=None, split=False):
    from pwm_sample_state import edge_cycles

    def op(pc):
        return ins[pc][1], ins[pc][2].split(";")[0].strip().lower()

    def branch(pc, name, dst):
        assert ins[pc][1] == name and target(ins[pc][2]) == dst

    assert op(0x9fe6) == ("lds", "r24, 0x168f") and op(0x9fea) == ("cpse", "r24, r1")
    branch(0x9fec, "rjmp", 0xa08a)
    # First channel, same requestedDuty[0] in both masked functions.
    for pc, reg in ((0xdbd2, "r25"), (0xd158, "r24")):
        assert op(pc) == ("lds", reg + ", 0x07ec")
        assert op(pc+4) == ("and", reg + ", " + reg)
    branch(0xdbd8, "breq", 0xdbf4)
    branch(0xd15e, "breq", 0xd180)
    branch(0xdc16, "call", 0xdb4e)
    assert op(0xd160) == ("lds", "r24, 0x0071") and op(0xd164) == ("sbrs", "r24, 1")
    branch(0xd17a, "brcc", 0xd180)
    assert op(0xd17c) == ("sbis", "0x18, 1")
    branch(0xd17e, "rjmp", 0xd1ac)
    assert [op(p) for p in (0xde54, 0xde66, 0xde72, 0xde84)] == [
        ("sbic", "0x18, 0")]*3 + [("sbis", "0x18, 0")]
    for p in (0xde56, 0xde74, 0xde8a):
        branch(p, "call", 0xd13e)
    assert op(0xd1f8) == ("ldi", "r24, 0x01") and op(0xd1fa) == ("out", "0x18, r24")
    # Only channels 0 and 1 enter this critical section and both calls.
    assert op(0xe3fc) == ("cpi", "r24, 0x02")
    branch(0xe3fe, "brcc", 0xe414)
    assert op(0xe404) == ("mov", "r17, r24")
    for p in (0xe4c6, 0xe536):
        assert op(p) == ("mov", "r24, r17")
    for p in (0xe516, 0xe538):
        branch(p, "call", 0xd252)
    branch(0xd254, "breq", 0xd266)
    assert op(0xd256) == ("cpi", "r24, 0x01")
    branch(0xd258, "brne", 0xd288)
    # Failed age test clears r13 until the protected rejection branch.
    assert op(0xe510) == ("mov", "r13, r1")
    branch(0xe512, "rjmp", 0xe4a6)
    assert all("r13" not in op(p)[1] and ins[p][1] not in ("call", "rcall")
               for p in range(0xe4a6, 0xe4c2, 2))
    assert op(0xe4c2) == ("and", "r13, r13")
    branch(0xe4c4, "breq", 0xe454)

    nodes = [(u[0][0], c["calls"].get(u), u[1]) for c in contexts.values() for u in c["graph"]]
    pcs = (0x9fde, 0x9fe0, 0xe436, 0xe438)
    starts = {p: [i for i, (pc, _, on) in enumerate(nodes) if on and pc == p] for p in pcs}
    source = []

    def observe(edges, blocked, charges, limit):
        assert len(edges) == len(nodes) == 107545 and limit == 7
        source.append((edges, blocked))
        return []

    with patch.dict(cumulative.__globals__, bounds=observe):
        cumulative(ins, contexts, cost, closed, limit=7)
    (edges, blocked), = source

    def solve(gates):
        @cache
        def body(key):
            if key not in closed:
                return 0
            ctx = contexts[key]
            graph = ctx["graph"]

            @cache
            def walk(u):
                pc = u[0][0]
                if pc == 0xdc16:
                    return None
                if not graph[u]:
                    return cost(ins[pc][1])
                tails = [edge_cycles(ins, cost, target, u[0], v[0]) + t
                         for v in graph[u] if gates.get(pc, v[0][0]) == v[0][0]
                         and (t := walk(v)) is not None]
                if tails:
                    return body(ctx["calls"].get(u)) + 4*(pc in sites) + max(tails)
                return None

            result = walk(ctx["entry"])
            assert result is not None
            return result

        @cache
        def step(i, k, stale=False):
            pc, child, _ = nodes[i]
            if not k and not blocked[i]:
                return 0
            stale |= pc == 0xe510
            dst = 0xe454 if pc == 0xe4c4 and stale else gates.get(pc)
            return body(child) + 4*(pc in sites) + max(
                edge_cycles(ins, cost, target, (pc,), (nodes[j][0],)) +
                step(j, k-int(not blocked[i]), stale)
                for j in edges[i] if dst is None or dst == nodes[j][0])

        return {p: tuple(max(step(i, k) for i in starts[p]) for k in range(1, 8)) for p in pcs}

    snapshots = ({0xde54: 0xde5a, 0xde66: 0xde6a},
                 {0xde54: 0xde56, 0xde66: 0xde6a},
                 {0xde54: 0xde5a, 0xde66: 0xde68, 0xde72: 0xde74, 0xde84: 0xde86})
    duties = ({0xdbd8: 0xdbf4, 0xd15e: 0xd180},
              {0xdbd8: 0xdbda, 0xd15e: 0xd160, 0xd164: 0xd168, 0xd17a: 0xd17c, 0xd17c: 0xd17e})
    cases = [[solve(s | d | {0xd258: 0xd25a, 0x9fea: 0x9fec}) for s in snapshots] for d in duties]
    assert [[r[0xe438][0] for r in group] for group in cases] == [[380,504,519],[392,510,525]]

    def combine(n):
        return {p: tuple(map(max, zip(*(r[p] for group in cases for r in group[:n]), strict=True)))
                for p in pcs}

    plain, wrapped = combine(1), combine(3)
    assert plain[0xe438] == tuple(range(392, 405, 2))
    assert wrapped[0xe438] == tuple(range(525, 538, 2))
    for profile in (plain, wrapped):
        assert profile[0xe436] == (1,) + tuple(x+1 for x in profile[0xe438][:-1])
        assert profile[0x9fde] == (1, 20, 22, 24, 25, 27, 32)
        assert profile[0x9fe0] == (19, 21, 23, 24, 26, 31, 33)
    print("TX_HEATER", plain[0xe438], wrapped[0xe438], "releaseProof=False", flush=True)
    if warm is None:
        assert not split
        return plain, wrapped
    assert warm == 0xe0c8
    # Only the later foreground synchronization sees the reset state.
    cases = [[solve(s | d | {0xd258: 0xd25a, 0x9fea: 0x9fec, 0xd1ec: 0xd1f0})
              for s in snapshots] for d in duties]
    assert [[r[0xe438][0] for r in group] for group in cases] == [[380,499,514],[392,505,520]]
    recent = combine(3)
    assert recent[0xe438] == tuple(range(520, 533, 2))
    assert recent[0xe436] == (1,) + tuple(range(521, 532, 2))
    print("TX_HEATER_RECENT", recent[0xe438], "releaseProof=False", flush=True)
    if split:
        from solo_tx_grants import evaluate
        return plain, wrapped, recent, evaluate(ins, sites, cost, target, solve, snapshots, duties)
    return plain, wrapped, recent
