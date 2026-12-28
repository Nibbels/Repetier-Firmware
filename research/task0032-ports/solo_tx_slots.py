"""X44 #2995, split queued TX continuations by active slot and retry.

Run after solo_tx_spacing. Arguments: clean firmware checkout, Arduino ZIP.
bounds returns independent old-handler prices, before adding foreground.
"""
from functools import cache
from pathlib import Path
import sys

import networkx as nx

import solo_tx_spacing as spacing

axes, slots, queue = spacing.axes, spacing.slots, spacing.queue
FIRST, SECOND, STEP = slots.FIRST, slots.SECOND, 0x2d216


def check(h, mask, ins, irq):
    """The two entries see opposite outcomes of the same active-slot test."""
    def node(pc):
        u, = (u for u in h if u[0] == pc)
        return u

    entry, a, b = map(node, (axes.adc.OPEN, FIRST, SECOND))
    slots.slot(h, entry, ins, irq)
    slots.z.nested(ins, irq)
    retry = {u for u in h if u[0] in slots.z.RETRY}
    slots.z.check_slot(h, entry, ins, irq, retry)

    # Reaching the repeat test via the null edge consumes seven admissions.
    later = node(0x313d8)
    assert not nx.has_path(nx.restricted_view(h, [a], []), entry, later)
    for pc in (0xebe0, 0xebe4, 0xebe8, 0xebea, 0xebec, 0xebf0, 0x313ce, 0x313d2, 0x313d6):
        assert not nx.has_path(nx.restricted_view(h, [node(pc)], []), a, later)
    assert {v[0] for v in h[node(0xebea)]} == {0xebec, 0xec0e}
    assert nx.shortest_path_length(h, node(0xec0e), later,
                                   weight=lambda u, v, d: int(v not in mask)) == 7

    # A later count test cannot see zero under the MOVING decision.
    begin, end = node(0xebec), node(0x313e0)
    span = nx.descendants(h, begin) & nx.ancestors(h, end) | {begin, end}
    assert len(span) == 28 and not {u for u in span if u[-1]}
    assert not {ins[u[0]][1] for u in span} & {"st", "std", "sts", "xch", "lac", "las", "lat"}
    assert axes.adc.MOVING[0xebf0] == 0xebf2
    for pc in (0xebec, 0x313dc):
        assert axes.op(ins, pc) == ("lds", "r24, 0x168f")
        assert axes.op(ins, pc+4) == ("cpse", "r24, r1")
    assert {v[0] for v in h[end]} == {0x313e2, 0x313e4}

    # On a CMP wait the pointer is still null in correctionDeadline.
    # Exclude queue dispatch only for this check, never for the other paths.
    idle = nx.restricted_view(h, [node(0xebec)], [])
    after = nx.descendants(idle, b)
    test, = (u for u in after if u[0] == 0x30f26)
    span = nx.ancestors(idle, test) & after | {test, b}
    assert len(span) == 170 and {u for u in span if u[-1]} == {b}
    assert not {ins[u[0]][1] for u in span} & {"st", "std", "sts", "xch", "lac", "las", "lat"}
    for pc in (0xecd6, 0xecda, 0x30fb0, 0x30fb4, 0x30fb8, 0x30f0a, 0x30f24):
        assert not nx.has_path(nx.restricted_view(idle, [u for u in span if u[0] == pc], []), b, test)
    assert {v[0] for v in idle[test]} == {0x30f28, 0x30f4a}

    for pc, op, args in (
        (0xecd6, "cpse", "r24, r1"), (0x31412, "ld", "r24, z"),
        (0x31414, "cpi", "r24, 0x04"), (0x31418, "cpi", "r24, 0x05"),
        (0x3141c, "cpse", "r24, r1"), (0x31420, "ldd", "r24, y+1"),
        (0x31422, "sbrs", "r24, 7"), (0x31454, "ldd", "r24, y+1"),
        (0x31456, "sbrs", "r24, 0"), (0x3145a, "lds", "r24, 0x168f"),
        (0x3145e, "ldd", "r25, y+2"), (0x31460, "cp", "r25, r24"),
        (0x2dcd4, "ldi", "r22, 0x00"), (0x2dcd6, "ldi", "r23, 0x02")):
        assert axes.op(ins, pc) == (op, args)
    for pc, op, target in (
        (0x31416, "breq", 0x31438), (0x3141a, "breq", 0x31444),
        (0x31462, "brcc", 0x31426), (0x31464, "call", 0x28454),
        (0x2ca4e, "call", 0x28454), (0x2d190, "call", 0x2c970),
        (0x2dcd0, "brlt", 0x2dcd4),
        (0x30f8e, "brne", 0x30fb0)):
        assert ins[pc][1] == op and irq["target"](ins[pc][2]) == target
    for u in (a, b):
        prev = node(u[0]-2)
        assert axes.op(ins, prev[0]) == ("nop", "") and list(h[prev]) == [u] and u not in mask
    return retry


