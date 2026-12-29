"""X44. Pressure trace, bed profile offset and shared 32-bit reader.

Use after solo_auto_profilexz. Same foreground owner, frame, AVR ABI,
interrupt and non-aliasing conditions as the preceding X/Z passes.
"""
import solo_qual_postlog as logs
from solo_auto_finalxz import HISTORY, SCAN, mem, previous, region, text, thermal, word, writers
from solo_qual_temperature import frame, sources, straight
from solo_qual_xzspill import caller_window, stable


BODIES = (
    (0x6a9a, 0x6ae4, "9ce4570fb09dc345f0ed73f3de1c2897b80adfdb8e1d7ee65b51b800f1ce0110"),
    (0x8216, 0x8344, "cbb2ae0e59624799b12fe45e851296f3e4e9055d2dd27aa73074ff6a040c27dc"),
    (0x83f8, 0x8488, "e26abfda49114ed9e83ff42c4dce393c7b70d507c7f2e1a70f2dc89a337c2fd9"),
    (0x87ac, 0x8a20, "c6d685439c7f61a1f81721db85b288bb3577c346953f691e6c48924fac660c05"),
    (0x18e74, 0x19004, "52ce05460df6c9d8520a9a125dd2fe9ccbddfc5225153911a139c6c537bab8c0"),
    (0x18778, 0x1879e, "0915eb8b036c19dc1fdad35b87a7436bcb7964672440c333465a888150f2b19c"),
    (0x1f852, 0x1fcb6, "eda92567850d35f83aeb39f8a353ab676544a1ac62b335583c8454111960609d"),
    (0x1ef32, 0x1efbc, "0795f42600f68ba89b848ecaa5c99ad6d5ffc172b2689c1307594a4639cbf505"),
    (0x19422, 0x1944c, "47627516af8dceb09fd1fd0bba9e4b46ebfbc3e6d89bb92adc3214f42184a046"),
    (0x1944c, 0x19498, "543f6b336d7e6eef6e29c0e8b72644df5015f6bb2205b798d3a947199514e7ab"),
    (0x19498, 0x195e2, "358f66c5ee214c16c8c7712ca3df62a5de04abf60c5173a9a1b69de5d4486a6f"),
    (0x195e2, 0x1986a, "b17a5f091bed2eed3d422bfdef56437f0fc236bc2fcd233069b492371981a31b"),
    (0x1986a, 0x19a48, "2bf547763e48be563683580d8ced14b4572cdc9ffd7992020b54fb9895e97e80"),
    (0x1ae5c, 0x1b608, "a1c48441e7376dd43384d982459751d491e6555a7cfa9d77b89b8fe8bf736011"),
    (0x1b872, 0x1b8a8, "6e1514fd2da20b9593a492ba968ee340eda0e8042e87f4c50d5c872647e8cea3"),
    (0x1b8a8, 0x1b9ee, "31ff484dae669b4186dca7076a02ff42326b68241be05f2c440637c21f76dc6d"),
    (0x1caa0, 0x1d4b2, "95ce8a5c0fbfd4a5008885e398b6fc58fdc8c2ca2b4e9906e7f299740bf24521"),
    (0x1eab0, 0x1eb22, "825339fc12ee18720a2f36093cfc110f451f8bb929981e75800da513ab4da668"),
    (0x1eb22, 0x1eb76, "2282fa294020fff8006b538153574b69a795fc1e06cca8f0dfc3833b9f872660"),
)

# Final instruction of a local pointer setup and its enclosing frame.
FRAMES = {
    pc: root for root, sites in (
        (0x83f8, (0x846c,)), (0xaf78, (0xc43e, 0xc44a, 0xc532, 0xc55a, 0xc5ac)),
        (0x1f852, (0x1fab0,)),
        (0x24802, (0x255be, 0x255ea, 0x255fc, 0x265b0, 0x2661e, 0x26794)),
        (0x2e5d4, (0x2e61c,)), (0x2e6e4, (0x2e710,)),
        (0x2e7f6, (0x2e8e2, 0x2e914, 0x2e9b4)), (0x2e9cc, (0x2eabc,)),
        (0x2eb10, (0x2eb90, 0x2ebc6)), (0x2ec30, (0x2ecb8, 0x2ed0c, 0x2ed56)),
    ) for pc in sites
}


