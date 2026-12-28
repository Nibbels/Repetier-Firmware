"""Linked X44 #2997 and #1433, X/Z through spills and indexed arrays."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzstatic as st
import solo_qual_motion as motion
import solo_qual_startup as startup
from solo_qual_offset import region, caller_window, frame, irq, word, straight
from solo_qual_temperature import sources


def stable(code, graph, start, end, lo, size, allowed=()):
    """No direct clobber between saving a pointer and its use.

    start is the last instruction of the save, leaving Y unshifted.
    Track temporary ADIW/SBIW displacements on every path to end.
    """
    _, edges, rev, calls = graph
    focus = region(graph, start, end)
    work, seen, writes = [(p, 0) for p in edges[start]], {}, set()
    while work:
        k, y = work.pop()
        if k not in focus:
            continue
        if k in seen:
            assert seen[k] == y
            continue
        seen[k] = y
        x = word(code, k)
        assert calls.get(k) not in frame.LOOSE_Y and x != 0xbfcd
        if x & 0xd208 == 0x8208 and lo <= y+st.displacement(x) < lo+size:
            writes.add(k)
        assert x & 0xfe0f not in (0x9209, 0x920a)
        if frame.written(x) & 6:
            assert x & 0xfe30 == 0x9620
            y += (-1 if x & 256 else 1)*((x & 15) | (x >> 2 & 48))
        work.extend((n, y) for n in edges[k])
    assert seen.keys() == focus and seen[end] == 0 and writes == set(allowed), (hex(end), writes)
    return seen


def buffers(code, graph, extra):
    _, _, rev, calls = graph
    assert rev[0x1ae5c] == {0x1cafc} and calls[0x1cafc] == 0x1ae5c
    straight(code, rev, 0x1caee, 'be016f5f7f4f8091240a9091250a0e942ed7')
    assert caller_window(code, graph, 0x1cafc, 1, 22) == (1, 40, 22)
    assert rev[0x37ed2] == {0x25c08, 0x25c14, 0x25f2c}
    for pc, offset in ((0x25c08, 33), (0x25c14, 17), (0x25f2c, 1)):
        assert calls[pc] == 0x37ed2
        straight(code, rev, pc-4, f'ce01{4*(offset//16)}1960f9469bf')
        assert caller_window(code, graph, pc, offset, 16) == (offset, 115, 16)
    for root, arg, save, slot, saved, loads, raw, symbol in (
            (0x1ae5c, 22, 0x1aeb8, 41, '7aa769a7', (0x1b592, 0x1b5b6, 0x1b5e2), 'e9a5faa5', 'out22'),
            (0x37ed2, 24, 0x37f06, 12, '9d878c87', (0x37fde, 0x3802e), 'ec85fd85', 'out16')):
        assert sources(code, graph, save, arg) == {(root, arg, True)}
        straight(code, rev, save, saved)
        caller_window(code, graph, save, slot, 2)
        for pc in loads:
            stable(code, graph, save+2, pc, slot, 2)
            straight(code, rev, pc, raw)
            extra[pc+2] = 30, (symbol, 0)
    # The serial frame argument can be static (0x724) or local.
    assert rev[0x33c1e] == {0xd6b8, 0xf772}
    straight(code, rev, 0xd6b4, 'ce0101960f940f9e')
    assert caller_window(code, graph, 0xd6b8, 1, 101) == (1, 110, 101)
    extra[0xd6b6] = 24, ('frame', 0)


def arrays(code, graph, extra):
    _, edges, rev, calls = graph
    startup.verify(code, graph)
    extra[0x9534] = 30, ('sample', 0)
    extra[0x1eed4] = 30, ('sample', 11)
    motion.homing(code, graph)
    straight(code, rev, 0x203fc, 'cf2dd0e0fe0183e0')
    straight(code, rev, 0x20404, 'ee0fff1f8a95e1f7ea5af54f1082118212821382fe0193e0')
    straight(code, rev, 0x2041c, 'ee0fff1f9a95e1f7ea5bf54f')
    for pc in (0x20404, 0x2041c):
        assert rev[pc] == {pc-2, pc+6} and rev[pc+2] == {pc}
    extra[0x2040e] = 30, ('xy', 0)
    extra[0x20426] = 30, ('xy', -16)
    # Seven pointers advance four bytes for each axis. The 12-byte
    # Cartesian array at 0x6c0 is skipped when r3 reaches three.
    st.prior.prior.zero_before(code, graph, 0x272e2, 0x2727c)
    straight(code, rev, 0x272ae,
             '89e894e09a8789870ee712e0ebe2f3e0fa83e98383e195e09c838b83ebe1f3e0fe83ed83'
             '83e095e098878f83e0ecf6e0fc87eb87312c')
    straight(code, rev, 0x272e4,
             'e985fa85c190d190e190f190fa87e987a701960160e070e080e89fe30f94a3de4b015c01f3e03f1629f1'
             'f8014080518062807380ac019b01c301b2010f94d6dc8823c1f0eb85fc856081718182819381'
             '0f94dddca30192010f943cdda70196010f943cdd0f94e3dfeb85fc856083718382839383')
    straight(code, rev, 0x27358,
             'f80181929192a192b1928f01e981fa812191319141915191fa83e983c701b6010f943cdd0f941cdf'
             'eb81fc816193719381939193fc83eb83ed81fe812191319141915191fe83ed83c701b6010f943cdd0f941cdf'
             'ef81f8856193719381939193f887ef8333948b859c8504969c878b8794e039128bcf')
    assert rev[0x272e4] == {0x272e2, 0x273cc} and rev[0x27358] == {0x2730c, 0x27326, 0x27356}
    assert edges[0x273ca] == {0x273cc, 0x273ce} and edges[0x273cc] == {0x272e4}
    ps = region(graph, 0x272e2, 0x273cc)
    assert all(calls[k] not in (*frame.LOOSE_Y, 0x3c51c, 0x3c552) for k in ps & calls.keys())
    assert caller_window(code, graph, 0x272ae, 1, 12) == (1, 12, 12)
    for pc, base in ((0x272e6, 0x489), (0x2730e, 0x27e), (0x2732a, 0x6c0), (0x2734e, 0x6c0),
                     (0x27358, 0x27e), (0x27366, 0x32b), (0x27382, 0x513), (0x27392, 0x31b),
                     (0x273ae, 0x503)):
        extra[pc] = 30, (f'axis{base:x}', 0)


def movement(code, graph, extra):
    _, edges, rev, calls = graph
    motion.cursor(code, graph)
    assert rev[0x22586] == {0x13bf8, 0x3187a, 0x34616}
    for pc in rev[0x22586]:
        assert calls[pc] == 0x22586
        straight(code, rev, pc-4, 'ce0101960f94c312')
        caller_window(code, graph, pc, 1, 47)
    assert sources(code, graph, 0x22628, 24) == {(0x22586, 24, True)}
    straight(code, rev, 0x22626, '2f969faf8eaf2f97')
    caller_window(code, graph, 0x22626, 77, 2)
    stable(code, graph, 0x2262c, 0x22d28, 77, 2)
    for k, reg, raw in ((0x227c2, 26, '2f96aeadbfad2f97'), (0x227e2, 30, '2f96eeadffad2f97')):
        stable(code, graph, 0x2262c, k, 77, 2)
        straight(code, rev, k, raw)
        extra[k+4] = reg, ('input', 0)
    # The next callee gets a pointer to one of four Y+53 slots,
    # Y+21 as scratch area, the saved argument and the axis index.
    assert rev[0x22d20] == {0x227c0}
    straight(code, rev, 0x227bc, '53e06512afc2')
    assert rev[0x227bc] == {0x227ba, 0x229a4}
    straight(code, rev, 0x26d32, 'bf87ae875b8b4a8b798b688b8d87')
    assert rev[0x26d32] == {0x26d30, 0x26d1e}
    caller_window(code, graph, 0x26d32, 11, 11)
    assert 0x26d3e in region(graph, 0x26cc6, 0x26d40)
    stable(code, graph, 0x26ccc, 0x26d3e, 11, 2)
    for k in (0x26fec, 0x270c4, 0x270fa):
        stable(code, graph, 0x26d3e, k, 14, 2)
        straight(code, rev, k, 'ee85ff85')
        extra[k+2] = 30, ('cursor', 0)
    stable(code, graph, 0x26d3e, 0x26d76, 11, 9)
    straight(code, rev, 0x26d76, '2d85f4e02f9f8001112448895989040f151f')
    extra[0x26d86] = 16, ('input4', 0)
    for k, raw in ((0x26e7e, 'e889f9892b853c85e20ff31f'), (0x26f66, 'e889f9892b853c85e20ff31f'),
                   (0x26f90, 'e889f9894b855c85e40ff51f')):
        stable(code, graph, 0x26d3e, k, 11, 9)
        straight(code, rev, k, raw)
        extra[k+10] = 30, ('input1', 0)
    for k in (0x26eb6, 0x26ed6, 0x26f74):
        stable(code, graph, 0x26d3e, k, 18, 2)
        assert sources(code, graph, k+4, 2) == {(0x26cd6, 2, False)}
        if k != 0x26ed6:
            straight(code, rev, k, 'ea89fb89e20df31d')
            extra[k+6] = 30, ('scratch4', 0)
    straight(code, rev, 0x26ed6, '8a899b89820d931d9d8b8c8b')
    stable(code, graph, 0x26ee0, 0x26f5a, 20, 2)
    straight(code, rev, 0x26f5a, 'ec89fd89')
    extra[0x26f5c] = 30, ('scratch4', 0)
    # The offset used with scratch is 7 + 4*i, hence 18 at i=2.
    caller_window(code, graph, 0x22d20, 21, 19)
    stable(code, graph, 0x26d3e, 0x26f28, 18, 2)
    straight(code, rev, 0x26f28, 'ea89fb89')
    extra[0x26f2a] = 30, ('scratch', 0)
    # Axis 2 selects the Z object instead of one of two XY positions.
    extra[0x26d30] = 30, ('xy', 0)
    assert sources(code, graph, 0x26d4e, 2) == {(0x26cd6, 2, False)}
    straight(code, rev, 0x26d4e, '910122583d4f3e832d83')
    extra[0x26d52] = 18, ('axis27e', 0)


def queue(code, graph, extra):
    _, edges, rev, calls = graph
    # The write head is bounded by the X/Z static pass. Save one copy
    # in Y+11/12. The second copy at Y+1 is decremented modulo 40.
    straight(code, rev, 0x170c6, 'f0908e162f2d30e03c872b8711e4129ff001139ff00d1124ed59f34f')
    caller_window(code, graph, 0x170c6, 1, 12)
    extra[0x170e0] = 30, ('head', 0)
    for pc in (0x17158, 0x171b4, 0x1723a, 0x17546, 0x175d2):
        stable(code, graph, 0x170d0, pc-18, 11, 2)
        straight(code, rev, pc-18, '81e42b853c85829ff001839ff00d1124ed59f34f')
        extra[pc] = 30, ('head', 0)
    straight(code, rev, 0x170fe, '80918e168983ce0101960f94d9068981189ff0011124ed59f34f')
    straight(code, rev, 0x20db2, 'fc019081992319f09150')
    straight(code, rev, 0x20dbc, '90830895')
    straight(code, rev, 0x20dc0, '97e2fccf')
    assert rev[0x20dbc] == {0x20dba, 0x20dc2} and rev[0x20dc0] == {0x20db8}
    assert sources(code, graph, 0x1710e, 16) == {(0x170d2, 16, False)}
    assert calls[0x17108] == 0x20db2
    extra[0x17116] = 30, ('head', 0)
    ps = region(graph, 0x170c6, 0x17280)
    assert not any(st.ui.low_write(word(code, k), 15) for k in ps)
    straight(code, rev, 0x17280, '21e4f29ec0011124dc01ad59b34f')
    extra[0x1728c] = 26, ('head', 0)
    # Four iterations bounded in motion.cursor(). The two extra
    # pointers advance at most once per turn, by four bytes each.
    straight(code, rev, 0x22766, '2959334fa5963faf2eafa597ae014b5d5f4fa1965faf4eafa197')
    assert rev[0x22766] == {0x22764} and rev[0x227a4] == {0x227a2}
    caller_window(code, graph, 0x22772, 37, 16)
    interval = region(graph, 0x2278c, 0x229a2)
    assert interval == region(graph, 0x2278c, 0x22d20)
    assert {0x2290a, 0x22942} <= interval and rev[0x2297c] == {0x22960, 0x2297a}
    assert 0x2290a not in st.prior.reach(0x22920, edges, 0x229a2)
    assert 0x22942 not in st.prior.reach(0x22958, edges, 0x229a2)
    stable(code, graph, 0x2277e, 0x2290a, 95, 2, (0x2291c, 0x2291e))
    stable(code, graph, 0x22770, 0x22942, 99, 2, (0x22954, 0x22956))
    straight(code, rev, 0x2290a, 'a196aeadbfada1976d937d938d939d93a196bfafaeafa197')
    straight(code, rev, 0x22942, 'a596aeadbfada597cd92dd92ed92fd92a596bfafaeafa597')
    extra[0x2290e] = 26, ('out4', 0)
    extra[0x22946] = 26, ('line4', 0)
    assert sources(code, graph, 0x227a4, 24) == {(0x22756, 24, False)}
    assert sources(code, graph, 0x227a4, 2) == {(0x2269c, 2, False)}
    straight(code, rev, 0x227a4, '829d9001839d300d1124a9014a59534f64965faf4eaf6497')
    for pc in (0x22934, 0x2296e):
        stable(code, graph, 0x227ba, pc, 82, 2)
        straight(code, rev, pc, '6496eeadffad6497')
        extra[pc+4] = 30, ('head', 3)


def parameters(code, graph, extra):
    # Each loop reads three consecutive words of four bytes. r16:r17
    # advances by four and the two optional destination cursors follow.
    _, edges, rev, calls = graph
    for start, k, init, first, limit, dest in (
            (0x350a8, 0x350b4, '1ae0e12e18e0f12e0ce218e0', 0x82c, 0x838, (0x80a,)),
            (0x35122, 0x35136, 'abe0ca2ea3e0da2ebfefeb2eb2e0fb2e03e418e0', 0x843, 0x84f, (0x30b, 0x2ff)),
            (0x351ae, 0x351c2, 'ebe2ce2ee3e0de2efbe1ef2ef3e0ff2e03e818e0', 0x883, 0x88f, (0x32b, 0x31b))):
        straight(code, rev, start, init)
        raw = 'b801ce0107960e94dd2b'
        if len(dest) == 2:
            raw += 'f60161937193819391936f01b801645f7f4fce0107960e94dd2b'
        raw += 'f70161937193819391937f010c5f1f4f'
        raw += {0x838: '0833f8e01f0779f7', 0x84f: '0f34f8e01f0711f7', 0x88f: '0f38f8e01f0711f7'}[limit]
        straight(code, rev, k, raw)
        end = k+len(raw)//2-2
        assert rev[k] == {k-2, end} and edges[end] == {k, end+2} and limit-first == 12
        for i, addr in enumerate(dest):
            pc = k+10+i*26
            assert calls[pc-4] == 0x57ba
            extra[pc] = 30, (f'param{addr:x}', 0)


def windows(code, graph):
    extra = {}
    buffers(code, graph, extra)
    arrays(code, graph, extra)
    movement(code, graph, extra)
    queue(code, graph, extra)
    parameters(code, graph, extra)
    return extra


LOCAL = {
    'out22': (22, (0,)), 'out16': (16, (0,)), 'frame': (101, (0,)),
    'input': (47, (0,)), 'input1': (47, (0, 1, 2)), 'input4': (47, (0, 4, 8)),
    'out4': (16, (0, 4, 8, 12)),
    'cursor': (16, (0, 4, 8, 12)), 'scratch': (19, (0,)), 'scratch4': (19, (0, 4, 8)),
}
STATIC = {'sample': (0x399, range(0x399, 0x399+9*12, 12), 11, 12),
          'xy': (0xa46, (0xa56, 0xa5e), 0, 8)}
STATIC['head'] = 0xc63, range(0xc63, 0xc63+65*40, 65), 0, 65
STATIC['line4'] = 0xc63, [0xc67+65*i+4*j for i in range(40) for j in range(4)], 0, 4
for addr in (0x80a, 0x30b, 0x2ff, 0x32b, 0x31b):
    STATIC[f'param{addr:x}'] = addr, range(addr, addr+12, 4), 0, 4
for addr in (0x489, 0x27e, 0x6c0, 0x32b, 0x513, 0x31b, 0x503):
    STATIC[f'axis{addr:x}'] = addr, range(addr, addr+(12 if addr == 0x6c0 else 16), 4), 0, 4


def analyze(code, graph, objects):
    uses, passed = st.collect(code, graph, windows(code, graph))

    def resolve(root, value, q, trail, proof):
        if value is None:
            return False
        symbol, delta = value
        off = irq.signed(delta+q, 16)
        if isinstance(symbol, frozenset):
            return all(resolve(root, v, off, trail, proof) for v in symbol)
        if symbol in LOCAL:
            n, starts = LOCAL[symbol]
            if any(not 0 <= s+off < n for s in starts):
                return False
            proof.update((symbol, s+off) for s in starts)
            return True
        if symbol in STATIC:
            first, starts, lo, size = STATIC[symbol]
            if not lo <= off < lo+size:
                return False
            for s in starts:
                if s+off not in objects or objects[s+off][0] != first:
                    return False
                proof.add((symbol, s+off))
            return True
        if isinstance(symbol, str):
            return False
        if symbol >= 0:
            addr = symbol+off
            if addr not in objects:
                return False
            a, n, _ = objects[addr]
            if not a <= symbol <= a+n:
                return False
            proof.add(('elf', addr))
            return True
        key = root, 2*(-symbol-1)
        return bool(root != frame.fg.MAIN and key not in trail and passed[key] and
                    all(resolve(k, v, off, trail | {key}, proof) for k, v in passed[key]))

    rows = {}
    for p, cases in uses.items():
        proof = set()
        if all(resolve(k, v, q, set(), proof) for k, v, q in cases) and any(t != 'elf' for t, _ in proof):
            rows[p] = proof
    return rows


EXPECTED = {'X': (0, 3), 'X+': (8, 6), '-X': (0, 0),
            'Z': (104, 75), 'Z+': (32, 13), '-Z': (0, 0)}


def verify(code, graph, objects):
    """After local.check(code) and allocation() for the pinned ZIP."""
    prior = st.verify(code, graph, objects) | st.local.verify(code, graph)
    rows = analyze(code, graph, objects)
    assert not prior & rows.keys()
    groups = st.post.inventory(code, graph[1])
    assert {m: tuple(len(r & rows.keys()) for r in groups[m]) for m in EXPECTED} == EXPECTED
    data = repr(sorted((p, sorted(proof)) for p, proof in rows.items())).encode()
    assert sha256(data).hexdigest() == '0e90fac5700585d0d5bc7e6cbb0ae699b772924456d16afce46d85e0b2726776'
    return set(rows)


def controls(code, graph, objects, sites):
    # Four offsets just past the respective local window and the last
    # byte of one of nine ring positions missing from the object map.
    data = bytearray(code)
    changed = {0x1b5f4: 0x8b96, 0x38040: 0x8b90, 0x26e8a: 0xa615, 0x26f64: 0x8793}
    for pc, op in changed.items():
        assert st.displacement(op) == st.displacement(word(code, pc))+1
        data[pc:pc+2] = op.to_bytes(2, 'little')
    missing = dict(objects)
    del missing[0x40f]
    after = analyze(data, graph, missing)
    assert {*changed, 0x954a, 0x1eed8} == sites-after.keys()
    for check, pc, op in ((buffers, 0x1b352, 0xa789),     # overwrite Y+41
                          (buffers, 0x25c04, 0x01cf),     # one wrong caller
                          (arrays, 0x273c8, 0xe095),      # fifth iteration
                          (movement, 0x26d78, 0xe0f5),    # scale five
                          (queue, 0x1714a, 0x853d),       # high byte from Y+13
                          (parameters, 0x350ce, 0x330c)): # fourth parameter
        data = bytearray(code)
        assert word(data, pc) != op
        data[pc:pc+2] = op.to_bytes(2, 'little')
        try:
            check(data, graph, {})
        except AssertionError:
            continue
        raise AssertionError(hex(pc))
    return len(changed)+7


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = st.allocation(path)
        graph, _ = st.local.check(code)
        sites = verify(code, graph, objects)
        results.append(sites)
        print('XZ_SPILL', path.name, len(sites), 'controls',
              controls(code, graph, objects, sites), flush=True)
    assert results[0] == results[1]
    print('XZ_SPILL_BOTH', EXPECTED, 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
