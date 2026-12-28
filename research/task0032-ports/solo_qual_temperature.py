"""Solo X44 #2997 and #1433, controller object references. Python 3.11+, both ZIPs."""
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_frame as frame
import solo_qual_offset as prior
from solo_qual_pointer import reach, straight
from solo_irq_preserve import PINS, image, word, BOARD

ROOTS = {0x2aff0: 0x2aff6, 0x2b314: 0x2b318, 0x2b338: 0x2b33e, 0x2b360: 0x2b37c}
BASES = {0x2be, 0x358}


def changed(x, pair):
    # All tracked register pairs exclude r0:r1 and X/Z. MOVW handled separately.
    assert 2 <= pair <= 24 and not pair % 2 or pair == 28
    if pair == 28:
        return bool(frame.written(x) & 6)
    d, group = x >> 4 & 30, x & 0xfc00
    if x >> 12 in (4, 5, 6, 7, 14):
        return d | 16 == pair
    if x & 0xfe00 == 0x9600:
        return 24+(x >> 3 & 6) == pair
    if group in (0x0800, 0x0c00, 0x1800, 0x1c00, 0x2000, 0x2400, 0x2800, 0x2c00):
        return d == pair
    if x & 0xd000 == 0x8000 or group == 0x9000:
        return d == pair and not x & 0x200
    if x & 0xfe0f in (0x9400, 0x9401, 0x9402, 0x9403, 0x9405, 0x9406, 0x9407, 0x940a):
        return d == pair
    frame.written(x)
    return d == pair and (x & 0xfe08 == 0xf800 or x & 0xf800 == 0xb000)


def sources(code, graph, pc, reg):
    tables, _, rev, calls = graph
    entries = {frame.fg.MAIN, *calls.values()}
    todo, seen, ends = [(pc, reg)], set(), set()
    while todo:
        k, r = todo.pop()
        if (k, r) in seen:
            continue
        seen.add((k, r))
        if k in entries:
            ends.add((k, r, True))
            continue
        assert rev[k]
        for p in rev[k]:
            x = word(code, p)
            if p in calls:
                assert calls[p] not in frame.LOOSE_Y and (2 <= r <= 16 or r == 28)
            elif x >> 8 == 1:
                if 2*(x >> 4 & 15) == r:
                    todo.append((p, 2*(x & 15)))
                    continue
            elif changed(x, r) or p in tables and r == 24:
                ends.add((p, r, False))
                continue
            todo.append((p, r))
    assert ends
    return ends


def selectors(code, graph):
    _, _, rev, _ = graph
    # r7-8 mod 256 < 2, therefore r7 = 8 or 9. SBC r19,r19 sees no borrow.
    straight(code, rev, 0x12734, '88ef870d823068f4272d2850330bc901')
    straight(code, rev, 0x12804, '81e090e09dcf')
    assert rev[0x12744] == {0x12808, 0x12742}
    straight(code, rev, 0x12744, '880f991ffc01ec55fb4f80819181')
    # The only reaching assignments to each selector precede a guard.
    straight(code, rev, 0x15b22, '182f823008f0')
    straight(code, rev, 0x13a40, '823098f4')
    straight(code, rev, 0x1a1c4, '882e81e0881548f0')
    assert code[0x13a44:0x13a4e] == bytes.fromhex('28e0813009f42ae0c82f')
    assert rev[0x13a4c] == {0x13a48, 0x13a4a} and rev[0x13a4a] == {0x13a48}
    straight(code, rev, 0x13a44, '28e0813009f4')
    assert rev[0x13a44] == {0x13a42}
    loads = {(0x12750, 24)}
    for pc, pair, sel, assign, guard, op, dest in (
            (0x15b42, 12, 16, 0x15b22, 0x15b2a, 'e12f', 'c080d180'),
            (0x13a64, 24, 28, 0x13a4c, 0x13a44, 'ec2f', '80819181'),
            (0x1a332, 14, 8, 0x1a1c4, 0x1a1cc, 'e82d', 'e080f180'),
            (0x1a226, 14, 8, 0x1a1c4, 0x1a1cc, 'e82d', 'e080f180'),
            (0x1a24e, 6, 8, 0x1a1c4, 0x1a1cc, 'e82d', '60807180'),
            (0x1a2c2, 6, 8, 0x1a1c4, 0x1a1cc, 'e82d', '60807180')):
        straight(code, rev, pc-14, op+'f0e0ee0fff1fec55fb4f'+dest)
        assert sources(code, graph, pc-14, sel) == {(assign, sel, False)}
        prior.region(graph, guard, pc-14)
        assert rev[guard] == {0x15b26 if guard == 0x15b2a else guard-2}
        loads.add((pc, pair))
    return loads


