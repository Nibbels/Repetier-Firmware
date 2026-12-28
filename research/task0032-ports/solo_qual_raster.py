"""X44 #2997 and #1433, coordinate header of the raw bed scan."""
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_ui as ui
from solo_qual_offset import caller_window, frame, irq, reach, region, straight, transitive, word

POINT = 0x1bbde
DISPATCH = 0x24802
SELECT = 0x24b78
CELLS = 0xaa3
INDEX = 0x919
MAXIMUM = 0xbc4
TARGETS = {0x1bc14, 0x1bc16}
WRITES = {
    0x918: {0x24de0,0x24ed8,0x25244}, 0xbc3: {0x1e410,0x1fb50,0x1bc20},
    INDEX: {0x24de4, 0x1c04c, 0x25248}, MAXIMUM: {0x1e40c, 0x1fb58, 0x1bc2c},
    0x920: {0x3221c, 0x32226},
    0x907: {0x156aa, 0x1c084, 0x1c098, 0x1c17a, 0x24a78, 0x24b5e,
            0x24c6c, 0x24d12, 0x24fe2, 0x2502e},
    0x91d: {0x1569c, 0x16a96, 0x1d4be, 0x24a80, 0x29b2c},
    0x91f: {0x156a4, 0x16a9e, 0x1ae1c, 0x1ae50, 0x24b50, 0x2504e, 0x254a6, 0x25858, 0x29b34}}


def direct(code, points):
    out = {k:set() for k in WRITES}
    for pc in points:
        if word(code, pc)&0xfe0f == 0x9200 and word(code, pc+2) in out:
            out[word(code, pc+2)].add(pc)
    return out


