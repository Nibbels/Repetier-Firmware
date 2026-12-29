"""X44. TWI transfer ownership, profile buffers and pressure samples.

Run through solo_auto_inventory after solo_auto_finalxz. The same
allocation, live caller, non-aliasing and interrupt assumptions apply.
"""
from solo_auto_finalxz import SCAN, mem, previous, region, text, thermal, word, writers
from solo_qual_xzspill import caller_window, sources, stable


BODIES = (
    (0x1bc34, 0x1bf8e, "5672f3eac31253774c9e0c25190987e9194f9f536a0ac7505ccc3e8d7441a3c8"),
    (0x19a48, 0x19d5e, "d6b043754da994937bae434f6e5b0ddb51b6c45571f2691a8694b3d157f7d878"),
    (0x1b9ee, 0x1bb58, "693ad2f55f1c24c7141bb88436e7ebd2d7120d6e5829026fc8849b788e5fe18b"),
    (0x1eab0, 0x1eb22, "825339fc12ee18720a2f36093cfc110f451f8bb929981e75800da513ab4da668"),
    (0x1cade, 0x1cae6, "8e569dce43fc994c839b465e7a93c91d747756453ab03a6876159dc812c6cf29"),
    (0x1caee, 0x1cb00, "c31155ac9d734f8b79844224a332354761fbe9f9dc21a33c7463e882b9c14063"),
    (0x19d5e, 0x19ece, "71841354040ae661e9aae32cc0ee95770b22bb662e052ae517adb0ad4f66da59"),
    (0x2484a, 0x24854, "c6fe12f8fa569c1f784dafdf0411f8b747727a07c4ddbab4802b314b1507ebcb"),
    (0xa57c, 0xa5ec, "00880b59d28cd949cb878104bf76deb7dc85d6cc592332ae18176a4524f8ddb6"),
    (0x11720, 0x1176e, "8182a81115652f48293314d9495cb34d77e1ce8c72f8601153398d28bb5da1aa"),
    (0xc56c, 0xc5bc, "97caa69c716ba21a113eb33c39b025416b2947a2c5ac6b49ad0a785a7a70d7a2"),
    (0xc5c6, 0xc5d2, "b050e8ccc36ebb4207a505174d6a8f79e62dc8b786d241e44c8785fbedb2ace1"),
    (0x255de, 0x25614, "792126e8e9fcf5f25566f4424022b023c145e97ab78afb80e247e56c9ef69f49"),
    (0x2e6e4, 0x2e784, "66e8e97347c148300e163c5cb1dca962676d5f013da2de3af5446b567602ed47"),
    (0x2e784, 0x2e7f6, "5853a72744afd2d648ae67505af20f33c5eceea8542c7f06197af8c4b93b3899"),
    (0x2e7f6, 0x2e9cc, "19376674547ccb88e283d76453b90bc616f2ab22f6fcad493a356cecd657c2e6"),
    (0x2eb10, 0x2ec30, "9fe6c49cbc06a00613b52afa6359a06402bf5b09e432e3a421d6e52958c1148b"),
    (0x2ec30, 0x2ed92, "8d0cdd1196375c98d3911413daac94101174d689d13917bdcbc029a20c5c3b12"),
    (0x8196, 0x81ae, "98191d0fbd3372ffbc7b593a70bcf78b268b1a531a3482d3ea78de2c1659b2a3"),
    (0x81c6, 0x8216, "081e25a78e87f818864e953d748314c6c14b5e437d127e11692ca87105c37c35"),
    (0x24546, 0x24572, "0a445a3844790919cb16fb738b81356aa862c7c17ddb0287cf8834b229962cd4"),
    (0x24572, 0x2458c, "23a531db783e8e170c2f10e994d7556473fa3c68fd5e57d5d26bee7e1430fa0d"),
    (0xc3ba, 0xc3c2, "cb3c8fce7eff219ec0d8c6e5e3aeda1a6de4fdb4f2e920ae35016eecadedee78"),
    (0x2552e, 0x255de, "2c536f0d26d11af8e439a8778fbd6a3475d247026b088abb84405e796af1f7c2"),
    (0x716a, 0x71a2, "79acc82389bb51edc0eeb560a0bbd030884ccd11cbc0a3aac7c6e50d30add4b5"),
    (0x3bc44, 0x3bc62, "12a2c601533162e064b9984bc633bda8734f7dd08884b97e272a8ca3b4513e5c"),
    (0x3c228, 0x3c250, "90387627bc91fd8f3cf847061caa5b178777e10e15dab7cf7acce6325edef02d"),
    (0x71a2, 0x72ba, "7efe23e5f7e273626f64a7c502ccff59536c5516e77242bd5f414d9fb51e8f91"),
    (0xa19e, 0xa2ba, "97b34ab166dd324ff9ffed56f22e1b7b32283a1bf11fef5e9f653ea052143ad7"),
    (0xa2ba, 0xa36e, "611493e91f2fc066d6c6d0379246b404fe9937a8dee4c916f469fa65e313d2c0"),
    (0xa36e, 0xa4e2, "34cb15c3156ac3f737d62fa245225bf99d6f4677e15ba1503b460afc28278db0"),
    (0xa4e2, 0xa57c, "4c0d2f278e4b2004d38dc93f6e0d8b94b391d6cc785b3adcfa64e8357be9ade6"),
    (0xa5ec, 0xa69e, "c0fbfa2ea0c5eedb930cb3b6c1eb820555693b0057ff49decd05536c568728dc"),
    (0xad32, 0xadf4, "dc268fcf8ccdb0bd873125521521b119e59be7872ef953d9f8f5c9e65cc99121"),
    (0xadf4, 0xaf78, "f1f167f291af0426a671f35cad575cd80893172df97fee66f27cfca33de9c372"),
    (0x1f616, 0x1f852, "e197498ddfb858068ac4df475b6c764e283a645396d3014a8151c6d9d4a45089"),
    (0x1f852, 0x1fcb6, "eda92567850d35f83aeb39f8a353ab676544a1ac62b335583c8454111960609d"),
    (0x16952, 0x169d8, "d538257c1b26d6ae070ff748e28b8bd76d151ece04e89834fa16875efebd735b"),
    (0x19004, 0x19422, "e5b787fed5ebadee43fccb429ad426785b514374f690d862a6cac596cace526b"),
    (0x2a612, 0x2a640, "0c0ac36e1d8d1d0baf4b482945fe2ffc758277b0cc2d6315ce8d365fbc28f24a"),
    (0x2a640, 0x2a7b0, "40073d88cdb822128b3bb93657a40271bdb1605f9d92c6a95d2874c45ebb0b1d"),
    (0x2a7b0, 0x2a7e4, "27a11a530c77019996f487d2cb54fdfbcaae8fd7ed328ef23018d9383d951749"),
    (0x2a7e4, 0x2a83c, "9e09f7b40a97a60554a674aa6ed5dccf878883abcefe33fedce9fa27d65df1ad"),
    (0x9034, 0x9df2, "0b91387d70eb268875375b591c21b3d6f8a8cee99eb4c37237e999b5c60d0181"),
    (0x35aec, 0x35b08, "6435f3816b5d766d22d9958eb8247784b08578aee80553f7f320ae4f877f8a41"),
    (0x31dca, 0x32092, "3f847da44576cad30c4f582de8054af0ef55858dd9864173d87ae28d1aa24b4e"),
    (0x23da8, 0x23dbc, "2fc9eb64f683e1c82d7b0a159d23f5a266787cd8b82e2adbe09738f3109f8ca9"),
    (0x249f8, 0x24a16, "067b5fa425f9a3968b9a6f99b93e4c62e523714ea5a05bf768eedce0e367180a"),
    (0x19422, 0x1944c, "47627516af8dceb09fd1fd0bba9e4b46ebfbc3e6d89bb92adc3214f42184a046"),
    (0x1944c, 0x19498, "543f6b336d7e6eef6e29c0e8b72644df5015f6bb2205b798d3a947199514e7ab"),
    (0x1ae5c, 0x1b608, "a1c48441e7376dd43384d982459751d491e6555a7cfa9d77b89b8fe8bf736011"),
)

