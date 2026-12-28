"""Linked X44 thermal X/Z destinations. Run with #2997 then #1433.

Check both unmodified archives and all preceding assignments with
assertions enabled. Retain the existing ABI, interrupt, stack and
no-external-alias assumptions. This is not a thermal safety proof.
"""
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_auto_writes as prior
import solo_auto_memory as mem
import solo_qual_startup as startup
from solo_qual_posttext import block
from solo_qual_xzspill import caller_window, frame, irq, region, sources, stable, st, straight, word


# Pin the bodies for the branch and register arguments below. A digest
# alone does not establish an address. Also check every incoming edge,
# the frame offsets, index bounds and every resulting byte destination.
BODIES = (
    (0x2b740, 0x2c7cc, "78d1f853d8f0a7edac489633ebfe34d40b27ae752cb2a63f4b0663d1da90a031"),
    (0x38e14, 0x3b27a, "3c1bc5dad6efa6cf81c1e3aec4a068c2f8ba4e5f6ab949c8c5bb95a041a1e6b6"),
    (0x1f166, 0x1f5e2, "c4b89758fbfe37586b9ebf0cdac52a5e9a558338b886a31c59ddb11b4fd0c65c"),
    (0xdc1e, 0xdc98, "2a2a970b5edf2f8656bfe973d3c2dda4dab839f29e6202ebe4b5212aa0c7ccfc"),
    (0xe3de, 0xe582, "346c4f3c0c07c3ee72e950ff4e3e921354ff7b4e5ea02e1c8e18e545ff4978f2"),
    (0xdcd0, 0xdd54, "8575f7ede636b4548667520eb266541cd28d5885a28620d8328e5e30da4121d6"),
    (0xdd54, 0xdd9e, "d2d4ad6038969d70dea033c71660216636eb8d60d2db0a19cf909d58634e4305"),
    (0xdcb0, 0xdcd0, "3e477ef9d68958ff5df5247395942240ab5d57e73f8f56cc2eb4f40fceec4485"),
    (0x2b452, 0x2b4ca, "548f9d1bd0a7ca00d8ae7326614aaeca6c2a7b855cfe41a94e6b18565a8bda7a"),
    (0x1efee, 0x1f0e4, "2dafb1dccc2a6d1554fe9afc03efea33d020d2146bafe7b55517d9d6aa702d63"),
    (0xedda, 0xef10, "f84e4ba63ba17dee8b9590f8b7300e30ab3956fc0d956d2b848245f068ce2fff"),
    (0x2aa4e, 0x2aa76, "c1fdafe8f4a9fae9359912900ec97ce824a53232be28f23720449c2cd1700588"),
)
MANAGE, TUNE, SAMPLE = 0x2b740, 0x38e14, 0x1f166
BUDGET = {MANAGE: 139, TUNE: 260, SAMPLE: 14, 0xaf78: 83}
SENSORS = [(MANAGE, 103), (TUNE, 150), (TUNE, 147)]
OBSERVATIONS = [(MANAGE, 66), (TUNE, 139), (TUNE, 131), (TUNE, 123)]


def initial(path):
    with ZipFile(path) as z:
        elf = z.read(irq.BOARD+"/build/Repetier.ino.elf")
    off, = unpack_from("<I", elf, 32)
    stride, n = unpack_from("<HH", elf, 46)
    assert stride == 40
    table = [unpack_from("<10I", elf, off+i*stride) for i in range(n)]
    data, = [s for s in table if s[3] == 0x800200]
    a, size = data[4:6]
    assert size == 0x2a8
    return elf[a:a+size]


class Targets:
    def __init__(self, code, objects):
        self.code = code
        self.objects = objects
        self.rows = {}

    def add(self, pc, slots, delta=0, repeat=1):
        # A slot is (owner, start, width). Negative owners refer to the
        # active frame of that function. Z displacement is decoded here.
        x = word(self.code, pc)
        if x & 0xd008 == 0x8000:
            assert repeat == 1
            delta += st.displacement(x)
        else:
            assert x & 0xfc0f in (0x9001, 0x900c, 0x900d)
            assert repeat == 1 or x & 15 in (1, 13)
        targets = set()
        for owner, start, width in slots:
            assert 0 <= delta and delta+repeat <= width, hex(pc)
            if owner < 0:
                assert 1 <= start and start+width-1 <= BUDGET[-owner]
            else:
                assert self.objects[owner][0] == owner
                assert all(self.objects.get(i) == self.objects[owner] for i in range(start, start+width))
            targets.update((owner, start+delta+i) for i in range(repeat))
        assert targets and pc not in self.rows
        self.rows[pc] = targets

    def group(self, slots, *sites):
        for pc in sites:
            self.add(pc, slots)

    def series(self, pc, slots, size, delta=0):
        for i in range(size):
            self.add(pc+2*i, slots, delta)
            if word(self.code, pc+2*i) & 0xfc0f in (0x9001, 0x900d):
                delta += 1


