"""X44 linked X/Z bounds for history, UI and decimal output.

Used after solo_auto_finalxz. Keep its non-aliasing, lifetime, startup,
interrupt and call ABI assumptions. Offsets refer to byte addresses.
"""
from solo_auto_finalxz import (
    HISTORY, caller_window, mem, previous, rest, stable, st, text, thermal, word, writers,
)
import solo_qual_report as report


BODIES = (
    (0x67f2, 0x6810, "37e654af97ce4bde6a73eb2eca634a34712ea66925e852ce626cfbfb7ae8e05e"),
    (0x69bc, 0x6a06, "8cf6dd35fb65bf9127f08d5291f9fc51f7bd74e164f9609875ff063c69d5ca1c"),
    (0x6a06, 0x6a9a, "abaa24216c2607ec118198976899787adb3874b60f54cd371eabc8ad0348e48f"),
    (0x6ddc, 0x6e6a, "6443b01f6f713e7dea885c12069cdf60de0fd0183349c23d3a16e28d4fcabaad"),
    (0x6e6a, 0x6ea2, "8d13d4fc8dec2a7d163c76bd915fcb506ad1a2bbc0d08ffefdd02e5d87c65bee"),
    (0x6ea2, 0x6ee4, "1f444d1afc724e9b5ab8576772c6d3fd382fe164b5fb2c082e680b4978539915"),
    (0xad1a, 0xad32, "9955112c5014daaeaaa2cc15c2b3a7d411332a434a91e303b03273d96db4fc47"),
    (0xd3c2, 0xd528, "2a0993573768e39139048c5453b7fa74d5e264acc53727c013b7b705a2f69024"),
    (0xd6f4, 0xd70e, "8da566b4b278ec52e248f837039b8e893392f3adf309b6acea4d58dbbcf613c1"),
    (0xf282, 0xf3c4, "bb06f25b408ee8c9b3db70c15e292078baaab1499037578eae2dc14324983cbf"),
    (0xf4ac, 0x1037c, "10fd91a67cda94af2cc4b4dcec3b4bf380292949e49fbd198dd1274c404cfc43"),
    (0x1037c, 0x106d8, "f5afebc531e6cd3d111043b7f30be05c5b443861c9be6e4695ed0c1c6d32d0f9"),
    (0x14b7a, 0x14bbc, "a10b9a99d378306ff0abb4576715faa1aa2dd2acd22e0410bba7ef35ae592052"),
    (0x16aa6, 0x16ad0, "9444f9599137a20355d985e967c3720b000a7cd31b1a7c2eeff752b4a6f7fb55"),
    (0x17a88, 0x18e74, "ebaf868fdcdf4dfc0ce74ac065f0468e5699938789f67f8f4c9913c099661e9d"),
    (0x18e74, 0x19004, "52ce05460df6c9d8520a9a125dd2fe9ccbddfc5225153911a139c6c537bab8c0"),
    (0x19004, 0x19422, "e5b787fed5ebadee43fccb429ad426785b514374f690d862a6cac596cace526b"),
    (0x1d80e, 0x1db26, "11b4662ebfd30a5d8bb95e058331c1ff57c85bd351f29c5be297dd48e5bc803e"),
    (0x1db26, 0x1e102, "3fd3db6adf33b94d69b8ec7380cf18fdddebb3da69150ed33d4b30b488faa50b"),
    (0x2382c, 0x23f46, "d20cd4ed00b68160b4bb26575a16ebd1b7a7e6e474f6fdf135ba8acefcb68a07"),
    (0x23f46, 0x24526, "4b783e945e87d1bc4d22f1ba1dd3143a52d913a99960418886f7f55af01bd579"),
    (0x280b2, 0x280f6, "e59662243df7879efe10e9c55ad806a04680b28a3f5c155751062b02fb8705f9"),
    (0x2b740, 0x2c7cc, "78d1f853d8f0a7edac489633ebfe34d40b27ae752cb2a63f4b0663d1da90a031"),
    (0x2e0d0, 0x2e1ce, "815ca52c5ebd2d3c956d2fdcd7b03b6aacb57c8c41b1926bf2a04b530a11910a"),
    (0x30728, 0x309de, "5ec99df3fd20931e22d49bb2716cb62ce41148ef8c6aca67828e96be9fe543b2"),
    (0x309de, 0x309f2, "0ce49989fa89856e34f8c56ae35550516423d099e5707f3daaa162fdd987ec9e"),
    (0x30aa6, 0x30ba4, "54148cf79a22fbb4c7126a9d8afae8041d606ef277e9b9d6b568ea05c35f07d8"),
    (0x356b0, 0x35770, "92d8057d224702e2296db9b0a189a478d1635ba34a01a6279d29d2fdc0225633"),
    (0x35770, 0x357dc, "420021383510724be9f27931893e2def1a07bb911f4495382e259ef8911dc3c6"),
    (0x36b26, 0x36e34, "4bb389a4bcf2cf035c26d8e52fca26c5a5f94593d0ca4b059d9b138a07e28a0f"),
    (0x3b5ac, 0x3b624, "a636d8c87ef5d3f3802d12f6025af3de216c6ab0ce4b7785f21dd6f050f945dd"),
)
# Constructor, destructor and offset of the scoped guard in the caller.
GUARDS = (
    (0x14b8e, 0x14ba8, 1), (0x1d840, 0x1d878, 1), (0x1db68, 0x1dc02, 78),
    (0x23872, 0x238ae, 35), (0x23f96, 0x23fc4, 22), (0x36b62, 0x36dc0, 21),
)
# Function, SP write completing frame allocation, frame size.
REPORTS = (
    (0xf282, 0xf298, 65), (0xf4ac, 0xf4dc, 71), (0x17a88, 0x17ab0, 78),
    (0x2b740, 0x2b774, 139), (0x3b5ac, 0x3b5c2, 65),
)