def offset_slots(code, graph, pc, reg):
    # Follow the same argument chain as solo_qual_bed's Y pass.
    # Retain frame identity and the final displacement for each path.
    _, _, rev, calls = graph
    todo, seen, found = [(pc, reg, 0)], set(), {}
    while todo:
        site, pair, add = todo.pop()
        assert 0 <= add <= 42
        if (site, pair, add) in seen:
            continue
        seen.add((site, pair, add))
        for end, r, entry in sources(code, graph, site, pair):
            if entry:
                assert rev[end] and end != frame.fg.MAIN
                for caller in rev[end]:
                    assert calls.get(caller) == end or (caller, end) == (0x1fcf2, 0x1ef32)
                    todo.append((caller, r, add))
                continue
            if end in (0x8372, 0x1fd66, 0x2ed18):
                delta = 42 if end == 0x2ed18 else 3
                assert r == 24 and word(code, end) == (0x968a if delta == 42 else 0x9603)
                todo.append((end, r, add+delta))
                continue
            if end in (0x985a, 0x9196, 0x1ad74, 0x23b78):
                straight(code, rev, end-2, "89ef98e0")
                assert r == 24 and add == 0
                found[end, add] = (0x8f9, 0x8f9, 8)
                continue
            assert end in FRAMES
            root = FRAMES[end]
            op = word(code, end)
            if end == 0x1fab0:
                assert r == 8
                start, base = 0x1faaa, 94
                straight(code, rev, start, "4e01bee58b0e911c")
            elif end == 0x255ea:
                assert r == 16 and sources(code, graph, end-2, r) == {(0x255be, 16, False)}
                start, base = 0x255ba, 20-19
                straight(code, rev, start, "8e010c5e1f4f")
                straight(code, rev, end-2, "03511109")
                mem.direct.zero(code, graph, end)
            elif end == 0x2eb90:
                assert r == 24
                start, base = 0x2eb88, 29-28
                straight(code, rev, start, "ce014d969c8f8b8f4c97")
            elif op & 0xff30 == 0x9600:
                start, base = end-2, (op & 15) | ((op >> 2) & 48)
                assert r == 24 and rev[end] == {start} and word(code, start) == 0x01ce
            else:
                start = end-4
                lo = word(code, end-2)
                assert r in (16, 18, 20, 22, 24) and word(code, start) == 0x010e | r << 3
                assert rev[end] == {end-2} and rev[end-2] == {start}
                assert lo & 0xf0f0 == 0x5000 | (r-16) << 4
                assert op & 0xf0f0 == 0x4000 | (r-15) << 4
                base = 65536-frame.immediate(lo)-256*frame.immediate(op)
            region(graph, root, start)
            caller_window(code, graph, start, base, 8+add)
            found[end, add] = (-root, base+add, 8)
    return found


def offsets(code, graph, out):
    combined = offset_slots(code, graph, 0x8228, 24)
    publish = offset_slots(code, graph, 0x1ef70, 10)
    assert len(combined) == 29 and len(publish) == 10
    assert publish.items() <= combined.items()
    assert graph[2][0x1ef76] == {0x1ef74, 0x1ef7c}
    out.four(0x822c, set(combined.values()), (4,))
    out.add(0x1ef76, set(publish.values()), repeat=8)


