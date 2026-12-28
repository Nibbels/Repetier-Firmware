"""X44 #2995, sufficient conditions for the E-only and short retry rows.

Use the two arguments of solo_tx_phase. No assumptions on when A wins.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

import solo_tx_retry as retry

slots = retry.slots


def bounds(g, start, ins, irq):
    moving = slots.axes.adc.MOVING
    view = nx.subgraph_view(g, filter_edge=lambda u, v: moving.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    node = partial(retry.retire.node, h)
    op = partial(slots.axes.op, ins)

    def branch(pc, name, target):
        assert ins[pc][1] == name and irq["target"](ins[pc][2]) == target

    def sequence(pc, expected):
        for name, args in expected:
            assert op(pc) == (name, args), hex(pc)
            pc += ins[pc][0]
        return pc

    # Load previous TOP and skip byte. A non-skipped, unsaturated age
    # gains TOP+1, with signed saturation to 0xffffff.
    assert sequence(0xe61e, [("lds", "r18, 0x0088"), ("lds", "r19, 0x0089"),
                            ("lds", "r24, 0x020c"), ("and", "r24, r24")]) == 0xe62c
    branch(0xe62c, "breq", 0xe6a4)
    assert sequence(0xe6a4, [("lds", f"r{24+i}, 0x{0x208+i:04x}") for i in range(4)] + [
        ("cpi", "r24, 0xff"), ("ldi", "r16, 0xff"), ("cpc", "r25, r16"),
        ("cpc", "r26, r16"), ("cpc", "r27, r1")]) == 0xe6be
    branch(0xe6be, "brne", 0xe6c2)
    assert sequence(0xe6c2, [
        ("add", "r24, r18"), ("adc", "r25, r19"), ("adc", "r26, r1"), ("adc", "r27, r1"),
        ("adiw", "r24, 0x01"), ("adc", "r26, r1"), ("adc", "r27, r1"),
        ("sbiw", "r24, 0x00"), ("cpc", "r26, r1"), ("ldi", "r17, 0x01"),
        ("cpc", "r27, r17")]) == 0xe6d8
    branch(0xe6d8, "brlt", 0xe6e2)
    assert sequence(0xe6da, [("ldi", f"r{24+i}, 0x{v:02x}")
                             for i, v in enumerate((255, 255, 255, 0))]) == 0xe6e2
    assert sequence(0xe6e2, [("sts", f"0x{0x208+i:04x}, r{24+i}") for i in range(4)]) == 0xe6f2
    assert 0xffffff+65535+1 < 2**31

    # The first TCNT1 sample is used only if OCF1A is clear.
    assert sequence(0x2d270, [("lds", "r12, 0x0084"), ("lds", "r13, 0x0085"),
                              ("sbis", "0x16, 1")]) == 0x2d27a
    branch(0x2d27a, "rjmp", 0x2dc5e)
    assert sequence(0x2dc5e, [("lds", f"r{8+i}, 0x{0x208+i:04x}") for i in range(4)] + [
        ("ldi", f"r{22+i}, 0x{v:02x}") for i, v in enumerate((0, 2, 0, 0))] + [
        ("sbc" if i else "sub", f"r{22+i}, r{8+i}") for i in range(4)] + [
        ("mov", "r15, r1"), ("mov", "r14, r1")] + [
        ("cpc" if i else "cp", f"r{12+i}, r{22+i}") for i in range(4)]) == 0x2dc8a
    branch(0x2dc8a, "brge", 0x2dc8e)
    assert {v[0] for v in h.pred[node(retry.AGE)]} == {0x2dc8a}
    assert {v[0] for v in h.pred[node(retry.FLAG)]} == {0x2d278}
    # The temporary TOP is 61000. This does not prove it was not missed.
    assert sequence(0xe78a, [("ldi", "r24, 0x48"), ("ldi", "r25, 0xee"),
                            ("sts", "0x0089, r25"), ("sts", "0x0088, r24")]) == 0xe796
    assert 0xee48 == 61000

    probe = node(0x2d270)
    span = nx.ancestors(h, probe) | {probe}
    graph = h.subgraph(span)
    order = list(nx.topological_sort(graph))
    assert len(span) == 1019 and order[0] == start and start[0] == 0xe5ba
    for pc in (0xe61e, 0xe62c, 0xe792, retry.FIRST-2, retry.FIRST, retry.STEP):
        assert not nx.has_path(nx.restricted_view(graph, [node(pc)], []), start, probe)
    # A correction before STEP can replace the age. Detect all four
    # direct stores. Only a null-slot history can reach this writer here.
    stores = {u for u in span if ins[u[0]][1] == "sts" and
              int(op(u[0])[1].split(",")[0], 0) in range(0x208, 0x20c)}
    assert {u[0] for u in stores} == {p+4*i for p in (0xe6e2, 0x31248) for i in range(4)}
    assert {u[0] for u in span if ins[u[0]][1] in ("st", "std", "xch", "lac", "las", "lat")} == {
        0xdb60, 0xdb62}
    for pc in (0xec0e, 0x31248):
        before = nx.descendants(nx.restricted_view(graph, [retry.retire.node(graph, pc)], []), start)
        assert not any(u in before and u[0] >= 0x31248 for u in stores)

    # Independent lower weights, never the existing upper cost routine.
    # Count branches, skips and all unspecified opcodes at just one clock.
    def lower(u, v, data):
        name = ins[u[0]][1]
        if name in ("call", "ret"):
            return 4
        if name == "jmp":
            return 3
        return 2 if name in ("push", "pop", "lds", "ldd", "sts", "rjmp") else 1

    def minimum(choices):
        paths = nx.subgraph_view(graph, filter_edge=lambda u, v: choices.get(u[0], v[0]) == v[0])
        distance = {start: 0}
        for u in order:
            if u in distance:
                for v in paths[u]:
                    distance[v] = min(distance.get(v, float("inf")), distance[u]+lower(u, v, {}))
        assert distance[probe] == nx.shortest_path_length(paths, start, probe, weight=lower)
        return distance[probe]

    own = minimum({}), minimum({0xe62c: 0xe6a4, 0xe6be: 0xe6c2})
    assert own == (292, 326)
    # solo_tx_phase.run independently checks the linked TX minimum of 61.
    ages = tuple(512-61-t for t in own)
    assert ages == (159, 125) and 128+1 >= ages[1]
    limits = tuple(top-1-512 for top in (3000, 0xff00))
    assert limits == (2487, 64767)
    print("TX_RETRY_AGE", own, ages, limits, "releaseProof=False", flush=True)
    return own, ages, limits


def run(root, archive):
    def inspect(g, start, ins, irq, *args):
        bounds(g, start, ins, irq)
    slots.axes.phase.run(root, archive, follow=inspect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