def display(code, graph, interrupts, out):
    _, _, rev, _ = graph
    thermal.incoming(graph, 0x16aa6, {start for start, _, _ in GUARDS})
    thermal.incoming(graph, 0xad1a, {end for _, end, _ in GUARDS})
    homing = {0x2387a, 0x36b6a}
    thermal.incoming(graph, 0xd6f4, homing)
    # The first word is the address of uid, copied by the constructor.
    # Only the mask at offset 2 is modified by markHoming.
    for start, end, pos in GUARDS:
        caller_window(code, graph, start, pos, 3)
        stable(code, graph, start, end, pos, 2)
        if start+8 in homing:
            stable(code, graph, start, start+8, pos, 2)
    for pc in (0xd6fa, 0xd700, 0xd704, 0xad28, 0xad2e):
        out.add(pc, rest.UID)

    # BSS/reset gives zero. The only other store starts at 1 or
    # increments a nonterminal column. Both paths to the load test !=0.
    reset = {0x16a42, 0x1e862, 0x14b4a, 0x30750, 0x30836, 0x308b6, 0x309ba}
    assert writers(code, graph, interrupts, {0xc2f}) == reset | {0x3098e}
    for pc in reset:
        assert word(code, pc) == 0x9210
        mem.direct.zero(code, graph, pc)
    assert rev[0x3098e] == {0x309b8, 0x3098c}
    assert rev[0x30994] == {0x30924, 0x3096c}
    assert word(code, 0x309b2) == 0x3184
    columns = range(1, 21)
    assert {1} | {c+1 for c in columns if c != 20} == set(columns)
    assert st.displacement(word(code, 0x3099e)) == 42
    out.add(0x3099e, rest.UID, columns)