def local(pairs, width):
    return [(-root, lo, width) for root, lo in pairs]


def array(base, width, n=2):
    return [(base, base+i*width, width) for i in range(n)]


def incoming(graph, root, callers, tails=()):
    _, edges, rev, calls = graph
    assert rev[root] == set(callers) | set(tails), hex(root)
    assert all(calls[p] == root for p in callers)
    assert all(edges[p] == {root} for p in tails)


def offsets(code, graph, base, end):
    """Propagate the displacement of Y from the completed prologue."""
    _, edges, rev, calls = graph
    work, seen, writes = [(base, 0)], {}, {}
    while work:
        k, y = work.pop()
        assert base <= k < end
        if k in seen:
            assert seen[k] == y
            continue
        seen[k] = y
        x = word(code, k)
        if x == 0xbfcd:
            continue
        assert calls.get(k) not in frame.LOOSE_Y
        assert x & 0xfe0f not in (0x9209, 0x920a, 0x9009, 0x900a)
        if x & 0xd208 == 0x8208:
            writes[k] = y+st.displacement(x)
        if frame.written(x) & 6:
            if x & 0xfe30 == 0x9620:
                y += (-1 if x & 256 else 1)*((x & 15) | (x >> 2 & 48))
            elif x & 0xf0f0 == 0x50c0:
                assert rev[k+2] == {k} and word(code, k+2) & 0xf0f0 == 0x40d0
            else:
                assert x & 0xf0f0 == 0x40d0 and word(code, k-2) & 0xf0f0 == 0x50c0
                y -= frame.signed(frame.immediate(word(code, k-2))+256*frame.immediate(x), 16)
        work.extend((n, y) for n in edges[k])
    assert all(rev[p] <= seen.keys() for p in seen if p != base)
    return seen, writes


def frames(code, graph):
    # The pinned prologues subtract 0x8b (SBC high with r1) or 0x104.
    mem.direct.zero(code, graph, 0x2b76a)
    m, mw = offsets(code, graph, 0x2b776, 0x2c7cc)
    t, tw = offsets(code, graph, 0x38e4a, 0x3b27a)
    assert min(mw.values()) == 1 and max(mw.values()) == BUDGET[MANAGE]
    assert min(tw.values()) > 0 and max(tw.values()) == BUDGET[TUNE]
    assert not m.keys() & t.keys()
    y, writes = m | t, mw | tw
    # Each first byte is initialized to 0xff. The only other writers
    # allowed during these lifetimes are SAMPLE and HeaterSample::release.
    for root, lo, save, init in ((MANAGE, 103, 0x2b816, 0x2b812), (TUNE, 150, 0x391fa, 0x391f4),
                                (TUNE, 147, 0x396f4, 0x396ee)):
        area = mw if root == MANAGE else tw
        assert {k for k, v in area.items() if v == lo} == {save}
        assert frame.immediate(word(code, init)) == 255
        region(graph, init, save)
    return y, writes


