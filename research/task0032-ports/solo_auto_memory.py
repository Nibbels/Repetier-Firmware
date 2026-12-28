"""X44 Arduino #2997 and Native #1433, propagate the selected GCode slot.

Pass the two original archives in order. All prior X/Z assignments are
recomputed to exclude double counting. Keep the existing object, ABI,
interrupt and register-preservation assumptions.
"""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzstatic as st
import solo_qual_xzspill as spill
import solo_qual_xzaxis as axis
import solo_qual_xzlcd as lcd
import solo_qual_xzqueue as queue
import solo_qual_xztwi as twi
import solo_qual_xzports as ports
import solo_qual_xzdirect as direct
from solo_qual_startup import startup
from solo_qual_xzstatic import irq, straight, word


def counts(code, sites):
    writes = sum(bool(word(code, p) & 512) for p in sites)
    return writes, len(sites)-writes


def previous(code, graph, objects):
    inventory = st.post.inventory(code, graph[1])
    remaining = set().union(*(row for m in st.EXPECTED for row in inventory[m]))
    assert counts(code, remaining) == (1220, 2677)
    frames = st.local.verify(code, graph)
    assert frames <= remaining
    remaining -= frames
    for module in (st, spill, axis, lcd, queue, twi, ports, direct):
        sites = module.verify(code, graph, objects)
        assert sites <= remaining, module.__name__
        remaining -= sites
    assert counts(code, remaining) == (193, 1448)
    return remaining


def selected(code, graph, objects, interrupts):
    _, edges, rev, calls = graph
    slots, width = st.SLOTS["command"]
    assert slots == (0x1690, 0x16bd) and width == 45
    assert objects[slots[0]][:2] == (slots[0], 93)
    assert all(objects[k] == objects[slots[0]] for k in range(slots[0], 0x16ed))
    # The constructor clears read_, write_ and count_ in this order.
    # The existing parser proof establishes the independent write index.
    assert code[0x3b384:0x3b390] == bytes.fromhex("1092ea161092eb161092ec16")
    writes = {p for p in set(edges) | interrupts if word(code, p) & 0xfe0f == 0x9200
              and word(code, p+2) == 0x16ea}
    assert writes == {0xf3d6, 0xf3e6} and not writes & interrupts
    assert rev[0xf3c4] and all(calls[p] == 0xf3c4 for p in rev[0xf3c4])
    straight(code, rev, 0xf3c4, "8091ec16882361f08091ea168f5f823041f08093ea16")
    assert edges[0xf3ca] == {0xf3cc, 0xf3e4} and word(code, 0xf3e4) == 0x9508
    assert edges[0xf3d4] == {0xf3d6, 0xf3e6} and rev[0xf3e6] == {0xf3d4}
    straight(code, rev, 0xf3e6, "1092ea16f7cf")
    direct.zero(code, graph, 0xf3e6)
    # The loaded index is incremented once. CPI/BREQ diverts 2 to STS r1
    # rather than publishing an intermediate out-of-range index.
    for index in range(2):
        inc = index+1
        assert (0 if inc == 2 else inc) == (index+1) % 2
        assert slots[index] == (45*index-0xe970) & 0xffff
        assert slots[index]+width <= 0x16ea

    # Empty queue returns null. Otherwise MUL and the two subtractions
    # return one of the slots in r25:r24. No ownership claim about data
    # referenced by fields of that GCode.
    assert rev[0xf3ec] and all(calls[p] == 0xf3ec for p in rev[0xf3ec])
    straight(code, rev, 0xf3ec, "8091ec16882349f08091ea162de2829fc00111248057994e0895")
    assert edges[0xf3f2] == {0xf3f4, 0xf406} and rev[0xf406] == {0xf3f2}
    straight(code, rev, 0xf406, "90e080e00895")
    # MOVW copies both returned bytes before OR destroys the low one.
    # The sole predecessor of the CPSE below is the nonzero branch.
    straight(code, rev, 0x36452, "0e94f6798c01892b09f459c0")
    assert calls[0x36452] == 0xf3ec and edges[0x3645a] == {0x3645c, 0x3645e}
    assert rev[0x3645e] == {0x3645a} and word(code, 0x3645e) == 0x10f1
    assert all(axis.origins(code, graph, 0x364c0, r) == {0x36456} for r in (16, 17))
    straight(code, rev, 0x364c0, "c8010f94f4a0")
    assert calls[0x364c2] == 0x341e8 and rev[0x341e8] == {0x364c2}
    return {0x3645e: (16, ("command", 0))}