def bounds(code, graph):
    _, edges, rev, calls = graph
    assert code[0x50be:0x50ce] == bytes.fromhex('27e1a8eab4e001c01d92a53db207e1f7')
    assert direct(code, edges) == WRITES
    straight(code, rev, 0x24dda, '81e080931a098093180980931909')
    # The same byte reaches the coordinate address and the new maximum.
    # The Z store targets the measured cell, not a byte in this count.
    straight(code, rev, POINT, '1091190900911809812f90e0fc012ce0029fe00df11d1124ee0fff1fed55f54f'
             'd183c083880f991fec01cd55d54fc701b6010f9415df79836883')
    assert 65536-0xf55d == CELLS and MAXIMUM == CELLS+2*12*12+1
    assert calls[0x1bc10] == 0x3be2a and calls[0x1bc10] not in frame.LOOSE_Y
    for p in transitive(graph, {0x1bc10}):
        x = word(code, p)
        assert x&0x1f0 != 0x110 and x&0xfff0 != 0x0180
        assert not (x>>12 in (4,5,6,7,14) and x&240 == 16)
        assert x == 0x9508 or (x&0x1f0 != 0x100 and
                                 not (x>>12 in (4,5,6,7,14) and x&240 == 0))
    straight(code, rev, 0x24fc2, '0091180948e1049f800111240d55154fc701b6010f9415dfd8016d937c93')
    straight(code, rev, 0x1bc18, '8091c30b801710f40093c30b')
    assert rev[0x1bc24] == {0x1bc1e, 0x1bc20}
    straight(code, rev, 0x1bc24, '8091c40b811710f41093c40b')
    assert word(code, 0x1e40c) == 0x9210 and 0x1e3f8 in calls.values()
    assert all(not frame.written(word(code, p))&1 for p in region(graph, 0x1e3f8, 0x1e40c))

    assert rev[0x1e410] == {0x1e40c} and word(code, 0x1e410) == 0x9210

    def saved(start, end, pair, ignored=()):
        ps = region(graph, start, end)
        assert all(not ui.low_write(word(code, p), r) for p in ps-set(ignored) for r in pair)
        return ui.restore(code, graph, {calls[p] for p in ps if p in calls}, pair)

    # The profile's Y dimension in the local header (Y+94+2) is tested
    # before publication. The later conversion writes to Y+1..Y+4.
    assert caller_window(code, graph, 0x1faaa, 94, 11) == (94,119,11)
    assert word(code,0x1f8ae) == 0x2411
    assert all(not frame.written(word(code,p))&1 for p in region(graph,0x1f8ae,0x1faaa))
    straight(code, rev, 0x1faaa, '4e01bee58b0e911c')
    saved(0x1fab0, 0x1fb58, (8,9))
    straight(code, rev, 0x1fae6, 'f40181818c3008f0cece')
    assert rev[0x1faf0] == {0x1faec}
    straight(code, rev, 0x1faf0, '82818c3008f0cace')
    assert rev[0x1faf8] == {0x1faf4}
    straight(code, rev, 0x1fb10, 'de0111961d018d010e944442')
    straight(code, rev, 0x1fb48, 'd40111962c9111972093c30b1296ac91a093c40b')
    ps = region(graph, 0x1faf8, 0x1fb58)
    assert ps & calls.keys() == {0x1fb18}
    assert all(word(code, p)&0xd208 != 0x8208 for p in ps)

    # Each revisit must pass CP r8,r12 / BRCC after loading the bound.
    # The loop may change r12 before this test. The winning value is
    # unchanged on the path from the successful edge through the move.
    # Include the X coordinate to keep the preceding Z store within
    # the 288 cell bytes, away from the two stored dimensions.
    assert rev[0x24bb0] == {0x24bac}
    assert word(code,0x24bac) == 0x9090 and word(code,0x24bae) == 0xbc3
    assert saved(0x24bb0, 0x24bc4, (8,9)) == 3
    straight(code, rev, 0x24bc4, '9d1408f44cc3')
    assert rev[0x24bca] == {0x24bc6} and word(code,0x24bca) == 0x24cc
    assert word(code,0x25244) == 0x92d0
    xs = region(graph,0x24bca,0x25244)
    assert {p for p in xs if ui.low_write(word(code,p),13)} == {0x24c0a}
    assert ui.restore(code,graph,{calls[p] for p in xs if p in calls},(12,13)) == 574
    assert word(code, 0x24bb0) == 0x9080 and word(code, 0x24bb2) == MAXIMUM
    assert saved(0x24bb0, 0x24be6, (8,9)) == 3
    straight(code, rev, 0x24be6, '8c1408f439c3')
    assert rev[0x24bec] == {0x24be8} and word(code, 0x24bec) == 0x2d0c
    assert word(code, 0x24c10) == 0x20cc and word(code, 0x25248) == 0x92c0
    assert word(code, 0x24c0a) == 0x20dd
    assert saved(0x24bec, 0x25248, (12,13), {0x24c0a,0x24c10}) == 574


