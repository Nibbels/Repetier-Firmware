"""Solo X44, additional bounds on foreground Y pointers in #2997 and #1433.

Python 3.11+, both original ZIPs, in order. Keep assertions enabled.
"""
from collections import Counter, defaultdict
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_frame as frame
import solo_irq_preserve as irq
from solo_irq_preserve import word

SLOT = 0x1690
WRITE = SLOT + 91
ASCII = 0x5110
MESH = 0x1e102
DRIFT = 0x950


def objects(path):
    # The archive hash covers the symbol listing as well.
    expected = {0x23a: (36, 'scanSettingsE'), 0x27e: (16, 'axisMMPerSteps_'),
                0x432: (26, 'senseOffsetControl'), 0x6ce: (48, 'moveTarget'),
                0x907: (22, 'heatBedScanE'), DRIFT: (228, 'scanPressure'),
                SLOT: (93, 'commandQueueE')}
    with ZipFile(path) as z:
        lines = z.read(irq.BOARD+'/symbols.txt').decode().splitlines()
    for base, (size, label) in expected.items():
        one, = (line.split() for line in lines if line.startswith(f'{base+0x800000:08x} ')
                and label in line)
        assert int(one[1], 16) == size and one[2] in ('B', 'D')
    return {i for base, (n, _) in expected.items() if base != SLOT
            for i in range(base, base+n)}


def straight(code, rev, start, raw):
    data = bytes.fromhex(raw)
    assert code[start:start+len(data)] == data, hex(start)
    pc = start
    while pc < start+len(data):
        past = pc
        pc += irq.width(word(code, pc))
        if pc < start+len(data):
            assert rev[pc] == {past}
    assert pc == start+len(data)


def reach(start, edges, cut=None):
    seen, work = set(), [start]
    while work:
        pc = work.pop()
        if pc not in seen and pc != cut:
            seen.add(pc)
            work.extend(edges[pc])
    return seen


def zero_before(code, graph, site, prior):
    # From a known function entry or a call return to STS, trace every
    # incoming edge and check that none invalidates the zero register.
    _, _, rev, calls = graph
    region = reach(site, rev, prior)
    assert prior in calls or prior == 0x1bc34 and prior in calls.values()
    assert min(region) > prior and region.isdisjoint(calls.values())
    assert all(rev[p] and not frame.written(word(code, p)) & 1 for p in region)


def parser(code, graph, interrupts):
    _, edges, rev, calls = graph
    # The constructor clears the index. The only foreground writes
    # increment it, then replace 2 with 0 before any other code can see
    # that transient index in the foreground. Interrupts cannot write it.
    assert code[0x3b388:0x3b38c] == bytes.fromhex('1092eb16')
    writes = {pc for pc in set(edges) | interrupts if word(code, pc) & 0xfe0f == 0x9200
              and word(code, pc+2) == WRITE}
    assert writes == {0x1008a, 0x10092, 0x1028a, 0x10292} and not writes & interrupts
    for start, prior, raw in (
            (0x10084, 0x1005c, '2091eb162f5f2093eb16223011f41092eb16'),
            (0x10284, 0x10250, '8091eb168f5f8093eb16823011f41092eb16')):
        straight(code, rev, start, raw)
        assert edges[start+12] == {start+14, start+18}
        # r1 is zero at the previous call's return, and still zero at STS.
        zero_before(code, graph, start+14, prior)

    # Between LDS r12 and MUL r12,r8 there are two possible callees.
    # Require no register-destination encoding for r12 or MOVW to r12:r13.
    def no_r12(points):
        for p in points:
            x = word(code, p)
            assert x & 0xfff0 != 0x0160
            assert x & 0x1f0 != 0xc0 or x & 0xf800 == 0xf000

    assert code[0xf784:0xf788] == bytes.fromhex('c090eb16')
    region = reach(0xf944, rev, 0xf784)
    assert len(region) == 196 and not region.intersection(calls.values())
    assert all(rev[p] for p in region)
    no_r12(region)
    assert {p: calls[p] for p in region if p in calls} == {0xf81a: 0x33b94, 0xf8a4: 0x3396a}
    binary = reach(0x33b94, edges)
    assert len(binary) == 69 and not binary.intersection(calls)
    no_r12(binary)
    # ResendEnvelope::ascii pushes r12 as its third register and restores
    # it in the only epilogue. Verify all frame operations on both sides.
    straight(code, rev, 0x3396a, 'af92bf92cf92df92ff920f931f93cf93df9300d000d0cdb7deb7')
    straight(code, rev, 0x33b3a, '26960fb6f894debf0fbecdbfdf91cf911f910f91ff90df90cf90bf90af900895')
    body = reach(0x3396a, edges)
    assert len(body) == 276 and {p for p in body if word(code, p) == 0x9508} == {0x33b58}
    assert all(0x3396a <= p < 0x33b94 for p in body) and not rev[0x3396a] & body
    assert all(word(code, p) & 0xfe0f not in (0x920f, 0x900f) and
               word(code, p) not in (0xd000, 0xbfcd)
               for p in body if p >= 0x33984 and not 0x33b3a <= p < 0x33b5a)
    # Copy 45 to r8, multiply the index in r12, add 0x1690 and pass
    # r25:r24. The CPSE allows only the MOVW and CALL path to parseAscii.
    straight(code, rev, 0xf944, '0c2d10e02de2822ec89c6001112496012057394e79014111')
    assert rev[0xf95e] == {0xf95a}
    straight(code, rev, 0xf95e, 'c9010e948828')
    assert rev[ASCII] == {0xf960} and calls[0xf960] == ASCII
    straight(code, rev, ASCII, '8f929f92af92bf92cf92df92ef92ff920f931f93cf93df93ec01')