def reader(code, graph, out):
    _, _, rev, _ = graph
    # The linker shares the same little-endian reader between profiles
    # and event pages. Four iterations shift by 0, 8, 16, 24.
    thermal.incoming(graph, 0x6a9a, {0x844e, 0x845e, 0x87fc, 0x8834, 0x8844, 0x8914,
                                     0x8930, 0x1879a, 0x18f08, 0x1f988})
    assert rev[0x6aae] == {0x6aac, 0x6ad8}
    thermal.incoming(graph, 0x83f8, {0x1f95e, 0x1facc})
    # Two decoded words at +6 and +10, then the CRC at +14.
    for pc in (0x1f95e, 0x1facc, 0x1f988):
        assert caller_window(code, graph, pc, 65, 18) == (65, 119, 18)
    buffers = [(-0x1f852, 65+n, 4) for n in (6, 10, 14)]
    # Reuse the page provenance, including the tail caller. The event
    # pass already established status 12 for the page at 18778.
    logs.pages(code, graph)
    assert sources(code, graph, 0x18f04, 28) == {(0x18ea6, 28, False)}
    region(graph, 0x18778, 0x1879a)
    for pc in (0x8830, 0x8840, 0x88fa):
        assert sources(code, graph, pc, 16) == {(0x87ac, 22, True)}
    assert rev[0x8910] == {0x890e, 0x8a1a}
    for pc in (0x8914, 0x8930):
        stable(code, graph, 0x8902, pc, 9, 2, (0x897e, 0x8980))
    # Counter pair at +40 and +48 with the second word four bytes later.
    buffers += [(HISTORY, 0x1723+n, 4) for n in (0, 6, 36, 40, 44, 48, 52)]
    out.add(0x6aae, buffers, repeat=4)


def fit(code, graph, interrupts, out):
    _, edges, rev, _ = graph
    thermal.incoming(graph, 0x19422, {0x19536, 0x19668, 0x1971e, 0x1af38, 0x1b12e,
                                     0x1b14e, 0x1b24e, 0x1b43e})
    thermal.incoming(graph, 0x1944c, {0x194f0, 0x19684, 0x1974a, 0x1aed4, 0x1b05e})
    thermal.incoming(graph, 0x19498, {0x1af90, 0x1b1d0, 0x1b308})
    thermal.incoming(graph, 0x195e2, {0x1af56, 0x1b0b2, 0x1b272})
    thermal.incoming(graph, 0x1ae5c, {0x1cafc})
    # Count <= 24 from the trace append pass. Each zeroing of count
    # also resets status. Only beginFit publishes pending (8), and it
    # first checks count >= 5 and resets phase. Status 1 can only be
    # published at the last phase, with the same count.
    field = {
        0xa09: {0x19a0e, 0x1b9c6, 0x1d01c, 0x1eb0c, 0x1eb56},
        0xa0a: {0x198ac, 0x1af60, 0x1b89e, 0x1b9ce, 0x1d020, 0x1eb10, 0x1eb5e},
        0x9fa: {0x1b036, 0x1b200, 0x1b23c, 0x1b332},
        0x9fb: {0x1b03c, 0x1b898},
    }
    changed = writers(code, graph, interrupts, field)
    for addr, pcs in field.items():
        assert {pc for pc in changed if word(code, pc+2) == addr} == pcs
    for reset, status in ((0x1b9c6, 0x1b9ce), (0x1d01c, 0x1d020),
                          (0x1eb0c, 0x1eb10), (0x1eb56, 0x1eb5e)):
        region(graph, reset, status)
        mem.direct.zero(code, graph, status)
    assert rev[0x198ac] == {0x198aa, 0x198e4, 0x19a0a}
    assert rev[0x1af60] == {0x1af5e, 0x1b49a, 0x1b49e, 0x1b508, 0x1b5f8}
    assert rev[0x1aeb8] == {0x1aeb0, 0x1aeb4}
    assert rev[0x1b898] == {0x1b896} and rev[0x1b89e] == {0x1b89c}
    assert edges[0x1b896] == {0x1b898, 0x1b8a6}
    assert edges[0x198a8] == {0x198aa, 0x198d0}
    region(graph, 0x198d0, 0x19a0e)

    # Count is not modified in the body or any downstream arithmetic.
    targets = {0x1aed4, 0x1af38, 0x1b05e, 0x1b12e, 0x1b14e, 0x1b24e, 0x1b43e}
    for pc in targets:
        region(graph, 0x1aeb8, pc)
    callees = text.transitive(graph, set(range(0x1ae5c, 0x1b608, 2)))
    assert not field[0xa09] & callees
    # Both regression loops explicitly require index < count. Loss
    # and the two full sweeps start at zero and exit at equality.
    assert rev[0x194e8] == {0x194e6, 0x195ae}
    assert rev[0x19660] == {0x1965e, 0x19692} and rev[0x19714] == {0x19712, 0x197e0}
    assert rev[0x1aece] == {0x1aecc, 0x1aef4} and rev[0x1b438] == {0x1b436, 0x1b496}
    stable(code, graph, 0x1964c, 0x1974a, 24, 1)
    for start, use in ((0x194ee, 0x19536), (0x19666, 0x19684), (0x1971e, 0x1974a)):
        region(graph, start, use)
    assert mem.axis.origins(code, graph, 0x1af38, 14) == {0x1aec4}
    assert mem.axis.origins(code, graph, 0x1b43e, 7) == {0x1b396}
    # Phase one starts at 2 and uses split-1 and split. Phase two
    # starts at 1 and uses split. The second post-increment is stored
    # before the test, but the terminal value is never dereferenced.
    assert rev[0x1b03c] == {0x1b03a, 0x1b242, 0x1b340}
    assert rev[0x1b052] == {0x1b04e} and rev[0x1b24a] == {0x1b246}
    assert edges[0x1b1fe] == {0x1b200, 0x1b23a}
    assert edges[0x1b33a] == {0x1b33c, 0x1b33e}
    assert mem.axis.origins(code, graph, 0x1b12e, 2) == {0x1b05a}
    assert mem.axis.origins(code, graph, 0x1b14e, 3) == {0x1b052}
    cells = set()
    for count in range(5, 25):
        indices = set(range(count))
        for phase in (1, 2):
            index = 2 if phase == 1 else 1
            while True:
                assert index in indices
                if phase == 1:
                    assert index-1 in indices
                index += 1
                if index >= count-2:
                    break
        for index in indices:
            base = 0x96e+4*count-4*index
            assert base == 0x972+4*(count-1-index)
            cells.add(base-0x972)
    assert cells == set(range(0, 96, 4))
    for pc in (0x19442, 0x19476):
        out.add(pc, [(SCAN, 0x972, 96)], cells, 2)