def dispatch(code, graph):
    tables, edges, rev, calls = graph
    def block(p, raw):
        end = p+len(raw)//2
        assert code[p:end] == bytes.fromhex(raw)
        for k in range(p+2, end, 2):
            if k in edges:
                assert rev[k] and all(p <= q < k for q in rev[k])
    # One dispatcher at a time. Both a nested dispatch and a discard
    # defer to the owning caller while dispatching is nonzero.
    assert rev[DISPATCH] == {0x32222} and calls[0x32222] == DISPATCH
    block(0x3221a, '81e0809320098c2f0f94012410922009')
    block(0x321e6, 'cf939091200991112bc0')
    block(0x24546, '8091200981110ec0')
    block(0x2456a, '81e0809321090895')
    assert edges[0x321ee] == {0x32246} and edges[0x2454c] == {0x2456a}
    assert rev[0x321f0] == {0x321ec} and rev[0x2454e] == {0x2454a}
    # Illegal index after ADD. No intervening selection of a scan phase
    # before requestAbort(8). Even an existing reason clears the retry.
    block(0x1c042, '8091190990911a09890f809319098c3008f188e01f910f91ff90ef90df90cf900c943ab5')
    block(0x24ed2, '809118098f5f809318098c3020f0')
    assert word(code,0x24ee0) == 0xe088 and edges[0x24ee0] == {0x24ee2}
    assert calls[0x24ee2] == 0x16a74 and edges[0x24ee6] == {0x24c70}
    assert edges[0x1c052] == {0x1c054, 0x1c096}
    block(0x16a74, 'cf93c82f80911d09882359f08c2f0e94576c882341f080911d090e94576c811102c0')
    assert rev[0x16a96] == {0x16a92,0x16a7e} and rev[0x16a9a] == {0x16a88,0x16a94,0x16a96}
    assert word(code, 0x16a96) == 0x93c0
    block(0x16a9a, '10921e0910921f09cf910895')
    # An incoming zero cannot displace a nonzero reason.
    block(0xd8ae, '982f8fee890f823038f081e09d3031f0953121f080e0089581e00895')
    assert rev[0x1bf8e] == {0x1c170,0x250c6} and edges[0x1c170] == {0x1bf8e}
    assert rev[0x1c0b2] == {0xd7bc,0x25056} and edges[0xd7bc] == {0x1c0b2}
    assert rev[0xd78c] == {0x25042}
    assert rev[0x1bb58] == {0x1c148,0x250b4}
    for p, root in ((0x25042,0xd78c),(0x25056,0x1c0b2),(0x250c6,0x1bf8e)):
        assert calls[p] == root and edges[p+4] == {0x24c70}
    block(0x24c70, 'cd58df4f0fb6f894debf0fbecdbfdf91cf911f910f91ff90ef90df90cf90bf90af909f908f907f906f905f904f903f902f900895')

    # Explore all ordinary instructions and calls. The named cuts below
    # are either the tested locks or the successful arms of idle tests.
    def walk(start, cuts):
        seen, todo = set(), [start]
        while todo:
            p = todo.pop()
            if p in seen or p in cuts:
                continue
            seen.add(p)
            todo.extend(edges[p])
            if p in calls:
                todo.append(calls[p])
        return seen
    locks = {0x321e6, 0x24546}
    busy = locks | {0x1564a, 0x29aba}
    critical = (WRITES[0x918] | WRITES[INDEX] | WRITES[0x907] | WRITES[0x91d] | WRITES[0x920] |
                {0x24fc2,0xd7ca,0xd7f4,0x1ae50,0x1eb96,0x1ebc0,0x1eba6,0x1eb7a,POINT,SELECT}) - {0x16a96}
    # The only independent start clears retry and enters phase one.
    # The Z scan start cannot clear abort while the bed scan is active.
    block(0x15628, '80914c048111f8ca80910709863109f4f3ca80910709882321f081e00e943ab5ebca')
    block(0x1569c, '10921d0910921e0910921f0981e080930709')
    block(0x29ab2, '90910709911145c0')
    assert rev[0x1564a] == {0x15640} and rev[0x29aba] == {0x29ab6}
    for gate, end in ((0x1564a,0x1569c),(0x29aba,0x29b2c)):
        ps = region(graph, gate, end)
        assert (ps | transitive(graph, ps)) & critical == {end}
    ambient = walk(frame.fg.MAIN, {DISPATCH,0x24546,0x1564a,0x29aba})
    assert ambient & critical == WRITES[0x920]
    block(0x1eb9e, 'cf93df93c7e0d9e018820e9491f510922209109223091092240910922509ede1f9e01082118212821d8adf91cf910895')
    assert calls[0x24562] == 0x1eb9e and rev[0x24566] == {0x24562}
    assert walk(0x2454e, set()) & critical == {0x1eba6,0x1ebc0,0x1eb7a,0x1eb96}

    # For an active bed scan every path to the phase table passes the
    # abort test first. Aborting selects phase 22, outside the table.
    block(0x24a58, '80910709882309f410c680910709882309f402c180911d09882309f450c086e18093070910911d0910921d09')
    assert not walk(DISPATCH, locks|{0x24a58}) & critical
    assert edges[0x24a74] == {0x24b16} and rev[0x24b16] == {0x24a74}
    assert walk(0x24a76, busy) & critical == {0x24a78,0x24a80,0x1eba6,0x1ebc0}
    block(0x24b4c, '80911f0910921f09882329f00e9491f588e080930709')
    block(0x24b62, 'e0910709e150e53108f081c0f0e08827e254fa4d8e4f0d947de1')
    assert rev[0x24b62] == {0x24b56,0x24b5e}
    assert not walk(0x24b16,locks|{0x24b4c}) & critical
    assert edges[0x24b56] == {0x24b58,0x24b62}
    assert len(tables[SELECT]) == 21 and edges[0x24b6c] == {0x24c70}
    # A new scan has no retry. The only other dispatch able to set
    # retry while the bed scan is idle is Z phase eight. Throughout
    # that path the Z phase stays nonzero and bars a bed scan start.
    block(0x256b6, 'e0914c04e150ea3008f0d7caf0e08827e859f44d8e4f0d947de1')
    z = tables[0x256cc]
    assert len(z) == 10 and edges[0x24a60] == {0x25682}
    assert 0x1ae50 not in walk(0x25682, locks | {z[7]})
    assert walk(z[7], locks | {0x15630}) & critical == {0x1ae50,0x29b2c}
    assert rev[0x15630] == {0x1562c}
    assert edges[0x25758] == {0x2575c} and edges[0x2575c] == {0x24c70}
    assert edges[0x24b58] == {0x24b5c} and rev[0x24b58] == {0x24b56}
    assert rev[0x1eb9e] == {0x24562,0x24b04} and calls[0x24b04] == 0x1eb9e
    assert not walk(0x24a76, busy|{0x1eb9e}) & {0x1ebc0}
    assert walk(0x1c054,set()) & critical == set()
    # Phases 1..4 may repeat or select their immediate successor.
    # No retry or measurement before phase 5 reinitializes the index.
    block(0x24cae, '83e0ddcf')
    block(0x24d10, '84e080930709')
    block(0x24d72, '85e07bcf')
    assert word(code,0x24c6a) == 0xe082 and word(code,0x24c6c) == 0x9380
    for i, pred in enumerate((0x24c6a,0x24cb0,None,0x24d74,0x24e28)):
        entry = tables[SELECT][i]
        assert reach(entry, edges) & rev[0x24c6c] == ({pred} if pred else set())
        assert walk(entry, busy | {0x24de0}) & critical == (
            {0x24d12} if i == 2 else set() if i == 4 else {0x24c6c})


