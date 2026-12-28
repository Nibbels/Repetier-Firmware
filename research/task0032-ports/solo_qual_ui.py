"""X44 #2997 and #1433, Y references in completion, waiting, menu and pressure."""
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_offset as prior
from solo_qual_offset import caller_window, frame, irq, reach, region, straight, transitive, word


def displacement(x):
    return (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)


def stable(code, graph, start, end, offset=None):
    _, _, _, calls = graph
    for p in region(graph, start, end):
        x = word(code, p)
        assert not frame.written(x) & 6 and calls.get(p) not in frame.LOOSE_Y
        if offset is not None and x & 0xd208 == 0x8208:
            assert displacement(x) not in (offset, offset+1)


def owners(code, graph):
    _, edges, rev, calls = graph
    for root, raw, sources in (
            (0x8fb4, 'cf93df93fc01c081d181', {0xa020, 0xbf82, 0x2de70, 0x34704}),
            (0x27b06, 'cf93df93ec01', {0x27b80, 0x28082, 0x2811e, 0x28296}),
            (0x27b40, 'cf93df93ec01', {0x27db0})):
        assert rev[root] == sources
        straight(code, rev, root, raw)
    # Pointers stored inside a local closure or wait token. Loops through
    # another invocation are included by the reverse walk.
    for init, send, off, budget in ((0x9fc2, 0xa020, 1, 3), (0xbf66, 0xbf82, 32, 83),
                                    (0x2de5a, 0x2de70, 1, 17), (0x346ec, 0x34704, 1, 56),
                                    (0x27d8e, 0x27db0, 1, 17)):
        job = send == 0x27db0
        data = '2de93ae03f832e833a832983' if job else '88e992e0'+('99a388a3' if off == 32 else '9a838983')
        straight(code, rev, init, data)
        last = init + len(data)//2 - 2
        assert caller_window(code, graph, last, off, 3) == (off, budget, 3)
        stable(code, graph, last, send, off)
        straight(code, rev, send-4, 'ce01'+('8096' if off == 32 else '0196'))
        assert rev[send] == {send-2} and calls[send] == (0x27b40 if job else 0x8fb4)
    stable(code, graph, 0x27b44, 0x27b78, 0)
    straight(code, rev, 0x27b78, '88819981df91cf910d94833d')
    for p in (0x2807e, 0x2811a):
        straight(code, rev, p, '8de99ae00f94833d')
    straight(code, rev, 0x28278, '8de99ae01f910f91ff90ef90df90cf90bf90af908f907f906f905f904f900d94833d')


def low_write(x, r):
    # All possible encodings for a destination in r2..r15.
    if x >> 8 == 1:
        return (x >> 4) & 15 == r//2
    if (x >> 4) & 31 != r:
        return False
    return (x & 0xfc00 in (0x0800, 0x0c00, 0x1800, 0x1c00, 0x2000, 0x2400, 0x2800, 0x2c00)
            or x & 0xd200 == 0x8000 or x & 0xfe00 == 0x9000
            or x & 0xfe0f in (0x9400, 0x9401, 0x9402, 0x9403, 0x9405, 0x9406, 0x9407, 0x940a)
            or x & 0xfe08 == 0xf800 or x & 0xf800 == 0xb000)


