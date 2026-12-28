"""Linked X44 #2997 and #1433, X/Z references into active local frames."""
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_post as post
from solo_qual_offset import frame, irq, word
from solo_qual_pointer import check
from solo_qual_ui import displacement


def overwrites(x):
    """Even register number containing the written byte or pair.

    Auto-index updates and the switch dispatch are handled separately.
    """
    d, group = x >> 4 & 30, x & 0xfc00
    if group == 0x9c00 or x >> 8 in (2, 3):
        return 0
    if x >> 8 == 1:
        return 2*(x >> 4 & 15)
    if x >> 12 in (4, 5, 6, 7, 14):
        return d | 16
    if x & 0xfe00 == 0x9600:
        return 24+(x >> 3 & 6)
    if group in (0x0800, 0x0c00, 0x1800, 0x1c00, 0x2000, 0x2400, 0x2800, 0x2c00):
        return d
    if x & 0xd000 == 0x8000 or group == 0x9000:
        return None if x & 0x200 else d
    if x & 0xfe0f in (0x9400, 0x9401, 0x9402, 0x9403, 0x9405, 0x9406, 0x9407, 0x940a):
        return d
    if x & 0xfe08 == 0xf800 or x & 0xf800 == 0xb000:
        return d
    frame.written(x)
    return None


def shifted(value, delta):
    if value is not None:
        return value[0], irq.signed(value[1]+delta, 16)


def src(x):
    return (x & 15) | (x >> 5 & 16)


def counts(code, graph, roots):
    # Straight copy/clear loops with a single initial counter definition.
    tables, edges, rev, calls = graph
    loops = {}
    for p in edges:
        if word(code, p) not in (0xf7e1, 0xf7e9):
            continue
        a = min(edges[p])
        if code[a:p-2] not in (b'\x01\x90\x0d\x92', b'\x1d\x92', b'\x11\x92'):
            continue
        dec = word(code, p-2)
        d = dec >> 4 & 31
        if dec & 0xfe0f != 0x940a or not 16 <= d < 26:
            continue
        if any(rev[q] != {q-2} or q in roots for q in range(a+2, p+2, 2)):
            continue
        pred = rev[a]-{p}
        for _ in range(16):
            if len(pred) != 1 or a in roots:
                break
            k, = pred
            x = word(code, k)
            if x >> 12 == 14 and 16+(x >> 4 & 15) == d:
                loops[p] = frame.immediate(x) or 256
                break
            if (k in roots or k in tables or k in calls or
                    overwrites(x) == d & 30 and (x >> 12 != 14 or (x >> 4 & 1) == d % 2)):
                break
            pred = rev[k]
    return loops