def history(code, graph, interrupts, out):
    tables, _, rev, _ = graph
    # Same state-12 page and payload spill as solo_auto_finalxz.events.
    direct = {0x188ca: (0, 4), 0x189b8: (0, 4), 0x189ea: (4, 4),
              0x18b8a: (23, 2), 0x18c78: (16, 2)}
    temp = (0x18c06, 0x18c26, 0x18c48)
    numbers = {0x188e0, 0x189ce, 0x18a32, 0x18a60, 0x18c92, 0x18cc0}
    thermal.incoming(graph, 0x69bc, direct.keys() | {0x356d2, 0x35708, 0x35794})
    thermal.incoming(graph, 0x356b0, temp)
    thermal.incoming(graph, 0x35770, numbers)
    for site in direct.keys() | numbers | set(temp):
        stable(code, graph, 0x18796, site, 66, 2)
    # Both wrappers inspect the flags at +23. Optional temperatures
    # read two bytes at +8 + 2*index for one of three literal indices.
    spans = set(direct.values()) | {(23, 2)}
    for index, site in enumerate(temp):
        assert word(code, site-16) == 0xe020+index
        spans.add((8+2*index, 2))
    assert rev[0x69d0] == {0x69ce, 0x69fa}
    out.add(0x69d0, [(HISTORY, 0x172d, 26)],
            {offset+i for offset, size in spans for i in range(size)})

    # The active transaction receives its source pointer at append.
    # A null source instead starts in phase 9. Finish can clear the
    # pointer only on paths to terminal phases 9 or 10.
    st.prior.media(code)
    assert not writers(code, graph, interrupts, {0x16ed, 0x16ee})
    assert writers(code, graph, interrupts, {0x170c, 0x170d}) == {
        0x30b58, 0x30b5c, 0x1842e, 0x18432}
    assert (word(code, 0x30b54), word(code, 0x30b56)) == (0xea87, 0xe197)
    states = {0x186e2: 11, 0x18d9a: 11, 0x30b92: 1, 0x18438: 9, 0x181fa: 11}
    assert writers(code, graph, interrupts, {HISTORY}) == states.keys() | {0x309e6}
    assert word(code, 0x309e6) == 0x9210
    for pc, value in states.items():
        assert word(code, pc-2) == 0xe080+value and word(code, pc) == 0x9380
    join = {0x18efe: 2, 0x18f16: 3, 0x18f1a: 4, 0x18f68: 5, 0x18f6c: 6,
            0x18fa2: 8, 0x18fec: 9, 0x18f9a: 10, 0x18fa6: 12}
    assert rev[0x18f00] == join.keys()
    for pc, value in join.items():
        assert word(code, pc if pc == 0x18efe else pc-2) == 0xe080+value
    # Only the path 1 -> 2 -> 3 -> 4 -> 5 -> 6 visits the three
    # baseByte callers (service phase 3 and finish phases 4/6).
    phases = [0x18efe, 0x18f04, 0x18f18, 0x18f1c, 0x18f6a, 0x18f6e]
    assert tables[0x18ee4][:6] == phases and tables[0x19064][2] == 0x190ac
    assert all(rev[p] == {0x18ee4} for p in phases) and rev[0x190ac] == {0x19064}
    thermal.incoming(graph, 0x6a06, {0x190ba, 0x18f30, 0x18f82})
    # Header indices below 10 and trailer indices from 36 up bypass LD.
    assert (word(code, 0x6a34), word(code, 0x6a5e)) == (0x306a, 0x3264)
    out.add(0x6a6e, [(HISTORY, 0x17a7, 26)], range(36-10))


def report_slots(code, graph):
    _, edges, _, calls = graph
    assert report.trace(code, graph, {0x6e7a}) == {(p, n, 64) for _, p, n in REPORTS}
    ends = {a: b for a, b, _ in BODIES}
    helpers = {0x67f2, 0x6810, 0x6830, 0x68cc, 0x6e6a, 0x2aa76, 0x2ace6,
               0x2aca6, 0x2adf8, 0x356b0, 0x35770, 0x3394a}
    slots = []
    for owner, base, size in REPORTS:
        assert size >= 65
        seen, stores = thermal.offsets(code, graph, base+2, ends[owner])
        reset = {pc for pc, offset in stores.items() if offset == 64}
        assert reset
        for pc in reset:
            assert word(code, pc) == 0xae1f
            mem.direct.zero(code, graph, pc)
        # No character, number or forwarding call before length = 0.
        todo, done = [base+2], set()
        while todo:
            pc = todo.pop()
            if pc not in seen or pc in reset or pc in done:
                continue
            done.add(pc)
            assert calls.get(pc) not in helpers
            todo.extend(edges[pc])
        slots.append((-owner, 1, 63))
    return slots