def verify(code, graph, objects, interrupts, remaining, uses):
    for body in BODIES:
        text.block(code, graph, *body)
    out = previous.Targets(code, objects)
    offsets(code, graph, out)
    reader(code, graph, out)
    fit(code, graph, interrupts, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (0, 10)
    return out.rows

def controls(code, graph, objects, interrupts, remaining, uses):
    def reject(c=code, obj=objects, cfg=graph, isr=interrupts):
        try:
            verify(c, cfg, obj, isr, remaining, uses)
        except AssertionError:
            return
        raise AssertionError("mutation accepted")

    # Offset forwarding and width, shared page reader and progress,
    # full sweep guard, minimum count and both split transitions.
    changes = ((0x1fd66, 0x9604), (0x2ed18, 0x968b), (0x9194, 0xef88),
               (0x822a, 0x9615), (0x1ef6e, 0xe099), (0x6ad4, 0x3228),
               (0x897c, 0x9639), (0x1f986, 0x960f), (0x1b894, 0x3094),
               (0x1b034, 0xe080), (0x1b1fe, 0), (0x1b33a, 0), (0x1971a, 0))
    for p, op in changes:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for end in (0x900, 0x175a, 0x9d1):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    tables, edges, rev, calls = graph
    for target, bypass in ((0x1944c, 0x19536), (0x1b03c, 0x1b034), (0x6a9a, 0x8450)):
        changed = rev.copy()
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    reject(isr=interrupts | {0x1b89e})
    return len(changes)+7
