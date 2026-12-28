"""Additional foreground Y objects, X44 #2997 and #1433. Both original ZIPs, in order."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_pointer as prior
from solo_qual_pointer import frame, irq, word, reach, straight

MOTION = 0x20144


def objects(path):
    with ZipFile(path) as z:
        rows = z.read(irq.BOARD+'/symbols.txt').decode().splitlines()
    for a, n, name in ((0x16ed, 29, 'mediaE'), (0x170a, 200, 'historyE'),
                       (0x89a, 2, 'Extruder::current'), (0x2a1, 94, 'extruder'),
                       (0x358, 65, 'heatedBedController'), (0x907, 22, 'heatBedScanE'),
                       (0x816, 65, 'PrintLine::direct'), (0xc63, 2605, 'PrintLine::queue'),
                       (0x724, 101, 'frameE')):
        line, = [r for r in rows if r.startswith(f'{a+0x800000:08x} {n:08x} ') and name in r]
        assert line.split()[2] in ('B', 'D')


def media(code):
    # Constructor X starts at history. Track all increments up to
    # ST Z,Xlow and STD Z+1,Xhigh with Z pointing at media.
    assert code[0x3b390:0x3b394] == bytes.fromhex('aae0b7e1')
    pos = 0x170a
    pc = 0x3b394
    while pc < 0x3b566:
        x = word(code, pc)
        if x & 0xfe30 == 0x9610:
            n = (x & 15) | ((x >> 2) & 48)
            pos += -n if x & 0x100 else n
        elif x in (0x921c, 0x921d, 0x921e):
            pos -= x == 0x921e
            assert 0x170a <= pos < 0x17d2
            pos += x == 0x921d
        elif x & 0xfe0f == 0x9200:
            assert 0x170a <= word(code, pc+2) < 0x17d2
        else:
            assert x >> 12 == 14 and (x >> 4) & 15 not in (10, 11)
        pc += irq.width(x)
    assert pos == 0x170a and code[pc:pc+8] == bytes.fromhex('edeef6e1b183a083')


def region(graph, start, end):
    _, _, rev, calls = graph
    ps = reach(end, rev, start)
    assert not ps.intersection(calls.values()) and all(rev[p] for p in ps)
    return ps


def transitive(graph, ps):
    _, edges, _, calls = graph
    body, work = set(), list(ps.intersection(calls))
    while work:
        p = work.pop()
        if p in calls and calls[p] not in body:
            sub = reach(calls[p], edges)
            work.extend(sub.intersection(calls))
            body.update(sub)
    return body


def timer(code, graph):
    _, _, rev, calls = graph
    straight(code, rev, 0xde4e, 'cf93df93ec01')
    assert rev[0xde4e] == {0xe478, 0x1f46a} and all(calls[p] == 0xde4e for p in rev[0xde4e])
    # setHeaterDuty reserves two bytes by PUSH. sampleForControl reserves
    # 14 by SBIW and copies Y+1 to r7:r6 before eventually passing it.
    straight(code, rev, 0xe3f4, '1f921f92cdb7deb7')
    straight(code, rev, 0xe474, 'ce0101960e94276f')
    straight(code, rev, 0x1f18a, 'cdb7deb72e970fb6f894debf0fbecdbf8c014b016a0188e09e012f5f3f4f3901')
    straight(code, rev, 0x1f468, 'c3010e94276f')
    for start, end in ((0xe3fa, 0xe474), (0x1f1a8, 0x1f468)):
        ps = region(graph, start, end)
        assert all(not frame.written(word(code, p)) & 6 and
                   word(code, p) not in (0xbfcd, 0xd000) and
                   word(code, p) & 0xfe0f not in (0x920f, 0x900f) and
                   calls.get(p) not in frame.LOOSE_Y for p in ps)
        if start == 0x1f1a8:
            extra = transitive(graph, ps)
            assert len(extra) == 31
            for p in ps | extra:
                x = word(code, p)
                assert x & 0x1f0 not in (0x60, 0x70) and x & 0xfff0 != 0x0130


def absolute(code, graph, interrupts):
    _, edges, rev, calls = graph
    slots = {p for p in set(edges) | interrupts if word(code, p) & 0xfe0f == 0x9200
             and word(code, p+2) in (0x16ed, 0x16ee, 0x89a, 0x89b, 0x168e)}
    assert slots == {0x35e86, 0x35e8a, 0x1706c} and not slots & interrupts
    media(code)
    for start in (0x18ea2, 0x19042):
        straight(code, rev, start, 'c091ed16d091ee16')
    straight(code, rev, 0x35e82, '81ea92e090939b0880939a08')
    for start in (0x27b9c, 0xa7d6):
        straight(code, rev, start, 'c0919a08d0919b08')
    # Both legal first arguments are constant, including the tail JMP.
    assert rev[0x2b168] == {0xab1a, 0xacca, 0xacda, 0x10836, 0x10846}
    straight(code, rev, 0x2b168, '8f929f92af92bf92cf92df92ef92ff920f931f93cf93df93ec01')
    straight(code, rev, 0xacb6, '88e593e0df91cf911f910f91ff90ef90df90cf900d94b458')
    for start in (0xab16, 0x10832):
        straight(code, rev, start, '8eeb92e00f94b458')
    for start in (0xacd6, 0x10842):
        straight(code, rev, start, '88e593e00f94b458')
    for root, pc, data in ((0xd78c, 0x25042, '0f931f93cf93df93ec01'),
                           (0xd7ca, 0x24ff6, 'cf93df93ec01'),
                           (0xd7f4, 0x24fec, 'cf93df93ec01')):
        assert rev[root] == {pc} and calls[pc] == root
        straight(code, rev, pc-4, '87e099e0')
        assert rev[pc] == {pc-2}
        straight(code, rev, root, data)


def geometry(code, graph):
    _, edges, rev, calls = graph
    assert rev[MOTION] == {0x36776, 0x22df6} and all(calls[k] == MOTION for k in rev[MOTION])
    straight(code, rev, MOTION, '4f925f926f927f928f929f92af92bf92cf92df92ef92ff920f931f93cf93df93ec01')
    straight(code, rev, 0x36772, '86e198e00f94a200')
    # Write index starts at zero. The only foreground direct update
    # selects either index+1 below 39 or zero.
    assert code[0x3b37c:0x3b380] == bytes.fromhex('10928e16')
    straight(code, rev, 0x17062, '90918e16973270f49f5f')
    straight(code, rev, 0x17086, '90e0f1cf')
    assert rev[0x17086] == {0x17068} and rev[0x1706c] == {0x17088, 0x1706a}
    assert code[0x1706c:0x17070] == bytes.fromhex('90938e16')
    # r16 can be advanced four slots. Every increment is guarded by
    # CPI r16,39 then BRCS, with the other path loading zero instead.
    assert code[0x22668:0x2266c] == bytes.fromhex('00918e16')
    assert code[0x22686:0x22692] == bytes.fromhex('073208f0c4c20f5f8150d1f7')
    assert code[0x22c14:0x22c18] == bytes.fromhex('00e03bcd')
    assert rev[0x22688] == {0x22686} and rev[0x2268c] == {0x22688}
    assert rev[0x2268a] == {0x22688} and rev[0x22c14] == {0x2268a}
    path = region(graph, 0x22668, 0x22756)
    helpers = transitive(graph, path)
    assert (len(path), len(helpers)) == (366, 576)
    # Check all possible destination encodings of r16, including MOVW.
    # MUL and RET never write it. MOVW r0,* only affects r0:r1.
    candidates = {}
    for p in path | helpers:
        x = word(code, p)
        if (x & 0x1f0 == 0x100 or x & 0xfff0 == 0x0180 or
                x >> 12 in (4, 5, 6, 7, 14) and x & 240 == 0):
            if x not in (0x9508, 0x9f05, 0x10b, 0x10c):
                candidates[p] = x
    assert candidates == {0x2268c: 0x5f0f, 0x22c14: 0xe000, 0x3c1a8: 0x930f,
                          0x3c1b2: 0x18c, 0x3c1e6: 0x910f}
    # __fp_powser pushes r16 and restores it before its only RET.
    block = reach(0x3c1a2, edges)
    assert {p for p in block if word(code, p) == 0x9508} == {0x3c1ee}
    assert all(0x3c1a2 <= p <= 0x3c1ee for p in block)
    assert rev[0x3c1a2] == {0x3c192}
    assert code[0x3c1a2:0x3c1f0] == bytes.fromhex(
        'df93cf931f930f93ff92ef92df927b018c01689406c0da2eef010f944fddfe01e894a59125913591'
        '45915591a6f3ef010f9449defe019701a801da9469f7df90ef90ff900f911f91cf91df910895')
    assert all(rev[p] <= block for p in block-{0x3c1a2})

    # Spill 65 * r16 to Y+104/105. Check all paths up to the reload,
    # including every temporary displacement used to access other locals.
    straight(code, rev, 0x22756, '81e4089f90011124aa963faf2eafaa97')
    straight(code, rev, 0x22dda, 'aa962ead3fadaa972d59334f390167964fad6797be016b5d7f4fc9010f94a200')
    focus = region(graph, 0x22764, 0x22dda)
    seen, work = set(), [(0x22766, 0)]
    while work:
        p, y = work.pop()
        if p not in focus or (p, y) in seen:
            continue
        seen.add((p, y))
        assert -1024 <= y <= 1024
        x = word(code, p)
        if x & 0xd208 == 0x8208:
            q = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
            assert q+y not in (104, 105)
        if frame.written(x) & 6:
            assert x & 0xfe30 == 0x9620
            n = (x & 15) | ((x >> 2) & 48)
            y += -n if x & 0x100 else n
        assert calls.get(p) not in frame.LOOSE_Y
        work.extend((t, y) for t in edges[p])
    assert {p for p, y in seen} == focus and {y for p, y in seen if p == 0x22dda} == {0}


def offsets(code, graph, previous):
    # A tag is introduced only by a pointer load or an argument transfer
    # established above. Propagate it through calls with proved Y restore.
    # snapshot uses caller Y+1. The last six categories use relative
    # offsets within each argument extent proved by arguments().
    limits = {'media': (0x170a, 200), 'extruder': (0x2a1, 94),
              'target': ((0x2be, 0x358), 65), 'scan': (0x907, 22),
              'geometry': ((0x816, *(0xc63+65*i for i in range(40))), 65),
              'snapshot': (1, 2), 'decoder': (0, 5), 'encoder': (0, 9),
              'integer': (0, 2), 'wait': (0, 2), 'object': (0, 6), 'rx': (0, 7)}
    tags = {0x18ea6: 'media', 0x19046: 'media', 0xa7da: 'extruder', 0x27ba0: 'extruder',
            0x2b180: 'target', 0xd794: 'scan', 0xd7ce: 'scan', 0xd7f8: 'scan',
            0x20164: 'geometry', 0xde52: 'snapshot', 0x56a8: 'decoder', 0x56dc: 'encoder',
            0x33416: 'integer', 0x8f90: 'wait', 0x27b44: 'object', 0x33c48: 'rx'}
    _, edges, _, calls = graph
    work = [(r, None) for r in {frame.fg.MAIN, *calls.values()}]
    seen, groups, other = set(), {}, set()
    while work:
        pc, tag = work.pop()
        if (pc, tag) in seen:
            continue
        seen.add((pc, tag))
        x = word(code, pc)
        if x & 0xd008 == 0x8008:
            if tag is None:
                other.add(pc)
            else:
                q = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
                base, size = limits[tag]
                assert q < size, ('bound', tag, hex(pc), q)
                row = tag, tuple(b+q for b in (base if isinstance(base, tuple) else (base, )))
                assert groups.setdefault(pc, row) == row
        if pc in tags:
            tag = tags[pc]
        elif frame.written(x) & 6 or calls.get(pc) in frame.LOOSE_Y:
            tag = None
        work.extend((p, tag) for p in edges[pc])
    assert not groups.keys() & (other | set(previous))
    counts = Counter((tag, bool(word(code, pc)&0x200)) for pc, (tag, _) in groups.items())
    expected = {'geometry': (14, 22), 'media': (13, 33), 'extruder': (0, 33),
                'target': (9, 15), 'scan': (2, 4), 'snapshot': (4, 0),
                'decoder': (5, 0), 'encoder': (9, 0), 'integer': (4, 6),
                'wait': (0, 2), 'object': (0, 5), 'rx': (1, 3)}
    assert expected == {k: (counts[k, True], counts[k, False]) for k, _ in counts}
    # The unfiltered entry graph can reach senseThermalReady before
    # Extruder::current is set. Do not assign early object coverage.
    early, work = set(), [frame.fg.MAIN]
    while work:
        k = work.pop()
        if k not in early and k != 0x35e8a:
            early.add(k)
            work.extend(edges[k])
            if k in calls:
                work.append(calls[k])
    possible = {k for k, (tag, row) in groups.items() if tag == 'extruder' and k in early}
    assert len(possible) == 17 and min(possible) == 0x27ba4
    assert 0x27b9c in early and 0xa7d6 not in early
    return groups


def arguments(code, graph):
    _, edges, rev, calls = graph
    entries = {
        0x56a2: (5, '1f93cf93df93ec01'),
        0x56d6: (9, '1f93cf93df93ec01'),
        0x33406: (2, 'cf92df92ef92ff920f931f93cf93df93ec01'),
        0x8f80: (2, '0f931f93cf93df93fc012281222369f0ec01'),
        0x27b40: (6, 'cf93df93ec01'),
        0x33c1e: (7, '1f93cf93df93fc01908191110bc08381811108c0411104c0862f'
                     '881f8827881f8283118282818823f9f0ef01')}
    passed = {}
    for root, (size, raw) in entries.items():
        data = bytes.fromhex(raw)
        span = set(range(root, root+len(data), 2))
        assert code[root:root+len(data)] == data
        assert all(rev[p] and rev[p] <= span for p in span-{root})
        for pc in rev[root]:
            assert calls[pc] == root
            if pc == 0xf772:
                straight(code, rev, 0xf76e, '84e297e00f940f9e')
                continue
            if pc == 0x1c502:
                prior.zero_before(code, graph, 0x1c4f4, 0x1c4e4)
                straight(code, rev, pc-20, '5e019ee1a90eb11c252dae014f5f5f4f662dc501')
                offset = 30
            elif word(code, pc-2) & 0xff30 == 0x9600:
                x = word(code, pc-2)
                offset = (x & 15) | ((x >> 2) & 48)
                assert word(code, pc-4) == 0x01ce and rev[pc-2] == {pc-4}
            else:
                lo, hi = word(code, pc-4), word(code, pc-2)
                assert lo & 0xf0f0 == 0x5080 and hi & 0xf0f0 == 0x4090
                assert word(code, pc-6) == 0x01ce and rev[pc-2] == {pc-4} and rev[pc-4] == {pc-6}
                offset = 65536-frame.immediate(lo)-256*frame.immediate(hi)
            assert rev[pc] == {pc-2}
            # Walk back to the unique Y snapshot. Direct compiler writes
            # to SP have already been checked by the frame pass.
            seen, work, heads = set(), [pc], set()
            while work:
                p = work.pop()
                if p in seen:
                    continue
                seen.add(p)
                assert rev[p] and p not in calls.values()
                if word(code, p) == 0xb7de:
                    heads.add(p)
                else:
                    work.extend(rev[p])
            at, = heads
            assert word(code, at-2) == 0xb7cd and rev[at] == {at-2}
            init = word(code, at+2)
            if init & 0xff30 == 0x9720:
                budget = (init & 15) | ((init >> 2) & 48)
                start = at+14
            elif init & 0xf0f0 == 0x50c0:
                assert word(code, at+4) == 0x09d1
                budget = frame.immediate(init)
                start = at+16
            else:
                budget, k, start = 0, at-2, at+2
                while word(code, k-2) in (0x921f, 0xd000):
                    assert rev[k] == {k-2}
                    k -= 2
                    budget += 1 if word(code, k) == 0x921f else 3
            if start != at+2:
                assert word(code, start-2) == 0xbfcd
                assert all(rev[p] == {p-2} for p in range(at+2, start, 2))
            assert 0 < offset <= budget-size+1, ('caller', hex(pc), offset, budget, size)
            # Follow both sides of branches. No temporary Y displacement
            # may remain on any path to the address calculation.
            focus = region(graph, start-2, pc)
            visited, work = set(), [(start, 0)]
            while work:
                k, y = work.pop()
                if k not in focus or (k, y) in visited:
                    continue
                visited.add((k, y))
                x = word(code, k)
                assert x not in (0xbfcd, 0xd000) and x & 0xfe0f not in (0x920f, 0x900f)
                assert calls.get(k) not in frame.LOOSE_Y and -1024 <= y <= 1024
                if frame.written(x) & 6:
                    assert x & 0xfe30 == 0x9620
                    n = (x & 15) | ((x >> 2) & 48)
                    y += -n if x & 0x100 else n
                work.extend((p, y) for p in edges[k])
            assert {k for k, y in visited} == focus and {y for k, y in visited if k == pc} == {0}
            passed[pc] = (offset, budget, size)
    assert len(passed) == 29
    return passed


def controls(code, graph, interrupts, previous):
    # All mutations happen after image binding, without changing edges.
    cases = (
        (0x3b390, 0xe0ab, media),                 # history base
        (0x1f1a4, 0x5f2e, timer),                 # Y+2 instead of Y+1
        (0x17066, 0x3298, geometry),              # compare with 40
        (0x22756, 0xe480, geometry),              # multiply by 64
        (0x22760, 0xaf3e, geometry),              # changed spill
        (0x36772, 0xe187, geometry),              # direct object
        (0x5d3c, 0x96cf, arguments),              # past caller locals
        (0x1c4f0, 0xe19f, arguments),             # special encoder caller
        (0x56ae, 0x835d, offsets),                # decoder offset 5
        (0xacd6, 0xe589, absolute))                # shifted bed pointer
    for pc, value, check in cases:
        assert word(code, pc) != value
        mutated = bytearray(code)
        mutated[pc:pc+2] = value.to_bytes(2, 'little')
        try:
            if check is media:
                media(mutated)
            elif check is offsets:
                offsets(mutated, graph, previous)
            elif check is absolute:
                absolute(mutated, graph, interrupts)
            else:
                check(mutated, graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation', hex(pc)))
    return len(cases)


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        objects(path)
        graph, interrupts = prior.check(code)
        previous = prior.targets(code, graph, prior.objects(path))
        absolute(code, graph, interrupts)
        timer(code, graph)
        geometry(code, graph)
        passed = arguments(code, graph)
        groups = offsets(code, graph, previous)
        results.append((passed, groups))
        assert len(groups) == 184
        print('OFFSET', path.name, len(passed), 'write', 61, 'read', 123, 'conditional', 17, flush=True)
    assert results[0] == results[1]
    tested = controls(code, graph, interrupts, previous)
    print('OFFSET_BOTH', 'runningRemaining', 52, 79, 'controls', tested, 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