# Call PC, caller frame, offset of the first payload byte, capacity.
READ = (
    (0xa2f0, 0xa2ba, 3, 2), (0xa332, 0xa2ba, 1, 2),
    (0xa464, 0xa36e, 1, 18), (0xa512, 0xa4e2, 1, 8),
    (0xa664, 0xa5ec, 1, 8), (0x1f7b4, 0x1f616, 1, 64),
    (0x1f8c8, 0x1f852, 65, 18), (0x1fbec, 0x1f852, 1, 64),
)
WRITE = (
    (0xa316, 0xa2ba, 5, 2), (0xa44c, 0xa36e, 19, 18),
    (0xa64a, 0xa5ec, 9, 8), (0x1f79a, 0x1f616, 1, 64),
)


HANDLES = (
    (0xaf78, 71, 73, 0xc59a, (0xc5b4, 0xc5ce)),
    (0x24802, 33, 49, 0x255e6, (0x25602, 0x25610)),
    (0x2eb10, 27, 29, 0x2eb8e, (0x2ebaa, 0x2ebd8, 0x2ebf8)),
    (0x2ec30, 51, 53, 0x2ed2c, (0x2ed5c, 0x2ed6a)),
    (0x2e7f6, 47, 49, 0x2e8f8, (0x2e9ba,)),
    (0x11720, 1, 3, 0x1173a, (0x11744,)),
    (0x2e6e4, 16, 18, 0x2e70a, (0x2e732,)),
    (0xa57c, 1, 4, 0xa596, (0xa5a0,)),
    (0x2e784, 1, 4, 0x2e79c, (0x2e7a6,)),
)