def join(*pairs):
    active = tuple(map(max, zip(*(r for r, _ in pairs), strict=True)))
    ends = {}
    for _, paths in pairs:
        for j, t in paths.items():
            ends[j] = max(t, ends.get(j, 0))
    return active, ends


def with_nops(values):
    out = values.copy()
    for pc in (FIRST, SECOND):
        active, ends = out[pc]
        out[pc-2] = ((1,) + tuple(t+1 if t else 0 for t in active[:-1]),
                     {j+1: t+1 for j, t in ends.items() if j < 6})
    return out


def bounds(g, start, ins, irq, *, unrestricted=False):
    """Case -> PC -> (old ticks to selection 1..7, old ticks to RETI after j).

    unrestricted removes only the X/Y/Z/E/pure/ready condition at FIRST
    and the preceding NOP. The queue conditions still apply.
    """
    from pwm_sample_state import edge_cycles
    allowed = axes.adc.MOVING
    view = nx.subgraph_view(g, filter_edge=lambda u, v: allowed.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    mask = irq["admission_blocked_states"](g, ins)
    retry = check(h, mask, ins, irq)
    again = slots.z.through_retry(h, retry)
    other = h.copy()
    other.remove_nodes_from(retry)
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(mask)))))
    entries, forced = queue.edges.implications(g, ins, irq, reverse)
    queue.extend(allowed, g, ins, irq, reverse, entries, forced, retire=True)
    sites = {u for u in h if u[-1] and u[0] != 0xe7ba and
             any(ins[v[0]][1] != "sei" for v in h.pred[u])}

    def price(graph, pc, choices, origins=sites):
        @cache
        def walk(u, n, mark):
            if not graph[u]:
                assert ins[u[0]][1] == "reti"
                return {n: 5}
            if u in entries:
                mark = forced[u]
            values = {}
            for v in graph[u]:
                if choices.get(u[0], v[0]) != v[0]:
                    continue
                if mark and mark[0] == u[0] and mark[1] != v[0]:
                    continue
                c = edge_cycles(ins, irq["cost"], irq["target"], u, v)
                m = mark if mark == forced.get(v) else None
                if v not in mask and n == 1:
                    tail = {0: 0}
                else:
                    tail = walk(v, n-int(v not in mask), m)
                for k, ticks in tail.items():
                    values[k] = max(values.get(k, 0), ticks+c)
            return values
        active, ends = [0]*7, {}
        for u in origins:
            if u[0] != pc or u not in graph:
                continue
            for n in range(1, 8):
                for left, ticks in walk(u, n, None).items():
                    if left:
                        ends[n-left] = max(ends.get(n-left, 0), ticks)
                    else:
                        active[n-1] = max(active[n-1], ticks)
        walk.cache_clear()
        return tuple(active), ends

    # At FIRST the null route does not reach the repeated test within
    # seven selections. The non-null route must choose 0x313da.
    hit = {0x313d8: 0x313da}
    passed = {0x2dcd0: 0x2dcd2}
    paths = ({},) if unrestricted else (slots.X, slots.Y, slots.Z, slots.E, slots.PURE, slots.READY)

    def moves(choices):
        return {FIRST: join(*(price(other, FIRST, hit | choices | path) for path in paths)),
                STEP: price(other, STEP, choices)}

    no_retry = moves(passed)
    no_z_retry = moves({})
    all_moves = {p: join(v, price(again, p, hit | {slots.z.TEST: 0x30f90}))
                 for p, v in no_z_retry.items()}

    # The CMP wait and dispatch are mutually exclusive. If a count is
    # read, the previous count test has already seen a nonempty queue.
    null = {0x313d8: 0x313dc, 0x313e0: 0x313e2}
    dispatch = null | {0xecd6: 0xecd8}
    regular = dispatch | {0x31416: 0x31418, 0x3141a: 0x3141c, 0x3141c: 0x31420}
    unblocked = regular | {0x31422: 0x31424}
    wait = price(h, SECOND, {0xebf0: -1, 0x30f26: 0x30f4a})
    command = price(h, SECOND, dispatch)
    ordinary = price(h, SECOND, regular)
    ready = price(h, SECOND, unblocked)
    assert wait == ((0,)*7, {0: 639})
    assert command[1] == {0: 522} and ordinary[1] == {0: 364}
    assert ready == ((230, 232, 234, 236, 239, 241, 243), {})
    assert all_moves[FIRST][1] == {1: 568, 2: 570} and all_moves[STEP][1] == {0: 393}
    assert no_z_retry[FIRST][1] == {1: 460, 2: 462} and no_z_retry[STEP][1] == {0: 285}
    assert not any(ret for row, ret in no_retry.values())

    # Pin the warmup caller and independently bound the regular retire calls.
    assert {u[1] for u in sites if u[0] == 0x28454} == {
        (0xe8d0, 0x31468), (0xe8d0, 0x2d0ae, 0x2ca52),
        (0xe8d0, 0x2d194, 0x2ca52), (0xe8d0, 0x2d23a, 0x2ca52)}
    pcs = (0x31464, 0x2ca4e, 0x28454)
    callers = {u for u in sites if u[0] in pcs[:2]}
    assert {v for u in callers for v in h[u]} == {u for u in sites if u[0] == pcs[2]}
    assert {u[0] for u in callers} == set(pcs[:2])
    assert all(v[1] == u[1]+(u[0]+4,) for u in callers for v in h[u])
    skipped = nx.subgraph_view(h, filter_edge=lambda u, v: (u[0], v[0]) != (0x31456, 0x3145a))
    after = sites & nx.descendants(skipped, start)
    subset = {u for u in sites if u[0] in pcs}
    assert subset - after == {u for u in subset if u[0] == 0x31464 or 0x31468 in u[1]}
    joined = {u for u in after if 0x2d194 in u[1]}
    retire = {p: price(h, p, {}, after) for p in pcs}
    successor = {p: price(h, p, {}, joined) for p in pcs}
    assert retire[0x31464] == ((0,)*7, {})
    assert retire[0x2ca4e] == ((5, 147, 152, 154, 156, 158, 160), {1: 286})
    assert retire[0x28454] == ((142, 147, 149, 151, 153, 155, 157), {0: 281})
    assert successor == {p: (active, {}) for p, (active, _) in retire.items()}

    # A nonempty queue after retiring skips idle scheduling. This also
    # covers a stationary boundary with a successor waiting in the queue.
    assert axes.op(ins, 0x2ca24) == ("lds", "r24, 0x168f")
    assert axes.op(ins, 0x2ca28) == ("cpse", "r24, r1")
    assert ins[0x2ca2a][1] == "rjmp" and irq["target"](ins[0x2ca2a][2]) == 0x2c990
    populated = {p: price(h, p, {0x2ca28: 0x2ca2a}, after) for p in pcs}
    assert populated[0x28454] == ((64, 69, 71, 73, 75, 77, 79), {0: 203})
    assert populated[0x2ca4e] == ((5, 69, 74, 76, 78, 80, 82), {1: 208})

    # Successful enableSteppers cannot enter the CLI/release pair.
    assert ins[0x31474][1] == "call" and irq["target"](ins[0x31474][2]) == 0x31354
    assert axes.op(ins, 0x31478) == ("cpse", "r24, r1")
    assert ins[0x3147a][1] == "rjmp" and irq["target"](ins[0x3147a][2]) == 0x31480
    assert {v[0] for u in sites if u[0] == 0x3147c for v in h.pred[u]} == {0x31478}
    awake = nx.subgraph_view(h, filter_edge=lambda u, v: (u[0], v[0]) != (0x31478, 0x3147c))
    awake_sites = sites & nx.descendants(awake, start)
    enabled = {p: price(h, p, {0x31478: 0x3147a}, awake_sites) for p in (0x31478, 0x3147c)}
    assert enabled == {0x31478: ((1, 3, 4, 9, 11, 13, 15), {}), 0x3147c: ((0,)*7, {})}

    # Equal signed 32-bit correction target and applied correction.
    for i in range(4):
        assert axes.op(ins, 0x30f66+4*i) == ("lds", f"r{20+i}, 0x{0x46e+i:04x}")
        assert axes.op(ins, 0x30f76+4*i) == ("lds", f"r{24+i}, 0x{0x46a+i:04x}")
        assert axes.op(ins, 0x30f86+2*i) == ("cpc" if i else "cp", f"r{20+i}, r{24+i}")
    settled = {p: price(h, p, {0x30f8e: 0x30f90})
               for p in (0xe7f4, 0xe7f6, 0xe802, 0xe8f4, 0xe8f6, 0xe8f8)}
    assert [ends for active, ends in settled.values()] == [
        {1: 231}, {0: 230}, {0: 224}, {1: 109, 2: 227}, {1: 226}, {0: 107}]
    # Current remaining time and requested TOP are tested independently.
    # Apply each restriction both before and after the nested TX.
    assert [axes.op(ins, 0xe7bc+2*i) for i in range(4)] == [
        ("cpc" if i else "cp", f"r{12+i}, r1") for i in range(4)]
    assert ins[0xe7c4][1] == "brne" and irq["target"](ins[0xe7c4][2]) == 0xe7c8
    assert [axes.op(ins, p) for p in range(0xe8e8, 0xe8f4, 2)] == [
        ("ldi", "r20, 0xb8"), ("cp", "r12, r20"), ("ldi", "r20, 0x0b"),
        ("cpc", "r13, r20"), ("cpc", "r14, r1"), ("cpc", "r15, r1")]
    assert ins[0xe8f4][1] == "brcs" and irq["target"](ins[0xe8f4][2]) == 0xe8f8

    def timing(choices):
        limited = nx.subgraph_view(h, filter_edge=lambda u, v: choices.get(u[0], v[0]) == v[0])
        origins = sites & nx.descendants(limited, start)
        return {p: price(h, p, choices | {0x30f8e: 0x30f90}, origins) for p in settled}

    short = timing({0xe8f4: 0xe8f8})
    no_wait = timing({0xe7c4: 0xe7c6})
    both = timing({0xe7c4: 0xe7c6, 0xe8f4: 0xe8f8})
    absent = ((0,)*7, {})
    assert no_wait == settled | {0xe7f4: absent, 0xe7f6: absent}
    narrow = {0xe802: absent, 0xe8f4: ((2, 0, 0, 0, 0, 0, 0), {1: 109}), 0xe8f6: absent}
    assert short == settled | narrow and both == no_wait | narrow

    # On a settled long-tail commit, no split above 0xfeff and both
    # compare tests clear, the returned TOP covers the full request.
    def branch(pc, op, dest):
        assert ins[pc][1] == op and irq["target"](ins[pc][2]) == dest

    def sequence(pc, ops):
        for name, args in ops:
            assert axes.op(ins, pc) == (name, args)
            pc += 2
        return pc

    branch(0xe804, "call", 0x30f4e)
    assert sequence(0x30f90, [("ldi", "r22, 0x00"), ("ldi", "r23, 0x00"),
                              ("movw", "r24, r22")] +
                    [("pop", f"r{i}") for i in range(15, 3, -1)] + [("ret", "")]) == 0x30fb0
    assert sequence(0xe808, [("movw", "r8, r12"), ("movw", "r10, r14"),
                             ("cp", "r12, r1"), ("ldi", "r17, 0xff"), ("cpc", "r13, r17"),
                             ("cpc", "r14, r1"), ("cpc", "r15, r1")]) == 0xe816
    branch(0xe816, "brcs", 0xe822)
    assert sequence(0xe822, [("movw", "r18, r8")] +
                    [("cpc" if i else "cp", f"r{22+i}, r1") for i in range(4)]) == 0xe82c
    branch(0xe82c, "breq", 0xe83a)
    assert axes.op(ins, 0xe858) == axes.op(ins, 0xe862) == ("sbis", "0x16, 1")
    branch(0xe85a, "rjmp", 0xe862)
    branch(0xe864, "rjmp", 0xed10)
    assert sequence(0xed10, [("ldi", "r27, 0x00"), ("ldi", "r26, 0x00")] +
                    [("cpc" if i else "cp", f"r{24+i}, r{12+i}") for i in range(4)]) == 0xed1c
    branch(0xed1c, "brcc", 0xed28)
    assert sequence(0xed28, [("mov", "r12, r1"), ("mov", "r13, r1"),
                             ("movw", "r14, r12")]) == 0xed2e
    branch(0xed2e, "rjmp", 0xe92e)
    clear = timing({0xe816: 0xe822, 0xe82c: 0xe83a, 0xe858: 0xe85a, 0xe862: 0xe864, 0xed1c: 0xed28})
    assert [ends for active, ends in clear.values()] == [
        {1: 220}, {0: 219}, {0: 213}, {1: 109, 2: 216}, {1: 215}, {0: 107}]

    return {
        "base": with_nops(all_moves | {SECOND: join(wait, command)}),
        "dispatch": with_nops(all_moves | {SECOND: command}),
        "ordinary": with_nops(all_moves | {SECOND: ordinary}),
        "unblocked": with_nops(all_moves | {SECOND: ready}),
        "no_z_retry": with_nops(no_z_retry | {SECOND: ready}),
        "no_retry": with_nops(no_retry | {SECOND: ready}),
        "after_warmup": retire,
        "populated": populated,
        "joined": successor,
        "enabled": enabled,
        "settled": settled,
        "clear": clear,
        "short": short,
        "no_wait": no_wait,
        "short_no_wait": both,
    }


