"""X44. Mesh indices and profile addresses on the reviewed linked images.

Called after solo_auto_finalxz. Keep its foreground ownership, interrupt,
frame, non-aliasing and ABI assumptions. Verify with assertions enabled.
"""
from hashlib import sha256

from solo_auto_finalxz import mem, previous, region, text, thermal, word, writers
from solo_qual_xzspill import caller_window


BODIES = (
    (0xd78c, 0xd7ca, "6e4f29908069cdd130a4f1e870c4000779a29321fb29d2dde9010240c52fbeae"),
    (0xd8ae, 0xd8cc, "60d39fde2ab30929ddb38be587bb233a6f087603053e08ee350b2101c340fce4"),
    (0x16a74, 0x16aa6, "cc3ff435cc4c024afa5b4e640cbb87598dbdafebdb1e97b98aacbe6ec8cef7ca"),
    (0x1ae1c, 0x1ae3e, "0ddcab3a02133d2639106e7dc180ad972657c86cfaf9462d015293fc0352f4f6"),
    (0x1ae3e, 0x1ae5c, "de92b8418ed8b1000c7dd4b19db8e9501f7d3719efa0c09c42ab34c8e4ade447"),
    (0x1bb58, 0x1bc34, "fcfa61367dc52ddc61b6d1fbd1416b03aaa0333202335eef1dd49a990bd841ca"),
    (0x1bf8e, 0x1c0b2, "0e82e0ccec05ceda3be08b450ca97415d92aaf0c0fed3d9ec43c09c231742c3c"),
    (0x1c0b2, 0x1c184, "e64432ae28107080fe3ede94d805b173850999cba96c65dbd83e2e6607069be5"),
    (0x1eb76, 0x1eb9e, "6d8b7b3e3f104f01910aeebda26cbdb785515dc7d22248ae6f440dc59b4c00e7"),
    (0x1eb9e, 0x1ebce, "e61efd55f6f8fb435ac8f7374e7a6dfe9591b936c93f9550038f1b1e1a7a17ba"),
    (0x24546, 0x24572, "0a445a3844790919cb16fb738b81356aa862c7c17ddb0287cf8834b229962cd4"),
    (0x29aae, 0x29b4a, "66852eeb18215ccefb213bddec9e5c89ab31ffa4a0f4b1bd3a9d1fb8fd0b0325"),
    (0x321e6, 0x32250, "67732bb2c1b8cfdde44486baa9d3d8cf6f5fc8a37d3e5cce247b57cb5628dce4"),
    (0x1563a, 0x156ae, "aebc45a09ae9456b50ebe1ad8ca6409c8d9de9288d38dcd0ca6d29384e9d158a"),
    (0x1e3f8, 0x1e43c, "5e591cb0f127c67acbf7340f9cd39e6956c6dc72ecaf5754372e7eb6d72fd6ac"),
    (0x1e102, 0x1e258, "7bddaaa1bd0029dfc80c77f66e3d332ac35f3365200e6f724ee2a1c8987dcf47"),
    (0x1ecac, 0x1ede6, "8d40c57735753e3039b211360d9a6476287de6ea791bb66f5139579f65703d75"),
    (0x1e270, 0x1e3f8, "9b99aebfdd19d5cd77d893ee50972a20663d59b4d4dc7e02c0b730c274c8e36e"),
    (0x1f852, 0x1fcb6, "eda92567850d35f83aeb39f8a353ab676544a1ac62b335583c8454111960609d"),
    (0x716a, 0x71a2, "79acc82389bb51edc0eeb560a0bbd030884ccd11cbc0a3aac7c6e50d30add4b5"),
    (0x3c228, 0x3c250, "90387627bc91fd8f3cf847061caa5b178777e10e15dab7cf7acce6325edef02d"),
    (0x3bc44, 0x3bc62, "12a2c601533162e064b9984bc633bda8734f7dd08884b97e272a8ca3b4513e5c"),
    (0x29b4a, 0x29e6a, "72cc90e530375f6dd07572dbe9ed86b0c301ad4bd6a5a028af361655e5360b76"),
    (0x28088, 0x280b2, "cae323408783929797a5274b6cb5978e562fcf3e8e23b542db98d6c6c556dd6a"),
    (0x38076, 0x3809e, "f1530ead22c2ec6c29bea2e343af46fcfd644c5af372497846ef4a321ee865b0"),
    (0x1d4b2, 0x1d542, "fd659b12fe60c51ac613e55b4af8ff5c044d9fc480bacd749584290f606fb5a1"),
    (0x8488, 0x8542, "b1ba177ca371d7953df39e98ef1b09bcbd5643ed0e2d53b01c2d0964c6cf127f"),
    (0x72ba, 0x7434, "c13697f87e6d42497894cc0a66640c3122a8c266a27684a36290eaa096405cc7"),
    (0xa4e2, 0xa57c, "4c0d2f278e4b2004d38dc93f6e0d8b94b391d6cc785b3adcfa64e8357be9ade6"),
)
MESH = previous.obj(0xaa3, 288)
INDEX = range(12)
AXIS = range(1, 12)
GRID = {24*x + 2*y for x in AXIS for y in AXIS}
HEAD = {n*stride for n in AXIS for stride in (2, 24)}
EXTENT = [(0xaa3, 0xbc3, 2)]