def handles(code, graph, out):
    # All top-level stores use a two-byte pointer in their frame.
    # It points to the one-byte ProfileIO object in that same frame.
    thermal.incoming(graph, 0x1f616, {0xc5b4, 0x25602, 0x2ebd8, 0x2ed5c})
    thermal.incoming(graph, 0x1f852, {0x2e732, 0x2ebaa})
    thermal.incoming(graph, 0xa2ba, {0x11744, 0x1f6a2})
    thermal.incoming(graph, 0xa36e, {0x1f84c, 0x2e9ba})
    thermal.incoming(graph, 0xa4e2, {0xa5a0, 0xa618, 0x2e7a6})
    thermal.incoming(graph, 0xa5ec, {0xc5ce, 0x25610, 0x2ebf8, 0x2ed6a})
    rows = []
    for root, pair, obj, init, callers in HANDLES:
        for pc in callers:
            caller_window(code, graph, pc, obj, 1)
            caller_window(code, graph, pc, pair, 2)
            stable(code, graph, init, pc, pair, 2)
        rows.append((-root, obj, 1))
    # Forwarding from save into invalidate and commit, and from select
    # into readSelector. Load uses the spill checked in the motion pass.
    for root, reg, sites in (
            (0x1f616, 12, (0x1f6a0, 0x1f794, 0x1f7ae, 0x1f84a)),
            (0xa2ba, 14, (0xa2ea, 0xa310, 0xa32c)), (0xa36e, 8, (0xa446, 0xa45e)),
            (0xa5ec, 16, (0xa644, 0xa65e)), (0x71a2, 14, (0x72a6,)), (0xa19e, 8, (0xa2a6,))):
        for pc in sites:
            assert sources(code, graph, pc, reg) == {(root, 24, True)}
    out.add(0x72a8, rows[:6])  # remaining three only call load or readSelector
    out.add(0xa2a8, rows)


