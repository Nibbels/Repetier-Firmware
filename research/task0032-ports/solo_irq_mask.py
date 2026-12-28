"""X44 #2997 and #1433, Timer1 self-exclusion on raw interrupt graphs."""
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_irq_objects as objects
import solo_irq_preserve as irq


def direct_mask(code, pc):
    return irq.word(code, pc) & 0xfe0f == 0x9200 and irq.word(code, pc+2) == 0x6f


def exclusion(code, graph):
    # The third pushed byte contains SREG with I=0 on hardware entry.
    # No path can pop that byte before the verified final restore.
    assert code[0xe5ba:0xe5c2].hex() == "1f920f920fb60f92"
    assert code[0xe69a:0xe6a4].hex() == "0f900fbe0f901f901895"
    first = {0xe5ba: 0, 0xe5bc: 1, 0xe5be: 2, 0xe5c0: 2}
    last = {0xe69a: 3, 0xe69c: 2, 0xe69e: 2, 0xe6a0: 1, 0xe6a2: 0}
    writers, visited, heights = defaultdict(set), set(), {}
    # Node includes the exact return stack. Count ordinary data bytes
    # separately. Model every non-final SREG restore as possibly open.
    todo = [((irq.VECTORS[17], ()), False, True, None, 0)]
    while todo:
        node, opened, enabled, forced, h = todo.pop()
        assert heights.setdefault(node, h) == h
        key = node, opened, enabled, forced
        if key in visited:
            continue
        visited.add(key)
        pc, calls = node
        assert not (opened and enabled), ("self-preemption", hex(pc))
        if pc in first or pc in last:
            assert not calls and h == (first[pc] if pc in first else last[pc])
        else:
            assert h >= 3
        x = irq.word(code, pc)
        if x & 0xfe0f == 0x920f:
            h += 1
        elif x & 0xfe0f == 0x900f:
            h -= 1
        elif x == 0xd000:
            h += 3
        if x == 0x9478:
            opened = True
        elif x == 0x94f8:
            opened = False
        elif x & 0xfe0f == 0xbe0f:  # OUT SREG
            opened = pc != 0xe69c
        if direct_mask(code, pc):
            assert x == 0x9380 and forced is not None
            enabled = forced
            writers[pc].add(enabled)
        # Keep forced OCIE1A values in r24 only through direct jumps.
        if x & 0xf0f0 == 0x7080 and not x & 2:
            forced = False
        elif x & 0xf0f0 == 0x6080 and x & 2:
            forced = True
        elif x & 0xfe0e != 0x940c and x >> 12 != 12:
            forced = None
        for child in graph[node]:
            dest = child[0]
            assert dest not in first or dest == pc+2
            assert dest not in last or dest == pc+2
            todo.append((child, opened, enabled, forced, h))
    assert heights.keys() == graph.keys()
    assert writers == {0xe786: {False}, 0xe618: {False, True}}
    return len(visited)


def verify(path, pins):
    code, destinations = objects.verify(path, pins)
    assert all(0x6f not in group for group in destinations.values())
    g, peaks = {}, {}
    for v in irq.VECTORS:
        peak, sites, _, _, _ = irq.audit(code, v, edges=g if v == 17 else None)
        peaks[v] = peak
        if v != 17:
            assert not any(direct_mask(code, p) for p in sites)
    states = exclusion(code, g)
    side = max(p for v, p in peaks.items() if v != 17)
    assert (peaks[17], side) == (103, 41)
    print("IRQ_MASK", path.name, "nodes", len(g), "states", states, "nested", peaks[17]+side)
    return code, g


def controls(code):
    trials = [(0xe784, 0x7f8d, 0x6082), (0xe616, 0x7f8d, 0x7f8f),
              (0xe942, 0x6082, 0x6080), (0xe5fe, 0x2389, 0x9478),
              (0xe5fe, 0x2389, 0xbf8f)]
    for pc, before, after in trials:
        assert irq.word(code, pc) == before
        copy = bytearray(code)
        copy[pc:pc+2] = after.to_bytes(2, "little")
        graph = {}
        irq.audit(copy, 17, edges=graph)
        try:
            exclusion(copy, graph)
        except AssertionError as error:
            if pc in (0xe5fe, 0xe784):
                assert error.args[0][0] == "self-preemption"
            continue
        raise AssertionError(("mutation accepted", hex(pc)))
    return len(trials)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    a, n = [verify(Path(path), pins) for path, pins in zip(sys.argv[1:], irq.PINS, strict=True)]
    assert a[1] == n[1]
    print("MASK_BOTH", "controls", controls(n[0]), "releaseProof=False")