def dispatch(code, graph):
    # Both jump tables leave the function to use linker trampolines.
    tables, edges, rev, _ = graph
    body = code[0x24802:0x24b7c]+code[0x24ba6:0x256d0]+code[0x256e4:0x269f4]
    assert sha256(body).hexdigest() == (
        "66a53cc2225f098d09bea71cd29aebcf68ae8ab25759c0ee60914f12210c08c9")
    arms = {}
    for jump, targets in (
            (0x24b78, (0x24c32, 0x24ca4, 0x24cb2, 0x24d30, 0x24d76, 0x24e2a, 0x24f4c,
                       0x24fe8, 0x24ff2, 0x24ffc, 0x2503e, 0x25048, 0x25056, 0x2505c,
                       0x25072, 0x24bac, 0x25266, 0x252ae, 0x252b2, 0x254ae, 0x2552e)),
            (0x256cc, (0x256e4, 0x2575e, 0x257a2, 0x25852, 0x25864, 0x258aa, 0x258d2,
                       0x25912, 0x2643a, 0x264b2))):
        assert edges[jump] == set(tables[jump])
        for i, (stub, dest) in enumerate(zip(tables[jump], targets, strict=True)):
            assert 2*word(code, jump+4+2*i) == stub
            assert word(code, stub) == 0x940d and 0x20000+2*word(code, stub+2) == dest
            assert rev[stub] == {jump} and edges[stub] == {dest}
            arms[dest] = {stub}
    body = set(range(0x24802, 0x269f4, 2)) & edges.keys()
    for pc in body - {0x24802}:
        assert rev[pc] - body == arms.get(pc, set()), hex(pc)
    thermal.incoming(graph, 0x24802, {0x32222})
    thermal.incoming(graph, 0x1bb58, {0x1c148, 0x250b4})
    thermal.incoming(graph, 0x1bf8e, {0x250c6}, {0x1c170})
    thermal.incoming(graph, 0x1c0b2, {0x25056}, {0xd7bc})
    thermal.incoming(graph, 0xd78c, {0x25042})
    thermal.incoming(graph, 0x1d4b2, {0x256b0})
    thermal.incoming(graph, 0x1eb76, {0x1d528, 0x2572a, 0x26854}, {0x24566})
    thermal.incoming(graph, 0x1eb9e, {0x24562, 0x24b04})