def save(code, graph, out):
    _, edges, rev, calls = graph
    # Two callers save a flat profile with both dimensions zero.
    # The other two copy BOTH maxima immediately into the header.
    assert rev[0x2ebcc] == {0x2ebca, 0x2ebd0}
    assert word(code, 0x2ed3a) == 0x8a19 and word(code, 0x2ed3c) == 0x8a1a
    stable(code, graph, 0xc576, 0xc5b4, 33, 2)
    stable(code, graph, 0x25570, 0x25602, 18, 2)
    assert calls[0xc3ba] == 0x81c6 and calls[0x81c8] == 0x8196 and calls[0x8196] == 0x24572
    # Only discardScans can reach clearWorking in the two relevant
    # call trees, including all nested calls servicing the EEPROM.
    # The G-code caller requires idle scan phase. The dispatcher has
    # the lock set, so a requested discard is deferred until return.
    for begin, site in ((0xc3c0, 0xc5b4), (0x25566, 0x25602)):
        direct = region(graph, begin, site) | {site}
        work = direct | text.transitive(graph, direct)
        assert work & rev[0x1e3f8] == {0x2455e}
        assert not work & {0x156aa, 0x1c084, 0x1c098, 0x1c17a, 0x24a78, 0x24b5e,
                           0x24c6c, 0x24d12, 0x24fe2, 0x2502e, 0x32226, 0x3221c,
                           0x1bc20, 0x1bc2c, 0x1fb50, 0x1fb58}
    assert rev[0x2455e] == {0x2455c} and edges[0x24554] == {0x24556, 0x24562}
    assert edges[0x2454a] == {0x2454c, 0x2454e} and edges[0x2454c] == {0x2456a}
    assert calls[0x1f74c] == calls[0x1f7f0] == 0x716a
    assert rev[0x1f70a] == {0x1f708, 0x1f83a}
    assert rev[0x1f732] == {0x1f730, 0x1f77c} and rev[0x1f7c0] == {0x1f7be, 0x1f820}
    # As in the loader, profileIndex first visits both headers, then
    # the interior column by column. Both save loops use even offsets.
    offsets = set()
    for x in range(12):
        for y in range(12):
            total = 2*(x+y+x*y)
            for page in range(0, total, 64):
                for i in range(0, min(64, total-page), 2):
                    n = (page+i)//2
                    if n < x:
                        col, row = n+1, 0
                    elif n < x+y:
                        col, row = 0, n-x+1
                    else:
                        q, r = divmod(n-x-y, y)
                        col, row = 1+q, 1+r
                    assert col <= x and row <= y
                    offsets.add(24*col+2*row)
    assert offsets == set(range(2, 288, 2))
    for pc in (0x1f764, 0x1f808):
        out.add(pc, previous.obj(0xaa3, 288), offsets, 2)


def windows(code, graph, out):
    _, edges, rev, _ = graph
    thermal.incoming(graph, 0x71a2, {pc for pc, *_ in WRITE})
    thermal.incoming(graph, 0xa19e, {pc for pc, *_ in READ})
    for pc, root, offset, size in READ+WRITE:
        caller_window(code, graph, pc, offset, size)
    # Caller windows from the previous profile check. The two variable
    # counts were clamped to 64 and use the same r3 (save) or r12 (load).
    assert mem.axis.origins(code, graph, 0x1f7b4, 3) == {0x1f72e}
    assert mem.axis.origins(code, graph, 0x1f79a, 3) == {0x1f72e}
    assert mem.axis.origins(code, graph, 0x1fbec, 12) == {0x1fbb8, 0x1fbc6}
    assert mem.axis.origins(code, graph, 0x1fbec, 2) == {0x1fb14}
    assert edges[0x7206] == {0x71da, 0x7208} and edges[0xa21c] == {0xa1e2, 0xa21e}
    assert rev[0x7250] == {0x724e, 0x725a}
    region(graph, 0x7208, 0x7250)
    assert mem.axis.origins(code, graph, 0x7250, 17) == {0x71ce}
    assert caller_window(code, graph, 0x7252, 3, 64) == (3, 77, 64)
    assert {n for n in range(256) if ((n-1) & 255) < 64} == set(range(1, 65))
    # LD Z+ computes its progress by subtracting the low byte of
    # the initial pointer. Even across a carry this is the true count.
    for low in range(256):
        for i in range(1, 65):
            assert (((low+i) & 255)-low) & 255 == i
    out.add(0x7250, [(-root, offset+i, 1) for _, root, offset, size in WRITE for i in range(size)])
    out.add(0x7252, [(-0x71a2, 3, 64)], repeat=64)