def digits(code, graph, out):
    _, _, rev, _ = graph
    text.decimal(code, graph)
    standalone = ((0x6ec2, 0x6ea2, 1), (0xd414, 0xd3c2, 4),
                  (0x10636, 0x1037c, 10), (0x2e148, 0x2e0d0, 1))
    thermal.incoming(graph, 0x6ddc, {pc for pc, _, _ in standalone} | {0x6e82, 0x280d6})
    slots = []
    for pc, owner, pos in standalone:
        caller_window(code, graph, pc, pos, 10)
        slots.append((-owner, pos, 10))
    # The ten-digit window fits even uint32_max. The display copy
    # checks the returned end cursor before each read of a digit.
    assert caller_window(code, graph, 0x2e1c8, 1, 10) == (1, 10, 10)
    assert rev[0x2e18c] == {0x2e18a, 0x2e1cc}
    out.add(0x2e1c8, [(-0x2e0d0, 1, 10)], range(10))
    slots.extend(report_slots(code, graph))
    # solo_qual_xzlcd.emergency already verifies the pointer, zero
    # resets and lengths of this three-byte PanelLine local.
    assert report.trace(code, graph, report.PANEL) == {(0x2e350, 3, i) for i in (1, 2, 3)}
    slots.append((0xbce, 0xbf9, 20))

    # From a valid length the character helper advances only below
    # capacity. Each digit checks cursor != end before ST X. On failure
    # the caller records full length, on success the actual distance.
    assert word(code, 0x67f6) == 0x338f and word(code, 0x280bc) == 0x31e4
    assert rev[0x6e42] == {0x6e40}
    for capacity in (20, 63):
        for start in range(capacity+1):
            assert start + (start < capacity) <= capacity
            for n in range(1, 11):
                cursor = start
                for _ in range(n):
                    if cursor == capacity:
                        break
                    assert 0 <= cursor < capacity
                    cursor += 1
                assert cursor == min(start+n, capacity)
    out.add(0x6e42, [(owner, base+i, 1) for owner, base, n in slots for i in range(n)])


def verify(code, graph, objects, interrupts, remaining, uses):
    for body in BODIES:
        text.block(code, graph, *body)
    assert objects.get(0xbce, ())[:2] == (0xbce, 149)
    assert objects.get(HISTORY, ())[:2] == (HISTORY, 200)
    out = previous.Targets(code, objects)
    display(code, graph, interrupts, out)
    history(code, graph, interrupts, out)
    digits(code, graph, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (3, 7)
    return out.rows


def controls(code, graph, objects, interrupts, remaining, uses):
    def reject(c=code, obj=objects, cfg=graph):
        try:
            verify(c, cfg, obj, interrupts, remaining, uses)
        except AssertionError:
            return
        raise AssertionError("accepted changed history/UI proof input")

    edits = (0x16aae, 0x309b2, 0x18c16, 0x30b54, 0x18f14, 0x6a5e, 0x67f6,
             0x6e3e, 0x6e76, 0x280bc, 0x2e18c, 0x637)
    for pc in edits:
        altered = bytearray(code)
        altered[pc] ^= 1
        reject(c=altered)
    remove = (0xbce, 0xc0c, 0x1745, 0x17c0)
    for end in remove:
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    tables, edges, rev, calls = graph
    extra = ((0xad1a, 0x14b8e), (0x30994, 0x3091a), (0x69bc, 0x188e0),
             (0x18f00, 0x18f90), (0x6ddc, 0x2e18a), (0x6e42, 0x6e3a))
    for target, bypass in extra:
        changed = rev.copy()
        assert bypass not in rev[target]
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    return len(edits)+len(remove)+len(extra)