def mesh(code, graph):
    _, _, rev, calls = graph
    # shapeCorrectionAt allocates twenty bytes at Y+1 through Y+20.
    # The first call uses Y+11 and the second Y+1. Both preserve Y.
    straight(code, rev, 0x1ecc4, 'cdb7deb764970fb6f894debf0fbecdbf69017a019b01ac01'
             '60e0ce010b960e9481f0a701960161e0ce0101960e9481f0')
    assert rev[MESH] == {0x1ece2, 0x1ecf0} and all(calls[p] == MESH for p in rev[MESH])
    straight(code, rev, MESH, '2f923f924f925f926f927f928f929f92af92bf92cf92df92ef92ff920f931f93cf93df93ec01')


def pressure(code, graph, interrupts):
    _, edges, rev, calls = graph
    # Eight-bin scan. Every path from the initial LDI pair goes through
    # ADIW Y,8 once per iteration and terminates on reaching 0x0990.
    block = set(range(0x1be9c, 0x1bec2, 2))
    assert code[0x1be9c:0x1bec2] == bytes.fromhex(
        'c0e5d9e0eea0ffa0ec14fd040cf46701e8a4f9a44e145f040cf427012896e9e0c039de0779f7')
    assert all(rev[p] and rev[p] <= block for p in block-{0x1be9c})
    assert edges[0x1bec0] == {0x1bea0, 0x1bec2}
    assert DRIFT+8*8 == 0x990
    # The write path multiplies the index by 8. The only interposed
    # call preserves r15 even through the division helpers.
    straight(code, rev, 0x1bf14, 'f090d209e8e0fe9ee0011124c05bd64f5695479537952795'
             '240d351d3ba32aa32a2f30e050e040e00f945ee13da32ca38091c6099091c709'
             '9fa38ea38091c8099091c90999a788a781e08f0d883091f08093d209')
    assert edges[0x1bf62] == {0x1bf64, 0x1bf88} and rev[0x1bf88] == {0x1bf62}
    helpers = {calls[0x1bf3c]}
    scanned = set()
    while helpers:
        pc = helpers.pop()
        if pc not in scanned:
            scanned.add(pc)
            x = word(code, pc)
            assert x & 0x1f0 != 0xf0 and x & 0xfff0 != 0x0170
            helpers.update(edges[pc])
            if pc in calls:
                helpers.add(calls[pc])
    assert len(scanned) == 62
    # On a match with 8 the next index is zero.
    reset = {0x1afa4: 0x1af90, 0x1ba6a: 0x1b9f6, 0x1bd8c: 0x1bc34, 0x1bf88: 0x1bf3c}
    writes = {p for p in set(edges) | interrupts if word(code, p) & 0xfe0f == 0x9200
              and word(code, p+2) == 0x9d2}
    assert writes == reset.keys() | {0x1bf64} and not writes & interrupts
    for p, anchor in reset.items():
        assert word(code, p) == 0x9210
        zero_before(code, graph, p, anchor)