def transfers(code, graph, interrupts, out):
    _, edges, rev, calls = graph
    thermal.incoming(graph, 0x2a7e4, {0x96e2, 0x970e, 0x9762, 0xa27c, 0xae80, 0xaf18,
                                      0x169b8, 0x192ce, 0x193be})
    thermal.incoming(graph, 0x2a640, {0x9204, 0xad78, 0x192f8, 0x2a7d8})
    thermal.incoming(graph, 0xadf4, {0x727e, 0x7290, 0xa260, 0x35b04})
    thermal.incoming(graph, 0xad32, {0xa28e, 0xae96})
    # startWire admits a non-null buffer of up to 66 bytes only
    # when idle. Writes to activeBuffer_ and active_ are paired.
    # No ISR participates and the transfer methods have no callbacks.
    for a, b in ((0x2a612, 0x2a7b0), (0x2a7e4, 0x2a83c)):
        body = set(range(a, b, 2))
        assert not body.intersection(calls) and not body.intersection(interrupts)
    assert writers(code, graph, interrupts, {0x6ba, 0x6bb, 0x789, 0x78a}) == {
        0x2a62e, 0x2a632, 0x2a636, 0x2a63a, 0x2a66a, 0x2a66e, 0x2a672,
        0x2a676, 0x2a804, 0x2a808, 0x2a80c, 0x2a810}
    fields = {a+i for a in (0x399, 0x16ef) for i in range(7, 11)}
    assert not writers(code, graph, interrupts, fields)
    for check in (0x2a7f8, 0x2a7fe, 0x2a802):
        assert edges[check] == {check+2, 0x2a838}
    # Each active stack transfer is waited for before the caller
    # returns. Timeout and service failure cancel the same instance.
    assert rev[0xa286] == {0xa282} and rev[0xae88] == {0xae86, 0xaf20}
    assert calls[0xada0] == 0x2a612 and edges[0xad88] == {0xad8a, 0xadcc}
    assert caller_window(code, graph, 0x727e, 67, 11) == (67, 77, 11)
    assert caller_window(code, graph, 0xa27c, 1, 11) == (1, 13, 11)
    assert caller_window(code, graph, 0x727e, 1, 66) == (1, 77, 66)
    assert caller_window(code, graph, 0xa260, 12, 2) == (12, 13, 2)
    stable(code, graph, 0xae32, 0xae76, 6, 2)
    for pc in (0xae92, 0xaf14):
        stable(code, graph, 0xae32, pc, 10, 2)
    for r, init in ((6, 0xa1d4), (7, 0xa1d4), (11, 0xa1d6)):
        assert mem.axis.origins(code, graph, 0xa27c, r) == {init}

    # Diagnostic media setup publishes history+25 before admitting
    # 1..56 bytes into the active state. Address prefix is two bytes before that pointer.
    # solo_auto_finalxz.events also checks the active/retry states.
    assert writers(code, graph, interrupts, {0x16fd, 0x16fe, 0x16ff}) == {
        0x190f0, 0x190f8, 0x190fc}
    assert rev[0x191e8] == {0x1903a, 0x191e4}
    region(graph, 0x191b0, 0x191e4)
    assert {n for n in range(256) if ((n-1) & 255) < 56} == set(range(1, 57))

    # From START the low address bit selects write (18 -> 28) or
    # read (40 -> 50). A mismatched peripheral status only stores at
    # 58 while expecting 50. Both paths test old index < length first.
    assert rev[0x2a768] == {0x2a6f0, 0x2a6fe} and rev[0x2a77e] == {0x2a72a}
    assert rev[0x2a704] == {0x2a6f8, 0x2a702}
    for pc, guard in ((0x2a6c6, 0x2a6b2), (0x2a724, 0x2a70c), (0x2a754, 0x2a740)):
        region(graph, 0x2a650, pc)
        region(graph, guard, pc)
    assert edges[0x2a6a8] == {0x2a6aa, 0x2a6f2}
    assert edges[0x2a70a] == {0x2a70c, 0x2a6c8}
    assert edges[0x2a736] == {0x2a738, 0x2a6f2}
    assert edges[0x2a73e] == {0x2a740, 0x2a6f2}

    # Gauge at 399 uses its embedded 3-byte buffer. Diagnostic media
    # and profile I/O use separate buffers. Probes with n=0 touch none.
    send = [(0x399, 0x39d, 1), (0x170a, 0x1721, 58),
            (-0x71a2, 1, 66), (-0xa19e, 12, 2)]
    out.add(0x2a724, [(owner, base+i, 1) for owner, base, n in send for i in range(n)])
    # Keep the last-byte path separate. The bound for variable-length
    # windows includes all positive lengths through the capacity.
    receive = [(0x399, 0x39d, 3, False), (0x170a, 0x1723, 56, True)]
    receive += [(-root, pos, n, n == 64) for _, root, pos, n in READ]
    last, other = [], []
    for owner, base, limit, variable in receive:
        for i in range(limit):
            if variable or i+1 == limit:
                last.append((owner, base+i, 1))
            if i+1 < limit:
                other.append((owner, base+i, 1))
    out.add(0x2a6c6, last)
    out.add(0x2a754, other)


