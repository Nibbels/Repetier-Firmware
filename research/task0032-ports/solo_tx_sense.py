"""Linked DMS foreground prefixes, RF2000-X44 #2995, after solo_tx_spacing.

rows() needs the unchanged foreground curves and arguments supplied to
solo_tx_foreground.foreground. 'still' only cuts queuedMotionMoving in the
first CLI at the exact interrupted PC. No assumption on later openings.
"""
from functools import cache
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

SERVICE = (0x9034, 1)
CONTEXT = (0x2064a, 0)
MOVING = (0x30eb0, 0)
SHORT = {0x9460, 0x97c0, 0x93c4}
LIMITS = (12, 73, 185, 186, 870, 872, 874)
# Resumed CLI, corresponding check, result edge on a stationary queue.
FIRST = {0x91e0: (0x9460, 0x9468, 0x946a), 0x92aa: (0x97c0, 0x97c6, 0x97c8),
         0x9338: (0x9368, 0x9376, 0x937a), 0x93aa: (0x93c4, 0x93ca, 0x93cc),
         0x9d1e: (0x9d88, 0x9d8e, 0x9ddc)}
RUNNING = {0x913c: 0x913e, 0x9d6c: 0x9d70, 0x9d74: 0x9d78,
           0x9d7c: 0x9d80, 0x9d84: 0x9d88}