def frame_args(code, graph, y):
    _, _, rev, _ = graph
    # Each pointer argument is MOVW from unshifted Y, SUBI and SBCI.
    # Record the saved sample object belonging to each call.
    initializers = {103: 0x2b816, 150: 0x391fa, 147: 0x396f4}
    def pointer(pc, reg, lo):
        source, = sources(code, graph, pc, reg)
        k, r, entry = source
        assert r == reg and not entry and y[k-4] == 0 and y[pc] == 0
        assert rev[k] == {k-2} and rev[k-2] == {k-4}
        assert word(code, k-4) == 0x010e | (reg//2 << 4)
        assert word(code, k-2) & 0xf0f0 == 0x5000 | ((reg-16) << 4)
        assert word(code, k) & 0xf0f0 == 0x4000 | ((reg-15) << 4)
        assert frame.immediate(word(code, k-2))+256*frame.immediate(word(code, k)) == 65536-lo
        if lo in initializers:
            region(graph, initializers[lo], pc)

    sample = (0x2b84e, 0x38f84, 0x3921a, 0x39714)
    incoming(graph, SAMPLE, sample)
    for pc, (_, lo) in zip(sample, OBSERVATIONS, strict=True):
        pointer(pc, 20, lo)
    for pc, (_, lo) in zip((0x2b84e, 0x3921a, 0x39714), SENSORS, strict=True):
        pointer(pc, 22, lo)
    straight(code, rev, 0x38f7e, "70e060e0c1010e94b3f8")
    release = {0x2b948: 103, 0x393f2: 150, 0x3979e: 150, 0x39784: 147,
               0x398d8: 147, 0x399a0: 147, 0x3b162: 147}
    incoming(graph, 0xdcb0, {*release, 0x1f4c0})
    for pc, lo in release.items():
        pointer(pc, 24, lo)
    assert sources(code, graph, 0x1f4c0, 24) == {(SAMPLE, 22, True)}
    duty = {0x2bf78: 103, 0x393e8: 150, 0x3ad80: 147}
    null = (0x2b04c, 0x2b28c, 0x2b876, 0x2b908, 0x2b9ac, 0x2b9ba, 0x3a026)
    incoming(graph, 0xe3de, {*duty, *null})
    for pc, lo in duty.items():
        pointer(pc, 20, lo)
    for pc in null:
        (k, r, entry), = sources(code, graph, pc, 20)
        assert not entry and r == 20
        straight(code, rev, k-2, "50e040e0")


def controllers(code, graph, data, interrupts, out):
    _, edges, rev, calls = graph
    assert data[0xbe] == 0 and data[0x158] == 1 and data[0x2a4:] == bytes.fromhex("be025803")
    # startup() proves the data copy and the guarded path before current
    # is assigned. absolute() and the earlier X/Z passes check its writers.
    early = startup.before(graph, True)
    watched = {0x2be, 0x358, 0x870, 0x79c}
    direct = {p for p in set(edges) | interrupts if word(code, p) & 0xfe0f == 0x9200
              and word(code, p+2) in watched}
    assert direct == {0x36276, 0x2c630, 0x2c63a} and not direct & interrupts
    st.temp.cursor(code, graph)
    assert (0x15b42, 12) in st.temp.selectors(code, graph)
    incoming(graph, TUNE, {0x15c10})
    assert sources(code, graph, 0x15c10, 24) == {(0x15b42, 12, False)}
    for pc in (0x2b84e, 0x2b862, 0x2c71a):
        assert sources(code, graph, pc, 24 if pc == 0x2b84e else 16) == {(0x2b7e2, 16, False)}
    for pc in (0x38f84, 0x3921a, 0x39714, 0x39422, 0x397a4, 0x39a18, 0x3ad84, 0x3b0d2):
        reg = 24 if pc in rev[SAMPLE] else 2
        assert sources(code, graph, pc, reg) == {(TUNE, 24, True)}
    for pc in (0x1f230, 0x1f3f0):
        assert sources(code, graph, pc, 16) == {(SAMPLE, 24, True)}

    # All fifteen paths to cachedReadingFresh, including the tail JMP.
    fixed = {0x8e34, 0xa0ce, 0xa106, 0xee26, 0xee66, 0x15322, 0x25b58}
    via_current = {0x8dde: 0x8dd0, 0x9ce8: 0x9cda, 0x25b3c: 0x25a4e}
    incoming(graph, 0x2b452, fixed | via_current.keys() | {0x27c32, 0x2df68, 0x2f61c, 0x37364}, {0x2aa72})
    incoming(graph, 0x2ddaa, {0xbf32, 0xc05c, 0x15304})
    for pc in fixed | {0xc05c, 0x15304}:
        assert sources(code, graph, pc, 24) == {(pc-2, 24, False)}
        assert rev[pc-2] == {pc-4} and code[pc-4:pc] in (bytes.fromhex("8eeb92e0"), bytes.fromhex("88e593e0"))
    for pc in (*via_current.values(), 0xbed4, 0x27ba0, 0x372ec, 0x2f5ea, 0x2c54c):
        assert not {pc-4, pc} & early
        straight(code, rev, pc-4, {0x27ba0: "c0919a08d0919b08", 0x2c54c: "e0919a08f0919b08"}.get(
            pc, "00919a0810919b08"))
    for pc, init in (via_current | {0xbf32: 0xbed4}).items():
        straight(code, rev, pc-4, "c8014d96")
        assert rev[pc] == {pc-2}
        extra = {(0xbede, 16, False)} if pc == 0xbf32 else set()
        assert sources(code, graph, pc-4, 16) == {(init, 16, False)} | extra
    straight(code, rev, 0xbedc, "01ea12e0")
    assert sources(code, graph, 0x2df68, 24) == {(0x2ddaa, 24, True)}
    assert sources(code, graph, 0x27bb2, 28) == {(0x27ba0, 28, False)}
    assert sources(code, graph, 0x37354, 16) == {(0x372ec, 16, False)}
    straight(code, rev, 0x27bb2, "8e01035e1f4f")
    straight(code, rev, 0x37354, "1801fde12f0e311c")
    mem.direct.zero(code, graph, 0x3735a)
    straight(code, rev, 0x2f5e6, "00919a0810919b08035e1f4f")
    straight(code, rev, 0x2f606, "0eeb12e0")
    straight(code, rev, 0x2f630, "08e513e0")
    for pc, ends in ((0x27c32, {(0x27bb6, 16)}), (0x37364, {(0x3735a, 2)}),
                     (0x2f61c, {(0x2f5f0, 16), (0x2f608, 16), (0x2f632, 16)})):
        assert sources(code, graph, pc, 24) == {(p, r, False) for p, r in ends}

    # liveTemperatureValid takes only an index below two. The last caller
    # has its own guard, the other three are in the pinned MANAGE body.
    incoming(graph, 0x2aa4e, {0x2c558, 0x2c5ac, 0x2c680, 0x2e488})
    straight(code, rev, 0x2e484, "823078f60f942755")
    assert edges[0x2e486] == {0x2e488, 0x2e426}
    for pc in (0x2c556, 0x2c67e):
        assert rev[pc] == {pc-2} and word(code, pc-4) == 0x3012
    assert word(code, 0x2c5aa) == 0xe081
    table = array(0x4a4, 2)
    regs = [(0x2a1, 0x2be, 65), (0x358, 0x358, 65)]
    out.series(0x2aa5e, table, 2)
    out.add(0x2b45c, regs)
    out.add(0x2c550, [(0x2a1, 0x2a1, 94)])
    # liveChannel starts at zero in BSS. INC may briefly publish 3,
    # but the only foreground successor then resets it to zero before
    # any call or channel lookup. Nonzero channels use channel-1.
    mem.direct.zero(code, graph, 0x2c63a)
    assert not {0x2c540, 0x2c62a} & interrupts
    for channel in range(3):
        assert 0 <= (channel+1 if channel+1 < 3 else 0) <= 2
        if channel:
            assert channel-1 in (0, 1)
    region(graph, 0x2c556, 0x2c576)
    region(graph, 0x2c654, 0x2c692)
    assert sources(code, graph, 0x2c576, 16) == {(0x2c550, 16, False)}
    assert sources(code, graph, 0x2c692, 16) == {(0x2c656, 16, False)}
    for pc in (0x2c582, 0x2c69e):
        out.series(pc, table, 2)
        out.series(pc+6, regs, 4)
    readings = array(0x890, 5)
    out.group(readings, 0x2b46e, 0x2b48e, 0x2b4a0, 0x2b4b8, 0x1f260, 0x1f382)
    for pc in (0x2b474, 0x1f268, 0x1f390):
        out.series(pc, readings, 4)
    out.group(array(0x7ec, 1), 0x2b86e, 0x2c736, 0x3942c, 0x397ae, 0x39a3a, 0x3a148, 0x3ad8e, 0x3b0dc)
    out.add(0x3ab14, [(0x7ec, 0x7ec, 1)])
    out.add(0x3ab42, [(0x7ec, 0x7ed, 1)])


def acquisition(code, graph, out):
    _, edges, rev, _ = graph
    for p in (0x1f236, 0x1f422, 0x1f3f4, 0x1f3f6, 0xdcfc, 0xdcfe):
        mem.direct.zero(code, graph, p)
    # First clear eight bytes at Y+1, then copy all eight to r21:r20.
    # r18 counts down from a copy of r24, leaving r24 for the second loop.
    assert caller_window(code, graph, 0x1f1a0, 1, 8) == (1, 14, 8)
    assert rev[0x1f1ae] == {0x1f1ac, 0x1f1b2} and rev[0x1f1bc] == {0x1f1ba, 0x1f1c2}
    for pc in (0x1f1ae, 0x1f1bc):
        out.add(pc, local([(SAMPLE, 1)], 8), repeat=8)
    observation = local(OBSERVATIONS, 8)
    sensor = local(SENSORS, 3)
    out.add(0x1f1be, observation, repeat=8)
    for pc in (0x1f250, 0x1f36e):
        assert sources(code, graph, pc, 2) == {(0x1f236, 2, False)}

    # r9:r8 can be null only before the comparison at 0x1f3f4.
    # The taken nonzero edge dominates every dereference and release.
    assert rev[0x1f3fc] == {0x1f3f8} and edges[0x1f3f8] == {0x1f3fa, 0x1f3fc}
    for pc in (0x1f402, 0x1f4b8, 0x1f562, 0x1f4c0):
        region(graph, 0x1f3fc, pc)
        assert sources(code, graph, pc, 8) == {(SAMPLE, 22, True)}
    out.group(sensor, 0x1f402, 0x1f4b8, 0x1f562, 0x1f564, 0x1f566, 0xdcb6, 0xdcca)

    # The non-null path compares channel r11 to 2 before access.
    # Y+12 and Y+13 hold twice the index across the timer call.
    assert rev[0x1f412] == {0x1f40e} and rev[0x1f576] == {0x1f56e}
    for pc in (0x1f434, 0x1f458, 0x1f472, 0x1f4ac, 0x1f566):
        region(graph, 0x1f412, pc)
    for pc in (0x1f44a, 0x1f472):
        assert sources(code, graph, pc, 14) == {(0x1f422, 14, False)}
    for pc in (0x1f480, 0x1f554):
        stable(code, graph, 0x1f42c, pc, 12, 2)
    for pc in (0x1f488, 0x1f55c):
        out.series(pc, array(0x886, 2, 3), 2)
    out.group(array(0x88c, 1, 3), 0x1f478, 0x1f47e, 0x1f49c, 0x1f4a0, 0x1f538,
              0x1f542, 0x1f546, 0x1f548, 0x1f54e, 0x1f552, 0xdcc2, 0xdcc6)
    # The other caller requests channel two and passes a null timestamp.
    # The ADC helper tail-jumps to checkAdcAge with r19:r18 unchanged.
    incoming(graph, 0xdd54, {0x8eba, 0x1f580})
    straight(code, rev, 0x8eae, "50e040e0be016f5f7f4f82e00e94aa6e")
    incoming(graph, 0xdcd0, {0x1f4ac}, {0xdd94})
    assert sources(code, graph, 0x1f580, 20) == {(SAMPLE, 20, True)}
    assert sources(code, graph, 0x1f4ac, 18) == {(SAMPLE, 20, True)}
    assert rev[0xdd02] == {0xdd00} and edges[0xdd00] == {0xdd02, 0xdd0c}
    out.series(0xdd04, observation, 4)
    for pc in (0x1f434, 0xdd68):
        out.series(pc, array(0x880, 2, 3), 2)
    for pc in (0x1f458, 0xdd8a, 0xdd26):
        out.series(pc, array(0x871, 4, 3), 4)
    out.group(array(0x87d, 1, 3), 0x1f442, 0xdd78, 0xdd3e)


def duty(code, graph, out):
    _, edges, rev, _ = graph
    # r24 < 2 on both the revoke and grant paths. The two other
    # revoke calls have constant arguments. All use the same arrays.
    incoming(graph, 0xdc1e, {0xdca0, 0xdca6, 0xe40e})
    straight(code, rev, 0xdc9e, "80e00e940f6e81e00e940f6e")
    assert edges[0xe3fe] == {0xe400, 0xe414} and rev[0xe400] == {0xe3fe}
    for pc in (0xe40e, 0xe46e, 0xe4c6, 0xe56a):
        region(graph, 0xe400, pc)
    # r15:r14 is nonzero and sample[0] == r17 before the indexed
    # operations. The timer call writes only the caller's Y+1 and Y+2.
    for pc in (0xe466, 0xe468):
        mem.direct.zero(code, graph, pc)
    assert rev[0xe46c] == {0xe46a} and rev[0xe474] == {0xe470}
    assert edges[0xe470] == {0xe472, 0xe474}
    st.prior.timer(code, graph)
    for pc in (0xe46e, 0xe482, 0xe4b4):
        region(graph, 0xe46c, pc)
        assert sources(code, graph, pc, 14) == {(0xe3de, 20, True)}
    for pc in (0xe48a, 0xe4c0):
        region(graph, 0xe474, pc)
    sensor = local(SENSORS, 3)
    out.group(sensor, 0xe46e, 0xe482, 0xe4b4)
    out.series(0xe494, sensor, 2, 1)
    out.group(array(0x88c, 1), 0xdc4c, 0xdc52, 0xdc56, 0xdc58, 0xdc5c,
              0xe48a, 0xe490, 0xe4a6, 0xe4ac, 0xe4b0, 0xe4bc, 0xe4c0)
    out.group(array(0x7ec, 1), 0xdc7c, 0xe4d2, 0xe56a)


def tune(code, graph, y, writes, out):
    _, edges, rev, _ = graph
    for pc in (0x3a102, 0x39b8a, 0x39c90, 0x3a138, 0x39afe, 0x3aafc, 0x3ac04, 0x3aca4):
        assert y[pc] == 0
    assert {p for p, q in writes.items() if p >= TUNE and 251 <= q <= 252} == {0x39a2e, 0x39a30}
    region(graph, 0x39a30, 0x3a138)
    assert rev[0x3a110] == {0x3a10e, 0x3a114}
    out.add(0x3a110, local([(TUNE, 81+4)], 27), repeat=27)
    # Two four-byte maxima at offsets 4*i, with i selected as either
    # zero or two. The second update reloads i+1. Both conditional
    # stores preserve r15:r14 across the float comparison.
    assert {p for p, q in writes.items() if p >= TUNE and q == 186} == {0x3971c, 0x39b04, 0x39b14, 0x39c1a}
    assert rev[0x39b1a] == {0x39b0c, 0x39b18} and rev[0x39c0a] == {0x39c08, 0x39b3c}
    region(graph, 0x39b04, 0x39b8e)
    region(graph, 0x39b04, 0x39c0e)
    region(graph, 0x39c1a, 0x39c94)
    mem.direct.zero(code, graph, 0x39b96)
    for j, load, store in ((0, 0x39bb0, 0x39bc6), (1, 0x39cb0, 0x39cc2)):
        indices = {(2 if n else 0)+j for n in range(256)}
        slots = local([(TUNE, 1+4*i) for i in indices], 4)
        assert max(indices) < 6
        out.series(load, slots, 4)
        out.series(store, slots, 4)

    # r17:r16 is either zero or Y+1. Only a nonzero result reaches
    # the six-entry report. The mask can skip one display per iteration.
    assert rev[0x3ab9e] == {0x3ab6a} and edges[0x3ab6a] == {0x3ab6c, 0x3ab9e}
    for pc in (0x3ab66, 0x3ab68, 0x3abfa, 0x3ac38, 0x3ac3e):
        mem.direct.zero(code, graph, pc)
    for pc in (0x3ab66, 0x3ac04, 0x3aca4):
        assert sources(code, graph, pc, 16) == {(0x3ab08, 16, False), (0x3ab00, 16, False)}
    region(graph, 0x3ab9e, 0x3aca4)
    assert rev[0x3abfc] == {0x3abfa, 0x3ac40} and edges[0x3ac40] == {0x3ac42, 0x3abfc}
    summary = local([(TUNE, 1)], 42)
    out.add(0x3ac06, summary)
    out.series(0x3ac1c, local([(TUNE, 1+4*i) for i in range(6)], 4), 4)
    out.add(0x3ac4a, summary, 41)
    for pc, delta in ((0x3ac58, 0), (0x3ac6e, 28), (0x3ac82, 0), (0x3ac9e, 36)):
        out.series(pc, summary, 4, delta)


def reports(code, graph, y, writes, out):
    _, _, rev, _ = graph
    # Two counted zero fills use pointers spilled before the channel loop.
    assert {p for p, q in writes.items() if p < TUNE and 106 <= q <= 109} == {
        0x2b7c2, 0x2b7c4, 0x2b7ce, 0x2b7d0}
    for save, pc, lo, size in ((0x2b7d0, 0x2bb0a, 1, 33), (0x2b7c4, 0x2c70c, 5, 27)):
        region(graph, save, pc)
        assert y[pc] == 0 and rev[pc] == {pc-2, pc+4}
        out.add(pc, local([(MANAGE, lo)], size), repeat=size)
    # Ledger::record tests channel < 3 before doubling. Its six mask
    # bytes are the subrange [0x8e4,0x8ea) of the 78-byte ledger.
    assert rev[0x1f016] == {0x1f012}
    region(graph, 0x1f016, 0x1f04c)
    out.group([(0x89e, 0x8e4+2*i, 2) for i in range(3)], 0x1f036, 0x1f038, 0x1f04a, 0x1f04c)

    # Captures of the temperature wait lambda refer to two distinct
    # single-byte variables in the dispatchMachine frame.
    incoming(graph, 0xedda, {0xbf74, 0xbfa2})
    straight(code, rev, 0xbf44, "1baa1ba6ce018b969a83898308969c838b83")
    assert caller_window(code, graph, 0xbf44, 1, 51) == (1, 83, 51)
    for pc in (0xbf74, 0xbfa2):
        stable(code, graph, 0xbf54, pc, 1, 4)
        straight(code, rev, pc-4, "ce0101960e94ed76")
    out.group(local([(0xaf78, 43)], 1), 0xedf8, 0xee36, 0xeeac)
    out.group(local([(0xaf78, 51)], 1), 0xeeb6, 0xeec4)


def verify(code, graph, objects, data, interrupts, remaining):
    for body in BODIES:
        block(code, graph, *body)
    out = Targets(code, objects)
    y, writes = frames(code, graph)
    frame_args(code, graph, y)
    controllers(code, graph, data, interrupts, out)
    acquisition(code, graph, out)
    duty(code, graph, out)
    tune(code, graph, y, writes, out)
    reports(code, graph, y, writes, out)
    expected = {p for p in remaining if any(a <= p < b for a, b, _ in BODIES)}
    assert expected-out.rows.keys() == {0x2c482, 0x2c484}
    assert out.rows.keys() <= expected
    assert mem.counts(code, out.rows) == (45, 118)
    return out.rows


def controls(code, graph, objects, data, interrupts, remaining):
    def reject(c=code, obj=objects, init=data, cfg=graph):
        try:
            verify(c, cfg, obj, init, interrupts, remaining)
        except AssertionError:
            return
        raise AssertionError("thermal mutation accepted")

    # Count, null handling, array scale, copy destination, grant limit,
    # first sample marker, autotune slot, guard and captured variable.
    changes = ((0x1f1a0, 0xe089), (0x1f3f4, 0x1482), (0x1f250, 0xe026),
               (0x39216, 0x4f7e), (0xe3fc, 0x3083), (0x391f4, 0xef83),
               (0x39b0e, 0xe056), (0x2e484, 0x3083), (0xbf50, 0x9609),
               (0x8eb8, 0xe083), (0x2f632, 0xe014), (0xdca4, 0xe082))
    for p, op in changes:
        altered = bytearray(code)
        assert word(code, p) != op
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for i in (0xbe, 0x158, 0x2a4):
        altered = bytearray(data)
        altered[i] ^= 2
        reject(init=altered)
    for end in (0x87c, 0x88e, 0x899, 0x8e9):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    # Additional predecessor of the only non-null report path.
    tables, edges, rev, calls = graph
    changed = rev.copy()
    changed[0x3ab9e] = rev[0x3ab9e] | {0x3ab08}
    reject(cfg=(tables, edges, changed, calls))
    return len(changes)+8


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = mem.axis.allocation(path)
        data = initial(path)
        graph, _ = st.local.check(code)
        remaining = mem.previous(code, graph, objects)
        commands, _, interrupts = mem.verify(code, graph, objects, remaining)
        remaining -= commands.keys()
        remaining -= prior.verify(code, graph, objects, remaining).keys()
        assert mem.counts(code, remaining) == (151, 975)
        rows = verify(code, graph, objects, data, interrupts, remaining)
        tests = controls(code, graph, objects, data, interrupts, remaining)
        left = remaining-rows.keys()
        assert mem.counts(code, left) == (106, 857)
        results.append((rows, left))
        print("X44_THERMAL", path.name, mem.counts(code, rows), "controls", tests,
              "remaining", mem.counts(code, left), flush=True)
    assert results[0] == results[1]
    print("X44_THERMAL_BOTH writes=45 reads=118 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