def verify(code, graph):
    bounds(code, graph)
    dispatch(code, graph)
    targets = set()
    for y in range(12):
        pos = CELLS + 2*y
        targets.update((pos, pos+1))
    assert targets == set(range(0xaa3, 0xabb))
    assert max(CELLS+2*(12*x+y)+1 for x in range(12) for y in range(12)) < 0xbc3
    return TARGETS.copy()


def objects(path):
    with ZipFile(path) as z:
        rows = z.read(irq.BOARD+'/symbols.txt').decode().splitlines()
    for base, size, label in ((0x907,22,'heatBedScanE'), (0xaa3,299,'workingMeshE')):
        row, = [r for r in rows if r.startswith(f'{base+0x800000:08x} {size:08x} B ')]
        assert label in row


def controls(code, graph):
    cases = ((0x1bc08,0x55cc,bounds), (0x1bc14,0x837a,bounds),
             (0x24dda,0xe08c,bounds), (0x1faf2,0x308d,bounds),
             (0x24be6,0x148d,bounds), (0x25248,0x92d0,bounds),
             (0x24edc,0x308d,dispatch), (0x1c050,0x308d,dispatch), (0x1c054,0xe080,dispatch),
             (0x156a4,0x9380,dispatch), (0x24b68,0x31e6,dispatch))
    for p, new, f in cases:
        assert word(code,p) != new
        data = bytearray(code)
        data[p:p+2] = new.to_bytes(2, 'little')
        try:
            f(data, graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation', hex(p)))
    return len(cases)


def run(arduino, native):
    results = []
    for path, pins in zip((arduino,native), irq.PINS, strict=True):
        code = irq.image(path,pins)
        objects(path)
        graph, interrupts = ui.prior.prior.check(code)
        assert not any(direct(code, interrupts).values())
        result = verify(code,graph)
        results.append({p:word(code,p) for p in result})
        print('RASTER',path.name,'write',len(result),'headerBytes',24,flush=True)
    assert results[0] == results[1]
    print('RASTER_BOTH','controls',controls(code,graph),'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