def validate(ins, contexts, h, target):
    """Check linked arguments, result tests and event history on this image."""
    def op(p):
        return ins[p][1], ins[p][2].split(";")[0].strip().lower()

    def branch(p, name, dst):
        assert ins[p][1] == name and target(ins[p][2]) == dst

    def unique(path):
        for a, b in zip(path, path[1:]):
            assert set(h.pred[b]) == {a}, hex(b)

    def writes(at):
        return {p for p in ins if ins[p][1] == "sts" and op(p)[1].startswith(at+",")}

    # Three false arguments. At the third call r24 is the zero result of
    # ANDI, untouched by the intervening test of r12 and the event byte.
    assert {u[0][0] for u, k in contexts[SERVICE]["calls"].items()
            if k == CONTEXT} == SHORT | {0x9368}
    for p in (0x9460, 0x97c0):
        unique([p-2, p])
        assert op(p-2) == ("ldi", "r24, 0x00")
    assert op(0x9366) == ("ldi", "r24, 0x01")
    unique([0x93b0, 0x93b2, 0x93b6, 0x93b8, 0x93bc, 0x93be, 0x93c2, 0x93c4])
    assert op(0x93b0) == ("andi", "r24, 0x03")
    branch(0x93b2, "breq", 0x93b6)
    assert op(0x93b6) == ("and", "r12, r12")
    branch(0x93b8, "brne", 0x93bc)
    assert [op(p) for p in (0x93bc, 0x93be, 0x93c2)] == [
        ("ldd", "r7, y+21"), ("sbrc", "r7, 2"), ("ldi", "r22, 0x00")]
    for p in (*SHORT, 0x9368):
        branch(p, "call", CONTEXT[0])

    # The value saved in r17 is not changed by the queued rate test.
    ctx = contexts[CONTEXT]["graph"]
    g = nx.DiGraph((u[0][0], v[0][0]) for u, v in ctx.edges)
    assert op(0x20652) == ("mov", "r17, r24")
    branch(0x206b2, "call", MOVING[0])
    branch(0x206b8, "breq", 0x2065e)
    for p, to in ((0x206bc, 0x206c4), (0x206e0, 0x20732)):
        assert op(p-2) == ("and", "r17, r17")
        branch(p, "breq", to)
    before = nx.descendants(g, 0x20652) & nx.ancestors(g, 0x206bc)
    after = nx.descendants(g, 0x206c4) & nx.ancestors(g, 0x206e0)
    assert all("r17" not in op(p)[1] for p in (before | after) - {0x206ba, 0x206de})
    assert all("r17" not in op(u[0][0])[1] for u in contexts[MOVING]["graph"])
    assert op(0x30ed4) == ("ldi", "r24, 0x00")
    assert op(0x2065e) == ("ldi", "r24, 0x00")
    for p in (0x9468, 0x97c6, 0x93ca):
        assert op(p-2) == ("and", "r24, r24") and ins[p][1] == "brne"
    assert op(0x9376) == ("cpse", "r24, r1")
    assert op(0x9d8c) == ("and", "r24, r24")
    branch(0x9d8e, "breq", 0x9ddc)

    for origin, (call, test, dst) in FIRST.items():
        assert op(origin)[0] == "cli" and dst in h[test]
        inner = nx.descendants(h, origin) & (nx.ancestors(h, test) | {test})
        assert call in inner
        assert all(not u[1] for u in contexts[SERVICE]["graph"] if u[0][0] in inner)
    branch(0x9d88, "call", MOVING[0])

    # Mode-specific tests. The foreground phase, reference, mesh and heat
    # state are not implied by the fact that the queue is occupied.
    assert op(0x9138) == ("lds", "r25, 0x0488")
    for p, q in RUNNING.items():
        assert q in h[p] and op(p) == ("cpse", "r25, r1" if p == 0x913c else "r24, r1")
    assert op(0x9d70) == ("lds", "r24, 0x0aa2") and op(0x9d80) == ("lds", "r24, 0x0809")
    branch(0x9d68, "call", 0x1e684)
    branch(0x9d78, "call", 0x7146)
    assert op(0x2076c) == ("lds", "r24, 0x0488")
    branch(0x20772, "breq", 0x20746)
    assert op(0x20746) == ("ldi", "r24, 0x00")
    assert op(0x92c4) == ("cpse", "r12, r1")
    assert op(0x933e) == ("lds", "r24, 0x0439")
    assert op(0x9342) == ("andi", "r24, 0x03")
    branch(0x9344, "breq", 0x9348)
    branch(0x9d66, "breq", 0x9ddc)

    # A previous false result cannot become a fresh positive result on
    # the IN/CLI path. The sole incoming edge to each RJMP is the LDI.
    for p, to in ((0x9458, 0x91de), (0x97d6, 0x9336)):
        unique([p, p+2])
        assert op(p) == ("ldi", "r24, 0x00")
        branch(p+2, "rjmp", to)
        assert op(to)[0] == "in" and op(to+2)[0] == "cli"
    assert op(0x91e2) == ("cpse", "r24, r1")
    assert op(0x933a) == ("and", "r24, r24")
    branch(0x933c, "breq", 0x936c)

    # Event flags are private to this foreground frame. Only one dispatch
    # can set Confirmed. It tests phase 4; Started needs phase 3.
    assert {p for p in h if op(p)[0] == "std" and op(p)[1].startswith("y+21,")} == {
        0x9256, 0x968e, 0x9694, 0x96c2, 0x978e, 0x97a2, 0x9de4, 0x9dee}
    for p, reg, value in ((0x968e, 20, 8), (0x9694, 18, 4), (0x96c2, 19, 4),
                          (0x9de4, 18, 2), (0x9dee, 18, 2)):
        unique([p-2, p])
        assert op(p-2) == ("ldi", f"r{reg}, 0x{value:02x}")
        assert op(p) == ("std", f"y+21, r{reg}")
    assert op(0x9256) == op(0x97a2) == ("std", "y+21, r1")
    unique([0x978a, 0x978c, 0x978e])
    assert [op(p) for p in (0x978a, 0x978c, 0x978e)] == [
        ("ldd", "r17, y+21"), ("ori", "r17, 0x01"), ("std", "y+21, r17")]
    unique([0x9240, 0x9244, 0x9246, 0x924a, 0x924c, 0x924e, 0x9680,
            0x9682, 0x9686, 0x9688, 0x968c, 0x968e, 0x9690])
    assert op(0x9240) == ("lds", "r25, 0x0425") and op(0x9686) == ("cpi", "r25, 0x04")
    branch(0x9688, "breq", 0x968c)
    branch(0x9690, "rjmp", 0x9258)
    assert op(0x9258) == ("lds", "r24, 0x0425") and op(0x9284) == ("cpi", "r24, 0x03")
    branch(0x9286, "breq", 0x928a)
    corridor = nx.descendants(h, 0x9258) & nx.ancestors(h, 0x9284)
    assert all("r24" not in op(p)[1] for p in corridor - {0x925c})
    assert op(0x925c) == ("and", "r24, r24")
    assert not nx.has_path(nx.restricted_view(h, [], [(0x9286, 0x928a)]), 0x968e, 0x978e)
    assert writes("0x0425") == {0x902e, 0x9578, 0x95d4, 0x95f4, 0x9668, 0x96a0, 0x36260}
    for p, bit in ((0x92a4, 1), (0x93ce, 0), (0x9400, 3)):
        reg = "r7" if bit == 0 else "r4"
        assert op(p) == ("sbrs", f"{reg}, {bit}")
    unique([0x92a2, 0x92a4, 0x92a8])
    unique([0x93ce, 0x93d2])
    unique([0x93fe, 0x9400])
    assert op(0x92a2) == op(0x93fe) == ("ldd", "r4, y+21")

    # A changed offset revokes the observation. No nested writer can
    # clear this bit, assuming normal register, object and stack ownership.
    for p in (0x9dc2, 0x92c8, 0x91e6):
        branch(p, "call", 0x1ebce)
    assert [op(p) for p in (0x1ebe2, 0x1ebe4, 0x93ac)] == [
        ("ori", "r24, 0x03"), ("sts", "0x0439, r24"), ("lds", "r24, 0x0439")]
    assert writes("0x0439") == {0x90be, 0x910c, 0x9126, 0x9372, 0x93e8,
                                0x93fa, 0x9434, 0x98ce, 0x1ebe4}
    revoke = contexts[0x1ebce, 0]["graph"]
    entry = contexts[0x1ebce, 0]["entry"]
    assert {u[0][0] for u in revoke.pred[next(u for u in revoke if u[0][0] == 0x1ebe4)]} == {0x1ebe2}
    cut = nx.restricted_view(revoke, [u for u in revoke if u[0][0] == 0x1ebe4], [])
    assert not any(ins[u[0][0]][1] == "ret" for u in nx.descendants(cut, entry))
    assert nx.descendants(h, 0x9dc2) & nx.ancestors(h, 0x93b2) == {
        0x9dc6, 0x9dca, 0x9dce, 0x9dd2, 0x9dd6, 0x9dd8, 0x9ddc, 0x9dde,
        0x93a8, 0x93aa, 0x93ac, 0x93b0}