def restore(code, graph, roots, registers=(10, 11)):
    # Carry two original low registers on the stack. The frame pass verifies
    # the protected SP writes, zero register and saved-byte separation.
    _, edges, rev, calls = graph
    a, b = registers
    assert a != b and min(a, b) >= 2 and max(a, b) <= 15
    masks = {a:1, b:2}
    done = set()
    while roots:
        root = roots.pop()
        if root in done:
            continue
        done.add(root)
        todo, seen = [(root, b'', None, 3)], set()
        while todo:
            state = todo.pop()
            if state in seen:
                continue
            seen.add(state)
            p, stack, y, live = state
            x = word(code, p)
            assert len(stack) < 2048 and len(seen) < 200000
            if p in calls:
                roots.add(calls[p])
                if calls[p] in frame.LOOSE_Y:
                    y = None
            elif x == 0x9508 or p == frame.fg.TAIL and root == frame.fg.ROW:
                assert live == 3 and not stack, (hex(root), hex(p), live)
                if p == frame.fg.TAIL:
                    roots.add(frame.fg.PARSE)
                continue
            elif x == 0xd000:
                stack += bytes(3)
            elif x & 0xfe0f == 0x920f:
                stack += bytes([live & masks.get((x >> 4) & 31, 0)])
            elif x & 0xfe0f == 0x900f:
                mask = masks.get((x >> 4) & 31, 0)
                live = (live & ~mask) | (stack[-1] & mask)
                stack = stack[:-1]
                if frame.written(x) & 6:
                    y = None
            elif x == 0xbfcd:
                assert y is not None and 0 <= y <= 2048
                stack = stack[:y].ljust(y, b'\0')
            else:
                live &= ~(int(low_write(x, a)) + 2*low_write(x, b))
                if x == 0xb7de and word(code, p-2) == 0xb7cd and rev[p] == {p-2}:
                    y = len(stack)
                elif y is not None and frame.written(x) & 6:
                    if x & 0xfe30 == 0x9620:
                        n = (x & 15) | ((x >> 2) & 48)
                        y += n if x & 0x100 else -n
                    elif x & 0xf0f0 == 0x50c0:
                        hi = word(code, p+2)
                        if (hi != 0x09d1 and hi & 0xf0f0 != 0x40d0) or rev[p+2] != {p}:
                            y = None
                    elif ((x == 0x09d1 or x & 0xf0f0 == 0x40d0) and rev[p] == {p-2}
                          and word(code, p-2) & 0xf0f0 == 0x50c0):
                        hi = 0 if x == 0x09d1 else frame.immediate(x)
                        y += frame.signed(frame.immediate(word(code, p-2))+256*hi, 16)
                    else:
                        y = None
            todo.extend((q, stack, y, live) for q in edges[p])
    return len(done)


def pressure(code, graph):
    _, edges, rev, calls = graph
    assert rev[0x31aca] == {0x1a0da, 0x23aa4}
    straight(code, rev, 0x31aca, 'cf93df93ec01')
    straight(code, rev, 0x1a0d6, '80e599e00f94658d')
    straight(code, rev, 0x23aa2, 'c5010f94658d')
    straight(code, rev, 0x23d42, 'fe0131965f0182e2')
    assert caller_window(code, graph, 0x23d42, 1, 34) == (1, 41, 34)
    ps = region(graph, 0x23d46, 0x23aa2)
    assert all(not low_write(word(code, p), r) for p in ps for r in (10, 11))
    return restore(code, graph, {calls[p] for p in ps if p in calls})


def menu(code, graph):
    _, edges, rev, calls = graph
    assert code[0x50be:0x50ce] == bytes.fromhex('27e1a8eab4e001c01d92a53db207e1f7')
    # uid+2 starts at zero in BSS. All increments are guarded at five.
    # A nested helper between the test and reload can only reset to zero.
    assert {p for p in edges if word(code, p)&0xfe0f == 0x9200 and
            word(code, p+2) == 0xbd0} == {0x1e612, 0x1e846, 0x303a6}
    assert word(code, 0x1e612) == 0x9210 and 0x1e5f0 in calls.values()
    assert all(not frame.written(word(code, p))&1 for p in region(graph, 0x1e5f0, 0x1e612))
    straight(code, rev, 0x1e6b6, '2091d00be22ff0e0ee0fff1fe253f44f418552854817590791f4')
    assert rev[0x1e6f4] == {0x1e6ce}
    straight(code, rev, 0x1e6f4, '253091f3ec01')
    ps = region(graph, 0x1e6f8, 0x1e840)
    assert not (ps | transitive(graph, ps)) & {0x1e846, 0x303a6}
    straight(code, rev, 0x1e840, 'e091d00bef5fe093d00b')
    straight(code, rev, 0x30390, '8091d00b813081f49091d10b913011f41092d10b')
    straight(code, rev, 0x303b8, '8111f4cf')
    straight(code, rev, 0x303a4, '81508093d00b')
    assert rev[0x303b8] == {0x30396} and rev[0x303a4] == {0x303a0, 0x303ba, 0x3039e}

    # On each loop entry Y = uid + 2 * child with child in 1..5.
    # Only child > 1 reaches the four reads and the decrement.
    straight(code, rev, 0x303d0, 'f090d00bff2009f4e9c0')
    straight(code, rev, 0x303da, '0f2d10e0e801cc0fdd1fc253d44f0f52144f')
    straight(code, rev, 0x303ec, '21e0f21609f43cc0')
    assert rev[0x303da] == {0x303d6} and rev[0x303ec] == {0x303ea, 0x3046a}
    assert rev[0x303f4] == {0x303f0}
    assert 0x303f2 not in region(graph, 0x303ec, 0x30444)
    inner = region(graph, 0x303f4, 0x30444)
    assert not any(low_write(word(code, p), 15) for p in inner | transitive(graph, inner))
    stable(code, graph, 0x303f4, 0x30444)
    straight(code, rev, 0x30444, '0f94cd5222978111')
    assert rev[0x3044c] == {0x3044a} and rev[0x30468] == {0x3044c}
    straight(code, rev, 0x30468, 'fa94c0cf')
    # The second section reloads uid+2 and indexes menuPos.
    straight(code, rev, 0x3046c, 'c091d00bd0e0fe01ee0fff1fe253f44f81859285fc012491223009f0')
    straight(code, rev, 0x3048a, '3496e590f490fc0133961491c253d44f0b81')
    assert rev[0x3048a] == {0x30486} and word(code, 0x30556) == 0x9623
    stable(code, graph, 0x30498, 0x30554)
    assert rev[0x30556] == {0x30554}


