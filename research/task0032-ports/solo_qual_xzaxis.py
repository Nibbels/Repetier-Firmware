"""Linked X44 #2997 and #1433, axis indices and motion targets through Z."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzstatic as st
import solo_qual_xzspill as spill
from solo_qual_xzspill import stable, caller_window, straight, irq, frame, word


def allocation(path):
    objects = st.allocation(path)
    with ZipFile(path) as z:
        elf = z.read(irq.BOARD+'/build/Repetier.ino.elf')
    assert objects[0x20e][:2] == (0x20e, 1) and elf[247464+14] == 255
    return objects


def origins(code, graph, pc, reg):
    """Last writes of one preserved byte, including LDI and MOVW."""
    _, _, rev, calls = graph
    assert 2 <= reg <= 17
    todo, seen, writes = [pc], set(), set()
    while todo:
        k = todo.pop()
        if k in seen:
            continue
        seen.add(k)
        assert k not in calls.values() and rev[k]
        for p in rev[k]:
            x = word(code, p)
            assert calls.get(p) not in (0x3c45a, 0x3c51c, 0x3c552)
            if st.overwrites(x) == (reg & 30) and (x >> 8 == 1 or ((x >> 4 ^ reg) & 1) == 0):
                writes.add(p)
            else:
                todo.append(p)
    return writes


def requests(code, graph, extra):
    _, _, rev, calls = graph
    for target, opcode, budget, pcs in (
            (0x20c4a, '2506', 52, (0x13bbe, 0x13bcc, 0x13bda)),
            (0x36f58, 'acb7', 56, (0x34678, 0x345b2, 0x345d8, 0x346a2))):
        assert rev[target] == set(pcs)
        for i, pc in enumerate(pcs):
            assert calls[pc] == target
            straight(code, rev, pc-6, f'6{i}e0ce0101960f94'+opcode)
            assert caller_window(code, graph, pc, 1, 48) == (1, budget, 48)
    straight(code, rev, 0x20c4a, '8f929f92af92bf92ff920f931f93cf93df9300d000d01f921f92cdb7deb78c01f62e')
    for pc in (0x20c86, 0x20cae):
        assert origins(code, graph, pc, 15) == {0x20c6a}
        assert all(origins(code, graph, pc, i) == {0x20c68} for i in (16, 17))
    straight(code, rev, 0x20c86, '6f2dc8010f947c05')
    straight(code, rev, 0x20cae, '24e0f29ef0011124e00ff11f')
    extra[0x20cb8] = 30, ('request3', 0)
    straight(code, rev, 0x36f58,
             '2f923f924f925f926f927f928f929f92af92bf92cf92df92ef92ff920f931f93cf93df93'
             'cdb7deb760970fb6f894debf0fbecdbf5c01162f19014a01633009f0')
    for pc in (0x36fea, 0x370b6):
        assert origins(code, graph, pc, 17) == {0x36f8e}
        assert all(origins(code, graph, pc, i) == {0x36f8c} for i in (10, 11))
    straight(code, rev, 0x36fea, '812f90e0fc01ee0fff1fee0fff1fea0dfb1dc082d182e282f382408a518a628a738aa80eb91ef501')
    straight(code, rev, 0x370b6, '84e0189ff0011124ea0dfb1d')
    extra[0x36ffa] = extra[0x370c0] = 30, ('request4', 0)
    extra[0x37010] = 30, ('flags', 0)
    # Both branches call the same helper with the original Y+1 and a
    # selector from 0..3. Its fourth caller passes moveTarget and 0..2.
    straight(code, rev, 0x36f98, '58c0')
    straight(code, rev, 0x36f9a, '69017a01002309f4')
    straight(code, rev, 0x36fa4, '63e00f947c05')
    straight(code, rev, 0x3704a, '002399f00f947c05')
    for pc, prev in ((0x36f98, 0x36f96), (0x36f9a, 0x36f96), (0x36fa4, 0x36fa0), (0x3704a, 0x36f98)):
        assert rev[pc] == {prev}
    assert rev[0x20af8] == {0x20c8a, 0x223de, 0x36fa6, 0x3704e}
    straight(code, rev, 0x20af8, '4f925f926f927f928f929f92af92bf92cf92df92ef92ff92cf93df93cdb7deb760970fb6f894'
             'debf0fbecdbf29013a0124e0629ff0011124e80ff91f')
    extra[0x20b32] = 30, ('both', 0)


def jog(code, graph, extra):
    _, edges, rev, calls = graph
    slots = set(edges) | set().union(*(irq.audit(code, v)[1] for v in irq.VECTORS))
    assert {k for k in slots if word(code, k) & 0xfe0f == 0x9200 and word(code, k+2) == 0x20e} == {
        0x7bbe, 0x224aa, 0x16688, 0x166c6}
    for pc in (0x7bbc, 0x224a8):
        straight(code, rev, pc, '8fef80930e02')
    for i, pc in enumerate((0x1686a, 0x1691a, 0x1627c)):
        assert word(code, pc) == 0xe010+i
    for pc in (0x16688, 0x166bc, 0x166c2, 0x1632c, 0x16812):
        assert origins(code, graph, pc, 17) == {0x1686a, 0x1691a, 0x1627c}
    straight(code, rev, 0x16684, '0230e8f010930e02')
    straight(code, rev, 0x166bc, '812f023010f4')
    straight(code, rev, 0x166c2, '812f8460')
    assert rev[0x166c2] == {0x166c0, 0x16686} and rev[0x166c6] == {0x166c0, 0x166c4}
    assert code[0x166c6:0x166ca] == bytes.fromhex('80930e02')
    # Only the unmarked values 0..2 reach the address calculation.
    straight(code, rev, 0x22276, '2f923f924f925f927f928f929f92af92bf92cf92df92ef92ff920f931f93cf93df93'
             '00d000d01f921f92cdb7deb770900e023fef731679f1')
    straight(code, rev, 0x222ae, '872d847090915608992309f440c0')
    straight(code, rev, 0x2233c, '8111b4c0')
    straight(code, rev, 0x22340, '8091a20a8111b0c0')
    straight(code, rev, 0x22348, '072d10e082e0e2e7f4e0781669f0')
    for pc, prev in ((0x222ae, 0x222ac), (0x2233c, 0x222ba), (0x22340, 0x2233c),
                     (0x22348, 0x22344), (0x22356, 0x22354), (0x22360, 0x2235e)):
        assert rev[pc] == {prev}
    straight(code, rev, 0x22356, '93e0e3e6f8e0791641f0')
    straight(code, rev, 0x22360, 'f80193e0')
    straight(code, rev, 0x22364, 'ee0fff1f9a95e1f7ea5af54f')
    assert rev[0x22364] == {0x22362, 0x2236a} and rev[0x22370] == {0x22354, 0x2235e, 0x2236e}
    assert word(code, 0x22370) == 0xb78f
    extra[0x22370] = 30, ('position', 0)
    for pc in (0x2239a, 0x2241e):
        assert origins(code, graph, pc, 16) == {0x22348} and origins(code, graph, pc, 17) == {0x2234a}
    assert origins(code, graph, 0x223d4, 7) == {0x222a4}
    straight(code, rev, 0x223d4, 'a2019101672d8eec96e00f947c05')
    straight(code, rev, 0x2239a, '4801880c991c880c991c')
    extra[0x223a2] = 8, ('index', 0)
    straight(code, rev, 0x2241e, 'f801e253f94f81e0')
    extra[0x22422] = 30, ('marked', 0)
    # In the producer, Y+24/25 saves four times the index.
    straight(code, rev, 0x1632c, 'a4e01a9fa0011124598f488ffa01e757fb4f')
    extra[0x1633c] = 30, ('steps', 0)
    caller_window(code, graph, 0x1632c, 1, 25)
    for pc in (0x1647a, 0x165c6, 0x16600):
        stable(code, graph, 0x16336, pc, 24, 2)
    straight(code, rev, 0x1647a, 'fe01319680e1df01')
    straight(code, rev, 0x16482, '1d928a95e9f7288d398de20ff31f')
    assert rev[0x16482] == {0x16480, 0x16486}
    extra[0x1648e] = 30, ('local16', 0)
    for pc in (0x165c6, 0x16600):
        straight(code, rev, pc, 'e88df98de054f94f')
        extra[pc+6] = 30, ('cartesian', 0)
    straight(code, rev, 0x1640a, '42e754e05a8b498b')
    straight(code, rev, 0x16812, '58e0159fc0011124dc01aa5ab54fba8ba98bf6cd')
    assert rev[0x16412] == {0x16410, 0x16824} and word(code, 0x16412) == 0x01b7
    for pc in (0x16498, 0x1672c):
        stable(code, graph, 0x16412, pc, 17, 2)
        straight(code, rev, pc, 'e989fa89')
        extra[pc+2] = 30, ('saved', 0)


def limits(code, graph, extra):
    _, _, rev, _ = graph
    # Subtract 0x411 then compare the unsigned result against six.
    # Split the surviving range at 0x414 and subtract its triple's base.
    straight(code, rev, 0x1a870, 'c301815194400697e8f684e1681684e078060cf042c1')
    assert rev[0x1a886] == {0x1a882} and word(code, 0x1a886) == 0xe181
    straight(code, rev, 0x1ab0a, '84e1bdce')
    straight(code, rev, 0x1a888, '362c381a94e0399e20011124')
    assert rev[0x1ab0a] == {0x1a884} and rev[0x1a888] == {0x1a886, 0x1ab0c}
    # Signed lower and upper guards admit 0x408..0x40e. The equality
    # test at 0x1a81a excludes 0x40e before the split at 0x40b.
    straight(code, rev, 0x1a812, '3c01462f8e30944009f4')
    straight(code, rev, 0x1a81e, '8fe0681684e07806f4f498e0691694e079060cf097c0')
    straight(code, rev, 0x1a962, '8be0681684e078060cf463c0')
    assert rev[0x1a96e] == {0x1a96a} and word(code, 0x1a96e) == 0xe08b
    straight(code, rev, 0x1aa34, '88e09ccf')
    straight(code, rev, 0x1a970, '362c381a94e0399e20011124')
    assert rev[0x1a81e] == {0x1a81a} and rev[0x1a962] == {0x1a832}
    assert rev[0x1aa34] == {0x1a96c} and rev[0x1a970] == {0x1a96e, 0x1aa36}
    extra[0x1a890] = extra[0x1a978] = 4, ('index', 0)
    # Three ADC channels. At index three CPC terminates the clear.
    st.prior.prior.zero_before(code, graph, 0x35eda, 0x35ec0)
    straight(code, rev, 0x35eda, '90e080e0')
    straight(code, rev, 0x35ede, 'fc01ee0fff1fe058f74f11821082fc01ee0fff1fee0fff1fef58f74f'
             '1082118212821382fc01e358f74f1082fc01e457f74f108201968330910511f7')
    assert rev[0x35ede] == {0x35edc, 0x35f18}
    for pc, name in ((0x35ee6, 'value'), (0x35ef8, 'time'), (0x35f06, 'ready'), (0x35f0e, 'sample')):
        extra[pc] = 30, (name, 0)


# (owner or zero for local, first possible address, stride, count).
# Local addresses are relative to the beginning of the checked window.
WINDOWS = {
    'request3': ((0, 0, 4, 3),), 'request4': ((0, 0, 4, 4),),
    'flags': ((0, 0, 1, 4),), 'local16': ((0, 0, 4, 3),),
    'both': ((0, 0, 4, 4), (0x6ce, 0x6ce, 4, 3)),
    'marked': ((0x6ce, 0x6ce, 1, 3),), 'steps': ((0x489, 0x489, 4, 3),),
    'cartesian': ((0x6c0, 0x6c0, 4, 3),),
    'position': ((0xa46, 0xa56, 8, 2), (0x45e, 0x472, 0, 1)),
    'saved': ((0xa46, 0xa56, 8, 3), (0x45e, 0x472, 0, 1)),
    'value': ((0x880, 0x880, 2, 3),), 'time': ((0x871, 0x871, 4, 3),),
    'ready': ((0x87d, 0x87d, 1, 3),), 'sample': ((0x88c, 0x88c, 1, 3),),
}


def analyze(code, graph, objects):
    extra = {}
    requests(code, graph, extra)
    jog(code, graph, extra)
    limits(code, graph, extra)
    uses, _ = st.collect(code, graph, extra)
    rows = {}
    for p, cases in uses.items():
        proof = set()
        if any(tag is None for _, tag, _ in cases):
            continue
        choices = {(name, d, q) for _, tag, q in cases for name, d in st.choices(tag)}
        for name, d, q in choices:
            off = irq.signed(q+d, 16)
            if name == 'index':
                # Four times 0..2, plus the linked constant and LDD/STD displacement.
                if off not in objects:
                    break
                candidates = ((objects[off][0], 0, 4, 3),)
            elif name in WINDOWS:
                candidates = WINDOWS[name]
            else:
                break
            for owner, start, step, count in candidates:
                for i in range(count):
                    addr = start+i*step+off
                    if owner:
                        assert addr in objects and objects[addr][0] == owner, hex(p)
                    else:
                        assert 0 <= addr < (16 if name == 'local16' else 48), hex(p)
                    proof.add((owner, addr))
        else:
            assert proof
            rows[p] = proof
    return rows


def verify(code, graph, objects):
    """After local.check(code) and allocation() for the pinned ZIP."""
    prior = st.local.verify(code, graph)
    prior.update(st.analyze(code, graph, objects)[0])
    prior.update(spill.analyze(code, graph, objects))
    rows = analyze(code, graph, objects)
    assert not prior & rows.keys()
    writes, reads = st.post.inventory(code, graph[1])['Z']
    assert (len(rows.keys() & writes), len(rows.keys() & reads), len(rows)) == (62, 56, 118)
    data = repr(sorted((p, sorted(proof)) for p, proof in rows.items())).encode()
    assert sha256(data).hexdigest() == '3d16d363821b3e67378b419c559933f3da5eb5937aa7658dfe49e81a7b2dc7f9'
    return set(rows)


def controls(code, graph, objects):
    changes = ((requests, 0x3469c, 0xe064),   # fourth caller uses index four
               (requests, 0x20cae, 0xe025),   # multiply by five
               (jog, 0x1686a, 0xe013),        # extra axis in producer
               (jog, 0x166c4, 0x6088),        # different marker bit
               (jog, 0x222b0, 0x7088),        # test the wrong bit
               (limits, 0x1a876, 0x9707),     # accept a seventh identifier
               (limits, 0x35f14, 0x3084))     # fourth channel
    for check, pc, op in changes:
        data = bytearray(code)
        assert word(data, pc) != op
        data[pc:pc+2] = op.to_bytes(2, 'little')
        try:
            check(data, graph, {})
        except AssertionError:
            continue
        raise AssertionError(hex(pc))
    # For index three, offset 45 would reach offset 48 in 48 bytes.
    data = bytearray(code)
    assert word(code, 0x37012) == 0xa614
    data[0x37012:0x37014] = bytes.fromhex('15a6')
    try:
        analyze(data, graph, objects)
    except AssertionError as error:
        assert error.args == ('0x37012',)
    else:
        raise AssertionError('last request flag')
    return len(changes)+1


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        objects = allocation(path)
        graph, _ = st.local.check(code)
        sites = verify(code, graph, objects)
        results.append(sites)
        print('XZ_AXIS', path.name, len(sites), 'controls',
              controls(code, graph, objects), flush=True)
    assert results[0] == results[1]
    print('XZ_AXIS_BOTH writes=62 reads=56 releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