def bounds(code, graph, interrupts):
    _, edges, rev, calls = graph
    # Foreground STS writers for the heat-bed phase, coordinates, abort,
    # retry budget/request, dispatch lock and the two mesh maxima.
    expected = {
        0x907: {0x156aa, 0x1c084, 0x1c098, 0x1c17a, 0x24a78, 0x24b5e,
                0x24c6c, 0x24d12, 0x24fe2, 0x2502e},
        0x918: {0x24de0, 0x24ed8, 0x25244},
        0x919: {0x24de4, 0x1c04c, 0x25248},
        0x91d: {0x1569c, 0x16a96, 0x1d4be, 0x24a80, 0x29b2c},
        0x91e: {0x156a0, 0x16a9a, 0x1ae32, 0x2504a, 0x254a2, 0x25854, 0x29b30},
        0x91f: {0x156a4, 0x16a9e, 0x1ae1c, 0x1ae50, 0x24b50, 0x2504e, 0x254a6, 0x25858, 0x29b34},
        0x920: {0x3221c, 0x32226},
        0xbc3: {0x1e410, 0x1bc20, 0x1fb50},
        0xbc4: {0x1e40c, 0x1bc2c, 0x1fb58},
    }
    found = writers(code, graph, interrupts, expected)
    for addr, pcs in expected.items():
        assert {pc for pc in found if word(code, pc+2) == addr} == pcs, hex(addr)

    # Guard against reentry. A discard under the lock is deferred.
    # An unlocked discard clears the heat-bed phase before both resets.
    region(graph, 0x321f0, 0x32222)
    assert edges[0x321ec] == {0x321ee, 0x321f0}
    assert edges[0x2454a] == {0x2454c, 0x2454e}
    assert calls[0x24562] == 0x1eb9e
    # Reset during Z-only work requires inactive heat-bed phase.
    region(graph, 0x29ab6, 0x29b2c)
    for pc in (0x256b0, 0x2572a, 0x26854, 0x25854):
        region(graph, 0x24a60, pc)

    # Restart enters phase 1 with no retry. In phases 1..5 no retry
    # budget can be armed. consumeRetry decrements only a positive value.
    region(graph, 0x15640, 0x156aa)
    assert edges[0x1ae2e] == {0x1ae30, 0x1ae3a}
    assert edges[0x1ae4c] == {0x1ae4e, 0x1ae56}
    assert rev[0x24c6c] == {0x24c6a, 0x24cb0, 0x24d74, 0x24e28, 0x24e74,
                            0x25054, 0x25070, 0x25264, 0x252ac, 0x252b0, 0x2552c}
    for arm, publish in ((0x24c32, 0x24c6a), (0x24ca4, 0x24cb0), (0x24cb2, 0x24d12),
                         (0x24d30, 0x24d74), (0x24d76, 0x24de4)):
        region(graph, arm, publish)
    assert rev[0x24e26] == {0x24e22, 0x24f36}
    assert word(code, 0x24dda) == 0xe081  # X=Y=1 before phase 7

    # Invalid increments publish reason 8, then exit immediately.
    # requestAbort only replaces a nonzero reason with a retreat-only
    # reason (13, 17, 18 or 21). Next tick aborts before the switch.
    assert edges[0x24ede] == {0x24ee0, 0x24ee8}
    assert edges[0x1c052] == {0x1c054, 0x1c096}
    assert edges[0x1c062] == {0x16a74} and calls[0x24ee2] == 0x16a74
    assert all(edges[pc] == {0x24c70} for pc in (0x24ee6, 0x25046, 0x2505a, 0x250ca))
    assert edges[0x24a72] == {0x24a74, 0x24a76}
    for pc in (0x24b78, 0x24fdc, 0x25042, 0x25056, 0x250b4, 0x24c06):
        region(graph, 0x24a74, pc)
    assert calls[0x16a82] == calls[0x16a8e] == 0xd8ae
    assert rev[0x16a96] == {0x16a7e, 0x16a92}

    # Inductive mesh bound. BSS and clearWorking set both maxima to
    # zero. The loader checks both header bytes before publication.
    for pc in (0x1e410, 0x1e40c):
        mem.direct.zero(code, graph, pc)
    assert edges[0x1faec] == {0x1faee, 0x1faf0}
    assert edges[0x1faf4] == {0x1faf6, 0x1faf8}
    assert caller_window(code, graph, 0x1faaa, 94, 11) == (94, 119, 11)
    assert caller_window(code, graph, 0x1fb18, 1, 4) == (1, 119, 4)
    for pc in (0x1fb50, 0x1fb58):
        region(graph, 0x1faec, pc)
        region(graph, 0x1faf8, pc)
        for reg, init in ((8, 0x1faae), (9, 0x1fab0)):
            assert mem.axis.origins(code, graph, pc, reg) == {init}
    # recordPoint raises maxima only to its admitted X and Y. The
    # revisit path copies its loop counters unchanged on a hit.
    assert rev[0x24bc4] == {0x24bc2, 0x25260} and rev[0x24be6] == {0x24be4, 0x24c30}
    for reg, init in ((7, 0x24bc2), (8, 0x24bb0), (9, 0x24bac)):
        assert mem.axis.origins(code, graph, 0x24c06, reg) == {init}
    for pc in (0x24c06, 0x25244, 0x25248):
        region(graph, 0x24bca, pc)
        region(graph, 0x24bec, pc)
    for old in INDEX:
        for delta in range(256):
            new = (old + delta) & 255
            if new < 12:
                assert new in INDEX and max(old, new) in INDEX
        assert set(range(1, old+1)) <= set(AXIS)


