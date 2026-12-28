"""Linked X44 #2997 and #1433, global objects addressed through X and Z."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzframe as local
import solo_qual_offset as prior
import solo_qual_temperature as temp
import solo_qual_ui as ui
from solo_qual_pointer import straight
from solo_qual_xzframe import post, frame, irq, word, displacement, overwrites, src


def allocation(path):
    with ZipFile(path) as z:
        elf = z.read(irq.BOARD+'/build/Repetier.ino.elf')
    off, = unpack_from('<I', elf, 32)
    stride, n = unpack_from('<HH', elf, 46)
    assert stride == 40
    table = [unpack_from('<10I', elf, off+i*stride) for i in range(n)]
    syms, = [s for s in table if s[1] == 2]
    strings = table[syms[6]][4]
    assert syms[9] == 16
    objects = {}
    for p in range(syms[4], syms[4]+syms[5], 16):
        ix, a, size, info, _, sec = unpack_from('<IIIBBH', elf, p)
        if info & 15 != 1 or not size or not 0x800200 <= a < 0x802200:
            continue
        section = table[sec]
        assert section[2] & 3 == 3 and section[3] <= a < a+size <= section[3]+section[5]
        start = a-0x800000
        label = elf[strings+ix:elf.index(b'\0', strings+ix)].decode()
        for i in range(start, start+size):
            assert i not in objects and label
            objects[i] = start, size, label
    assert len(set(objects.values())) == 192 and len(objects) == 5589
    data, = [s for s in table if s[3] == 0x800200]
    a = data[4]+0x4a4-0x200
    assert elf[a:a+4] == bytes.fromhex('be025803')
    for start, n in ((0x2a1, 94), (0x358, 65), (0x4a4, 4), (0x7a2, 32),
                     (0x816, 65), (0x950, 228), (0xc63, 2605), (0x1690, 93)):
        assert objects[start][:2] == (start, n)
    return objects


def pair(row, i):
    a, b = row[i:i+2]
    if type(a) is type(b) is int:
        return a+256*b, 0
    if isinstance(a, tuple) and a[2] == 0 and b == a[:2]+(1,):
        return a[:2]


def put(row, i, base, n=0):
    if base is None:
        row[i] = row[i+1] = None
    else:
        origin, delta = base
        delta = irq.signed(delta+n, 16)
        row[i], row[i+1] = (origin, delta, 0), (origin, delta, 1)


SLOTS = {
    'command': ((0x1690, 0x16bd), 45),
    'line': (tuple(0xc63+65*i for i in range(40)), 65),
    'table': ((0x4a4, 0x4a6), 2),
    'regulator': ((0x2be, 0x358), 65),
    'invalid': ((0x7a2, 0x7b2), 16),
}


def seeds(code, graph):
    _, edges, rev, calls = graph
    # Prior parser and geometry establish both index intervals and spills.
    prior.geometry(code, graph)
    straight(code, rev, 0xfa5e, '809ef001819ef00d1124e057f94e')
    assert temp.sources(code, graph, 0xfa5e, 8) == {(0xf94a, 8, False)}
    assert temp.sources(code, graph, 0xfa5e, 16) == {(0xf946, 16, False)}
    assert all(calls.get(k) != 0x3c45a for k in prior.region(graph, 0xf94a, 0xfa5e))
    straight(code, rev, 0x2269a, '202e312c51e4059ff0011124ed55f34f')
    straight(code, rev, 0x226be, '91e4929df001939df00d1124ed59f34f')
    assert temp.sources(code, graph, 0x226be, 2) == {(0x2269c, 2, False)}
    assert 0x2269a in prior.region(graph, 0x22668, 0x22756)
    s = {0xf94e: (12, ('command', -0x1690)), 0xfa6a: (30, ('command', 0)),
         0x226a8: (30, ('line', 64)), 0x226cc: (30, ('line', 0)),
         0x22de4: (18, ('line', 0))}
    # Repeated reconstructions of the command pointer from r16:r17.
    for pc in range(0xfa6c, 0x100f8, 2):
        if code[pc-6:pc+2] != bytes.fromhex('f00d1124e057f94e'):
            continue
        r = (word(code, pc-14) >> 4) & 15
        assert r in (2, 4, 7, 8, 9)
        straight(code, rev, pc-14, f'{r}de2{r}09ff001{r}19ff00d1124e057f94e')
        assert temp.sources(code, graph, pc-14, 16) == {(0xf946, 16, False)}
        assert all(calls.get(k) not in (0x3c51c, 0x3c552)
                   for k in prior.region(graph, 0xf946, pc-14))
        s[pc] = 30, ('command', 0)
    for pc, reg in temp.selectors(code, graph):
        s[pc-4] = 30, ('table', 0)
        s[pc] = reg, ('regulator', 0)
    temp.cursor(code, graph)
    s[0x2b7da] = 26, ('table', 0)
    s[0x2b7e2] = 16, ('regulator', 0)
    # Same two iterations as the temperature table, advance 16 bytes.
    straight(code, rev, 0x2b7a6, '32ea232e37e0332e')
    straight(code, rev, 0x2b94c, 'e0e12e0e311c')
    assert rev[0x2b952] == {0x2b950}
    for pc in (0x2b7d4, 0x2b94c):
        assert temp.sources(code, graph, pc, 2) == {(0x2b7ac, 2, False), (0x2b950, 2, False)}
    s[0x2b7d6] = 2, ('invalid', 0)
    # One pressure argument can also be the caller's 34-byte local.
    ui.pressure(code, graph)
    assert rev[0x31dca] == {0x23db8, 0x24a12}
    straight(code, rev, 0x23db6, 'c5010f94e58e')
    straight(code, rev, 0x24a0e, '80e599e00f94e58e')
    ps = prior.region(graph, 0x23d46, 0x23db6)
    assert all(not ui.low_write(word(code, p), r) for p in ps for r in (10, 11))
    ui.restore(code, graph, {calls[p] for p in ps if p in calls})
    for pc in (0x23db6, 0x23aa2):
        s[pc] = 24, ('pressure', 0)
    early, work = set(), [frame.fg.MAIN]
    while work:
        k = work.pop()
        if k not in early and k != 0x35e8a:
            early.add(k)
            work.extend(edges[k])
            if k in calls:
                work.append(calls[k])
    return s, early


def choices(pair):
    origin, delta = pair
    if isinstance(origin, frozenset):
        return {(o, irq.signed(n+delta, 16)) for o, n in origin}
    return {(origin, delta)}


def join(old, new):
    row = [a if a == b else None for a, b in zip(old, new)]
    for i in range(2, 32, 2):
        if row[i] is not None and row[i+1] is not None:
            continue
        a, b = pair(old, i), pair(new, i)
        if a is None or b is None:
            continue
        cases = choices(a) | choices(b)
        if len(cases) <= 4:
            put(row, i, (frozenset(cases), 0))
    return tuple(row)


def collect(code, graph, extra=None):
    tables, edges, rev, calls = graph
    labels, early = seeds(code, graph)
    if extra:
        assert not labels.keys() & extra.keys()
        labels.update(extra)
    roots = {frame.fg.MAIN, *calls.values()}
    loops = local.counts(code, graph, roots)
    uses, passed = defaultdict(set), defaultdict(set)
    for root in sorted(roots):
        # A negative origin names an incoming register pair. Keep symbolic
        # values paired, so unrelated low and high bytes never form a slot.
        entry = [(-1-(i//2), 0, i % 2) for i in range(32)]
        entry[1] = None if root == frame.PRODUCT else 0
        todo, states = [(root, tuple(entry), 0)], {}
        while todo:
            p, row, turn = todo.pop()
            key = p, turn
            if key in states:
                old = states[key]
                if old == row:
                    continue
                row = join(old, row)
                if old == row:
                    continue
            states[key] = row
            x = word(code, p)
            r = list(row)
            if p in calls or p == frame.fg.TAIL and root == frame.fg.ROW:
                target = calls.get(p, frame.fg.PARSE)
                for i in range(2, 32, 2):
                    passed[target, i].add((root, pair(row, i)))
                if p == frame.fg.TAIL:
                    continue
                r = [None, 0]+r[2:18]+[None]*14
                if target not in frame.LOOSE_Y:
                    r[28:30] = row[28:30]
                if target == 0x3c45a:
                    r[8:10] = [None]*2
                if target in (0x3c51c, 0x3c552):
                    r[16] = None
            elif p in tables:
                r[0] = r[24] = r[30] = r[31] = None
            else:
                d = overwrites(x)
                reg = x >> 4 & 31
                if x & 0xd000 == 0x8000 or x & 0xfc00 == 0x9000:
                    mode = ('Y' if x & 8 else 'Z') if x & 0xd000 == 0x8000 else post.MODES.get(x & 15)
                    if mode:
                        i = {'X': 26, 'Y': 28, 'Z': 30}[mode.strip('+-')]
                        q = displacement(x) if x & 0xd000 == 0x8000 else -int(mode[0] == '-')
                        if i != 28:
                            uses[p].add((root, pair(row, i), q))
                        if len(mode) == 2:
                            put(r, i, pair(row, i), -1 if q else 1)
                    elif x & 15 in (5, 7):
                        put(r, 30, pair(row, 30), 1)
                if d is not None:
                    if x >> 8 == 1:
                        a = 2*(x & 15)
                        r[d:d+2] = row[a:a+2]
                    elif x & 0xfe0f == 0x9000:
                        a = word(code, p+2)
                        r[reg] = {0x16ed: 10, 0x16ee: 23}.get(a)
                        if p not in early and a in (0x89a, 0x89b):
                            r[reg] = (0xa1, 2)[a-0x89a]
                    elif x >> 12 == 14:
                        r[reg | 16] = frame.immediate(x)
                    elif x & 0xfc00 == 0x2c00:
                        r[reg] = row[src(x)] if type(row[src(x)]) is int else None
                    elif x & 0xfc00 == 0x2400 and reg == src(x):
                        r[reg] = 0
                    elif x & 0xfe00 == 0x9600:
                        n = (x & 15) | (x >> 2 & 48)
                        put(r, d, pair(row, d), -n if x & 256 else n)
                    elif x & 0xfc00 == 0x9c00 or x >> 8 in (2, 3):
                        r[0] = r[1] = None
                    elif x & 0xf010 == 0x5000 and rev[p+2] == {p} and p+2 not in roots:
                        hi = word(code, p+2)
                        if hi & 0xf0f0 == 0x4000 | (d-15) << 4 or (
                                row[1] == 0 and hi == 0x0801 | (d+1) << 4):
                            k = frame.immediate(x)+(256*frame.immediate(hi) if hi >> 12 == 4 else 0)
                            put(r, d, pair(row, d), -k)
                            p += 2
                        else:
                            r[d] = None
                    else:
                        r[d+(reg & 1)] = None
            if p in labels:
                put(r, *labels[p])
            if p in (0x2269c, 0x2b950):
                assert row[1] == 0
            row = tuple(r)
            if p in loops:
                turn = (turn+1) % loops[p]
                todo.append((min(edges[p]) if turn else p+2, row, turn))
            else:
                todo.extend((n, row, turn) for n in edges[p])
    return uses, passed


def analyze(code, graph, objects, extra=None):
    uses, passed = collect(code, graph, extra)

    def visit(root, value, q, trail, proof):
        if value is None:
            return False
        origin, delta = value
        shift = irq.signed(q+delta, 16)
        if isinstance(origin, frozenset):
            return all(visit(root, v, shift, trail, proof) for v in origin)
        if origin == 'pressure':
            if not 0 <= shift < 34:
                return False
            proof.add((-0x23d42, 1+shift))
            return True
        if isinstance(origin, str):
            bases, size = SLOTS[origin]
            if not 0 <= shift < size:
                return False
            for b in bases:
                if b not in objects or objects.get(b+shift) != objects[b]:
                    return False
                proof.add((objects[b][0], b+shift))
            return True
        if origin >= 0:
            end = origin+shift
            if end not in objects:
                return False
            a, n, _ = objects[end]
            if not a <= origin <= a+n:
                return False
            proof.add((a, end))
            return True
        key = root, 2*(-origin-1)
        return bool(root != frame.fg.MAIN and key not in trail and passed[key] and
                    all(visit(k, v, shift, trail | {key}, proof) for k, v in passed[key]))

    known = {}
    for p, entries in uses.items():
        proof = set()
        if all(visit(r, v, q, set(), proof) for r, v, q in entries):
            assert proof and any(a > 0 for a, _ in proof)
            known[p] = proof
    return known, uses.keys()-known.keys()


EXPECTED = {'X': (44, 117), 'X+': (79, 98), '-X': (5, 0),
            'Z': (251, 389), 'Z+': (0, 13), '-Z': (0, 0)}


def verify(code, graph, objects):
    """After local.check(code) and allocation() for the pinned archive."""
    interrupts = set().union(*(irq.audit(code, v)[1] for v in irq.VECTORS))
    prior.prior.parser(code, graph, interrupts)
    prior.absolute(code, graph, interrupts)
    assert not any(word(code, p) & 0xfe0f == 0x9200 and 0x4a4 <= word(code, p+2) < 0x4a8
                   for p in set(graph[1]) | interrupts)
    frames = local.verify(code, graph)
    groups = post.inventory(code, graph[1])
    rows, left = analyze(code, graph, objects)
    assert not rows.keys() & frames
    assert rows.keys() | left == set().union(*(r for m in EXPECTED for r in groups[m]))
    assert {m: tuple(len(r & rows.keys()) for r in groups[m]) for m in EXPECTED} == EXPECTED
    mixed = {p for p, proof in rows.items() if any(a < 0 for a, _ in proof)}
    assert len(mixed) == 75 and sum(bool(word(code, k) & 512) for k in mixed) == 45
    assert all({a for a, b in rows[k]} == {-0x23d42, 0x950} for k in mixed)
    assert all({b-1 for a, b in rows[k] if a < 0} ==
               {b-0x950 for a, b in rows[k] if a > 0} for k in mixed)
    assert len({a for proof in rows.values() for a, b in proof if a > 0}) == 31
    # Bind every candidate byte to the instruction and its owning object.
    data = repr(sorted((p, sorted(proof)) for p, proof in rows.items())).encode()
    assert sha256(data).hexdigest() == '6df9ae6faee838c0741aa33130c1f55f720ce6136ad4a8045ae0b9e3f0f51e84'
    return set(rows)


def controls(code, graph, objects, sites):
    changes = ((0xdb5c, 0xeeef, 0xdb62),   # adjacent object
               (0x367c4, 0xe580, 0x20f0c), # only the direct caller
               (0x31e1e, 0x9692, 0x31e20), # only the local 34-byte window
               (0x226aa, 0x8211, 0x226aa), # byte 65 inside queue, outside slot
               (0xfac8, 0xa755, 0xfac8))   # byte 45 inside queue, outside slot
    data = bytearray(code)
    for p, x, site in changes:
        assert site in sites and word(code, p) != x
        data[p:p+2] = x.to_bytes(2, 'little')
    missing = dict(objects)
    del missing[0x4a6]
    _, left = analyze(data, graph, missing)
    assert all(site in left for _, _, site in changes), [hex(k) for _, _, k in changes if k not in left]
    assert 0x1274e in sites and 0x1274e in left
    for p, x in ((0x2b94c, 0xe1e1), (0xfab8, 0xe27e)):
        data = bytearray(code)
        data[p:p+2] = x.to_bytes(2, 'little')
        try:
            seeds(data, graph)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    return len(changes)+3


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        prior.objects(path)
        objects = allocation(path)
        graph, _ = local.check(code)
        sites = verify(code, graph, objects)
        results.append(sites)
        print('XZ_STATIC', path.name, len(sites), 'controls',
              controls(code, graph, objects, sites), flush=True)
    assert results[0] == results[1]
    print('XZ_STATIC_BOTH', EXPECTED, 'mixed=75 releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
