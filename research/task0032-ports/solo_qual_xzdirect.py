"""Linked X44 #2997 and #1433, direct motion and homing vectors."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzstatic as st
import solo_qual_motion as motion
from solo_qual_posttext import block
from solo_qual_xzaxis import origins
from solo_qual_xzspill import stable, straight, region, caller_window, irq, word, frame


def zero(code, graph, pc):
    """Stop at a call boundary, a zeroing EOR or a regular entry."""
    tables, _, rev, calls = graph
    work, seen = [pc], set()
    while work:
        k = work.pop()
        if k not in seen:
            seen.add(k)
            assert rev[k] and k != frame.PRODUCT
            if k in calls.values():
                continue
            for p in rev[k]:
                x = word(code, p)
                if p in calls or x == 0x2411:
                    continue
                assert not frame.written(x) & 1, hex(p)
                work.append(p)


def bounded(code, graph, a, b, skip, digest, sites):
    """One external entry into a separate exit path, no bypass."""
    _, edges, rev, _ = graph
    assert sha256(code[a:b]).hexdigest() == digest
    scope = set(range(a, b, 2)) & edges.keys()
    assert sites <= scope and {p for p in scope if rev[p]-scope} == {a, skip}
    assert not st.prior.reach(skip, edges, a) & sites


def groups(*starts):
    return {p+i for p in starts for i in range(0, 8, 2)}


def direct(code, graph):
    _, _, rev, calls = graph
    assert rev[0x36534] == {0x16718, 0x26c34, 0x24454}
    for pc, n in ((0x16718, 35), (0x26c34, 24), (0x24454, 52)):
        assert calls[pc] == 0x36534
        assert caller_window(code, graph, pc, 1, 16) == (1, n, 16)
        if pc != 0x24454:
            straight(code, rev, pc-4, 'ce0101960f949ab2')
    straight(code, rev, 0x242ac, 'de0111966d0180e1fd01')
    straight(code, rev, 0x24452, 'c6010f949ab2')
    assert all(origins(code, graph, 0x24452, r) == {0x242b0} for r in (12, 13))
    assert caller_window(code, graph, 0x242ac, 1, 16) == (1, 52, 16)

    # The unsigned guard on the saved selector excludes 3..255.
    straight(code, rev, 0x23f9a, '2ea1233058f4')
    span = stable(code, graph, 0x23f9e, 0x2416a, 38, 1)
    assert graph[1][0x23f9e] & span.keys() == {0x23fa0}
    assert caller_window(code, graph, 0x23f9a, 38, 1) == (38, 52, 1)
    straight(code, rev, 0x2416a, '4ea134e0439f80011124f801e258fd4f80819181a281b381')
    for pc in (0x241c6, 0x242c4):
        assert all(origins(code, graph, pc, r) == {0x24170} for r in (16, 17))
    straight(code, rev, 0x241c6, 'f801e55ffc4fc080d180e280f380')
    assert rev[0x242b6] == {0x242ba, 0x242b4}
    straight(code, rev, 0x242b6, '11928a95e9f74ca15da1b101fd01e00ff11f4083518322827383')
    # Scan up to four input values, then process four on the full path.
    # Three pointers saved at offsets 17/21/25 advance by four each.
    records = groups(0x3657a, 0x3666a, 0x36696, 0x366c6, 0x366e4)
    bounded(code, graph, 0x36534, 0x367e6, 0x3671c,
            'd74696f9893f3e0fbf7ba6500862dfa34c4a44b73d6c62ac2cb1176cc3f8a492', records)
    assert caller_window(code, graph, 0x36644, 1, 26) == (1, 33, 26)
    zero(code, graph, 0x3665e)
    assert rev[0x3657a] == {0x36578, 0x36630} and rev[0x36668] == {0x36666, 0x366fe}
    assert rev[0x36692] == {0x3668e, 0x3675c}
    assert all(calls[k] not in frame.LOOSE_Y for k in (0x366d2, 0x366da))
    return records | groups(0x2417a, 0x241cc, 0x242c8)


def reference(code, graph):
    _, _, rev, calls = graph
    motion.homing(code, graph)
    straight(code, rev, 0x20430, 'cc0fdd1fcc0fdd1ffe01e150fd4f80809180a280b380fe01ef54f94f2081318142815381')
    assert rev[0x20370] == {0x20490, 0x204ba, 0x204d2}
    for pc in rev[0x20370]:
        assert calls[pc] == 0x20370 and origins(code, graph, pc, 15) == {0x203d4}
        straight(code, rev, pc-2, '8f2d0f94b801')
    straight(code, rev, 0x20370, 'ef920f931f93cf93df93c82fde2d83e0e82e8c2f0f946d01')
    assert rev[0x202da] == {0x20384, 0x23922, 0x2395e, 0x23cbc, 0x23d0e}
    for pc in rev[0x202da]-{0x20384}:
        straight(code, rev, pc-2, '82e00f946d01')
    block(code, graph, 0x202da, 0x20328, '1cba99a63d5462b3c79e5a257cb355aabee149016c4cf79267a1edec5a7f6aa2')
    assert caller_window(code, graph, 0x20306, 1, 12) == (1, 12, 12)
    return groups(0x20320, 0x2043e, 0x2044c)


def pause(code, graph):
    _, _, rev, calls = graph
    # Four iterations each for collecting, checking and publishing.
    records = groups(0xb9f4, 0xba9a, 0xbaa4, 0xbb40, 0xbbf4, 0xbc8e)
    records |= {0xbb90, 0xbb9a, 0xbba6, 0xbbb0}
    bounded(code, graph, 0xb99e, 0xbcb8, 0xbaea,
            '78ef622054d61ea91dd77c0a976c87bf320cf5d92251fa841dcbb7aa3f8ea4df', records | {0xbbd0})
    zero(code, graph, 0xb99e)
    assert caller_window(code, graph, 0xb99e, 1, 83) == (1, 83, 83)
    assert caller_window(code, graph, 0xbbd0, 32, 4) == (32, 83, 4)
    assert rev[0xb9ba] == {0xb9b8, 0xba28} and rev[0xba88] == {0xba86, 0xbab6}
    assert rev[0xba46] == {0xba44, 0xba7c} and rev[0xba5a] == {0xba56, 0xbc98, 0xbbe0}
    assert origins(code, graph, 0xbbce, 15) == {0xba46}
    assert all(origins(code, graph, 0xba82, r) == {0xba30} for r in (10, 11))
    body = region(graph, 0xba2a, 0xba7c)
    assert all(calls[k] not in (*frame.LOOSE_Y, 0x3c45a, 0x3c51c, 0x3c552) for k in body & calls.keys())
    assert {k for k in body if st.overwrites(word(code, k)) in (8, 16)} == {
        0xba3e, 0xba40, 0xba42, 0xba5c, 0xba5e, 0xba60, 0xba62}

    # Conversion takes the index in r24 and the output in r18:r19.
    assert rev[0x27952] == {0xbbd0, 0x1c85e, 0x1c9fa}
    assert all(calls[p] == 0x27952 for p in rev[0x27952])
    straight(code, rev, 0x1c9f2, '9e012f5f3f4f83e00f94a93c')
    assert caller_window(code, graph, 0x1c9fa, 1, 4) == (1, 4, 4)
    straight(code, rev, 0x1c83e, '81e7c82e8ae0d82ece0101967c0110e0')
    straight(code, rev, 0x1c84e, 'f60141915191619171916f019701812f0f94a93c811115c0')
    straight(code, rev, 0x1c890, '1f5ff4e0ef0ef11c1330c9f6')
    assert rev[0x1c84e] == {0x1c84c, 0x1c89a} and rev[0x1c890] == {0x1c864}
    assert caller_window(code, graph, 0x1c83e, 1, 12) == (1, 12, 12)
    block(code, graph, 0x27952, 0x27a8c, 'a0e2bb4343b32a5a335a8591ad92a66343b938e739715e388fdb9d42a1c7305c')
    for pc in (0x279fe, 0x27a5a):
        assert all(origins(code, graph, pc, r) == {0x279ca} for r in (16, 17))
    return records | groups(0x1c850, 0x2797e, 0x27a00, 0x27a5c)


def windows(objects):
    for base, size, offset, count in (
            (0x27e, 16, 0, 4), (0x30b, 16, 0, 3), (0x816, 65, 4, 4),
            (0x2ff, 12, 0, 2), (0x6b1, 8, 0, 2), (0x489, 16, 0, 4), (0xa6a, 51, 7, 4)):
        for i in range(count):
            for j in range(4):
                k = base+offset+4*i+j
                assert objects.get(k, ())[:2] == (base, size)


def verify(code, graph, objects):
    st.local.verify(code, graph)
    windows(objects)
    sites = set()
    for f, writes, reads in ((direct, 12, 20), (reference, 4, 8), (pause, 20, 24)):
        rows = f(code, graph)
        assert not sites & rows and len(rows) == writes+reads
        assert sum(bool(word(code, p) & 512) for p in rows) == writes
        sites |= rows
    return sites


def controls(code, graph, objects, sites):
    changes = ((direct, 0x366f6, 0xe025), (direct, 0x23f9c, 0x3024), (direct, 0x242ae, 0x9612),
               (reference, 0x23920, 0xe083), (reference, 0x20314, 0xe0b5),
               (pause, 0x1c898, 0x3014), (pause, 0xbab2, 0x3085), (pause, 0xba76, 0xe095),
               (pause, 0xbbba, 0x5e21), (pause, 0x1c9f8, 0xe084))
    for f, p, x in changes:
        data = bytearray(code)
        assert word(data, p) != x
        data[p:p+2] = x.to_bytes(2, 'little')
        try:
            f(data, graph)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    missing = dict(objects)
    del missing[0x6b8]
    try:
        windows(missing)
    except AssertionError:
        return len(changes)+1
    raise AssertionError('short endstop array')


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = st.allocation(path)
        graph, _ = st.local.check(code)
        sites = verify(code, graph, objects)
        results.append(sites)
        print('XZ_DIRECT', path.name, len(sites), 'controls',
              controls(code, graph, objects, sites), flush=True)
    assert results[0] == results[1]
    print('XZ_DIRECT_BOTH writes=36 reads=52 releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