def run(root, archive):
    def inspect(g, start, ins, irq, *args):
        old = {FIRST: {0: 441, 1: 568, 2: 570}, FIRST-2: {1: 442, 2: 569, 3: 571},
               SECOND: {0: 649}, SECOND-2: {1: 650}, STEP: {0: 393},
               0x31464: {1: 567}, 0x2ca4e: {1: 286}, 0x28454: {0: 562},
               0x31478: {1: 143}, 0x3147c: {0: 141}, 0xe7f4: {1: 508},
               0xe7f6: {0: 507}, 0xe802: {0: 501}, 0xe8f4: {1: 109, 2: 504},
               0xe8f6: {1: 503}, 0xe8f8: {0: 107}}
        assert spacing.endings(g, start, ins, irq, {p: min(v) for p, v in old.items()}) == (old, 13)
        print("TX_SLOTS previous", {hex(p): d for p, d in old.items()}, flush=True)
        cases = bounds(g, start, ins, irq)
        wide = bounds(g, start, ins, irq, unrestricted=True)
        first = (201, 1014, 1025, 1027, 1028, 1030, 1032)
        for name, result in cases.items():
            assert wide[name].keys() == result.keys()
            for p, (active, ends) in result.items():
                assert ends.keys() <= old[p].keys() and all(t <= old[p][k] for k, t in ends.items())
                expected = {FIRST: first, FIRST-2: (1, *(t+1 for t in first[:-1]))}.get(p, active)
                assert wide[name][p] == (expected, ends)
            print("TX_SLOTS", name, {hex(p): pair for p, pair in result.items()},
                  "releaseProof=False", flush=True)
        print("TX_SLOTS unrestricted", hex(FIRST), first, "releaseProof=False", flush=True)
    axes.phase.run(root, archive, follow=inspect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