def rows(ins, contexts, closed, sites, cost, target, curves, mode="any"):
    from pwm_sample_state import edge_cycles

    assert mode in ("any", "off", "still", "running", "raw")
    service = contexts[SERVICE]
    graph = service["graph"]
    assert len(graph) == 1409
    def pc(u):
        return u[0][0]
    h = nx.DiGraph((pc(u), pc(v)) for u, v in graph.edges)
    assert nx.is_directed_acyclic_graph(h)
    assert set(sites).isdisjoint(h)
    validate(ins, contexts, h, target)
    def edge(u, v):
        return edge_cycles(ins, cost, target, u[0], v[0])

    @cache
    def masked(key, forced):
        ctx = contexts[key]
        table = {}
        for u in reversed(list(nx.topological_sort(ctx["graph"]))):
            p = pc(u)
            child = ctx["calls"].get(u)
            assert not u[1] and p not in sites
            charge = masked(child, ()) if child else 0
            choices = [edge(u, v)+table[v] for v in ctx["graph"][u]
                       if dict(forced).get(p, pc(v)) == pc(v)]
            assert choices or not ctx["graph"][u]
            table[u] = charge + (max(choices) if choices else cost(ins[p][1]))
        value = table[ctx["entry"]]
        assert value <= closed[key]
        return value

    normal = masked(CONTEXT, ())
    short = masked(CONTEXT, ((0x206bc, 0x206c4), (0x206e0, 0x20732)))
    stopped = masked(CONTEXT, ((0x206b8, 0x2065e),))
    assert (normal, short, stopped, masked(MOVING, ())) == (279, 224, 104, 25), (normal, short, stopped)
    case = {p for p, r in curves.items() if 0x9034 <= p < 0x9df2 and
            any(a > b for a, b in zip(r, LIMITS, strict=True))}
    assert len(case) == 31
    published = case - nx.descendants(nx.restricted_view(h, [0x92a8], []), SERVICE[0])
    assert len(published) == 17, [hex(x) for x in sorted(published)]
    result = {}
    for origin in sorted(case):
        first_call, pinned = None, {}
        if mode != "raw":
            if origin in (0x9458, 0x945a) or mode == "off":
                pinned[0x91e2] = 0x91e6
            if origin in (0x97d6, 0x97d8):
                pinned[0x933c] = 0x936c
            if mode == "off":
                pinned.update({0x92c4: 0x92c8, 0x9344: 0x9346, 0x93b8: 0x93ba, 0x9d66: 0x9ddc})
            if mode == "still":
                # Only if CLI itself is the resumed opcode.
                if origin in FIRST:
                    first_call, check, dst = FIRST[origin]
                    pinned[check] = dst
            if mode == "running":
                pinned.update(RUNNING)
            if origin in published:
                pinned[0x9400] = 0x9402

        @cache
        def walk(u, n, dirty=False, started=False):
            p = pc(u)
            opening = int(u[1] and not u[2])
            if opening and not n:
                return 0
            child = service["calls"].get(u)
            if child and child not in closed:
                entry = contexts[child]["entry"]
                assert entry[1] and not entry[2]
                return cost(ins[p][1]) + (curves[pc(entry)][n-opening-1] if n > opening else 0)
            charge = masked(child, ()) if child else 0
            if child == CONTEXT and mode != "raw":
                charge = stopped if first_call == p else (short if p in SHORT else normal)
            if p == 0x9dc2 and mode != "raw":
                dirty = True
            if p == 0x93d2 and mode != "raw":
                started = True
            chosen = pinned.get(p)
            if dirty and p == 0x93b2:
                chosen = 0x93b4
            if started and p == 0x9400:
                chosen = 0x9402
            options = [edge(u, v) + walk(v, n-opening, dirty, started) for v in graph[u]
                       if chosen is None or chosen == pc(v)]
            assert options
            return charge + max(options)

        u, = (u for u in graph if pc(u) == origin and u[1])
        result[origin] = tuple(walk(u, n) for n in range(1, 8))
        assert all(x <= y for x, y in zip(result[origin], curves[origin], strict=True))
        if mode == "raw":
            assert result[origin] == tuple(curves[origin])
        walk.cache_clear()
    return result


def run(root, archive):
    import solo_adc_queue
    import solo_tx_foreground
    seen = []
    def check(ins, labels, contexts, closed, sites, cost, target, cumulative):
        curves, _ = solo_tx_foreground.foreground(ins, labels, contexts, closed, sites,
                                                  cost, target, cumulative)
        for mode, expected in (("raw", (341, 352, 323, 453, 244, 698)),
                               ("any", (286, 297, 323, 377, 244, 502)),
                               ("running", (286, 297, 323, 377, 244, 502)),
                               ("still", (160, 173, 148, 162, 171, 471)),
                               ("off", (43, 57, 26, 45, 63, 109))):
            result = rows(ins, contexts, closed, sites, cost, target, curves, mode)
            focus = tuple(result[p][0] for p in FIRST) + (result[0x9d1e][2],)
            assert focus == expected
            print("TX_SENSE", mode, len(result), focus, "releaseProof=False", flush=True)
        seen.append(True)
    with patch.object(solo_adc_queue, "refine", check):
        solo_adc_queue.run(root, archive)
    assert seen == [True]


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
