"""X44 #2997 and #1433, further bounded X/Z accesses after solo_auto_rest.

Pass both original ZIPs, Arduino then Native. Retain the earlier ABI,
object, non-aliasing, lifetime and interrupt assumptions.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_auto_rest as rest
from solo_auto_rest import mem, previous, thermal, text
from solo_qual_xzspill import caller_window, irq, region, stable, st, straight, word


BODIES = (
    (0x87ac, 0x8a20, "c6d685439c7f61a1f81721db85b288bb3577c346953f691e6c48924fac660c05"),
    (0x309f2, 0x30a16, "d2603965800e32c2f2fbdc76be37136c7d96b8afeea359ecdff9d0642275be20"),
    (0x19498, 0x195e2, "358f66c5ee214c16c8c7712ca3df62a5de04abf60c5173a9a1b69de5d4486a6f"),
    (0x195e2, 0x1986a, "b17a5f091bed2eed3d422bfdef56437f0fc236bc2fcd233069b492371981a31b"),
    (0x1986a, 0x19a48, "2bf547763e48be563683580d8ced14b4572cdc9ffd7992020b54fb9895e97e80"),
    (0x19a48, 0x19d5e, "d6b043754da994937bae434f6e5b0ddb51b6c45571f2691a8694b3d157f7d878"),
    (0x19d5e, 0x19ece, "71841354040ae661e9aae32cc0ee95770b22bb662e052ae517adb0ad4f66da59"),
    (0x1ae5c, 0x1b608, "a1c48441e7376dd43384d982459751d491e6555a7cfa9d77b89b8fe8bf736011"),
    (0x19ece, 0x1a0f4, "0f600a83423ace7aba40f3518e70a69a016eec516f7a23e7eb47d4fb626921bb"),
    (0x1b608, 0x1b63e, "86c495fa6822594d7cf81caff5fe13b50628569bf46200407117d83ff9270af3"),
    (0x1b63e, 0x1b682, "b030c81b5bbf2e7bfa200e81d97426ea6fe1f993d79bd9ba1ae6a85849708a83"),
    (0x67ce, 0x67f2, "ef7e604bd58ca7643fce20e3d022ffb7bdd173995ea6fdc94925b3ab92405a14"),
    (0x19004, 0x19422, "e5b787fed5ebadee43fccb429ad426785b514374f690d862a6cac596cace526b"),
    (0x1c37e, 0x1c73e, "5240097e78ef6f7155957520ee538f443b9031cbd11a6adb0dd9a01eb3cf2188"),
    (0xaf78, 0xd13e, "0036dedb3f733c00312471948c365a540e9e6c725d94bea9cc751025ea9a3699"),
    (0x1211a, 0x12ad4, "927e4dbe77b9ca180b551aa0859c78d1d424e1c2b2057fb4f990bebc163f4b98"),
    (0x1a188, 0x1a3dc, "073e62a3d2f49835031113f451e42b50b49cd1d3a8a84ab7cdb7b23ea4f8517a"),
    (0x370d8, 0x371e8, "f55b959db52cf71e9cb0ea19b64a6b36a4e891d47af689314886f3ff1d6e3e3e"),
    (0x18e74, 0x19004, "52ce05460df6c9d8520a9a125dd2fe9ccbddfc5225153911a139c6c537bab8c0"),
    (0x16952, 0x169d8, "d538257c1b26d6ae070ff748e28b8bd76d151ece04e89834fa16875efebd735b"),
    (0x6950, 0x698c, "cc6056c3115070fee84a31b981f9d7c97fa9913d7018f5d91684931cb22e956d"),
    (0x34f4c, 0x34fba, "2ba7c568bcc16de89d2e4ab6f4aa02aafc6db0c2432bec276f54d65c4edbc637"),
    (0x246a4, 0x246ba, "2bb1b7547499c63557de309266f86b679a25cf088c9d5623260c3752f708be4a"),
    (0xed98, 0xedda, "32dbda5cd0eeaf18d2459568fcfd61680776b31b3d295ed695f42b009b1ad6fd"),
    (0x34fba, 0x34fe0, "5c28bb63d1eed99521bfade57abe9a3309c737521d78c8340b9122112fe03d94"),
    (0x32a56, 0x3338e, "a343fe42f880c9c3ca90d701dacac3025cf2573e96e1ef51755f7308f2fd91df"),
    (0x17a88, 0x18e74, "ebaf868fdcdf4dfc0ce74ac065f0468e5699938789f67f8f4c9913c099661e9d"),
    (0x13c28, 0x148f2, "350e740d62cb769c5a68a949973aaf3a58497bfb5450ed9ad7f1d2feeaa94c30"),
    (0x15700, 0x15da2, "ce0d9abcef665ee9291a7640115e2ddb03580f4ae44cd0c46083d48f358ced9e"),
    (0x14bbc, 0x15700, "c9aa20592931f4c1b6dbc24b030eb1abbe4e456c73747dc0fed280d5d70be6a5"),
    (0x35200, 0x35224, "e190b2837a191cbc3f6efeddd53584505d822e1dfcaf44a1de006493b41c11f5"),
)
HISTORY = 0x170a
SCAN = 0x950


def writers(code, graph, interrupts, addresses):
    stores = {p for p in set(graph[1]) | interrupts if word(code, p) & 0xfe0f == 0x9200
              and word(code, p+2) in addresses}
    assert not stores & interrupts
    return stores


def events(code, graph, interrupts, out):
    _, edges, rev, calls = graph
    # Page decoder compares two four-byte record counters. The saved
    # cursor is advanced by four after each of exactly two iterations.
    assert caller_window(code, graph, 0x896e, 1, 23) == (1, 23, 23)
    assert rev[0x8910] == {0x890e, 0x8a1a}
    assert edges[0x8992] == {0x8994, 0x8996}
    stable(code, graph, 0x890c, 0x896a, 16, 2, (0x898a, 0x898c))
    out.four(0x896e, [(-0x87ac, 1, 8)], (0, 4))
    # Z = Y+4*(1-comparison), LDD has displacement 1..4.
    out.four(0x89f0, [(-0x87ac, 1, 8)], (-1, 3))

    # Only state 12 returns 4 at 67ce. Even when the prevalidated
    # path skips decode, the CPI at 186f0 requires exactly that return.
    # A successful 309f2 also requires state 12.
    assert rev[0x18778] == {0x186fa, 0x18774}
    assert calls[0x186b8] == 0x67ce and calls[0x18722] == calls[0x18244] == 0x309f2
    assert edges[0x186f2] == {0x186f4, 0x186ec}
    assert rev[0x1878c] == {0x18782, 0x1878a}
    changed = writers(code, graph, interrupts, {HISTORY})
    for a, b in ((0x186b2, 0x18778), (0x18244, 0x182cc)):
        span = region(graph, a, b) | {a}
        assert not changed & (span | text.transitive(graph, span))
    # Page pointer 1723, payload 172d. Y+66 stores payload.
    page = [(HISTORY, 0x1723, 56)]
    payload = [(HISTORY, 0x172d, 26)]
    out.add(0x18884, page, (35,))
    for pc in (0x1890e, 0x18940, 0x18a1c, 0x18a4a, 0x18a78, 0x18ab8,
               0x18afc, 0x18b6a, 0x18caa, 0x18cd8, 0x187e4, 0x18d0a):
        stable(code, graph, 0x18796, pc, 66, 2)
        if pc not in (0x187e4, 0x18d0a):
            out.add(pc, payload)
    thermal.incoming(graph, 0x6950, {0x187e4, 0x18d0a})
    out.add(0x6956, payload)
    thermal.incoming(graph, 0x34f4c, {0x182c4, 0x182da})
    assert rev[0x182d8] == {0x182fa, 0x182d6}
    region(graph, 0x1824e, 0x182da)
    out.add(0x34f4e, payload+[(HISTORY, 0x17a7, 26)], count=3)

    # Constructor stores history at media+0. Service and finish load
    # the same Y. Three compare loops and two producer loops.
    st.prior.media(code)
    assert not writers(code, graph, interrupts, {0x16ed, 0x16ee})
    for pc, top, count in ((0x190c0, 0x190b6, 52), (0x19154, 0x19128, 8),
                           (0x18f28, 0x18f26, 52), (0x18f7a, 0x18f78, 56),
                           (0x18fb0, 0x18fb0, 8)):
        assert len(rev[top]) == 2
        out.add(pc, page, repeat=count)
    # The setup pointer lives in BSS. Service publishes history+25
    # before the first active state. A retry from state 3 retains it.
    assert writers(code, graph, interrupts, {0x16fe, 0x16ff}) == {0x190f8, 0x190fc}
    assert writers(code, graph, interrupts, {0x1700}) == {0x169d2, 0x18e9a, 0x191e4, 0x192ea}
    thermal.incoming(graph, 0x16952, {0x191f8}, {0x192ba})
    assert rev[0x191e8] == {0x1903a, 0x191e4}
    region(graph, 0x190fc, 0x191e4)
    for pc, addr in ((0x16976, 0x1721), (0x16982, 0x1722)):
        out.add(pc, [(HISTORY, addr, 1)])


def pressure(code, graph, interrupts, out):
    _, edges, rev, _ = graph
    thermal.incoming(graph, 0x19498, {0x1af90, 0x1b1d0, 0x1b308})
    thermal.incoming(graph, 0x19d5e, {0x1b1e8, 0x1b320})
    thermal.incoming(graph, 0x195e2, {0x1af56, 0x1b0b2, 0x1b272})
    # Two local Lines, plus a separate 16-byte Candidate.
    for pc, pos, size in ((0x1af90, 29, 12), (0x1b1d0, 17, 12), (0x1b308, 29, 12),
                          (0x1b1e8, 1, 16), (0x1b320, 1, 16)):
        assert caller_window(code, graph, pc, pos, size) == (pos, 58, size)
    lines = [(-0x1ae5c, pos, 12) for pos in (17, 29)]
    for pc, pos, load in ((0x1950a, 4, 0x19504), (0x19522, 8, 0x1951c), (0x1956c, 0, 0x19568)):
        stable(code, graph, 0x194d2, load, 13, 2)
        out.four(pc, lines, (pos,))
    candidate = [(-0x1ae5c, 1, 16)]
    for pc in (0x19dbc, 0x19dfa, 0x19e86):
        stable(code, graph, 0x19d8c, pc, 5, 2)
    out.four(0x19dc0, candidate)
    out.four(0x19e8a, candidate)
    out.add(0x19e02, candidate, repeat=16)
    # Optional float* is 0x9ee or null, which skips the store.
    stable(code, graph, 0x19624, 0x197fc, 9, 2)
    for pc in (0x1b09e, 0x1b0a0, 0x1b264, 0x1b266):
        mem.direct.zero(code, graph, pc)
    assert rev[0x19804] == {0x19802}
    out.four(0x1980c, [(SCAN, 0x9ee, 4)])

    # Trace count starts at zero and cannot advance above 24. The
    # previous position is read before the capacity check, only for n>0.
    resets = {0x1b9c6, 0x1d01c, 0x1eb0c, 0x1eb56}
    assert writers(code, graph, interrupts, {0xa09}) == resets | {0x19a0e}
    for pc in resets:
        mem.direct.zero(code, graph, pc)
    assert rev[0x19a0c] == {0x19986, 0x19a06}
    assert edges[0x19a06] == {0x19a08, 0x19a0c}
    for n in range(25):
        if n:
            assert 0x94c+4*n+34 == 0x972+4*(n-1)
        if n != 24:
            assert n+1 <= 24
    out.add(0x19998, [(SCAN, 0x972, 96)], range(0, 96, 4), 2)
    out.four(0x19a1e, [(SCAN, SCAN, 34+96)], range(0, 96, 4))

    # Fixed drift sweeps start at 950 and stop at 990 by increments
    # of eight. They do not need a bound on the separate ring head.
    assert rev[0x19af8] == {0x19af6, 0x19b64}
    assert rev[0x19bda] == {0x19bd8, 0x19c5a}
    stable(code, graph, 0x19ada, 0x19c50, 13, 2, (0x19b5c, 0x19b5e))
    assert mem.axis.origins(code, graph, 0x19bda, 16) == {0x19ad0, 0x19c4c}
    for pc, pos in ((0x19afe, 34), (0x19b12, 36), (0x19b2c, 38), (0x19b44, 40),
                    (0x19bdc, 0), (0x19c18, 36)):
        out.add(pc, [(SCAN, SCAN, 98)], range(pos, pos+64, 8), 2)

    # The two wrappers pass r25:r24 unchanged to measure. Its result
    # reference remains in r15:r14 throughout the callee.
    thermal.incoming(graph, 0x19ece, {0x1b626, 0x1b66a})
    for reg in (14, 15):
        assert mem.axis.origins(code, graph, 0x1a068, reg) == {0x19efa}
    slots = set()
    for root, sites in ((0x1b608, {0x1d488, 0x254ee, 0x1ccfc, 0x1b8fc, 0x1c25c}),
                        (0x1b63e, {0x1cf04, 0x1cd24})):
        thermal.incoming(graph, root, sites)
        for pc in sites:
            owner, pos, budget = {0x254ee: (0x24802, 1, 115), 0x1b8fc: (0x1b8a8, 1, 2),
                                  0x1c25c: (0x1c184, 1, 2), 0x1cf04: (0x1caa0, 25, 40)
                                  }.get(pc, (0x1caa0, 27, 40))
            straight(code, rev, pc-4, {1: "ce010196", 25: "ce014996", 27: "ce014b96"}[pos])
            assert rev[pc] == ({pc-2, 0x1d000, 0x1d168} if pc == 0x1cf04 else {pc-2})
            assert caller_window(code, graph, pc, pos, 2) == (pos, budget, 2)
            slots.add((-owner, pos, 2))
    # Two jumps share the CALL at 1cf04 with different local outputs.
    for branch, pos, raw in ((0x1d000, 27, "ce014b96"), (0x1d168, 23, "ce014796")):
        straight(code, rev, branch-4, raw)
        assert rev[branch] == {branch-2} and edges[branch] == {0x1cf04}
        assert caller_window(code, graph, branch, pos, 2) == (pos, 40, 2)
        slots.add((-0x1caa0, pos, 2))
    out.add(0x1a06a, slots, count=2)


def commands(code, graph, out):
    _, edges, rev, _ = graph
    obj = previous.obj
    thermal.incoming(graph, 0xaf78, {0x34a96})
    assert caller_window(code, graph, 0xb6cc, 1, 16) == (1, 83, 16)
    # Three optional pointers on the stack. Only non-null entries
    # reach the four-byte load, all from the selected GCode.
    assert rev[0xb6c4] == {0xb6c2, 0xb774}
    assert rev[0xb70a] == {0xb708, 0xb7ba}
    stable(code, graph, 0xb6ba, 0xb6c4, 80, 2, (0xb6d2, 0xb6d4))
    for reg in (16, 17):
        assert mem.axis.origins(code, graph, 0xb66e, reg) == {0xafae}
    assert mem.axis.origins(code, graph, 0xb754, 10) == {0xb6bc, 0xb76c}
    assert mem.axis.origins(code, graph, 0xb754, 11) == {0xb6bc, 0xb76e}
    out.add(0xb6cc, [(-0xaf78, 1, 6)], (0, 2, 4), 2)
    out.four(0xb70a, [(0x1690, b, 45) for b in (0x1690, 0x16bd)], (10, 14, 18))
    out.four(0xb754, obj(0x31b, 16)+obj(0x32b, 16), (0, 4, 8))
    # Four report items. The fourth takes a separate direct Y path.
    assert rev[0xbabc] == {0xbaba, 0xbb04}
    for reg, step in ((10, 0xbafc), (11, 0xbafe)):
        assert mem.axis.origins(code, graph, 0xbccc, reg) == {0xba30, step}
    out.four(0xbccc, [(-0xaf78, 1, 16)], (0, 4, 8))
    # The panel copy has an independent limit even if the source text
    # has no early NUL. The terminator can occupy byte twenty.
    assert rev[0xc87e] == {0xc87c, 0xc890}
    region(graph, 0xc874, 0xc892)
    line = [(0xbce, 0xc3b, 21)]
    out.add(0xc88e, line, repeat=20)
    out.add(0xc89a, line, range(21))

    # All five EEPROM tool setting branches save a four-byte field
    # pointer to Y+69..70 before joining the common decoder.
    assert rev[0x1c42e] == {0x1c3f4, 0x1c418, 0x1c42c, 0x1c4cc, 0x1c4e2}
    assert caller_window(code, graph, 0x1c6e6, 69, 2) == (69, 70, 2)
    stable(code, graph, 0x1c42e, 0x1c6e6, 69, 2)
    out.four(0x1c6ee, [(0x2a1, 0x2aa, 20)], range(0, 20, 4))
    assert caller_window(code, graph, 0x124ae, 46, 18) == (46, 110, 18)
    assert rev[0x124ae] == {0x124ac, 0x124b2}
    out.add(0x124ae, [(-0x1211a, 46, 18)], repeat=18)

    thermal.incoming(graph, 0x246a4, {0x14cd0, 0x15d48, 0x15484})
    thermal.incoming(graph, 0xed98, {0xc122, 0xc150})
    for pc, value in ((0x14cd0, 1), (0x15d48, 0), (0x15484, 0), (0xc122, 4), (0xc150, 3)):
        assert rev[pc] == {pc-2} and word(code, pc-2) == 0xe080+value
    for pc in (0x246ae, 0x246b4):
        out.add(pc, obj(0x7fa, 5), (0, 1))
    out.add(0xedae, obj(0x7fa, 5), (3, 4))
    thermal.incoming(graph, 0x34fba, {0x35214, 0x1479e})
    # UI setting excludes index 4. EEPROM fields 8a3..8a7 map
    # to 0..4 under eight-bit addition of 0x5d.
    region(graph, 0x1472a, 0x1479e)
    assert mem.axis.origins(code, graph, 0x1479c, 6) == {0x14720}
    assert rev[0x35204] == {0x35202, 0x35222}
    assert mem.axis.origins(code, graph, 0x35212, 16) == {0x35200, 0x35218}
    out.add(0x34fc2, obj(0x7f5, 5), range(5))


def channels(code, graph, out):
    _, _, rev, _ = graph
    # The thermal pass proves both pointers and channel numbers.
    for reg, origin in ((14, 0x1a224), (15, 0x1a226)):
        assert mem.axis.origins(code, graph, 0x1a3b2, reg) == {origin}
    region(graph, 0x1a1cc, 0x1a224)
    out.add(0x1a3c2, previous.obj(0x890, 10), (0, 5))
    # One conditional second iteration. The second pass has index
    # one and the comparison at 32ea4 then exits to 32db8.
    assert rev[0x32e08] == {0x32eac}
    assert rev[0x32e0c] == {0x32db6, 0x32e0a}
    for reg, origins in ((2, {0x32da4, 0x32e12}), (3, {0x32da8, 0x32e12}),
                         (16, {0x32dac, 0x32e08}), (17, {0x32daa, 0x32e0a})):
        assert mem.axis.origins(code, graph, 0x32e0c, reg) == origins
    out.add(0x32e0e, previous.obj(0x4a4, 4), (0, 2), 2)
    out.four(0x32e1a, [(0x2a1, 0x2be, 65), (0x358, 0x358, 65)])
    out.add(0x32e30, previous.obj(0x7ec, 4), (0, 1))
    thermal.incoming(graph, 0x370d8, {0x27ebc, 0x27ecc})
    straight(code, rev, 0x27eba, "82e00f946cb8")
    straight(code, rev, 0x27eca, "81e00f946cb8")
    out.four(0x37102, previous.obj(0x489, 16), (4, 8))
    out.four(0x3710e, previous.obj(0x30b, 16), (4, 8))


def verify(code, graph, objects, interrupts, remaining, uses):
    for body in BODIES:
        text.block(code, graph, *body)
    out = previous.Targets(code, objects)
    events(code, graph, interrupts, out)
    pressure(code, graph, interrupts, out)
    commands(code, graph, out)
    channels(code, graph, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (33, 83)
    return out.rows


def controls(code, graph, objects, interrupts, remaining, uses):
    def reject(c=code, obj=objects, cfg=graph):
        try:
            verify(c, cfg, obj, interrupts, remaining, uses)
        except AssertionError:
            return
        raise AssertionError("mutation accepted")

    # Record count, page state and extent, trace capacity and candidate,
    # alternate output frame, acceleration and panel bounds, EEPROM,
    # current table, axis and channel.
    changes = ((0x8990, 0x3032), (0x67da, 0x308d), (0x190c6, 0x3319),
               (0x19a04, 0x3199), (0x19e02, 0x900c), (0x1d166, 0x9648),
               (0xb770, 0x30f4), (0xc888, 0x3195), (0x1c4d2, 0x9628),
               (0x124a0, 0xe143), (0x3521c, 0x3a09), (0x27eca, 0xe084),
               (0x32ea4, 0x3002))
    for p, op in changes:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for end in (0x1723+55, 0x972+95, 0x2aa+19, 0x7f5+4):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    tables, edges, rev, calls = graph
    for target, bypass in ((0x18778, 0x18720), (0x1cf04, 0x1cf00),
                           (0x19d5e, 0x1af90), (0x32e0c, 0x32e08)):
        changed = rev.copy()
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    return len(changes)+8


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = mem.axis.allocation(path)
        graph, _ = st.local.check(code)
        remaining = mem.previous(code, graph, objects)
        commands, _, interrupts = mem.verify(code, graph, objects, remaining)
        remaining -= commands.keys()
        remaining -= previous.outputs.verify(code, graph, objects, remaining).keys()
        remaining -= thermal.verify(code, graph, objects, thermal.initial(path), interrupts, remaining).keys()
        assert mem.counts(code, remaining) == (106, 857)
        uses, _ = st.collect(code, graph)
        remaining -= previous.verify(code, graph, objects, interrupts, remaining, uses).keys()
        assert mem.counts(code, remaining) == (88, 599)
        remaining -= rest.verify(code, graph, objects, interrupts, remaining, uses).keys()
        assert mem.counts(code, remaining) == (63, 330)
        rows = verify(code, graph, objects, interrupts, remaining, uses)
        tests = controls(code, graph, objects, interrupts, remaining, uses)
        left = remaining-rows.keys()
        assert mem.counts(code, left) == (30, 247)
        results.append((rows, left))
        print("X44_FINALXZ", path.name, mem.counts(code, rows), "controls", tests,
              "remaining", mem.counts(code, left), flush=True)
    assert results[0] == results[1]
    print("X44_FINALXZ_BOTH writes=33 reads=83 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
