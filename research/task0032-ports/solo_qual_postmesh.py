"""X44 #2997 and #1433, foreground LD Y+ inside BedMeshProfile::appendCrc.
Python 3.11+ with assertions, both original ZIPs in order.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_offset as prior
from solo_qual_offset import caller_window, frame, irq, reach, region, straight, word
from solo_qual_report import pair
from solo_qual_ui import low_write, restore

ROOT, READ = 0x8a20, 0x8a36


def zero(code, graph, pc):
    # At the two 16-bit range checks r1 is zero from a CLR or
    # a returning call covered by the frame proof.
    _, _, rev, calls = graph
    seen, work, ends = set(), [pc], set()
    while work:
        k = work.pop()
        if k in seen:
            continue
        seen.add(k)
        assert rev[k] and k not in calls.values()
        for p in rev[k]:
            if p in calls or word(code, p) == 0x2411:
                ends.add(p)
            else:
                assert not frame.written(word(code, p)) & 1
                work.append(p)
    return ends


def loop(code, graph):
    _, edges, rev, calls = graph
    assert rev[ROOT] == {0x8a62, 0xa40e, 0x1f82e, 0x1f99c, 0x1fbfe}
    assert all(calls[p] == ROOT for p in rev[ROOT]) and ROOT != frame.PRODUCT
    # Y <- r20:r21. The end pointer in r16:r17 adds unsigned r18,
    # including low-byte carry. Every entry has r1 == 0.
    straight(code, rev, ROOT, '0f931f93cf93df93ea018a01020f111d')
    straight(code, rev, 0x8a30, 'c017d10721f049910e944a43f9cf')
    straight(code, rev, 0x8a3e, 'df91cf911f910f910895')
    assert rev[0x8a30] == {0x8a2e, 0x8a3c}
    assert edges[0x8a34] == {READ, 0x8a3e} and rev[0x8a3e] == {0x8a34}
    assert calls[0x8a38] == 0x8694 and edges[0x8a3c] == {0x8a30}
    body = reach(0x8694, edges)
    assert body == set(range(0x8694, 0x86f8, 2)) and body.isdisjoint(calls)
    assert all(not pair(word(code, k), r) for k in body for r in (16, 28))


def fixed(code, graph):
    _, _, rev, calls = graph
    # The selector passes the same r22:r23 object to the CRC as it
    # populated via Y. Check both origins, including the end pointer
    # kept in r16:r17 across the selection loop.
    straight(code, rev, 0x8a48, 'cf93df93eb019ae0988319828a831b8224e0ab016fef7fefcb010e941045')
    assert rev[0x8a48] == {0xa54a, 0xa634} and all(calls[p] == 0x8a48 for p in rev[0x8a48])
    straight(code, rev, 0xa51e, '8e01075f1f4f')
    straight(code, rev, 0xa524, '81918f3f61f4e017f107d1f7')
    assert rev[0xa524] == {0xa522, 0xa52e} and rev[0xa542] == {0xa528}
    straight(code, rev, 0xa542, '8b818a3060f4b8010e942445')
    straight(code, rev, 0xa62c, 'be01675f7f4f8f2d0e942445')
    assert caller_window(code, graph, 0xa51e, 9, 8) == (9, 16, 8)
    assert caller_window(code, graph, 0xa62c, 9, 8) == (9, 17, 8)
    # Headers at Y+19 and Y+65. The immediate in r18 is 14.
    straight(code, rev, 0xa402, '2ee0ae014d5e5f4fc301b2010e941045')
    straight(code, rev, 0x1f990, '2ee0ae014f5b5f4fc301b2010e941045')
    assert caller_window(code, graph, 0xa404, 19, 14) == (19, 36, 14)
    assert caller_window(code, graph, 0x1f992, 65, 14) == (65, 119, 14)


def variable(code, graph):
    _, _, rev, calls = graph
    # CP low,65 and CPC high,0 then BRCS. Otherwise load 64.
    straight(code, rev, 0x1f71a, '5c01a01ab10a91e4a916b10418f040e4a42eb12c')
    straight(code, rev, 0x1fbb6, '6c01c01ad10a91e4c916d10418f070e4c72ed12c')
    assert rev[0x1f72e] == {0x1f726, 0x1f72c} and word(code, 0x1f72e) == 0x2c3a
    assert rev[0x1fbca] == {0x1fbc2, 0x1fbc8}
    assert zero(code, graph, 0x1f724) == {0x1f6ee, 0x1f82e}
    assert zero(code, graph, 0x1fbc0) == {0x1fb70, 0x1fc96, 0x1fbfe}
    # Save keeps the count in r3, load in r12. Load saves Y+1
    # in r2:r3 before entering either of its loops.
    straight(code, rev, 0x1f822, '232dae014f5f5f4fc301b2010e941045')
    straight(code, rev, 0x1fb10, 'de0111961d01')
    straight(code, rev, 0x1fbf6, '2c2da101c301b2010e941045')
    assert caller_window(code, graph, 0x1f824, 1, 64) == (1, 72, 64)
    for k in (0x1fb10, 0x1fbfe):
        assert caller_window(code, graph, k, 1, 64) == (1, 119, 64)
    save = region(graph, 0x1f72e, 0x1f822)
    pointer = region(graph, 0x1fb14, 0x1fbf6)
    count = region(graph, 0x1fbca, 0x1fbf6) | {0x1fbca}
    assert (len(save), len(pointer), len(count)) == (111, 194, 21)
    assert not any(low_write(word(code, k), 3) for k in save)
    assert not any(low_write(word(code, k), r) for k in pointer for r in (2, 3))
    assert not any(low_write(word(code, k), 12) for k in count)
    assert restore(code, graph, {calls[p] for p in (save|pointer) if p in calls}, (2, 3)) == 182
    assert restore(code, graph, {calls[p] for p in count if p in calls}, (12, 13)) == 178


def verify(code, graph):
    loop(code, graph)
    fixed(code, graph)
    variable(code, graph)
    for n in range(65536):
        borrow = int((n & 255) < 65)
        size = n & 255 if n >> 8 < borrow else 64
        assert size == min(n, 64)
    # High address cancels in pointer equality. Include every low-byte
    # carry and the empty buffer. Caller windows preclude address wrap.
    for low in range(256):
        for size in range(65):
            end_lo = (low+size) & 255
            end_hi = int(low+size >= 256)
            cursor = low
            while True:
                # CP and CPC combine equality across both bytes.
                lo = (cursor & 255)-end_lo
                hi = (cursor >> 8)-end_hi-int(lo < 0)
                if lo == hi == 0:
                    break
                assert 0 <= cursor-low < size
                cursor += 1
            assert cursor-low == size
    return {READ}


def controls(code, graph):
    cases = ((0x8a2e, 0x1d10, loop), (0x8a36, 0x914a, loop), (0x86b8, 0xe001, loop),
             (0x8a58, 0xe025, fixed), (0xa520, 0x5f06, fixed), (0xa402, 0xe02f, fixed),
             (0x1f720, 0xe492, variable), (0x1fbc4, 0xe471, variable),
             (0x1fb14, 0x011c, variable), (0x1f778, 0x9433, variable),
             (0x1f63e, 0x53cf, variable), (0x1fc96, 0x2400, variable),
             (0xa210, 0x902f, variable), (0x73b6, 0x90df, variable))
    for p, x, check in cases:
        assert word(code, p) != x
        changed = bytearray(code)
        changed[p:p+2] = x.to_bytes(2, 'little')
        try:
            check(changed, graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted', hex(p)))
    return len(cases)


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        graph, _ = prior.prior.check(code)
        sites = verify(code, graph)
        assert sites == {READ} and word(code, READ) == 0x9149
        results.append(sites)
        print('POSTMESH', path.name, 'write', 0, 'read', 1,
              'controls', controls(code, graph), flush=True)
    assert results[0] == results[1]
    print('POSTMESH_BOTH', len(results[0]), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