def analyze(code, graph):
    tables, edges, rev, calls = graph
    roots = {frame.fg.MAIN, *calls.values()}
    preserved = (1 << 18)-4  # r2..r17
    # These are upper bounds on what a returning callee can change.
    # Check every RET against them below, including the three exceptions.
    losses = {0x3c45a: 0x300, 0x3c51c: 0x10000, 0x3c552: 0x10000}
    bad = defaultdict(int)
    loops = counts(code, graph, roots)
    uses, passed = defaultdict(set), defaultdict(set)

    def bind(target, root, regs, stack):
        for i, value in enumerate(regs):
            passed[target, i].add((root, stack, value))

    for root in sorted(roots):
        # (None, d) denotes entry SP + d, (i, d) entry pair i + d.
        # The bare value None means unknown. Nonzero slots are saved
        # bytes, 2..17 name a saved original register. Hardware return
        # bytes above entry SP are never included in the stack vector.
        work = [(root, b'', tuple((i, 0) for i in range(16)), root != frame.PRODUCT, 0, preserved)]
        seen = {}
        while work:
            p, stack, regs, zero, turn, live = work.pop()
            key = p, stack, zero, turn
            # At a join retain only origins common to every path.
            if key in seen:
                old, held = seen[key]
                live &= held
                if old != regs:
                    regs = tuple(a if a == b else None for a, b in zip(old, regs))
                if old == regs and held == live:
                    continue
            seen[key] = regs, live
            assert len(stack) < 2048 and len(seen) < 200000
            x = word(code, p)
            r = list(regs)
            if p in calls:
                bind(calls[p], root, regs, stack)
                r = [None]*16
                r[1:9] = regs[1:9]
                drop = losses.get(calls[p], 0)
                if drop:
                    live &= ~drop
                    for i in range(1, 9):
                        if drop & (3 << (2*i)):
                            r[i] = None
                if calls[p] not in frame.LOOSE_Y:
                    r[14] = regs[14]
                zero = True
            elif p == frame.fg.TAIL and root == frame.fg.ROW:
                bind(frame.fg.PARSE, root, regs, stack)
                assert not stack and live == preserved
                continue
            elif x == 0x9508:
                bad[root] |= preserved & ~live
            elif x == 0xd000:
                stack += bytes(3)
            elif x & 0xfe0f == 0x920f:
                d = x >> 4 & 31
                stack += bytes([d if live & (1 << d) else int(d != 1)])
            elif x & 0xfe0f == 0x900f:
                assert stack
                d = x >> 4 & 31
                if 2 <= d <= 17:
                    live = (live & ~(1 << d)) | (int(stack[-1] == d) << d)
                stack = stack[:-1]
                r[(x >> 5) & 15] = None
                if x == 0x901f:
                    zero = False
            elif x == 0xbfcd:
                assert r[14] is not None and r[14][0] is None
                depth = -r[14][1]
                assert 0 <= depth < 2048
                stack = stack[:depth].ljust(depth, b'\0')
            elif p in tables:
                r[0] = r[12] = r[15] = None
            else:
                d = overwrites(x)
                if x & 0xd000 == 0x8000 or x & 0xfc00 == 0x9000:
                    mode = 'Y' if x & 8 else 'Z'
                    if x & 0xd000 != 0x8000:
                        mode = post.MODES.get(x & 15, '')
                    if mode:
                        i = {'X': 13, 'Y': 14, 'Z': 15}[mode.strip('+-')]
                        q = displacement(x) if x & 0xd000 == 0x8000 else -int(mode[0] == '-')
                        if i != 14:
                            uses[p].add((root, stack, shifted(regs[i], q)))
                        if len(mode) == 2:
                            r[i] = shifted(regs[i], -1 if q else 1)
                    elif x & 15 in (5, 7):   # LPM/ELPM with Z+
                        r[15] = shifted(regs[15], 1)
                if d is not None:
                    r[d//2] = None
                    if 2 <= d <= 16:
                        live &= ~((3 if x >> 8 == 1 else 1 << (x >> 4 & 1)) << d)
                if frame.written(x) & 1:
                    zero = x == 0x2411
                if x >> 8 == 1:
                    r[d//2] = regs[x & 15]
                elif x & 0xfe00 == 0x9600:
                    n = (x & 15) | (x >> 2 & 48)
                    r[d//2] = shifted(regs[d//2], -n if x & 256 else n)
                elif x == 0xb7de and rev[p] == {p-2} and word(code, p-2) == 0xb7cd:
                    r[14] = None, -len(stack)
                elif (x & 0xf010 == 0x5000 and rev[p+2] == {p} and p+2 not in roots):
                    hi = word(code, p+2)
                    if hi & 0xf0f0 == 0x4000 | (d-15) << 4 or (
                            zero and hi == 0x0801 | (d+1) << 4):
                        k = frame.immediate(x)
                        if hi >> 12 == 4:
                            k += 256*frame.immediate(hi)
                        r[d//2] = shifted(regs[d//2], -k)
                        live &= ~(3 << d)
                        p += 2
                elif (zero and d and x & 0xfc10 == 0x0c00 and rev[p] == {p-2}
                      and rev[p+2] == {p} and p not in roots and p+2 not in roots):
                    ld = word(code, p-2)
                    if (ld >> 12 == 14 and 16+(ld >> 4 & 15) == src(x) and
                            word(code, p+2) == 0x1c01 | ((d+1) << 4)):
                        r[d//2] = shifted(regs[d//2], frame.immediate(ld))
                        live &= ~(3 << d)
                        p += 2
            regs = tuple(r)
            if p in loops:
                turn = (turn+1) % loops[p]
                work.append((min(edges[p]) if turn else p+2, stack, regs, zero, turn, live))
            else:
                work.extend((n, stack, regs, zero or n == p+2 and p in (*frame.COUNTERS, frame.BACK), turn, live)
                            for n in edges[p])

    assert {root: mask for root, mask in bad.items() if mask} == losses, "restore"

    def resolve(row, delta, trail, proofs):
        # Each formal parameter must be valid in EVERY incoming context.
        # Fail closed on cycles. Values passed down into a callee refer
        # to a still active caller; stack slots include saved registers.
        if not row:
            return False
        for root, stack, value in row:
            if value is None:
                return False
            reg, off = shifted(value, delta)
            if reg is None:
                if not 0 <= -off < len(stack) or stack[-off]:
                    return False
                proofs.add((root, len(stack), -off))
            elif root in trail or root == frame.fg.MAIN or not resolve(
                    passed[root, reg], off, trail | {root}, proofs):
                return False
        return True

    success = {}
    for p, row in uses.items():
        proofs = set()
        if resolve(row, 0, set(), proofs):
            success[p] = proofs
    return success, uses.keys()-success.keys()


EXPECTED = {'X': (28,16), 'X+': (70,15), '-X': (4,0),
            'Z': (192,215), 'Z+': (13,33), '-Z': (0,0)}


def verify(code, graph):
    groups = post.inventory(code, graph[1])
    known, left = analyze(code, graph)
    both = set().union(*(row for m in EXPECTED for row in groups[m]))
    assert known.keys() | left == both and not known.keys() & left
    assert {m: tuple(len(row & known.keys()) for row in groups[m])
            for m in EXPECTED} == EXPECTED
    assert all(known.values()) and len(known[0x7240]) == 64
    return set(known)


def controls(code, graph, sites):
    # Independent sites, same instruction widths and branch targets.
    changes = ((0x723c, 0xe48c, 0x7240),   # 76 clears from offset three
               (0x725e, 0xe4f4, 0x7268),   # 11 bytes, now one too far
               (0xc2aa, 0x9610, 0xc2ae),   # first X+ equals SP
               (0xc2b6, 0x01fb, 0xc2be),   # Z copied from a nonframe register
               (0x1230c, 0xe6be, 0x12314), # displacement crosses the frame
               (0x12b88, 0x9607, 0x59c8))  # only one of the forwarded arguments
    data = bytearray(code)
    for p, x, site in changes:
        assert site in sites and word(code, p) != x
        data[p:p+2] = x.to_bytes(2, 'little')
    _, left = analyze(data, graph)
    assert all(site in left for _, _, site in changes), [hex(k) for _, _, k in changes if k not in left]
    data = bytearray(code)
    assert word(code, 0x8738) == 0x910f
    data[0x8738:0x873a] = bytes.fromhex('1f91')
    try:
        analyze(data, graph)
    except AssertionError as error:
        assert error.args == ('restore',)
    else:
        raise AssertionError('missing register restore')
    return len(changes)+1


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        graph, _ = check(code)
        sites = verify(code, graph)
        results.append(sites)
        print('XZ_FRAME', path.name, len(sites), 'controls', controls(code, graph, sites), flush=True)
    assert results[0] == results[1]
    print('XZ_FRAME_BOTH', EXPECTED, 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