def targets(code, graph, static):
    # A pointer is known here only from a new pair of constants or one of
    # the verified object transfers. Both forms invalidate the frame model's
    # affine Y. Any other Y arithmetic discards this classification.
    _, edges, _, calls = graph
    rows = defaultdict(set)
    work = [(r, None, None, None) for r in {frame.fg.MAIN, *calls.values()}]
    seen = set()
    while work:
        item = work.pop()
        if item in seen:
            continue
        seen.add(item)
        pc, special, lo, hi = item
        x = word(code, pc)
        if x & 0xd008 == 0x8008:
            q = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
            if special == ASCII:
                assert q < 45, 'slot'
                rows[pc].add(('slot', (SLOT+q, SLOT+45+q)))
            elif special == MESH:
                assert q < 10, 'mesh'
                rows[pc].add(('mesh', (1+q, 11+q)))
            elif special == DRIFT:
                assert 34 <= q <= 41
                rows[pc].add(('drift', tuple(DRIFT+8*k+q for k in range(8))))
            elif lo is not None and hi is not None:
                addr = lo+256*hi+q
                assert addr in static or addr in (0x101, 0x102, 0x10b), 'address'
                rows[pc].add(('static' if addr in static else 'io', (addr,)))
            else:
                rows[pc].add(None)
        if pc in (0x1be9e, 0x1beb8, 0x1bf22):
            special, lo, hi = DRIFT, None, None
        elif pc in (0x5128, 0x1e126):
            assert x == 0x01ec
            special, lo, hi = (ASCII if pc == 0x5128 else MESH), None, None
        elif x & 0xf0f0 == 0xe0c0:
            special, lo = None, frame.immediate(x)
        elif x & 0xf0f0 == 0xe0d0:
            special, hi = None, frame.immediate(x)
        elif frame.written(x) & 6 or calls.get(pc) in frame.LOOSE_Y:
            special, lo, hi = None, None, None
        work.extend((p, special, lo, hi) for p in edges[pc])
    assert len(rows) == 3464+3843 and all(len(row) == 1 for row in rows.values())
    subset = {p: next(iter(row)) for p, row in rows.items() if None not in row}
    counts = Counter((cat, bool(word(code, pc) & 0x200)) for pc, (cat, _) in subset.items())
    amounts = {cat: (counts[cat, True], counts[cat, False],
                     len({a for name, row in subset.values() if name == cat for a in row}))
               for cat, _ in counts}
    assert amounts == {'slot': (55, 31, 90), 'mesh': (20, 0, 20), 'drift': (8, 4, 64),
                       'static': (49, 36, 77), 'io': (8, 8, 3)}
    assert all(0x1bea0 <= pc <= 0x1beae or 0x1bf30 <= pc <= 0x1bf5a
               for pc, (cat, _) in subset.items() if cat == 'drift')
    return subset


def check(code):
    graph = frame.fg.graph(code)
    _, obs, _ = frame.audit(code, graph)
    assert (obs['other'], obs['other_r']) == (253, 281)
    interrupts = set().union(*(irq.audit(code, v)[1] for v in irq.VECTORS))
    parser(code, graph, interrupts)
    mesh(code, graph)
    pressure(code, graph, interrupts)
    return graph, interrupts


def controls(code, graph, interrupts, static):
    # All edits keep instruction lengths and branch targets unchanged.
    for pc, value, case, reason in (
            (0x1008e, 0x3023, 'parser', '0x10084'),  # wrap at three
            (0xf948, 0xe22e, 'parser', '0xf944'),    # multiply by 46
            (0x1ece0, 0x960c, 'mesh', '0x1ecc4'),    # second area starts at +12
            (0x1bf18, 0xe0e9, 'pressure', '0x1bf14'),
            (0x512a, 0xa61d, 'target', 'slot'),      # offset 45
            (0x1e202, 0x879a, 'target', 'mesh'),     # offset 10
            (0x318e0, 0xe2d1, 'target', 'address')): # stack range
        changed = bytearray(code)
        assert word(code, pc) != value
        changed[pc:pc+2] = value.to_bytes(2, 'little')
        try:
            if case == 'parser':
                parser(changed, graph, interrupts)
            elif case == 'mesh':
                mesh(changed, graph)
            elif case == 'pressure':
                pressure(changed, graph, interrupts)
            else:
                targets(changed, graph, static)
        except AssertionError as error:
            assert error.args == (reason,), (hex(pc), error.args)
        else:
            raise AssertionError(('accepted mutation', hex(pc)))


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        static = objects(path)
        graph, interrupts = check(code)
        rows = targets(code, graph, static)
        write = sum(bool(word(code, p) & 0x200) for p in rows)
        read = len(rows)-write
        assert (write, read) == (140, 79)
        results.append(rows)
        print('ACCESS', path.name, len(rows), 'write', write, 'read', read, flush=True)
    assert results[0] == results[1]
    controls(code, graph, interrupts, static)
    print('ACCESS_BOTH', 'remaining', 253-write, 281-read, 'controls', 7, 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