def grid(code, graph, out):
    _, edges, rev, calls = graph
    # Fill loops: 11 columns starting at 0xabb and 11 rows per column.
    assert rev[0x24df6] == {0x24df4, 0x24e18} and rev[0x24dfa] == {0x24df8, 0x24e0e}
    assert {0xabb+24*i+2*j for i in range(11) for j in AXIS} == {0xaa3+d for d in GRID}
    out.add(0x24e04, MESH, GRID, 2)
    out.add(0x24c06, MESH, GRID, 2)
    # Include the zero coordinate for checked increments, even though
    # the usual traversal starts at one. Both results stay in the array.
    out.add(0x24fdc, MESH, range(0, 288, 24), 2)
    out.add(0x1bbfe, MESH, range(0, 288, 2), 2)
    # Raw-grid check, extrema and in-place normalization. Both local
    # limits must independently pass the unsigned subtraction test.
    assert {n for n in range(256) if ((n-2) & 255) < 10} == set(range(2, 12))
    assert edges[0x252e8] == {0x252ea, 0x25300} and edges[0x25316] == {0x25318, 0x2532e}
    assert calls[0x25416] == calls[0x25470] == 0x7a36 and word(code, 0x7a36) == 0x9508
    for top, enter, back in ((0x2532e, 0x25316, 0x2535e), (0x25332, 0x25330, 0x25354),
                             (0x25402, 0x253f2, 0x2543e), (0x25408, 0x25406, 0x25432),
                             (0x25462, 0x25460, 0x25492), (0x25468, 0x25466, 0x25486)):
        assert rev[top] == {enter, back}
    for pc in (0x2533c, 0x25412, 0x2546a, 0x2547e):
        region(graph, 0x25300, pc)
        for reg, load in ((16, 0x25300), (17, 0x252de)):
            assert mem.axis.origins(code, graph, pc, reg) == {load}
        out.add(pc, MESH, GRID, 2)


def profile(code, graph, out):
    _, edges, rev, calls = graph
    thermal.incoming(graph, 0x1e270, {0x1f9d6, 0x253da})
    assert rev[0x1e2c0] == {0x1e2be, 0x1e386} and rev[0x1e2ee] == {0x1e2ec, 0x1e3f6}
    out.add(0x1e330, MESH, range(24, 288, 24), 2)
    out.add(0x1e3a0, MESH, range(2, 24, 2), 2)
    assert rev[0x1f9ea] == {0x1f9e8, 0x1fa68} and rev[0x1f9f6] == {0x1f9f4, 0x1fa22}
    region(graph, 0x1f9c6, 0x1fa08)
    out.add(0x1fa08, MESH, GRID, 2)

    # The loader recalculates x+y+x*y with current extents, rejects
    # larger/equal positions, then indexes the very same X and Y.
    assert calls[0x1fc64] == 0x3bc44 and calls[0x1fc8c] == 0x716a
    assert calls[0x7194] == 0x3c228
    region(graph, 0x1fc32, 0x1fcac)
    region(graph, 0x1fc88, 0x1fcac)
    offsets = set()
    for x in INDEX:
        for y in INDEX:
            for n in range(x+y+x*y):
                if n < x:
                    col, row = n+1, 0
                elif n < x+y:
                    col, row = 0, n-x+1
                else:
                    assert y
                    col, row = divmod(n-x-y, y)
                    col, row = col+1, row+1
                assert 0 <= col <= x and 0 <= row <= y
                offsets.add(24*col+2*row)
    assert offsets == HEAD | GRID
    out.add(0x1fcac, MESH, offsets, 2)

    # Selector tests each byte of the first window, stopping before Y+9.
    assert rev[0xa524] == {0xa522, 0xa52e}
    assert caller_window(code, graph, 0xa51a, 1, 8) == (1, 16, 8)
    out.add(0xa524, [(-0xa4e2, 1, 8)], repeat=8)


