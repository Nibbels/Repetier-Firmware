"""X44 #2997 and #1433, bound indexed Z stores and caller-owned outputs.

Pass the Arduino and Native ZIPs in that order. Recompute the earlier
X/Z assignments. All addresses are byte offsets, relative to Y for
a frame and absolute for a static object. Retain the previous stack,
ABI, interrupt, object lifetime and indirect alias assumptions.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_auto_memory as mem
from solo_qual_posttext import block, decimal
from solo_qual_xzspill import caller_window, frame, irq, sources, stable, st, straight, word


def stores(code, rows, offsets, bases):
    """Check ST/STD Z+q and record every possible byte destination."""
    for pc, offset in offsets:
        x = word(code, pc)
        assert x & 0xd208 == 0x8200 and st.displacement(x) == offset, hex(pc)
        targets = set()
        for owner, lo, size, base in bases:
            assert lo <= base+offset < lo+size
            targets.add((owner, base+offset))
        assert targets and rows.setdefault(pc, targets) == targets


def patches(code, graph, rows):
    # LDI the local base, add Y and MUL the selected index by seven.
    # Three instructions write offset 1, 0 and 2. Two builders share
    # their final four stores. A fresh incoming edge would break the join.
    rev = graph[2]
    assert rev[0x120ba] == {0x1201c, 0x120b8}
    straight(code, rev, 0x120ba, "4382548265827682")
    for pc, root, reg, lo, frame_size, zero, one, tail, raw in (
            (0xd05e, 0xaf78, 24, 1, 83, 0xd058, 0xd132, 0xd084,
             "e1e0f0e0ec0ffd1f27e0829fe00df11d112484e09ae09183808381e08283"
             "8f2d90e0b0e0a0e083839483a583b683"),
            (0x11ffe, 0x11e76, 20, 30, 58, 0x11fdc, 0x11ff6, 0x120ba,
             "eee1f0e0ec0ffd1f87e0489fe00df11d112487ee99e09183808384e082834ec0"),
            (0x12098, 0x11e76, 20, 30, 58, 0x12074, 0x12092, 0x120ba,
             "eee1f0e0ec0ffd1f87e0489fe00df11d11248dee99e09183808382e0828366247724")):
        straight(code, rev, pc, raw)
        assert caller_window(code, graph, pc, lo, 14) == (lo, frame_size, 14)
        assert sources(code, graph, pc+10, reg) == {(zero, reg, False), (one, reg, False)}
        for n, source in enumerate((zero, one)):
            assert word(code, source) == 0xe000 | ((reg-16) << 4) | n
        offsets = [(pc+22, 1), (pc+24, 0), (pc+28, 2)]
        offsets.extend((tail+2*i, i+3) for i in range(4))
        stores(code, rows, offsets, [(root, lo+7*n, 7, lo+7*n) for n in range(2)])


def suffixes(code, graph, rows):
    _, _, rev, calls = graph
    decimal(code, graph)
    for pc, root, lo, frame_size, tail, raw in (
            (0x6eb8, 0x6ea2, 1, 11, (0x6ec8,), "be01655f7f4fce0101960e94ee36fc011082"),
            (0xd40a, 0xd3c2, 4, 15, (0xd41c, 0xd420), "be01625f7f4fce0104960e94ee362de0fc0120832ae02183"),
            (0x1062c, 0x1037c, 10, 25, (0x1063c, 0x1063e, 0x10642, 0x10646, 0x10648, 0x1064a),
             "be016c5e7f4fce010a960e94ee36fc01008311838fe682838be6838304831583")):
        # r25:r24 = Y+lo, r23:r22 = Y+lo+10 (exclusive).
        straight(code, rev, pc, raw)
        size = 10+len(tail)
        assert calls[pc+10] == 0x6ddc
        assert caller_window(code, graph, pc+10, lo, size) == (lo, frame_size, size)
        # Each iteration either skips a leading zero or appends one digit.
        # Units are mandatory. The equality exit (return null) precedes
        # ST X and cannot be reached with ten bytes of digit capacity.
        lengths = set()
        for top in (4, 9):
            counts = {0}
            for i in range(top, -1, -1):
                assert max(counts) < 10
                counts = {n+1 for n in counts} | ({0} if i else set())
            lengths |= counts
        assert lengths == set(range(1, 11))
        stores(code, rows, zip(tail, range(len(tail))), [(root, lo, size, lo+n) for n in lengths])


def speed(code, graph, rows):
    _, _, rev, calls = graph
    root = 0x21fcc
    assert rev[root] == {0x1752c, 0x1757c} and all(calls[p] == root for p in rev[root])
    assert root not in frame.LOOSE_Y
    assert caller_window(code, graph, 0x17518, 1, 4) == (1, 32, 4)
    # First Y+3, then Y+1. Both pushes are high byte first. The first
    # pointer stays below the second one until four POPs in the caller.
    straight(code, rev, 0x17518, "ce0103969f938f9329893a894b895c89c301b2010f94e60f")
    stable(code, graph, 0x17518, 0x17570, 1, 4)
    straight(code, rev, 0x17570, "ce0101969f938f93c301b2010f94e60f0f900f900f900f90")
    straight(code, rev, root,
             "2f923f924f925f926f927f928f929f92af92bf92cf92df92ef92ff920f931f93cf93df93"
             "cdb7deb72e970fb6f894debf0fbecdbf2b013c012d833e834f8358871a8709870f94e206")
    # 18 saved registers, 14 locals and a three-byte return address.
    slot = 18+14+3+1
    for pc, raw in ((0x22014, "eca1fda191838083"), (0x221c4, "eca1fda131822082")):
        stable(code, graph, 0x21ffe, pc, slot, 2)
        straight(code, rev, pc, raw)
        assert st.displacement(word(code, pc)) == slot
        assert st.displacement(word(code, pc+2)) == slot+1
        stores(code, rows, [(pc+4, 1), (pc+6, 0)], [(0x17092, n, 2, n) for n in (1, 3)])


def static_object(objects, base, size):
    assert objects[base][:2] == (base, size)
    assert all(objects.get(i) == objects[base] for i in range(base, base+size))


def profiles(code, graph, objects, rows):
    _, _, rev, calls = graph
    static_object(objects, 0x33b, 6)
    assert rev[0x1ac9c] == {0x353e6, 0x3540a}
    for pc, arg in ((0x353e6, "80e0"), (0x3540a, "81e0")):
        straight(code, rev, pc-2, arg+"0e944ed6")
        assert calls[pc] == 0x1ac9c
    block(code, graph, 0x1ac9c, 0x1ad4c, "373175d122ff4d263b3274674b38bae75ddc648e0a81042059e4b7db3b72e1a3")
    # r24 is only tested by AND r24,r24 until the first address. LDI
    # r25,0 zero-extends the index, including on the path via 0x1ad46.
    for pc in (0x1ace8, 0x1ad16):
        assert sources(code, graph, pc, 24) == {(0x1ace6, 24, False)}
    stores(code, rows, [(0x1acee, 0)], [(0x33b, 0x33b, 2, (n-0xfcc5) & 0xffff) for n in range(2)])
    stores(code, rows, [(0x1ad20, 1), (0x1ad22, 0)],
           [(0x33b, 0x33d, 4, (2*n-0xfcc3) & 0xffff) for n in range(2)])


def owners(code, graph, objects, rows):
    _, _, rev, calls = graph
    static_object(objects, 0x298, 9)
    # All four local WaitOwner instances hold &Printer::inactivity.
    sites = ((0x9fc2, 0xa06a, 1), (0xbf66, 0xbfb4, 32), (0xbf66, 0xbfc4, 32),
             (0x2de5a, 0x2de8a, 1), (0x346ec, 0x3473c, 1))
    assert rev[0x8f80] == {pc for _, pc, _ in sites}
    for start, pc, lo in sites:
        assert calls[pc] == 0x8f80
        caller_window(code, graph, start, lo, 3)
        straight(code, rev, start, "88e992e0"+("9a838983" if lo == 1 else "99a388a3"))
        stable(code, graph, start+6, pc, lo, 2)
        straight(code, rev, pc-4, "ce01"+("0196" if lo == 1 else "8096")+"0e94c047")
    # millis leaves r17:r16 and Y intact. The four-byte timestamp does
    # not overlap the saved frame pointer, which is loaded again via Y.
    straight(code, rev, 0x8f80, "0f931f93cf93df93fc012281222369f0ec01008111810e94aa45"
             "f8016083718382839383e881f9811086")
    assert calls[0x8f96] == 0x8b54
    straight(code, rev, 0x8b54, "2fb7f8946091a9047091aa048091ab049091ac042fbf0895")
    stores(code, rows, [(0x8f9c+2*i, i) for i in range(4)]+[(0x8fa8, 8)], [(0x298, 0x298, 9, 0x298)])


def verify(code, graph, objects, remaining):
    rows = {}
    patches(code, graph, rows)
    suffixes(code, graph, rows)
    speed(code, graph, rows)
    profiles(code, graph, objects, rows)
    owners(code, graph, objects, rows)
    assert rows.keys() <= remaining
    assert mem.counts(code, rows) == (38, 0)
    return rows


def controls(code, graph, objects, remaining):
    changes = ((0xd132, 0xe082), (0x11ff6, 0xe042), (0x120a0, 0xe088), (0x120c0, 0x8277),
               (0x10634, 0x960b), (0xd420, 0x8322), (0x6e3a, 0x17a7), (0x1751c, 0x938f),
               (0x221c4, 0xa1ed), (0x35408, 0xe082), (0xbf66, 0xe989), (0x8fa8, 0x8611))
    for p, op in changes:
        altered = bytearray(code)
        assert word(code, p) != op
        altered[p:p+2] = op.to_bytes(2, "little")
        try:
            verify(altered, graph, objects, remaining)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    for end in (0x340, 0x2a0):
        shortened = objects.copy()
        del shortened[end]
        try:
            verify(code, graph, shortened, remaining)
        except AssertionError:
            continue
        raise AssertionError(hex(end))
    return len(changes)+2


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = mem.axis.allocation(path)
        graph, _ = st.local.check(code)
        remaining = mem.previous(code, graph, objects)
        remaining -= mem.verify(code, graph, objects, remaining)[0].keys()
        assert mem.counts(code, remaining) == (189, 975)
        rows = verify(code, graph, objects, remaining)
        tests = controls(code, graph, objects, remaining)
        left = remaining-rows.keys()
        assert mem.counts(code, left) == (151, 975)
        results.append((rows, left))
        print("X44_OUTPUTS", path.name, mem.counts(code, rows), "controls", tests,
              "remaining", mem.counts(code, left), flush=True)
    assert results[0] == results[1]
    print("X44_OUTPUTS_BOTH writes=38 reads=0 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
