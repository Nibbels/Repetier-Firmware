"""X44 #2997 and #1433, motion and report X/Z byte destinations.

Use both original ZIPs, Arduino then Native. Recompute the earlier
assignments. Retain the ABI, object, alias and interrupt assumptions.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_auto_memory as mem
import solo_auto_writes as outputs
import solo_auto_thermal as thermal
from solo_qual_posttext import block
from solo_qual_xzspill import caller_window, irq, region, sources, stable, st, straight, word


BODIES = (
    (0x17092, 0x17606, "a668e7c3a46749adbe41b65ed9e372ad2ce944b3afb3ed041e2a174147fed1c5"),
    (0x26c88, 0x27156, "b322ea81a98f32b46ed7ce7761e92ad0a9b824d1b8e8e66be5eb9b2dfdc01a85"),
    (0x20144, 0x202da, "dbe543aaabc32797f6d064614cf7ba4025aca9443f9f1f46521895d53aa7539e"),
    (0x20e7c, 0x21fcc, "612cff4cbce82fb707f4f22385d3cb8ca8d5cc349c529e06c958564251369a92"),
    (0x22586, 0x2361e, "acf1ea6ea7939e29d65697b0e910e19c1de7df2432d68a229fe0a3196d921c38"),
    (0x36534, 0x36b26, "ecd1a38b8484dc10ee33bbb5e8c6a17a0582a143656ca6d2260c81f7a669a73f"),
    (0x1efbc, 0x1efd8, "edb2f04b951491c9c7ff436dadbaffbc86376b6ae3a9000a16af4a821bc90436"),
    (0x3c210, 0x3c228, "baca57acfc739885d13c1995cba1899b4024e31f0c90b32edb49e11b8c597608"),
)
QUEUE = [(0xc63, 0xc63+65*i, 65) for i in range(40)]
LINES = QUEUE+[(0x816, 0x816, 65)]
INPUT = [(-root, 1, 48) for root in (0x13b0e, 0x317c8, 0x341e8)]
DISTANCES = [(-0x36534, 1, 16), (-0x22586, 37, 16)]


class Targets:
    def __init__(self, code, objects):
        self.code = code
        self.objects = objects
        self.rows = {}

    def add(self, pc, slots, offsets=(0,), count=1, repeat=1):
        # A negative owner identifies an active caller's frame. All
        # local windows below must be checked against caller_window.
        offsets = set(offsets)
        assert count == 1 or repeat == 1
        for p in range(pc, pc+2*count, 2):
            x = word(self.code, p)
            mode = x & 0xfc0f
            if x & 0xd008 == 0x8000:
                q = st.displacement(x)
            else:
                assert mode in (0x9001, 0x900c, 0x900d, 0x900e), hex(p)
                q = -int(mode == 0x900e)
            assert repeat == 1 or mode in (0x9001, 0x900d)
            targets = set()
            for owner, base, size in slots:
                for n in offsets:
                    assert 0 <= n+q and n+q+repeat <= size, (hex(p), n, q, size)
                    for j in range(repeat):
                        a = base+n+q+j
                        if owner > 0:
                            assert self.objects[owner][0] == owner and self.objects.get(a) == self.objects[owner]
                        targets.add((owner, a))
            assert targets and p not in self.rows
            self.rows[p] = targets
            if mode in (0x9001, 0x900d):
                offsets = {n+1 for n in offsets}
            if mode == 0x900e:
                offsets = {n-1 for n in offsets}

    def four(self, pc, slots, offsets=(0,)):
        self.add(pc, slots, offsets, 4)


def obj(base, size):
    return [(base, base, size)]


def lookahead(code, graph, out):
    _, edges, rev, calls = graph
    # The earlier queue pass proves decrement with wrap and the initial
    # write index. Y+1 is the local copy. Only a nonzero previous pointer
    # in r3:r2 reaches the body at 0x17166. Y+5 stores the current line.
    assert calls[0x17108] == 0x20db2
    assert caller_window(code, graph, 0x17108, 1, 6) == (1, 32, 6)
    assert mem.axis.origins(code, graph, 0x17282, 15) == {0x170c6}
    assert rev[0x17166] == {0x17164} and edges[0x17164] == {0x17166, 0x171a2}
    for pc in (0x171fa, 0x171fc, 0x17160, 0x17162):
        mem.direct.zero(code, graph, pc)
    assert mem.axis.origins(code, graph, 0x175ec, 2) == {0x1713a, 0x171fc}
    assert mem.axis.origins(code, graph, 0x175ec, 3) == {0x1713a, 0x171fa}
    for pc in (0x17308, 0x17352, 0x17406, 0x174a4, 0x17550):
        stable(code, graph, 0x17290, pc, 5, 2)
    for n in range(40):
        assert (n-1 if n else 39) == (n+39) % 40
        assert QUEUE[n][1] == (n*65-0xf39d) & 0xffff
    for pc, offset, count in (
            (0x1716a, 3, 1), (0x17198, 0, 1), (0x17248, 20, 1), (0x1724e, 0, 1),
            (0x17256, 22, 1), (0x1725c, 0, 1), (0x172aa, 40, 4), (0x1730c, 0, 4),
            (0x17328, 24, 4), (0x17356, 0, 4), (0x17376, 28, 4), (0x1740c, 32, 4),
            (0x1742c, 0, 4), (0x174aa, 36, 4), (0x174ca, 0, 4), (0x17508, 48, 4),
            (0x17514, 52, 2), (0x17556, 48, 4), (0x17566, 40, 4), (0x17594, 0, 6),
            (0x175f0, 57, 2), (0x175f6, 0, 1), (0x175fa, 0, 1)):
        region(graph, 0x17166, pc)
        out.add(pc, QUEUE, [offset], count)
    assert {a-0xc63 for _, a in out.rows[0x175f2]} == {65*i+56 for i in range(40)}


def queue_inputs(code, graph, out):
    _, edges, rev, calls = graph
    # Four iterations, with axis 3 bypassing prepareDestinationSteps.
    # r5:r4 advances by four, Y+84 advances over three Cartesian values.
    assert rev[0x227bc] == {0x227ba, 0x229a4} and rev[0x22d20] == {0x227c0}
    assert edges[0x227be] == {0x227c0, 0x227c2} and calls[0x22d32] == 0x26c88
    for pc in (0x22792, 0x22986, 0x229a0):
        mem.direct.zero(code, graph, pc)
    for reg, init, step in ((4, 0x22792, 0x22986), (6, 0x227a2, 0x22980)):
        assert sources(code, graph, 0x22d3c, reg) == {(init, reg, False), (step, reg, False)}
    stable(code, graph, 0x2279e, 0x22d46, 84, 2, (0x22996, 0x22998))
    stable(code, graph, 0x2278a, 0x228a2, 92, 2, (0x228b4, 0x228b6))
    # Every completed iteration advances the scale pointer once.
    region(graph, 0x228b8, 0x2297c)
    assert caller_window(code, graph, 0x2278c, 53, 16) == (53, 111, 16)
    out.four(0x228aa, obj(0x27e, 16), range(0, 16, 4))
    out.four(0x22d3e, [(-0x22586, 53, 16)], range(0, 12, 4))
    out.four(0x22d4e, obj(0x6c0, 12), range(0, 12, 4))
    # The full target copy needs one additional byte beyond the earlier
    # field references. Check the 48-byte allocation in every caller.
    thermal.incoming(graph, 0x22586, {0x13bf8, 0x3187a, 0x34616})
    for pc, size in ((0x13bf8, 52), (0x3187a, 48), (0x34616, 56)):
        straight(code, rev, pc-4, "ce0101960f94c312")
        assert caller_window(code, graph, pc, 1, 48) == (1, size, 48)
    stable(code, graph, 0x2262c, 0x229f0, 77, 2)
    assert rev[0x229fc] == {0x229fa, 0x22a02}
    out.add(0x229fc, INPUT, repeat=48)


def destination(code, graph, out):
    _, edges, rev, _ = graph
    # Reject index >= 3, zero extend then shift twice into r3:r2.
    thermal.incoming(graph, 0x26c88, {0x22d32})
    assert rev[0x26cc6] == {0x26cc0} and edges[0x26cc0] == {0x26cc2, 0x26cc6}
    xyz = range(0, 12, 4)
    for pc in (0x26cd8, 0x26cf8, 0x26d4e, 0x26eda, 0x26f9e, 0x26fb8, 0x26fce, 0x2703c, 0x270a0):
        assert sources(code, graph, pc, 2) == {(0x26cd6, 2, False)}
        region(graph, 0x26cc6, pc)
    stable(code, graph, 0x26d56, 0x26de8, 5, 2)
    for pc in (0x26cde, 0x26dec):
        out.four(pc, obj(0x27e, 16), xyz)
    for pc in (0x26cfe, 0x27042, 0x270a6, 0x2713a):
        out.four(pc, obj(0x489, 16), xyz)
    out.four(0x26faa, obj(0x6ce, 48), xyz)
    out.four(0x26fd4, obj(0x6c0, 12), xyz)
    # Both incoming paths skip axis 2 before the nonzero displacement
    # of seven bytes. This matters for the 16-byte Y+21 scratch area.
    assert rev[0x26ed6] == {0x26ed4, 0x26eac} and rev[0x26fb8] == {0x26fb6}
    region(graph, 0x26ea6, 0x26eac)
    region(graph, 0x26eb6, 0x26ed4)
    stable(code, graph, 0x26d3e, 0x26ed6, 13, 1)
    stable(code, graph, 0x26d3e, 0x26fb2, 13, 1)
    stable(code, graph, 0x26d38, 0x26ed6, 18, 2)
    assert caller_window(code, graph, 0x22d32, 21, 16) == (21, 111, 16)
    out.four(0x26ee4, [(-0x22586, 21, 16)], (0, 4))
    out.four(0x26fbe, obj(0x7ca, 16), (0, 4))


def geometry(code, graph, out):
    _, _, rev, _ = graph
    thermal.incoming(graph, 0x20144, {0x22df6, 0x36776})
    thermal.incoming(graph, 0x20e7c, {0x22e3a, 0x367c8})
    for pc in (0x22df6, 0x22e3a):
        assert caller_window(code, graph, pc, 37, 16) == (37, 111, 16)
        assert sources(code, graph, pc, 24) == {(0x22de4, 18, False)}
        assert sources(code, graph, pc, 22) == {(pc-4, 22, False)}
    assert caller_window(code, graph, 0x36662, 1, 16) == (1, 33, 16)
    stable(code, graph, 0x36654, 0x36662, 17, 2)
    for pc in (0x3676e, 0x367c0):
        # Direct move splits the pointer Y+1 between Y+29 and r17.
        stable(code, graph, 0x36664, pc, 29, 1)
        assert mem.axis.origins(code, graph, pc, 17) == {0x36666}
    assert rev[0x201c6] == {0x201aa, 0x201c4}
    assert rev[0x201a8] == {0x201a6, 0x202ce, 0x202d2}
    mem.direct.zero(code, graph, 0x201c4)
    # Four possible primary axes. The field begins four bytes into the line.
    out.four(0x201d8, LINES, range(4, 20, 4))
    for pc in (0x201ec, 0x2020a, 0x20212, 0x20248):
        out.four(pc, DISTANCES)
    for pc in (0x212b8, 0x212e4, 0x21318, 0x21348):
        stable(code, graph, 0x20eb4, pc-4, 9, 2)
        out.four(pc, DISTANCES)
    # Y+39 and Y+33 are advanced by four on each of four iterations.
    assert rev[0x21148] == {0x21146, 0x211b2}
    for r, init, step in ((16, 0x2112c, 0x211a0), (17, 0x2112a, 0x211a2)):
        assert mem.axis.origins(code, graph, 0x211a0, r) == {init, step}
    mem.direct.zero(code, graph, 0x211b0)
    stable(code, graph, 0x2112c, 0x21148, 33, 2, (0x211aa, 0x211ac))
    stable(code, graph, 0x2112c, 0x21148, 39, 2, (0x21154, 0x21156))
    out.four(0x2114c, DISTANCES, range(0, 16, 4))
    out.four(0x219de, obj(0x30b, 16), range(0, 16, 4))


def checked(code, graph, out, uses):
    _, edges, rev, _ = graph
    for p in (0x21456, 0x21458, 0x21d50, 0x21d52, 0x21da0, 0x22e06, 0x22e0c, 0x22e0e,
              0x367aa, 0x367ac, 0x367ae, 0x367b0):
        mem.direct.zero(code, graph, p)
    # Four optional bytes in the queue caller. The direct caller passes
    # zero for both optional pointers and cannot reach either dereference.
    assert caller_window(code, graph, 0x22e3a, 17, 4) == (17, 111, 4)
    stable(code, graph, 0x20ec6, 0x21452, 41, 2)
    assert rev[0x2145e] == {0x2145a} and rev[0x214ec] == {0x214e8}
    out.four(0x21460, [(-0x22586, 17, 4)])
    out.four(0x214fe, LINES, (4, 8))
    # A zero extra parameter bypasses the stricter primary-axis < 2
    # test at 0x214e6. Use the four-axis geometry assignment instead.
    # All intervening X/Z writes in this function address other fields.
    for a, b in ((0x22df6, 0x22e3a), (0x36776, 0x367c8)):
        region(graph, a, b)
    touched = set()
    for pc in region(graph, 0x20e7c, 0x2154c):
        if pc in uses and word(code, pc) & 512:
            for root, (origin, shift), q in uses[pc]:
                assert root == 0x20e7c and origin == -13
                touched.add(shift+q)
    assert touched == {0, *range(20, 40), 52, 53}
    assert rev[0x21536] == {0x21534, 0x21bbc}
    accel = obj(0x503, 16)+obj(0x513, 16)
    out.four(0x2154c, accel, range(0, 16, 4))
    # Four iterations start at one, advance by one and exit at five.
    assert rev[0x21578] == {0x21576, 0x21726}
    stable(code, graph, 0x21564, 0x21578, 58, 2, (0x21584, 0x21586))
    stable(code, graph, 0x21564, 0x21578, 9, 2, (0x2171e, 0x21720))
    stable(code, graph, 0x21564, 0x21578, 52, 2)
    out.four(0x2157c, LINES, range(4, 20, 4))
    out.four(0x215b2, accel, range(0, 16, 4))
    assert rev[0x215ce] == {0x215ca}
    out.four(0x215ec, obj(0x489, 16), (0, 4))

    # Y+46 stores MoveTarget or null. The taken branch after OR and
    # CPI r17,2 limit both r17 and its complementary axis in r9 to 0/1.
    stable(code, graph, 0x2262c, 0x22e10, 77, 2)
    stable(code, graph, 0x20eca, 0x21f04, 46, 2)
    assert rev[0x21d66] == {0x21d62} and rev[0x21d9a] == {0x21d96}
    assert edges[0x21d50] == {0x21d52, 0x21d54}
    assert mem.axis.origins(code, graph, 0x21d94, 9) == {0x21d52, 0x21d4e}
    assert mem.axis.origins(code, graph, 0x21d94, 17) == {0x21d4a}
    region(graph, 0x21d66, 0x21f04)
    region(graph, 0x21d9a, 0x21f04)
    for pc in (0x21dd0, 0x21e82):
        out.four(pc, INPUT, (0, 4))
    for pc in (0x21e02, 0x21ebc):
        out.four(pc, INPUT, (16, 20))
    out.four(0x21e20, INPUT)
    out.four(0x21e46, INPUT, (24,))
    for pc in (0x21dde, 0x21e9c):
        out.four(pc, obj(0x6ce, 48), (0, 4))
    for pc in (0x21e0c, 0x21eb2):
        out.four(pc, obj(0x6ce, 48), (16, 20))
    out.four(0x21f04, obj(0x489, 16), (0, 4))


def reports(code, graph, interrupts, out):
    _, edges, rev, _ = graph
    # The thermal pass pinned MANAGE. Initially cursor and active flag
    # are zero (BSS). New reports reset the cursor before setting active.
    # An increment to 61 clears active before any further dispatch.
    block(code, graph, *thermal.BODIES[0])
    thermal.incoming(graph, 0x1efbc, {0x2c450})
    stores = {p for p in set(edges) | interrupts if word(code, p) & 0xfe0f == 0x9200
              and word(code, p+2) in (0x8f2, 0x8f6)}
    assert stores == {0x2c32e, 0x2c334, 0x1efc2, 0x1efd2} and not stores & interrupts
    assert rev[0x2c33c] == {0x2c338, 0x2c2c2} and rev[0x2c406] == {0x2c350}
    assert rev[0x2c456] == {0x2c43e} and rev[0x2c450] == {0x2c438, 0x2c44c, 0x2c48c}
    for pc in (0x2c32e, 0x1efd2):
        mem.direct.zero(code, graph, pc)
    region(graph, 0x2c34a, 0x2c450)
    region(graph, 0x2c456, 0x2c482)
    # The first 25 cursor values bypass mask division. Replay the
    # linked unsigned divide-by-12 for all remaining values. CP sets
    # carry for a borrow. A successful SUB clears it before ADC.
    masks = set()
    for cursor in range(25, 61):
        lo, hi, carry = cursor-25, 0, 0
        for turn in range(9):
            if turn:
                hi = (hi << 1) | carry
                carry = int(hi < 12)
                if not carry:
                    hi -= 12
            lo, carry = ((lo << 1) | carry) & 255, lo >> 7
        quotient = lo ^ 255
        assert (quotient, hi) == divmod(cursor-25, 12)
        masks.add(2*quotient)
    assert masks == {0, 2, 4}
    out.add(0x2c482, [(0x8ec, 0x8ec, 6)], masks, 2)


def mesh(code, graph, out):
    _, edges, rev, _ = graph
    for body in (
            (0x1f616, 0x1f852, "e197498ddfb858068ac4df475b6c764e283a645396d3014a8151c6d9d4a45089"),
            (0x1f852, 0x1fcb6, "eda92567850d35f83aeb39f8a353ab676544a1ac62b335583c8454111960609d"),
            (0xa36e, 0xa4e2, "34cb15c3156ac3f737d62fa245225bf99d6f4677e15ba1503b460afc28278db0"),
            (0x1e3f8, 0x1e43c, "5e591cb0f127c67acbf7340f9cd39e6956c6dc72ecaf5754372e7eb6d72fd6ac"),
            (0x2e6b6, 0x2e6e4, "e86687a47374bdb857cd22d0d8f7242dec26b3a291278dfd0174a4e5e13351b9")):
        block(code, graph, *body)
    # A 16-bit counter clears 288 bytes of the 299-byte working mesh.
    assert rev[0x1e404] == {0x1e402, 0x1e40a}
    out.add(0x1e404, obj(0xaa3, 288), repeat=288)
    # setStatusP returns when bit 4 is set. Otherwise r18 starts at
    # zero. At most twenty characters, then a single NUL.
    assert rev[0x2e6c2] == {0x2e6be} and rev[0x2e6c8] == {0x2e6c6, 0x2e6d6}
    out.add(0x2e6d0, [(0xbce, 0xc3b, 20)], repeat=20)
    out.add(0x2e6e0, [(0xbce, 0xc3b, 21)], range(21))

    # Every Verified destination starts at Y+1. One caller subtracts
    # 19 from Y+20, another subtracts 28 from Y+29.
    thermal.incoming(graph, 0x1f616, {0xc5b4, 0x25602, 0x2ebd8, 0x2ed5c})
    thermal.incoming(graph, 0x1f852, {0x2e732, 0x2ebaa})
    thermal.incoming(graph, 0xa36e, {0x2e9ba, 0x1f84c})
    for pc, raw in ((0xc43a, "9e012f5f3f4f"), (0x255ba, "8e010c5e1f4f"),
                    (0x2eb88, "ce014d969c8f8b8f4c97"), (0x2ed0a, "ce010196"),
                    (0x2e70c, "8e010f5f1f4f"), (0x2e8de, "ae014f5f5f4f")):
        caller_window(code, graph, pc, 1, 15)
        straight(code, rev, pc, raw)
    straight(code, rev, 0x255e8, "03511109")
    mem.direct.zero(code, graph, 0x255ea)
    assert sources(code, graph, 0x255e8, 16) == {(0x255be, 16, False)}
    for pc, reg, last, source in (
            (0xc5b4, 20, 0xc43e, 18), (0x25602, 20, 0x255ea, 16),
            (0x2ebd8, 20, 0x2eb90, 24), (0x2ed5c, 20, 0x2ed0c, 24),
            (0x2e732, 20, 0x2e710, 16), (0x2ebaa, 20, 0x2eb90, 24),
            (0x2e9ba, 16, 0x2e8e2, 20)):
        assert sources(code, graph, pc, reg) == {(last, source, False)}
    stable(code, graph, 0x1f656, 0x1f83c, 71, 2)
    assert sources(code, graph, 0xa49e, 10) == {(0xa36e, 16, True)}
    stable(code, graph, 0x1f896, 0x1fa3e, 111, 2)
    stable(code, graph, 0x1f896, 0x1fa4e, 111, 2)
    commit = [(-p, 1, 15) for p in (0xaf78, 0x24802, 0x2eb10, 0x2ec30, 0x2e7f6)]
    load = [(-p, 1, 15) for p in (0x2e6e4, 0x2eb10)]
    assert rev[0xa4a0] == {0xa49e, 0xa4a6} and rev[0x1fa46] == {0x1fa44, 0x1fa4c}
    out.add(0xa4a2, commit, repeat=11)
    out.four(0xa4aa, commit)
    out.add(0x1fa48, load, repeat=11)
    out.four(0x1fa58, load, [11])

    # The load call also spills its two-byte device handle at Y+109.
    for pc, lo, raw in ((0x2e732, 16, "ce0140960e9429fc"), (0x2ebaa, 27, "ce014b960e9429fc")):
        straight(code, rev, pc-4, raw)
        caller_window(code, graph, pc, lo, 2)
    for pc in (0x1f8bc, 0x1fbe0):
        stable(code, graph, 0x1f8a0, pc, 109, 2)
        out.add(pc+8, [(-0x2e6e4, 16, 2), (-0x2eb10, 27, 2)], count=2)
    assert rev[0x1f91e] == {0x1f91c, 0x1f92a}
    caller_window(code, graph, 0x1f912, 65, 18)
    out.add(0x1f91e, [(-0x1f852, 65, 18)], repeat=18)

    # save reads the header through Z after the multiply. The linked
    # multiply uses r0:r1 and r22..r25, preserving both bytes of Z.
    headers = []
    for pc, init, root, lo, raw in (
            (0xc5b4, 0xc5a8, 0xaf78, 32, "be01605e7f4f"), (0x25602, 0x255f8, 0x24802, 17, "be016f5e7f4f"),
            (0x2ebd8, 0x2ebc2, 0x2eb10, 16, "be01605f7f4f"), (0x2ed5c, 0x2ed52, 0x2ec30, 16, "be01605f7f4f")):
        straight(code, rev, init, raw)
        assert sources(code, graph, pc, 22) == {(init+4, 22, False)}
        caller_window(code, graph, init, lo, 11)
        headers.append((-root, lo, 11))
    assert sources(code, graph, 0x1f6aa, 14) == {(0x1f616, 22, True)}
    straight(code, rev, 0x3bc44, "a29fb001b39fc001a39f700d811d1124911db29f700d811d1124911d0895")
    out.add(0x1f6e0, headers)

    # Both load and save clamp the remaining count to 64. Every loop
    # visits even offsets and increments its index twice, so even an
    # odd count of 63 touches at most byte 63.
    for p in (0x1f724, 0x1f730, 0x1f738, 0x1f7be, 0x1fbc0, 0x1fc06):
        mem.direct.zero(code, graph, p)
    assert rev[0x1f732] == {0x1f730, 0x1f77c} and rev[0x1f7c0] == {0x1f7be, 0x1f820}
    assert rev[0x1fc08] == {0x1fc06, 0x1fcb4}
    assert all(mem.axis.origins(code, graph, 0x1fc18, r) == {0x1fb14} for r in (2, 3))
    stable(code, graph, 0x1fbce, 0x1fc08, 113, 1)
    pairs = {i for n in range(65) for i in range(0, n, 2)}
    for pc, root in ((0x1f774, 0x1f616), (0x1f7d4, 0x1f616), (0x1fc1e, 0x1f852)):
        caller_window(code, graph, pc, 1, 64)
        out.add(pc, [(-root, 1, 64)], pairs, 2)


def active_extruder(code, graph, objects, remaining):
    # Reuse the guarded startup and the verified assignment to current.
    # Reload both pointer bytes. In retractAdmitted the addition of 29
    # already selects the first controller inside the extruder.
    early = thermal.startup.before(graph, True)
    rev = graph[2]
    for pc, raw in ((0x9cd6, "00919a0810919b08"), (0x27b9c, "c0919a08d0919b08"),
                    (0x372e8, "00919a0810919b08")):
        straight(code, rev, pc, raw)
        assert not {pc, pc+4} & early
    assert sources(code, graph, 0x37354, 16) == {(0x372ec, 16, False)}
    straight(code, rev, 0x37354, "1801fde12f0e311c")
    mem.direct.zero(code, graph, 0x3735a)
    seeds = {0x9cda: (16, (0x2a1, 0)), 0x27ba0: (28, (0x2a1, 0)), 0x3735a: (2, (0x2be, 0))}
    known, _ = st.analyze(code, graph, objects, seeds)
    rows = {pc: known[pc] for pc in known.keys() & remaining}
    assert rows.pop(0x9cf6) == {(0x2a1, 0x2be)}
    assert rows.pop(0x27be4) == {(0x2a1, 0x2f4)}
    assert len(rows) == 16 and all(0x665c <= p <= 0x6690 for p in rows)
    for targets in rows.values():
        ((owner, first), (other, second)) = sorted(targets)
        assert (owner, other) == (0x2a1, 0x358)
        assert 0 <= first-0x2be == second-0x358 < 65
    return {p: known[p] for p in (*rows, 0x9cf6, 0x27be4)}


def verify(code, graph, objects, interrupts, remaining, uses):
    for body in BODIES:
        block(code, graph, *body)
    out = Targets(code, objects)
    lookahead(code, graph, out)
    queue_inputs(code, graph, out)
    destination(code, graph, out)
    geometry(code, graph, out)
    checked(code, graph, out, uses)
    reports(code, graph, interrupts, out)
    mesh(code, graph, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (18, 240)
    extra = active_extruder(code, graph, objects, remaining-out.rows.keys())
    assert mem.counts(code, extra) == (0, 18)
    return out.rows | extra


def controls(code, graph, objects, interrupts, remaining, uses):
    def reject(c=code, obj=objects, cfg=graph):
        try:
            verify(c, cfg, obj, interrupts, remaining, uses)
        except AssertionError:
            return
        raise AssertionError("mutation accepted")

    # Queue count and guard, primary axis, reference, copy length,
    # optional input, axis advance, report limit, divisor, mesh and UID.
    changes = ((0x17168, 0x9614), (0x17160, 0x1420), (0x201a6, 0xe084),
               (0x22e34, 0x5d6a), (0x229ee, 0xe381), (0x367aa, 0x2c92),
               (0x26cbe, 0x3084), (0x22982, 0xe025), (0x1efc6, 0x338e),
               (0x2c45a, 0xe06b), (0x1e3fc, 0xe281), (0x2e6d4, 0x3125),
               (0x255e8, 0x5102), (0x2e8e2, 0x4f5e), (0x9cd6, 0x9110),
               (0x37356, 0xe1fe))
    for p, op in changes:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for end in (0x30b+15, 0x8ec+5, 0xc3b+20):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    tables, edges, rev, calls = graph
    for target, bypass in ((0x17166, 0x171fc), (0x26ed6, 0x26ea4), (0x1f852, 0x2e9ba)):
        changed = rev.copy()
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    return len(changes)+6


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
        remaining -= outputs.verify(code, graph, objects, remaining).keys()
        remaining -= thermal.verify(code, graph, objects, thermal.initial(path), interrupts, remaining).keys()
        assert mem.counts(code, remaining) == (106, 857)
        uses, _ = st.collect(code, graph)
        rows = verify(code, graph, objects, interrupts, remaining, uses)
        tests = controls(code, graph, objects, interrupts, remaining, uses)
        left = remaining-rows.keys()
        assert mem.counts(code, left) == (88, 599)
        results.append((rows, left))
        print("X44_MOTION", path.name, mem.counts(code, rows), "controls", tests,
              "remaining", mem.counts(code, left), flush=True)
    assert results[0] == results[1]
    print("X44_MOTION_BOTH writes=18 reads=258 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