def interpolation(code, graph, out):
    _, edges, rev, _ = graph
    thermal.incoming(graph, 0x1e102, {0x1ece2, 0x1ecf0})
    for call, offset in ((0x1ece2, 11), (0x1ecf0, 1)):
        assert caller_window(code, graph, call, offset, 10) == (offset, 20, 10)
    out.four(0x1e140, previous.obj(0x489, 16), (0, 4))
    out.add(0x1e18e, EXTENT, (0, 1))
    # Indices start at 2. A skipped loop writes (1,1), an exhausted
    # loop writes (last,last), a hit writes (current-1,current).
    assert rev[0x1e192] == {0x1e190, 0x1e23e} and rev[0x1e242] == {0x1e19a, 0x1e240}
    assert rev[0x1e1b6] == {0x1e1b4, 0x1e236}
    region(graph, 0x1e19c, 0x1e1b6)
    out.add(0x1e1b6, MESH, HEAD-{2, 24}, 2)
    for limit in INDEX:
        i = 2
        while i <= limit:
            assert i-1 in AXIS and i in AXIS
            i += 1
        assert i-1 in AXIS
    for pc in (0x1ed12, 0x1ed3c, 0x1ed70, 0x1ed92):
        out.add(pc, MESH, GRID, 2)


def neighborhood(code, graph, out):
    _, _, rev, _ = graph
    thermal.incoming(graph, 0x29b4a, {0x257b4, 0x257c8, 0x3808c})
    thermal.incoming(graph, 0x38076, {0xc2fa, 0xc316, 0xd0de})
    for pc, axis in ((0x257b4, 0), (0x257c8, 1), (0xc2fa, 0), (0xc316, 1), (0xd0de, 1)):
        assert rev[pc] == {pc-2} and word(code, pc-2) == 0xe080+axis
    for reg, start in ((12, 0x29b88), (13, 0x29b8a)):
        assert mem.axis.origins(code, graph, 0x29c18, reg) == {start}
    out.four(0x29b9a, previous.obj(0x80a, 12), (0, 4))
    out.add(0x29c18, EXTENT, (0, 1))
    thermal.incoming(graph, 0x28088, {0x29c3c, 0x29cae, 0x29cc4, 0x29cfc,
                                     0x29d2a, 0x29d36, 0x29d42, 0x29d4e})
    # First/last supports are a nonempty subsequence of 1..limit.
    # An explicit anchor is clamped. Automatic mode uses MUL high.
    assert rev[0x29c2e] == {0x29c2c, 0x29c70}
    assert rev[0x29ca8] == {0x29ca6, 0x29e3a, 0x29e3e, 0x29e42}
    region(graph, 0x29c86, 0x29d4e)
    for lo in AXIS:
        for hi in range(lo, 12):
            anchors = {lo + ((hi-lo+1)*v >> 8) for v in range(256)}
            anchors.update(max(lo, min(hi, v)) for v in range(1, 256))
            for anchor in anchors:
                assert lo <= anchor <= hi
                assert anchor == hi or anchor+1 in AXIS
                assert anchor == lo or anchor-1 in AXIS
    out.add(0x280a2, MESH, HEAD, 2)


def verify(code, graph, objects, interrupts, remaining, uses):
    for body in BODIES:
        text.block(code, graph, *body)
    out = previous.Targets(code, objects)
    dispatch(code, graph)
    bounds(code, graph, interrupts)
    grid(code, graph, out)
    profile(code, graph, out)
    interpolation(code, graph, out)
    neighborhood(code, graph, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (10, 37)
    return out.rows

def controls(code, graph, objects, interrupts, remaining, uses):
    def reject(c=code, obj=objects, cfg=graph, isr=interrupts):
        try:
            verify(c, cfg, obj, isr, remaining, uses)
        except AssertionError:
            return
        raise AssertionError("mutation accepted")

    # Fill and retry counts, index checks, abort dispatch, extents,
    # row stride, division, interpolation and selector sentinel.
    changes = ((0x24e0a, 0x308d), (0x1ae2e, 0), (0x24edc, 0x308d),
               (0x1c050, 0x308d), (0x24a72, 0), (0x1faea, 0x308d),
               (0x1faf2, 0x308d), (0x1bbec, 0xe02d), (0x1fc84, 0),
               (0x3c22c, 0xe150), (0x1e190, 0xe011), (0x29cb6, 0),
               (0xc314, 0xe082), (0xa520, 0x5f06))
    for p, op in changes:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for end in (0xbc2, 0xbc4, 0x490, 0x811):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    tables, edges, rev, calls = graph
    for target, bypass in ((0x24bc4, 0x24bbc), (0x25332, 0x2532e),
                           (0x1bb58, 0x24d10), (0x29ca8, 0x29c82)):
        changed = rev.copy()
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    reject(isr=interrupts | {0x1fb58})
    for pc in (0x24b7c, 0x256d0, tables[0x24b78][0]+2):
        altered = bytearray(code)
        altered[pc] ^= 1
        reject(c=altered)
    return len(changes)+12