def verify(code, graph):
    owners(code, graph)
    menu(code, graph)
    assert pressure(code, graph) == 574
    # Follow all callers and tail jumps. An untagged route to a counted
    # operand would invalidate the result at that instruction.
    _, edges, _, calls = graph
    tags = {0x27b0a: ('job', range(6)), 0x8fbc: ('wait', range(9)),
            0x31ace: ('report', range(34)), 0x303ec: ('path', range(7, 11)),
            0x30498: ('position', (3,)), 0x30556: ('position', (0,))}
    seen, groups, other = set(), {}, set()
    work = [(r, None) for r in {frame.fg.MAIN, *calls.values()}]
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
                name, offsets = tags[tag]
                assert displacement(x) in offsets
                assert groups.setdefault(pc, name) == name
        if pc in tags:
            tag = pc
        elif frame.written(x)&6 or calls.get(pc) in frame.LOOSE_Y:
            tag = None
        work.extend((p, tag) for p in edges[pc])
    assert not groups.keys() & other
    counts = prior.Counter((name, bool(word(code, p)&0x200)) for p, name in groups.items())
    assert {name: (counts[name, True], counts[name, False]) for name, _ in counts} == {
        'job': (2, 4), 'wait': (5, 1), 'report': (0, 9), 'path': (0, 4), 'position': (2, 3)}
    return set(groups)


def objects(path):
    with ZipFile(path) as z:
        rows = z.read(irq.BOARD+'/symbols.txt').decode().splitlines()
    for base, size, name in ((0x298, 9, 'Printer::inactivity'), (0xa9d, 6, 'Printer::printJob'),
                             (0xbce, 149, 'uid'), (0x950, 228, 'Calibration::scanPressure')):
        row, = [r for r in rows if r.startswith(f'{base+0x800000:08x} {size:08x} ')]
        assert row.split()[2] in ('B', 'D') and row.endswith(' '+name)


def controls(code, graph):
    tests = ((0x27d90, 0xe03b, owners), (0x9fc2, 0xe989, owners),
             (0x1e6f4, 0x3026, menu), (0x30448, 0x9721, menu),
             (0x23d44, 0x9632, pressure), (0x31e42, 0x909f, pressure),
             (0x30558, 0x8189, verify), (0x8fc6, 0x8729, verify))
    for p, new, check in tests:
        assert word(code, p) != new
        altered = bytearray(code)
        altered[p:p+2] = new.to_bytes(2, 'little')
        try:
            check(altered, graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation', hex(p)))
    return len(tests)


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        objects(path)
        graph, interrupts = prior.prior.check(code)
        assert not any(word(code, p)&0xfe0f == 0x9200 and word(code, p+2) == 0xbd0
                       for p in interrupts)
        old = prior.prior.targets(code, graph, prior.prior.objects(path))
        nexts = prior.offsets(code, graph, old)
        found = verify(code, graph)
        assert not found.intersection(old) and not found.intersection(nexts)
        assert len(found) == 30 and sum(bool(word(code, p)&0x200) for p in found) == 9
        results.append({p: word(code, p) for p in found})
        print('UI', path.name, 'write', 9, 'read', 21, flush=True)
    assert results[0] == results[1]
    print('UI_BOTH', 'controls', controls(code, graph), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
