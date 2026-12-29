"""X44 #2997 and #1433, remaining motion and print X/Z readers.

Run after solo_auto_finalxz with the same queue, stack, ABI, object
lifetime and indirect ownership conditions. Pass Arduino then Native.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_auto_finalxz as prior
import solo_irq_objects as irq_objects
import solo_qual_ui as ui
from solo_auto_finalxz import mem, previous, rest, thermal, text, writers
from solo_qual_xzspill import caller_window, irq, motion, region, sources, stable, st, startup, straight, word


BODIES = (
    (0x3809e, 0x387be, "9e01f69506588f12773ec1bdc285083f1a52b1ff09058b76765a22b0f7d8aaa8"),
    (0x20144, 0x202da, "dbe543aaabc32797f6d064614cf7ba4025aca9443f9f1f46521895d53aa7539e"),
    (0x20a2a, 0x20a68, "ec13999edd55363166c585838ccbf05aed10664987b52b4d7d8ff13af2585719"),
    (0x2064a, 0x2073e, "0f8367d38d014aeba92640d769eb2d2365200a2bc00f8ef3712b425704a5ccec"),
    (0x1ede6, 0x1ee4a, "405009ed3f243fc7817bc0078949013d904e0650d27d964dc57905ea74cec51a"),
    (0x32a56, 0x3338e, "a343fe42f880c9c3ca90d701dacac3025cf2573e96e1ef51755f7308f2fd91df"),
    (0x30eb0, 0x30eda, "681c3b4846e7209f4a1dc6707d2fde6fd6da819a8d152eec899351a3052bc1a9"),
    (0x2ed92, 0x2edac, "3c98b6a15842a38dbbb9a1a038f683baf26f978db3f05e0a1e08d7943f9f4521"),
    (0x9034, 0x9df2, "0b91387d70eb268875375b591c21b3d6f8a8cee99eb4c37237e999b5c60d0181"),
    (0x36b26, 0x36e34, "4bb389a4bcf2cf035c26d8e52fca26c5a5f94593d0ca4b059d9b138a07e28a0f"),
    (0x36f58, 0x370d8, "de91eda2b914368ad3f59b592ed7389a8235ea1f8f30c7e34f614dcfa6422920"),
    (0xf0d8, 0xf0ea, "bb9c7a300f0235503c027c492937370bb87471ad5115c4629576b76caed7948a"),
    (0x23750, 0x237b2, "1ddd8ed67b11ae14d51d64a74b496970665bb89107e67e4ac097b53799bee7fc"),
    (0x23676, 0x2368e, "fc7a7250b857451bb1ffb9f72323b4f49a4937667179af0ebf22cd25c0cec1ae"),
    (0x27ae2, 0x27b06, "6322b1f33dc06c5dcf3696a5258ad6eae297b67da8d99256d5c31fd6a18754a2"),
    (0xd6c8, 0xd6f4, "cb17935c7f9d705197866c1be339831c301a8c78f0eb05340b6a1e9d05b98f98"),
    (0x27d5a, 0x28088, "4f51ebabcfa856bec9480557f8d9ec094129f907031c039414e8f97575437c38"),
    (0x27b40, 0x27b84, "36d660574cecb6f84d2b0c5434cda023067295a4fd9f64814fb883129eaea0e4"),
    (0x27b06, 0x27b40, "70cf8e5572dc233b275357a469082f8bd44ab35177cdd4766e8c55b60af9ab6a"),
    (0x23f46, 0x24526, "4b783e945e87d1bc4d22f1ba1dd3143a52d913a99960418886f7f55af01bd579"),
    (0x15da2, 0x16952, "c07124fbd9ab6647574589481d4a2d3a0719b4f7a8ceeba92fe597df6309b70f"),
    (0x2f002, 0x30366, "f557706b7f905c02b0fcbf0e168693d1c65bf59845de9b226c4c793d15dc1d79"),
    (0x371e8, 0x372b8, "7cc73dc804bb8c8c01c1cd7aba6dae37497c2bcdd0001cb9c19fc88d4e796b77"),
    (0x20022, 0x2005a, "fa106504575d375561d9c163ad2291814967913136b539061f9bad21f4bba6b1"),
    (0x27952, 0x27a8c, "a0e2bb4343b32a5a335a8591ad92a66343b938e739715e388fdb9d42a1c7305c"),
    (0x26c88, 0x27156, "b322ea81a98f32b46ed7ce7761e92ad0a9b824d1b8e8e66be5eb9b2dfdc01a85"),
    (0xaf78, 0xd13e, "0036dedb3f733c00312471948c365a540e9e6c725d94bea9cc751025ea9a3699"),
    (0x1c7e8, 0x1c918, "1e47eac07ec30d6a1d25dbfeb3b76cd9920e9d6aa3d1ed2bf1e90b1d4c3d1b05"),
    (0x1c918, 0x1caa0, "930e42d78b102dc0de9a68d7737a45a3614e4439a388be636dcb83c8717a081f"),
    (0x22586, 0x2361e, "acf1ea6ea7939e29d65697b0e910e19c1de7df2432d68a229fe0a3196d921c38"),
)
QUEUE = previous.QUEUE
XY = [(0xa46, 0xa46, 16)]
XYZ_DIRECT = [(0xa46, 0xa56, 4), (0xa46, 0xa5e, 4), (0x45e, 0x472, 4)]
JOB = previous.obj(0xa9d, 6)


def argument(uses, root, pc, count, offset=0):
    # Reuse the independent X/Z propagation. -13 denotes r25:r24.
    for i in range(count):
        assert uses[pc+2*i] == {(root, (-13, offset), i)}


def extension(code, graph, interrupts, out):
    _, edges, rev, calls = graph
    # Slot axis byte. BSS starts cleared. Geometry assigns 0,1,2,3.
    # Warm-up reuses the same byte for the descending counts 3,2,1,0.
    # Retain the previous no-foreign-indirect-write assumption.
    mem.queue.labels(code, graph)
    assert rev[0x201a8] == {0x201a6, 0x202ce, 0x202d2}
    assert [word(code, p) for p in (0x201a6, 0x202cc, 0x202d0)] == [0xe081, 0xe082, 0xe083]
    assert word(code, 0x201a8) == 0x838a and word(code, 0x201c4) == 0x821a
    assert rev[0x22eb2] == {0x22eb0, 0x22edc}
    assert mem.axis.origins(code, graph, 0x22eb2, 17) == {0x22ea6, 0x22eb2}
    assert mem.axis.origins(code, graph, 0x22ed2, 17) == {0x22eb2}
    assert edges[0x22eb4] == {0x22eb6, 0x22ede}
    assert [word(code, p) for p in (0x22ea6, 0x22eb2, 0x22ed2)] == [0xe014, 0x5011, 0x8312]
    region(graph, 0x22eb6, 0x22ed2)
    axes = {a+2 for _, a, _ in QUEUE}
    assert not writers(code, graph, interrupts, axes)
    assert not any(axes & s for s in irq_objects.expected().values())
    assert len(QUEUE) == 40 and tuple(a for _, a, _ in QUEUE) == irq_objects.SLOTS

    # X is the preceding slot, r23:r22 the following slot. Compare
    # X[2] saved at Y+3 with the other axis in r20. Equal directions
    # can bypass the later axis < 2 test, so keep all four values.
    thermal.incoming(graph, 0x3809e, {0x234da})
    assert rev[0x3817a] == {0x38176} and rev[0x3812c] == {0x3812a}
    straight(code, rev, 0x3813c, "11968c911197")
    straight(code, rev, 0x38162, "d8964d915c91d997")
    # X adjustments +1,-1,+56,postincrement,-57 restore the base.
    assert sources(code, graph, 0x38180, 22) == {(0x3812c, 22, False)}
    straight(code, rev, 0x3817a, "1296fc91fb83db0112964c911297f413")
    assert rev[0x3818c] == {0x38188} and edges[0x3818a] == {0x38776}
    assert rev[0x3821a] == {0x381f2, 0x38216}
    stable(code, graph, 0x3817e, 0x3821a, 3, 1)
    mem.queue.intact(code, graph, 0x380fa, 0x38232, 18)
    ps = region(graph, 0x38184, 0x3824e)
    assert not calls.keys() & ps
    assert {p for p in ps if st.overwrites(word(code, p)) == 20} == {0x381b2, 0x381bc}
    assert [word(code, p) for p in (0x381b2, 0x381bc)] == [0xe051, 0xe050]
    for pc in (0x3825c, 0x3853e):
        assert mem.axis.origins(code, graph, pc, 2) == {0x3811a}
        assert mem.axis.origins(code, graph, pc, 3) == {0x3811c}
    for pc in (0x3835c, 0x3855c):
        stable(code, graph, 0x38222, pc, 10, 2)
    stable(code, graph, 0x38370, 0x38426, 50, 2)
    # Y+10 is the zero-extended axis. Y+50 stores the address of
    # mmPerStep(axis). gridGain takes only the low two bytes of delta.
    for i, (_, base, width) in enumerate(QUEUE):
        for axis in range(4):
            addr = (65*i+4*(axis+1)-0xf39d) & 0xffff
            assert base+4+4*axis == addr and addr+3 < base+width
            assert (4*axis-0xfd82) & 0xffff == 0x27e+4*axis
    for p, n in ((0x38246, 4), (0x3826e, 4), (0x38572, 2)):
        out.add(p, QUEUE, range(4, 20, 4), n)
    out.four(0x3842a, previous.obj(0x27e, 16), range(0, 16, 4))


def active(code, graph, uses, out):
    _, edges, rev, calls = graph
    # Recheck the masked snapshots in all four callers and the null
    # exits of both functions on the path through FirstModelLayer.
    motion.active(code, graph)
    thermal.incoming(graph, 0x20a2a, {0x1ee30})
    assert sources(code, graph, 0x1ee30, 24) == {(0x1ede6, 24, True)}
    assert rev[0x20a30] == {0x20a2e}
    for pc, offset in ((0x20a36, 64), (0x20a3c, 0), (0x20a42, 0), (0x20a48, 0)):
        region(graph, 0x20a30, pc)
        assert uses[pc] == {(0x20a2a, (-13, offset), st.displacement(word(code, pc)) if not offset else 0)}
        out.add(pc, QUEUE, (offset,))
    # A true result requires Y[2]<2 at 1ee3c. The subsequent reload
    # uses the same slot and no intervening writer.
    assert rev[0x1ee40] == {0x1edf8, 0x1ee3e}
    assert edges[0x1ee3e] == {0x1edf6, 0x1ee40}
    assert not calls.keys() & region(graph, 0x206e2, 0x20714)
    out.four(0x20714, QUEUE, (4, 8))

    # In servicePrintFeatures, the read at 332a8 has a second entry.
    # 30eb0 can return nonzero only after seeing a non-null active
    # slot. SREG was already masked. Both reloads retain that snapshot
    # or explicitly test their own pointer before following it.
    assert rev[0x332a8] == {0x33012, 0x332a6}
    assert rev[0x33284] == {0x33282} and rev[0x33008] == {0x33004}
    assert edges[0x30ebe] == {0x30ec0, 0x30ed4}
    assert rev[0x30ed6] == {0x30ed2, 0x30ed4}
    assert word(code, 0x30ed4) == 0xe080
    span = region(graph, 0x32ffa, 0x332a8)
    assert {p: calls[p] for p in span & calls.keys()} == {0x33004: 0x30eb0, 0x33268: 0x2ed92}
    assert word(code, 0x32ffa) == 0x94f8
    for p in span:
        x = word(code, p)
        assert x != 0x9478 and not (x & 0xf800 == 0xb800 and ((x >> 5) & 48 | (x & 15)) == 63)
    straight(code, rev, 0x33008, "e0918b16f0918c168111")
    straight(code, rev, 0x33278, "e0918b16f0918c163097a1f0")
    out.add(0x3328a, QUEUE, (64,))
    out.add(0x33290, QUEUE)
    out.four(0x33296, QUEUE)
    out.add(0x332a8, QUEUE)


def strain(code, graph, interrupts, data, out):
    _, edges, rev, calls = graph
    # The initial ring head is zero, 955e remains the only writer.
    # The previous slot at head zero uses the separate 986e path.
    assert len(data) == 0x2a8 and data[0x422-0x200] == 0
    startup.writers(code, graph, interrupts)
    startup.sample(code, graph)
    assert rev[0x9c62] == {0x9c60, 0x9872} and rev[0x986e] == {0x9c5c}
    assert rev[0x9c5e] == {0x9c5a} and rev[0x9c82] == {0x9c7e}
    straight(code, rev, 0x986e, "88e090e0f7c1")
    straight(code, rev, 0x9c5e, "8150990b")
    for head in range(9):
        slot = head-1 if head else 8
        assert ((12*slot-0xfc67) & 0xffff)+11 == 0x3a4+12*((head-1) % 9)
    samples = [(0x399, 0x3a4+12*i, 12) for i in range(9)]
    out.add(0x9c72, samples, (-11,), 2)
    out.four(0x9c82, samples, (-11,))
    # After the earlier thermal proof, current+29 is exactly the
    # hotend controller. cachedReadingFresh preserves r17:r16.
    assert data[0xbe] == 0
    assert rev[0x9cf2] == {0x9cee} and calls[0x9ce8] == 0x2b452
    assert mem.axis.origins(code, graph, 0x9cf2, 16) == {0x9cd6}
    assert mem.axis.origins(code, graph, 0x9cf2, 17) == {0x9cda}
    straight(code, rev, 0x9cf2, "d8015d96ec91b5e0eb9ff0011124e057f74f80819181")
    assert 0x2a1+29 == 0x2be and -0xf770 & 0xffff == 0x890
    out.add(0x9d04, previous.obj(0x890, 10), count=2)


def selectors(code, graph, out):
    _, edges, rev, calls = graph
    # checkHome receives only the three literal selectors in command
    # order. Its r17 is reused for the scale and the software endstop.
    homes = (0xd022, 0xd030, 0xd03e)
    thermal.incoming(graph, 0x36b26, homes)
    for i, pc in enumerate(homes):
        assert rev[pc] == {pc-2} and word(code, pc-2) == 0xe080+i
    assert sources(code, graph, 0x36b5a, 24) == {(0x36b26, 24, True)}
    assert word(code, 0x36b5a) == 0x2f18
    for p in (0x36bf8, 0x36c02):
        assert mem.axis.origins(code, graph, p, 17) == {0x36b5a}
    straight(code, rev, 0x36bf8, "812f0e94646b")
    straight(code, rev, 0x36c02, "212e012e000c3308f101ee0fff1fee0fff1fe757fb4fc080d180e280f380")
    out.four(0x36c18, previous.obj(0x489, 16), (0, 4, 8))
    # stageModalCoordinate gets Y+1 and 0..3. Selector 3 takes a
    # separate branch. The Cartesian scale is at request+4*(8+i).
    mem.axis.requests(code, graph, {})
    assert rev[0x37074] == {0x3704c}
    assert sources(code, graph, 0x37074, 22) == {(0x36f58, 22, True)}
    assert sources(code, graph, 0x37082, 24) == {(0x36f58, 24, True)}
    straight(code, rev, 0x37074, "e62ff0e03896ee0fff1fee0fff1fe80ff91f2081318142815381")
    out.four(0x37086, [(-0x341e8, 1, 48)], (32, 36, 40))

    # UI: r17 is 0,1,2. Both indexed XY pointers bypass Z.
    for p in (0x1627e, 0x16590, 0x16812):
        assert mem.axis.origins(code, graph, p, 17) == {0x1627c, 0x1686a, 0x1691a}
    assert [word(code, p) for p in (0x1686a, 0x1691a, 0x1627c)] == [0xe010, 0xe011, 0xe012]
    straight(code, rev, 0x1627e, "812f0e94646b")
    straight(code, rev, 0x163b8, "123009f024c2")
    straight(code, rev, 0x16458, "123009f099c0")
    region(graph, 0x163bc, 0x16812)
    assert rev[0x16590] == {0x1645c}
    # Saved unsigned selector, both consumers are after the <3 gate.
    straight(code, rev, 0x23f9a, "2ea1233058f4")
    assert rev[0x23fa0] == {0x23f9e}
    for pc in (0x24036, 0x242d0):
        region(graph, 0x23fa0, pc)
        stable(code, graph, 0x23f7a, pc, 38, 1)
    straight(code, rev, 0x24036, "8ea10e94646b")


def endstops(code, graph, out):
    _, edges, rev, calls = graph
    # Other selectors originate in prepareDestinationSteps, the
    # four-axis command loop, and deriveParkingSteps.
    thermal.incoming(graph, 0xd6c8, {0xbbe4, 0x16280, 0x24038, 0x26d6e, 0x27a0e, 0x36bfa})
    straight(code, rev, 0x26cbe, "833010f0")
    assert rev[0x26cc6] == {0x26cc0}
    span = region(graph, 0x26cc6, 0x26d3e)
    assert not calls.keys() & span
    assert {p for p in span if st.overwrites(word(code, p)) == 24} == {0x26d24, 0x26d2a}
    assert [word(code, p) for p in (0x26d24, 0x26d2a)] == [0xe093, 0x959a]
    stable(code, graph, 0x26d3e, 0x26d6c, 13, 1)
    straight(code, rev, 0x26d6c, "8d850e94646b")

    # r9:r8 runs from 0 to 3. r15 carries the selector. The endstop
    # call excludes 3, while the parking routine receives all four.
    assert rev[0xba46] == {0xba44, 0xba7c}
    straight(code, rev, 0xba40, "912c812c312c")
    straight(code, rev, 0xba5a, "5fef851a950a")
    straight(code, rev, 0xba76, "94e08916910421f7")
    for reg, init, step in ((8, 0xba42, 0xba5c), (9, 0xba40, 0xba5e)):
        assert mem.axis.origins(code, graph, 0xba46, reg) == {init, step}
    for pc in (0xbbce, 0xbbe2):
        assert mem.axis.origins(code, graph, pc, 15) == {0xba46}
    straight(code, rev, 0xbbce, "8f2d0f94a93c")
    straight(code, rev, 0xbbda, "23e0f21609f4")
    assert rev[0xbbe2] == {0xbbde}
    straight(code, rev, 0xbbe2, "8f2d0e94646b")

    thermal.incoming(graph, 0x27952, {0xbbd0, 0x1c85e, 0x1c9fa})
    straight(code, rev, 0x1c9f8, "83e00f94a93c")
    assert rev[0x1c84e] == {0x1c84c, 0x1c89a}
    assert mem.axis.origins(code, graph, 0x1c85c, 17) == {0x1c84c, 0x1c890}
    straight(code, rev, 0x1c85c, "812f0f94a93c")
    straight(code, rev, 0x1c890, "1f5ff4e0ef0ef11c1330c9f6")
    assert sources(code, graph, 0x27970, 24) == {(0x27952, 24, True)}
    assert not any(st.overwrites(word(code, p)) == 28 for p in region(graph, 0x27970, 0x27a0c))
    straight(code, rev, 0x279dc, "c330b1f4")
    assert rev[0x27a0c] == {0x279de}
    straight(code, rev, 0x27a0c, "8c2f0e94646b")
    # The Z endstop uses a fixed LDS. The remaining two indices
    # select four bytes each in the XY endstop array.
    assert rev[0xd6de] == {0xd6ca}
    straight(code, rev, 0xd6c8, "823049f4")
    out.four(0xd6ea, previous.obj(0x6b1, 8), (0, 4))


def direct(code, graph, uses, out):
    _, edges, rev, calls = graph
    fixed = {0x26b04: "86e59ae0", 0x26b1a: "8ee59ae0", 0x26b30: "82e794e0", 0x26b42: "83e698e0"}
    thermal.incoming(graph, 0x23750, fixed.keys() | {0x1641a, 0x242e6})
    for pc, raw in fixed.items():
        straight(code, rev, pc-4, raw+"0f94a81b")
    # Both variable selectors were checked in selectors(). UI stores
    # either the fixed Z pointer or 0xa56+8*i in Y+17. The other
    # caller computes the same choice directly in r25:r24.
    straight(code, rev, 0x1640a, "42e754e05a8b498b")
    straight(code, rev, 0x16812, "58e0159fc0011124dc01aa5ab54fba8ba98bf6cd")
    assert rev[0x16412] == {0x16410, 0x16824}
    assert caller_window(code, graph, 0x16412, 17, 2) == (17, 35, 2)
    straight(code, rev, 0x16412, "b701a60189899a890f94a81b")
    straight(code, rev, 0x242d0, "fea182e794e0f23031f028e0f29fc00111248a5a954f")
    assert rev[0x242e6] == {0x242d8, 0x242e4}
    argument(uses, 0x23750, 0x23756, 4)
    out.four(0x23756, XYZ_DIRECT + previous.obj(0x863, 4))



def snapshot(code, graph, uses, out):
    _, edges, rev, calls = graph
    fixed = {0xc8e2, 0xc932, 0x16858, 0x168f6, 0x16934, 0x23e92, 0x28062,
             0x31bce, 0x31bde, 0x31c80, 0x31cc8, 0x36bba, 0x36e00}
    thermal.incoming(graph, 0xf0d8, fixed | {0x1659c, 0x2f3f2, 0x2fb72}, {0x2004e})
    for pc in fixed:
        raw = code[pc-4:pc].hex()
        assert raw in ("8ee49ae0", "82e59ae0")
        straight(code, rev, pc-4, raw+"0e946c78")
    # r17 from selectors(), unsigned r16 < 2 and a tail caller with
    # r24 < 2. Two distinct pairs of XY fields, each four bytes apart.
    straight(code, rev, 0x16590, "24e0129fc00111248a5b954f0e946c78")
    straight(code, rev, 0x2fb62, "0230e0f414e0019fc00111248a5b954f0e946c78")
    straight(code, rev, 0x2003e, "823040f424e0829fc0011124825b954f0c946c78")
    # Unsigned <4, then reject 3 and 2, yielding 0..1 in r17:r16.
    straight(code, rev, 0x2f2d4, "843008f0d0ce")
    assert rev[0x2f2da] == {0x2f2d6}
    straight(code, rev, 0x2f2da, "082f10e0833009f072c0")
    assert rev[0x2f3c8] == {0x2f2e2} and rev[0x2f3e4] == {0x2f3ca}
    straight(code, rev, 0x2f3c8, "823061f4")
    straight(code, rev, 0x2f3e4, "c801880f991f880f991f825b954f0e946c78")
    for reg, init in ((16, 0x2f2da), (17, 0x2f2dc)):
        assert mem.axis.origins(code, graph, 0x2f3e4, reg) == {init}
    for i in range(4):
        assert uses[0xf0de+2*i] == {(0xf0d8, (-13, 0), i), (0x20022, None, i)}
    out.four(0xf0de, XY, (0, 4, 8, 12))


def jobs(code, graph, uses, out):
    _, edges, rev, calls = graph
    fixed = {0x236a2, 0x244e0, 0x282a2, 0x372f4}
    thermal.incoming(graph, 0x23676, fixed | {0x27ae8, 0x27b30, 0x27b4a})
    for pc in fixed:
        straight(code, rev, pc-4, "8de99ae00f943b1b")
    ui.owners(code, graph)
    straight(code, rev, 0x27b2e, "ce010f943b1b")
    straight(code, rev, 0x27b46, "888199810f943b1b")
    straight(code, rev, 0x27ae2, "fc01808191810f943b1b")

    # The outer closure points to Y+6, holding the singleton job.
    # Both wrapper invocations instead take Y+4, holding &Y[6].
    outer = {0x27da4, 0x27e24, 0x27e78}
    wrappers = {0x27ff8, 0x28032}
    thermal.incoming(graph, 0x27ae2, outer | {0x37246})
    thermal.incoming(graph, 0x371e8, wrappers)
    straight(code, rev, 0x27d8e, "2de93ae03f832e833a8329838b838e010a5f1f4fc8010f94713d")
    for pc in outer | wrappers:
        stable(code, graph, 0x27d94, pc, 6, 2)
        assert caller_window(code, graph, pc, 6, 2) == (6, 17, 2)
    for pc in outer | {0x27fe8}:
        assert mem.axis.origins(code, graph, pc, 16) == {0x27d9e}
        assert mem.axis.origins(code, graph, pc, 17) == {0x27da0}
    for pc in outer:
        straight(code, rev, pc-2, "c8010f94713d")
    straight(code, rev, 0x27fe8, "1d830c83")
    for pc in wrappers:
        stable(code, graph, 0x27fea, pc, 4, 2)
        assert caller_window(code, graph, pc, 4, 2) == (4, 17, 2)
        straight(code, rev, pc-4, "ce0104960f94f4b8")
    assert sources(code, graph, 0x37208, 24) == {(0x371e8, 24, True)}
    for reg in (12, 13):
        assert mem.axis.origins(code, graph, 0x37240, reg) == {0x37208}
    straight(code, rev, 0x37240, "f601808191810f94713d")
    argument(uses, 0x27ae2, 0x27ae4, 2)
    argument(uses, 0x23676, 0x23678, 1)
    assert uses[0x2367a] == {(0x23676, (-13, 0), 5)}
    out.add(0x27ae4, [(-0x27d5a, 6, 2)], count=2)
    out.add(0x23678, JOB, count=2)


def verify(code, graph, objects, interrupts, remaining, uses, data):
    for body in BODIES:
        text.block(code, graph, *body)
    out = previous.Targets(code, objects)
    extension(code, graph, interrupts, out)
    active(code, graph, uses, out)
    strain(code, graph, interrupts, data, out)
    selectors(code, graph, out)
    endstops(code, graph, out)
    direct(code, graph, uses, out)
    snapshot(code, graph, uses, out)
    jobs(code, graph, uses, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (0, 61)
    return out.rows



def controls(code, graph, objects, interrupts, remaining, uses, data):
    def reject(c=code, obj=objects, cfg=graph, init=data):
        try:
            verify(c, cfg, obj, interrupts, remaining, uses, init)
        except AssertionError:
            return
        raise AssertionError("mutation accepted")

    # Alter the geometry and warm-up axes, byte loads, sample wrap,
    # cartesian selectors and offsets, wrapper and closure.
    changes = ((0x201a6, 0xe084), (0x22ea6, 0xe015), (0x3817a, 0x9613),
               (0x1ee3c, 0x3083), (0x32ffa, 0x9478), (0x986e, 0xe089),
               (0x9cf4, 0x965e), (0xd03c, 0xe083), (0x37078, 0x963c),
               (0xba76, 0xe095), (0x279dc, 0x30c4), (0x23f9c, 0x3024),
               (0x2fb62, 0x3003), (0x27da0, 0x4f1e), (0x27d90, 0xe03b))
    for p, op in changes:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for end in (0x27e+15, 0x6b1+7, 0xa9d+5):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    for index in (0x222, 0xbe):
        altered = bytearray(data)
        altered[index] = 9
        reject(init=altered)
    tables, edges, rev, calls = graph
    for target, bypass in ((0x20a2a, 0x1ee2e), (0x3818c, 0x38186),
                           (0x332a8, 0x33280), (0x9c5e, 0x9c5c),
                           (0x27a0c, 0x279dc), (0x2f3e4, 0x2f3c8)):
        changed = rev.copy()
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    return len(changes)+11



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
        args = code, graph, objects, interrupts, remaining, uses
        remaining -= prior.verify(*args).keys()
        assert mem.counts(code, remaining) == (30, 247)
        rows = verify(*args, thermal.initial(path))
        tests = controls(*args, thermal.initial(path))
        left = remaining-rows.keys()
        assert mem.counts(code, left) == (30, 186)
        results.append((rows, left))
        print("X44_MOTIONXZ", path.name, mem.counts(code, rows), "controls", tests,
              "remaining", mem.counts(code, left), flush=True)
    assert results[0] == results[1]
    print("X44_MOTIONXZ_BOTH writes=0 reads=61 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