def pressure(code, graph, out):
    _, edges, rev, _ = graph
    # Optional reference is null at one caller. The other passes
    # either null or the two bytes of the scan's local reference.
    thermal.incoming(graph, 0x31dca, {0x23db8, 0x24a12})
    assert rev[0x24a08] == {0x24a02, 0x24a06}
    assert edges[0x31eaa] == {0x31eac, 0x31ee8}
    assert sources(code, graph, 0x31eac, 16) == {(0x31dca, 16, True)}
    out.add(0x31eae, [(SCAN, 0xa26, 2)], count=2)

    # The trace pass bounds count at 24. Include count=0 without
    # making any claim that a missing sample is semantically valid.
    # In advanceFit, SUBI followed by SBC sign-extends 0-1 to -1.
    assert mem.axis.origins(code, graph, 0x1b4b0, 7) == {0x1b396}
    assert mem.axis.origins(code, graph, 0x1b548, 16) == {0x1b4bc}
    for pc in (0x1b4c6, 0x1b54e):
        region(graph, 0x1b396, pc)
        out.add(pc, [(SCAN, SCAN, 130)], range(-4, 96, 4), 2)
    for pc in (0x1943e, 0x19460):
        out.add(pc, [(SCAN, 0x96e, 100)], range(0, 100, 4), 2)