def cursor(code, graph):
    _, edges, rev, _ = graph
    straight(code, rev, 0x2b796, '24ea34e0cf57df4f39832883c158d040')
    straight(code, rev, 0x2b7ae, 'e8961faee897')
    straight(code, rev, 0x2b7d4, 'cf57df4fa881b981c158d0400d911d91cf57df4fb983a883c158d040')
    straight(code, rev, 0x2b952, 'e896ffade897f130e1f6')
    straight(code, rev, 0x2b914, '91e0e8969fafe8975bcf')
    assert rev[0x2b7d4] == {0x2b7d2, 0x2b91c} and rev[0x2b914] == {0x2b95a}
    prior.region(graph, 0x2b796, 0x2b7ae)
    prior.region(graph, 0x2b7ae, 0x2b7d2)
    prior.region(graph, 0x2b7ee, 0x2b952)
    # No other direct Y store in the loop may overwrite index or cursor.
    region = prior.region(graph, 0x2b796, 0x2b95a) | {0x2b796}
    work, offsets, stores = [(0x2b796, 0)], {}, set()
    while work:
        k, y = work.pop()
        if k not in region:
            continue
        if k in offsets:
            assert offsets[k] == y
            continue
        offsets[k] = y
        x = word(code, k)
        assert graph[3].get(k) not in frame.LOOSE_Y
        if x & 0xd208 == 0x8208:
            q = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
            if y+q in (119, 129, 130):
                stores.add((k, y+q))
        if frame.written(x) & 6:
            if x & 0xfe30 == 0x9620:
                y += (-1 if x & 256 else 1)*((x & 15) | ((x >> 2) & 48))
            elif x & 0xf0f0 == 0x50c0:
                assert rev[k+2] == {k} and word(code, k+2) & 0xf0f0 == 0x40d0
            else:
                assert x & 0xf0f0 == 0x40d0 and word(code, k-2) & 0xf0f0 == 0x50c0
                y -= frame.signed(frame.immediate(word(code, k-2))+256*frame.immediate(x), 16)
        work.extend((n, y) for n in edges[k])
    assert stores == {(0x2b79e, 130), (0x2b7a0, 129), (0x2b7b0, 119),
                      (0x2b7e8, 130), (0x2b7ea, 129), (0x2b918, 119)}, stores
    assert offsets[0x2b7d4] == offsets[0x2b952] == 0
    assert edges[0x2b95a] == {0x2b914, 0x2b95c}


def verify(code, graph):
    _, edges, rev, calls = graph
    loads = selectors(code, graph)
    cursor(code, graph)
    loads.add((0x2b7e2, 16))
    straight(code, rev, 0xa9cc, '80919a0890919b084d96')
    loads.add((0xa9d4, 24))
    # Resolve incoming arguments, including tail transfers and forwarded arguments.
    resolved = set()
    def argument(root, reg, path):
        key = root, reg
        assert key not in path
        if key in resolved:
            return
        assert rev[root] and root in calls.values()
        for p in rev[root]:
            for k, r, entry in sources(code, graph, p, reg):
                if entry:
                    argument(k, r, path | {key})
                elif (k, r) not in loads:
                    lo, hi = word(code, k-2), word(code, k)
                    assert rev[k] == {k-2}
                    assert lo & 0xf0f0 == 0xe000 | (r-16) << 4
                    assert hi & 0xf0f0 == 0xe000 | (r-15) << 4
                    assert frame.immediate(lo)+256*frame.immediate(hi) in BASES
        resolved.add(key)
    sites = set()
    for root, tag in ROOTS.items():
        argument(root, 24, set())
        assert sources(code, graph, tag, 24) == {(root, 24, True)}
        assert word(code, tag) == 0x01ec
        todo, seen = [(root, False)], set()
        while todo:
            p, live = todo.pop()
            if (p, live) in seen or p != root and p in ROOTS:
                continue
            seen.add((p, live))
            x = word(code, p)
            if x & 0xd008 == 0x8008:
                assert live
                q = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
                assert all(base <= base+q < base+65 for base in BASES)
                sites.add(p)
            if p == 0x2b34a:
                assert live
                straight(code, rev, p, 'fe01e05cff4f1082')
            if p == tag:
                live = True
            elif frame.written(x) & 6 or calls.get(p) in frame.LOOSE_Y:
                live = False
            todo.extend((n, live) for n in edges[p])
        area = {p for p, _ in seen}
        assert all(rev[p] <= area for p in area-{root})
    assert len(sites) == 37 and sum(bool(word(code, p) & 512) for p in sites) == 23
    return sites


def controls(code, graph):
    cases = ((0x12738, 0x3083), (0x12804, 0xe082), (0x13a40, 0x3083),
             (0x1a1c6, 0xe082), (0x15b24, 0x3083), (0x2b796, 0xea26),
             (0x2b958, 0x30f2), (0xa9d4, 0x964e), (0x2b4ca, 0xeb8f),
             (0x2b33e, 0x01eb), (0x2b34c, 0x5cef))
    for k, x in cases:
        assert word(code, k) != x
        changed_code = bytearray(code)
        changed_code[k:k+2] = x.to_bytes(2, 'little')
        try:
            verify(changed_code, graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted', hex(k)))
    return len(cases)


def run(paths):
    results = []
    for path, pins in zip(paths, PINS, strict=True):
        code = image(path, pins)
        prior.objects(path)
        with ZipFile(path) as z:
            assert '008004a4 00000004 D tempController' in z.read(BOARD+'/symbols.txt').decode().splitlines()
            elf = z.read(BOARD+'/build/Repetier.ino.elf')
            start = 247464 + 0x4a4 - 0x200
            assert elf[start:start+4] == bytes.fromhex('be025803')
        graph, interrupts = prior.prior.check(code)
        prior.absolute(code, graph, interrupts)
        _, edges, _, calls = graph
        assert not any(word(code, p) & 0xfe0f == 0x9200 and 0x4a4 <= word(code, p+2) < 0x4a8
                       for p in set(edges) | interrupts)
        early, work = set(), [frame.fg.MAIN]
        while work:
            k = work.pop()
            if k not in early and k != 0x35e8a:
                early.add(k)
                work.extend(edges[k])
                if k in calls:
                    work.append(calls[k])
        assert 0xa9cc not in early
        results.append(verify(code, graph))
        print('TEMPERATURE', path.name, 'write', 23, 'read', 14,
              'controls', controls(code, graph), flush=True)
    assert results[0] == results[1]
    print('TEMPERATURE_BOTH', len(results[0]), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run([Path(s).resolve() for s in sys.argv[1:]])