def resolve(code, graph, objects, remaining, seed):
    # Propagate the same finite set of origins across all call contexts.
    # st.analyze rejects unsupported joins and checks each offset against
    # the 45-byte slot before looking up the containing ELF allocation.
    rows, _ = st.analyze(code, graph, objects, seed)
    return {p: rows[p] for p in remaining & rows.keys()}


def verify(code, graph, objects, remaining):
    startup(code, graph)
    interrupts = set().union(*(irq.audit(code, vector)[1] for vector in irq.VECTORS))
    seed = selected(code, graph, objects, interrupts)
    rows = resolve(code, graph, objects, remaining, seed)
    assert counts(code, rows) == (4, 473)
    assert {p for p in rows if word(code, p) & 512} == set(range(0xb878, 0xb880, 2))
    offsets = set()
    for targets in rows.values():
        ((owner, first), (other, second)) = sorted(targets)
        assert owner == other == 0x1690 and 0 <= first-owner < 45 and second == first+45
        offsets.add(first-owner)
    assert offsets == set(range(45))
    snapshot = sorted((p, sorted(proof)) for p, proof in rows.items())
    assert sha256(repr(snapshot).encode()).hexdigest() == (
        "dc0152f55229923a5bd00ed95387baded8c2b608b64f7800d16f47f96daf7960")
    return rows, seed, interrupts


def controls(code, graph, objects, remaining, rows, seed, interrupts):
    # Constructor, wrap limit, reset register, slot size, empty return,
    # null branch and actual call argument.
    changes = ((0x3b384, 0x9220), (0xf3d2, 0x3083), (0xf3e6, 0x9220),
               (0xf3f8, 0xe22e), (0xf408, 0xe081), (0x3645a, 0xf009), (0x364c0, 0x01c7))
    for p, op in changes:
        altered = bytearray(code)
        assert word(code, p) != op
        altered[p:p+2] = op.to_bytes(2, "little")
        try:
            selected(altered, graph, objects, interrupts)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    # Keep the first three stores in the slot, but put the last one at
    # offset 45. Also move three independent LDDs one byte past the end.
    altered = bytearray(code)
    for p in (0xb078, 0xbea0, 0x34b80):
        assert word(code, p) == 0xa564 and st.displacement(0xa565) == 45
        altered[p:p+2] = bytes.fromhex("65a5")
    assert word(code, 0xb876) == 0x9652
    altered[0xb876:0xb878] = bytes.fromhex("9a96")
    after = resolve(altered, graph, objects, remaining, seed)
    assert rows.keys()-after.keys() == {0xb078, 0xbea0, 0x34b80, 0xb87e}
    assert after[0xb87c] == {(0x1690, 0x16bc), (0x1690, 0x16e9)}
    # Change just one forwarded argument. All accesses below that
    # dispatch edge must lose their certificates, including nested calls.
    assert word(code, 0x34a94) == 0x01c6
    altered = bytearray(code)
    altered[0x34a94:0x34a96] = bytes.fromhex("c701")
    after = resolve(altered, graph, objects, remaining, seed)
    lost = rows.keys()-after.keys()
    assert counts(code, lost) == (4, 289) and after.keys() <= rows.keys()
    assert 0x3647c in after and 0x34b80 in after and 0xb878 in lost
    return len(changes)+5


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = axis.allocation(path)
        graph, _ = st.local.check(code)
        remaining = previous(code, graph, objects)
        rows, seed, interrupts = verify(code, graph, objects, remaining)
        tests = controls(code, graph, objects, remaining, rows, seed, interrupts)
        left = remaining-rows.keys()
        assert counts(code, left) == (189, 975)
        results.append((rows, left))
        print("X44_GCODE", path.name, counts(code, rows), "controls", tests,
              "remaining", counts(code, left), flush=True)
    assert results[0] == results[1]
    print("X44_GCODE_BOTH writes=4 reads=473 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