def drift(code, graph, interrupts, out):
    _, edges, rev, _ = graph
    # Trace candidates alias the ring cursor at 9d2. The direct STS
    # writers alone would be insufficient. Check the mode gates at the
    # two exclusive entries, including the indirect candidate copy.
    thermal.incoming(graph, 0x1bc34, {0x248cc})
    thermal.incoming(graph, 0x19a48, {0x1bf76})
    thermal.incoming(graph, 0x1ae5c, {0x1cafc})
    thermal.incoming(graph, 0x19d5e, {0x1b1e8, 0x1b320})
    assert writers(code, graph, interrupts, {0xa31}) == {0x1ba98, 0x1eb18}
    assert edges[0x1cae4] == {0x1cae6, 0x1caee}
    assert edges[0x24850] == {0x24852, 0x24854}
    for start, call, candidate in ((0x1caee, 0x1cafc, True), (0x24854, 0x248cc, False)):
        span = region(graph, start, call) | {call}
        touched = span | text.transitive(graph, span)
        assert not {0x1ba98, 0x1eb18} & touched
        assert (0x19e04 in touched) == candidate
    # Every drift activation resets the cursor before setting the mode.
    region(graph, 0x1ba6a, 0x1ba98)
    assert writers(code, graph, interrupts, {0x9d2}) == {
        0x1afa4, 0x1ba6a, 0x1bd8c, 0x1bf64, 0x1bf88}
    for pc in (0x1afa4, 0x1ba6a, 0x1bd8c, 0x1bf88):
        mem.direct.zero(code, graph, pc)
    assert mem.axis.origins(code, graph, 0x1bf5e, 15) == {0x1bf14}
    assert edges[0x1bf62] == {0x1bf64, 0x1bf88} and rev[0x1bf68] == {0x1bf64, 0x1bf8c}
    assert rev[0x19b6c] == {0x19b6a, 0x19b96}
    text.unchanged(code, graph, 0x19aba, 0x19b64, 30)
    for n in range(8):
        new = 0 if n+1 == 8 else n+1
        assert new in range(8) and (new-1 if new else 7) == n
    out.add(0x19acc, [(SCAN, 0x972, 64)], range(0, 64, 8), 2)
    out.add(0x19b80, [(SCAN, SCAN, 98)], range(0, 64, 8), 2)


def verify(code, graph, objects, interrupts, remaining, uses):
    for body in BODIES:
        text.block(code, graph, *body)
    out = previous.Targets(code, objects)
    handles(code, graph, out)
    save(code, graph, out)
    windows(code, graph, out)
    transfers(code, graph, interrupts, out)
    pressure(code, graph, out)
    drift(code, graph, interrupts, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (3, 22)
    return out.rows

def controls(code, graph, objects, interrupts, remaining, uses):
    def reject(c=code, obj=objects, cfg=graph, isr=interrupts):
        try:
            verify(c, cfg, obj, isr, remaining, uses)
        except AssertionError:
            return
        raise AssertionError("mutation accepted")

    # Page length, loop carry, handle, flat header, profile index,
    # scan discard, active length, TWI direction and receive limits,
    # cancellation, history capacity and optional sample.
    changes = ((0x7204, 0x3481), (0x7256, 0), (0x2ed28, 0x96c4),
               (0x2ed3c, 0x8a0a), (0x1f7e4, 0), (0x2454a, 0),
               (0x2a800, 0x3424), (0x2a76c, 0), (0x2a6a8, 0), (0x2a73e, 0),
               (0x2a70a, 0), (0xada0, 0), (0x191aa, 0x3389), (0x31eaa, 0),
               (0x1b4b4, 0), (0x1945e, 0x4ff5), (0x1cae4, 0), (0x19b94, 0xe0e8),
               (0x1bf60, 0x3089), (0x1ba6a, 0))
    for p, op in changes:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for end in (0x39f, 0x175a, 0xa27, 0xbc2):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    tables, edges, rev, calls = graph
    for target, bypass in ((0x71a2, 0x1f7b4), (0x2a7e4, 0x2a7d8),
                           (0x2a704, 0x2a6fa), (0x1f70a, 0x1f71a)):
        changed = rev.copy()
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    reject(isr=interrupts | {0x2a7e4})
    return len(changes)+9
