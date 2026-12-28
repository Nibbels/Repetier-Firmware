"""X44 #2997 and #1433, input and EventLog X/Z byte destinations.

Use both original ZIPs, Arduino then Native. Recompute the earlier
assignments. Retain the ABI, object, alias and interrupt assumptions.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_auto_memory as mem
import solo_auto_motion as previous
import solo_auto_thermal as thermal
import solo_qual_posttext as text
from solo_qual_xzspill import caller_window, irq, region, stable, st, straight, word


BODIES = (
    (0xd528, 0xd6c8, "c4d21c62df8c6abd445ffe1db775891d44dd1d311e782d27ba3c1c1bc84dce24"),
    (0xf4ac, 0x1037c, "10fd91a67cda94af2cc4b4dcec3b4bf380292949e49fbd198dd1274c404cfc43"),
    (0x333ea, 0x33406, "a8b7f242d3100ffa27c43a2ac853e1abe174a6b98148131901d3a643cbef6e29"),
    (0x33406, 0x334f8, "01ed71492fff0037e7f2b5f9ee66b3d2f9f4ea16df48d7a2799deff929b75a5b"),
    (0x33548, 0x33834, "ed22dd42e9f4862d8c3ac2291640ffd644ddacba9d1977fd074ee9e25525b57a"),
    (0x33834, 0x33904, "b436e6d5ee5b6ef051bde6deccd5c8653aac36b338d002604bdc43a6868c72f8"),
    (0x33904, 0x3394a, "3aec52154cc666850c57654c81254d2027e4b1090b3cde03e9af6eb94a0bc07c"),
    (0x3396a, 0x33b94, "ace0a53aba51091d16fce9b61c61466efccf850ecaa1f2c9264cf110b7c06db0"),
    (0x33cc6, 0x33d4c, "1766fd742a606fa6f4da105bd05824541536888e46aa4fe318bfa7ab8ef1f81b"),
    (0x33d4c, 0x341e8, "862afb97f035c65cef3e98d211d9b645ee65db5740674ecad8cd1ce092d09ffa"),
    (0x3bc2e, 0x3bc44, "5f36c3098fa327db49f5cb3bae4e8c2af158c7d0a6bfa56363448e913ff8501a"),
    (0x3bc44, 0x3bc62, "12a2c601533162e064b9984bc633bda8734f7dd08884b97e272a8ca3b4513e5c"),
    (0x17a88, 0x18e74, "ebaf868fdcdf4dfc0ce74ac065f0468e5699938789f67f8f4c9913c099661e9d"),
    (0x30ba4, 0x30bce, "c7047add38d971bdb38242f896cec7e057df0f8d2198f86341ce2caa5b3f0e9b"),
    (0x34ea6, 0x34eec, "b723f47b58b72f11afd329454666dacb5f4dc3155d66ad88ff5bfc5d3aff4b59"),
    (0x34eec, 0x34f4c, "c000b214fc78c0526671049822427f3461adced93bef68f879b874cd6be3302c"),
)

FRAME = [(0x724, 0x724, 101), (-0xd528, 1, 101)]
PAYLOAD = [(owner, base+5, size-5) for owner, base, size in FRAME]


def frames(code, graph, out):
    # Static frame at f772 and Y+1 at d6b8. Local state occupies
    # Y+102..110. Both append callers require old length below 96.
    text.receiver(code, graph)
    text.binary(code, graph)
    assert graph[1][0xd5d8] == {0xd5da, 0xd5dc}
    assert word(code, 0xd5d6) == 0x3680
    for pc in (0xd6b8, 0xd650):
        region(graph, 0xd5dc, pc)
    assert caller_window(code, graph, 0xd66a, 1, 110) == (1, 110, 110)
    assert caller_window(code, graph, 0xd6b8, 1, 101) == (1, 110, 101)
    for pc in (0x33c54, 0x33cac, 0x33cc2):
        out.add(pc, FRAME, range(int(pc == 0x33cac), 96))

    # Fast binary copy. n is the smaller of the remaining frame
    # bytes and remaining input, clamped to 96-old. Both <256.
    # An unsigned wrap of old_input+n cannot introduce extra copies.
    for old in range(96):
        for available in range(1, 256):
            n = min(available, 96-old)
            assert old+n <= 96 and 255-available+n <= 255
    out.add(0xd650, PAYLOAD[1:], range(1, 96))
    for pc in (0xd64e, 0xd6b2):
        # The high byte is explicitly cleared before subtracting 0xfada.
        out.add(pc, [(0x526, 0x526, 256)], range(256))

    thermal.incoming(graph, 0x33d4c, {0xd66a, 0x1017a})
    thermal.incoming(graph, 0x33cc6, {0xf9b0, 0x33dea})
    for pc in (0x33d9c, 0x33da4, 0x33dac, 0x33dd4, 0x33dde, 0x33de6,
               0x33e2a, 0x33e7a, 0x33e8e, 0x33e90, 0x34170, 0x3418e):
        out.add(pc, FRAME)
    # Binary length starts at 4 including the checksum. Success
    # requires equality with the new length, at most 96. Checksum
    # consumes min(remaining, 21) bytes and the two final bytes.
    for length in range(4, 97):
        n = length-2
        cursor = 0
        while cursor < n:
            cursor += min(n-cursor, 21)
        assert cursor == n and cursor+1 < 96
    out.add(0x33ce2, PAYLOAD, range(94))
    out.add(0x33d34, PAYLOAD, range(2, 95))
    out.add(0x33d3e, PAYLOAD, range(3, 96))
    for pc, offset in ((0x33e0c, 1), (0x33e10, 0), (0xf83e, 1), (0xf846, 0)):
        out.add(pc, PAYLOAD if pc > 0x10000 else PAYLOAD[:1], (2+offset, 4+offset, 5+offset))
    out.add(0x33e3a, PAYLOAD, (2, 4, 5, 6, 7))
    out.add(0x33e50, PAYLOAD, (4, 5, 6, 7))
    out.add(0xf890, FRAME[:1], range(95))


def binary(out):
    # Enumerate present N M G X Y Z E F T S P, version and text.
    # Bits 7, 13 and 14 do not change the byte count. V1 clears the
    # extension field at fcb0. V2 uses only the low eleven bits.
    # The complete mask is reloaded from the same command slot at fb30.
    rx = PAYLOAD[:1]
    starts = {}
    short, ends, extension = set(), set(), set()
    for v2 in (False, True):
        for has_text in (False, True):
            for mask in range(2048):
                pos = (4+has_text if v2 else 2) + 2*(mask & 1)
                for bit, pc in enumerate((0xfb06 if v2 else 0xfcd4, 0xfb26 if v2 else 0xfcf6,
                                          0xfd2c, 0xfb70, 0xfb98, 0xfbc0, 0xfbe8, 0xfc10,
                                          0xfc2c, 0xfc54), 1):
                    if mask & (1 << bit):
                        width = (1+v2 if bit <= 2 else 1 if bit == 8 else 4)
                        starts.setdefault((pc, width), set()).add(pos)
                        pos += width
                    if bit == 2:
                        early = pos
                if v2:
                    extension.add(pos)
                # Length cannot wrap even before the extension mask
                # check. NUL on M117 can precede the regular text end.
                assert pos+4*16+79+2 < 256
                if not has_text:
                    continue
                for count in range(12 if v2 else 1):
                    end = pos+4*count
                    hi = min(79, 94-end) if v2 else 16
                    lo = 0 if v2 else 16
                    assert early <= end and end+hi+2 <= 96
                    ends.update(range(end+lo, end+hi+1))
                    if mask & 2:
                        short.update(range(early+lo, early+hi+1))
    for (pc, width), offsets in starts.items():
        out.add(pc, rx, offsets, width)
    out.add(0xfc94, rx, extension, repeat=4)
    for pc, offsets in ((0xfd10, short), (0xfd5e, ends)):
        assert max(offsets) == (90 if pc == 0xfd10 else 94)
        out.add(pc, rx, offsets)


def ascii_input(code, graph, out):
    # Only ASCII append success reaches these walkers. It stores a
    # NUL at old length 1..95. M117 can only shorten that string.
    # All callers of the shared readers must supply one of the two
    # frames. 333ea also has a local tail loop at 33402.
    for root, callers in (
            (0x33406, {0x335d6, 0x3379a, 0x33f12, 0x33fc0, 0x340a8}),
            (0x33548, {0x5494, 0x34006}),
            (0x33834, {0x523c, 0x526e, 0x52bc, 0x539c, 0x53ba, 0x53d0, 0x542c, 0x33f6a, 0x34064}),
            (0x33904, {0x532e, 0x5344, 0x535a, 0x5370, 0x5386, 0x53f8}),
            (0x3396a, {0xf8a4, 0x34194})):
        thermal.incoming(graph, root, callers)
    thermal.incoming(graph, 0x333ea, {0x3341a, 0x33598, 0x335fa, 0x336b4, 0x33ef0,
                                    0x33f36, 0x33fe2, 0x340d2}, {0x33402})
    assert graph[2][0x5148] == {0x5146, 0x522a}
    # r9:r8 is current, r17:r16 next. Only non-NUL bytes reach
    # dispatch. M117 digits, spaces and text advance only on nonzero.
    for pc in (0x5150, 0x52e2, 0x52f6, 0x5302, 0x530e, 0x543a, 0x3391a):
        out.add(pc, PAYLOAD[:1], range(96))
    # Sign, digits, exponent, dot, whitespace, command and '*' each
    # advance after a nonzero test. Lookahead Z+1 follows a digit,
    # an exponent or a sign. 3377a rereads the already scanned range.
    for pc in (0x333f0, 0x33422, 0x3343a, 0x33476, 0x334b6,
               0x335a0, 0x33602, 0x3365c, 0x336bc, 0x336d2, 0x3370c,
               0x33726, 0x33736, 0x3374a, 0x33756, 0x3377a, 0x3383e,
               0x33860, 0x338bc, 0x338d4, 0x33ef8, 0x33f3e, 0x33f8a,
               0x33fea, 0x34028, 0x340da):
        out.add(pc, PAYLOAD, range(95 if pc in (0x334b6, 0x33736, 0x33860) else 96))
    # ResendEnvelope::ascii receives length minus NUL. The initial
    # spaces, N, digits, star scan and checksum use indices <r15.
    # The multiply pair at 3bc2e/3bc44 preserves r31:r30 and r1=0.
    for pc in (0x33994, 0x339a4, 0x339ba, 0x339d8, 0x339fe, 0x33a40,
               0x33a52, 0x33a6e, 0x33a8e, 0x33ab6, 0x33ae8, 0x33afa,
               0x33b0a, 0x33b84):
        out.add(pc, PAYLOAD, range(95))


def events(code, graph, out):
    _, edges, rev, calls = graph
    thermal.incoming(graph, 0x17a88, {0x8bcc, 0x363b0}, {0x8bfa})
    for pc in (0x8bcc, 0x8bfa, 0x363b0):
        straight(code, rev, pc-4, '8ee998e0'+('0c9444bd' if pc == 0x8bfa else '0e9444bd'))
    # The retained ledger argument is passed to the selector.
    # Return is zero, ledger, or ledger+35. Zero exits at 17fa8.
    for reg in (16, 17):
        assert mem.axis.origins(code, graph, 0x17f9e, reg) == {0x17ab2}
    assert calls[0x17fa0] == 0x30ba4
    assert edges[0x17fa6] == {0x17fa8, 0x17faa}
    slots = [(0x89e, 0x89e+35*i, 35) for i in range(2)]
    assert caller_window(code, graph, 0x17fb8, 66, 2) == (66, 78, 2)
    # The output int& is Y+1..2, separate from the record at Y+66.
    for root, callers in ((0x34ea6, {0x17fb8, 0x181ca}),
                          (0x34eec, {0x1806e, 0x18156, 0x18174, 0x1818e, 0x181a8})):
        thermal.incoming(graph, root, callers)
        for pc in callers:
            assert code[pc-6:pc] == bytes.fromhex("ce018e5b9f4f")
            stable(code, graph, 0x17fb0, pc, 66, 2)
    stable(code, graph, 0x17fb0, 0x17fd0, 66, 2)
    for pc in (0x34eac, 0x34ec0, 0x34f0a, 0x34f1c, 0x34f2c, 0x34f3c):
        out.add(pc, slots)
    for pc in (0x34f10, 0x34f22, 0x34f32, 0x34f42):
        out.four(pc, slots)
    # X is restored after reading valid bits at +31 and +32.
    for pc, offset, count in (
            (0x17fde, 31, 2), (0x17fe8, 0, 4), (0x1802a, 31, 2), (0x18040, 4, 4),
            (0x180a0, 31, 1), (0x180aa, 24, 2), (0x180e4, 31, 1), (0x180ee, 26, 1),
            (0x180f4, 31, 1), (0x180fe, 27, 1), (0x18104, 31, 2), (0x18110, 28, 1),
            (0x18116, 31, 2), (0x18122, 29, 1), (0x18128, 31, 1), (0x18132, 30, 1),
            (0x1813e, 31, 2)):
        out.add(pc, slots, (offset,), count)
    # Two independent serializers write exactly 26 bytes each to
    # history. First Z+, then X+ carried by the preserved r15:r14.
    assert rev[0x17f30] == {0x17f2e, 0x17f5e}
    assert rev[0x17fce] == {0x17fcc, 0x1801a}
    for reg, origins in enumerate(({0x17fc4, 0x18010}, {0x17fc8, 0x18010},
                                   {0x17fcc, 0x18012}, {0x17fca, 0x18014}), 14):
        assert mem.axis.origins(code, graph, 0x1800e, reg) == origins
    for pc in (0x17f54, 0x1800e):
        out.add(pc, [(0x170a, 0x17a7, 26)], repeat=26)


DISPLAY = (
    (0x1e6a0, 0x1e8a0, "511458ef4bd579d64223c50a983d86d75fe5a22c88b7d94963a7c344406c442f"),
    (0x303be, 0x305c0, "e36178ca1ff6337ba7782deb8ba58ea5929ab09875625ea7bf0dbce751716896"),
    (0x30380, 0x303be, "d4409c89ca97293e1603cd7934dc59dfcb5a3f9822ce61cafcccce7ba716fcb5"),
    (0x1e62e, 0x1e640, "cda320d5998b0db96a98fd25d934a7a513d1a6cb2b7f605b6b65bea21c81280f"),
    (0x1e5f0, 0x1e62e, "5255926585c1f6bc3a7e9b0f311114205c8b16a2957b464211f29a4d6a26a5d8"),
    (0x148f2, 0x14b7a, "febfc33a27ab11fee3df7725f5d96d08ad7d553642fc771013cd0c92ee88997f"),
    (0x15700, 0x15da2, "ce0d9abcef665ee9291a7640115e2ddb03580f4ae44cd0c46083d48f358ced9e"),
    (0x30728, 0x309de, "5ec99df3fd20931e22d49bb2716cb62ce41148ef8c6aca67828e96be9fe543b2"),
    (0x2efc0, 0x2f002, "e556a77f85ad236ce03f0e24c6364191d91f36f11191d7f6a2318c8dd0bc2022"),
    (0x14bbc, 0x15700, "c9aa20592931f4c1b6dbc24b030eb1abbe4e456c73747dc0fed280d5d70be6a5"),
    (0x169f6, 0x16a74, "de8a4289597ab8e9cdadd605a3dd746426fb5e842c746ebcc09221f7a0f8df3e"),
    (0x305c0, 0x30728, "2e8a23b9467f9e26477cd801cd09e68083e5a1e5b78e60731eae6fd3b191c418"),
    (0x15da2, 0x16952, "c07124fbd9ab6647574589481d4a2d3a0719b4f7a8ceeba92fe597df6309b70f"),
    (0x13c28, 0x148f2, "350e740d62cb769c5a68a949973aaf3a58497bfb5450ed9ad7f1d2feeaa94c30"),
    (0x2f002, 0x30366, "f557706b7f905c02b0fcbf0e168693d1c65bf59845de9b226c4c793d15dc1d79"),
)
UID = [(0xbce, 0xbce, 149)]


def menus(code, graph, interrupts, out):
    # The menu level starts at zero in BSS. Only exit, push and
    # escape publish a new level. The push guard precedes two possible
    # calls, which can reset the level, but cannot push another menu.
    _, edges, rev, _ = graph
    writers = {p for p in set(edges) | interrupts if word(code, p) & 0xfe0f == 0x9200
               and word(code, p+2) == 0xbd0}
    assert writers == {0x1e612, 0x1e846, 0x303a6} and not writers & interrupts
    assert out.objects[0xbd0][:2] == (0xbce, 149)
    mem.direct.zero(code, graph, 0x1e612)
    before = region(graph, 0x1e6f8, 0x1e840)
    assert (before | text.transitive(graph, before)) & writers == {0x1e612}
    assert edges[0x1e6f6] == {0x1e6dc, 0x1e6f8}
    assert rev[0x303a4] == {0x3039e, 0x303a0, 0x303ba}
    assert edges[0x303b8] == {0x303ba, 0x303bc}
    levels = {0}
    for _ in range(6):
        levels |= {n+1 for n in levels if n != 5} | {n-1 for n in levels if n}
    assert levels == set(range(6))
    # UID + 9 + 2*n is a two-byte menu pointer. The two walks
    # down to earlier levels stop at level zero or one respectively.
    for pc in (0x1e6c6, 0x3047c, 0x1499c, 0x15952, 0x159ee, 0x16a32,
               0x3077a, 0x15edc, 0x30658):
        out.add(pc, UID, range(0, 12, 2), 2)
    assert rev[0x2efd0] == {0x2efce, 0x2effc}
    out.add(0x2efd4, UID, range(13, 22, 2), 2)
    out.add(0x30404, UID, range(5, 9))
    out.add(0x1e87e, UID, range(12, 21, 2), 2)
    for pc in (0x1e888, 0x1e88a):
        out.add(pc, UID, range(1, 6))
    # Six separate bytes each for position and top. Visibility
    # and selection change their contents, not their addresses.
    for pc in (0x304b4, 0x304c4, 0x3051c, 0x30520, 0x3053c, 0x30540,
               0x1497c, 0x149e0, 0x149f0, 0x149f4, 0x14a16, 0x14a58, 0x30700):
        out.add(pc, UID, range(3, 9))
    for pc in (0x1498c, 0x14a30, 0x159ce, 0x159de, 0x30546, 0x3054c, 0x3057e, 0x30594, 0x30602):
        out.add(pc, UID, levels)
    for pc in (0x304f6, 0x30552, 0x3059a):
        out.add(pc, UID, range(21, 27))


def display(code, graph, out):
    obj = previous.obj
    # Reuse the pinned table and heater IDs from the thermal pass.
    table = obj(0x4a4, 4)
    regs = [(0x2a1, 0x2be, 65), (0x358, 0x358, 65)]
    for pc in (0x141de, 0x15bb6, 0x2f202):
        out.add(pc, table, (0, 2), 2)
    for pc in (0x2f20e, 0x2fd5a, 0x2fd6c, 0x2fd88, 0x2fd9c):
        out.add(pc, regs)
    for reg, init in ((16, 0x141de), (17, 0x141e0)):
        assert mem.axis.origins(code, graph, 0x14294, reg) == {init}
    out.four(0x14204, regs)
    out.four(0x14298, regs, (10,))
    out.add(0x2fb42, obj(0x7ec, 4), (1,))
    # Two preheat profiles, first two bytes then two 16-bit words.
    for reg, sources in ((16, {0x1403a, 0x1404a}), (17, {0x1403c, 0x14048})):
        for pc in (0x1405c, 0x140b2, 0x140d2, 0x148d6):
            assert mem.axis.origins(code, graph, pc, reg) == sources
    for pc in (0x14062, 0x140b8, 0x15506, 0x2f53a):
        out.add(pc, obj(0x33b, 6), (0, 1))
    for pc in (0x140de, 0x148e2, 0x15516, 0x2f548):
        out.add(pc, obj(0x33b, 6), (2, 4), 2)
    # Commands 0x692..0x696 exclude the fifth index. 0x7d0..2
    # produce indices 2..4 by adding 0x32 to the low byte.
    region(graph, 0x13c6c, 0x14742)
    region(graph, 0x14d7e, 0x154e0)
    out.add(0x14742, obj(0x7f5, 5), range(4))
    for pc in (0x154d0, 0x154e0):
        out.add(pc, obj(0x7fa, 5), range(2, 5))
    out.add(0x2fb0e, obj(0x7fa, 5), (3, 4))
    # Decimal subscript 0..3, Cartesian letter 0..2, or XY.
    assert graph[2][0x2f2da] == {0x2f2d6}
    for reg, init in ((16, 0x2f2da), (17, 0x2f2dc)):
        assert mem.axis.origins(code, graph, 0x2f362, reg) == {init}
    out.four(0x2f370, [(0xbce, 0xc14, 16)], range(0, 16, 4))
    out.four(0x2f38a, obj(0x27e, 16), range(0, 16, 4))
    out.four(0x2fb88, obj(0x27e, 16), (0, 4))
    out.four(0x3001a, obj(0x7ca, 16), (0, 4))
    out.four(0x2f582, obj(0x31b, 16)+obj(0x32b, 16), (0, 4, 8))
    out.four(0x2f6f0, obj(0x2ff, 12)+obj(0x30b, 16), (0, 4, 8))
    # The column is checked before each read and incremented once.
    assert graph[2][0x2f99a] == {0x2f998, 0x2f9be}
    for pc in (0x2f9a4, 0x2f9b4):
        out.add(pc, [(0xbce, 0xc3b, 21)], range(20))


def extension(code, graph, out):
    text.block(code, graph, 0x3809e, 0x387be,
               "9e01f69506588f12773ec1bdc285083f1a52b1ff09058b76765a22b0f7d8aaa8")
    # Earlier queue check proves Y+1 and Y+2 are indices 0..39.
    # Four iterations, independent of the stored primary axis.
    for pc, reg, origins in (
            (0x38320, 17, {0x380f6}), (0x38320, 16, {0x38230}), (0x38344, 10, {0x38118}),
            (0x3838a, 16, {0x38350, 0x3851a}), (0x3838a, 17, {0x3834e, 0x3851c}),
            (0x38372, 12, {0x38234}), (0x3837c, 14, {0x3825e})):
        assert mem.axis.origins(code, graph, pc, reg) == origins
    assert graph[2][0x3838a] == {0x38388, 0x3853c}
    stable(code, graph, 0x3832e, 0x383d2, 4, 2, (0x38526, 0x38528))
    stable(code, graph, 0x38336, 0x3841a, 6, 2, (0x38532, 0x38534))
    stable(code, graph, 0x3834c, 0x383d2, 40, 4)
    stable(code, graph, 0x38384, 0x384a4, 52, 4)
    for left in range(40):
        right = (left+1) % 40
        for axis in range(4):
            first = 0xc67+65*left+4*axis
            # MULSU 0xbf by the unsigned previous index means -65*left.
            second = (first-65*left+65*right) & 0xffff
            assert second == previous.QUEUE[right][1]+4+4*axis
    for pc in (0x383b6, 0x383e6):
        out.four(pc, previous.QUEUE, range(4, 20, 4))
    out.four(0x3841e, previous.obj(0x27e, 16), range(0, 16, 4))
    for pc in (0x384a8, 0x384b0):
        out.add(pc, previous.QUEUE, (52,), 2)


def verify(code, graph, objects, interrupts, remaining, uses):
    for body in BODIES+DISPLAY:
        text.block(code, graph, *body)
    out = previous.Targets(code, objects)
    frames(code, graph, out)
    binary(out)
    ascii_input(code, graph, out)
    events(code, graph, out)
    menus(code, graph, interrupts, out)
    display(code, graph, out)
    extension(code, graph, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (25, 269)
    return out.rows


def controls(code, graph, objects, interrupts, remaining, uses):
    def reject(c=code, obj=objects, cfg=graph):
        try:
            verify(c, cfg, obj, interrupts, remaining, uses)
        except AssertionError:
            return
        raise AssertionError("mutation accepted")

    # Local bound, append displacement, binary text cap, checksum
    # loop, ASCII lookahead, serializer counts, record selector,
    # ledger argument and spill, push limit, profile, axis and loop.
    changes = ((0xd5d6, 0x3681), (0x33c54, 0x8366), (0x33c12, 0x3591),
               (0x33cda, 0xe146), (0x33736, 0x8182), (0x17f5a, 0x312b),
               (0x18016, 0x310b), (0x30bc4, 0x9684), (0x8bc8, 0xe98f),
               (0x17fae, 0xaf8d), (0x1e6f4, 0x3026), (0x1403a, 0xe002),
               (0x2f2d4, 0x3085), (0x38536, 0x3005))
    for p, op in changes:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for end in (0x729+95, 0x89e+69, 0x17a7+25, 0x33b+5, 0x27e+15):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    tables, edges, rev, calls = graph
    for target, bypass in ((0x3396a, 0xd66a), (0x34eec, 0x17a88),
                           (0x1e840, 0x303a6), (0x3838a, 0x3834c)):
        changed = rev.copy()
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    return len(changes)+9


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
        rows = verify(code, graph, objects, interrupts, remaining, uses)
        tests = controls(code, graph, objects, interrupts, remaining, uses)
        left = remaining-rows.keys()
        assert mem.counts(code, left) == (63, 330)
        results.append((rows, left))
        print("X44_REST", path.name, mem.counts(code, rows), "controls", tests,
              "remaining", mem.counts(code, left), flush=True)
    assert results[0] == results[1]
    print("X44_REST_BOTH writes=25 reads=269 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
