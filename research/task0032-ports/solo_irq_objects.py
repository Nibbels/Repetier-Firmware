"""X44 #2997 and #1433, data objects reached by indirect IRQ stores."""
from collections import defaultdict, deque
from pathlib import Path
from struct import unpack_from
import sys
from typing import NamedTuple
from zipfile import ZipFile

import solo_irq_preserve as irq

BOARD, word = irq.BOARD, irq.word
QUEUE = 0xc63
SLOTS = tuple(QUEUE+65*k for k in range(40))


class Values(NamedTuple):
    origin: tuple
    values: tuple


def calc(fn, *args):
    if None in args:
        return None
    origins = {a.origin for a in args if isinstance(a, Values)}
    if not origins:
        return fn(*args)
    if len(origins) > 1:
        return None
    origin, = origins
    length, = {len(a.values) for a in args if isinstance(a, Values)}
    return Values(origin, tuple(fn(*(a.values[i] if isinstance(a, Values) else a for a in args))
                                for i in range(length)))


def lo(v):
    return calc(lambda n: n & 255, v)


def hi(v):
    return calc(lambda n: n >> 8 & 255, v)


def pair(s, r):
    return calc(lambda a, b: a+256*b, s[r], s[r+1])


def transfer(code, pc, row, calls):
    x = word(code, pc)
    s = list(row)
    d, src = (x >> 4) & 31, (x & 15) | ((x >> 5) & 16)
    group, op, imm = x & 0xfc00, x & 0xfe0f, (x & 15) | ((x >> 4) & 240)
    carry = None
    if x == 0xd000:
        s.extend([None]*3)
    elif op == 0x920f:
        s.append(None if pc in (0x2aaf2, 0xded0, 0xded2) else s[d])
    elif op == 0x900f:
        s[d] = s.pop()
    elif x >> 12 == 11:
        if not x & 0x0800:
            s[d] = None
    elif op == 0x9000:
        addr = word(code, pc+2)
        sources = {0x168d: range(40), 0x4cc: range(3), 0x626: range(256)}
        if pc in (0x28464, 0x28468):
            assert addr == (0x168b if pc == 0x28464 else 0x168c)
            s[d] = (lo if pc == 0x28464 else hi)(Values((0x28464, calls), SLOTS))
        else:
            s[d] = Values((pc, calls), tuple(sources[addr])) if addr in sources else None
    elif x & 0xd000 == 0x8000:
        if not x & 0x0200:
            s[d] = None
    elif x & 0xfc00 == 0x9000 and x & 15 in (1, 2, 4, 5, 8, 9, 10, 12, 13, 14):
        if not x & 0x0200:
            s[d] = None
        if x & 15 not in (4, 12):
            r = 26 if x & 15 in (13, 14) else 28 if x & 15 in (9, 10) else 30
            s[r] = s[r+1] = None
    elif group == 0x2c00:
        s[d] = s[src]
    elif x >> 8 == 1:
        a, b = 2*(d & 15), 2*(src & 15)
        s[a:a+2] = s[b:b+2]
    elif group == 0x9c00:
        v = calc(lambda a, b: a*b, s[d], s[src])
        s[0], s[1] = lo(v), hi(v)
    elif x & 0xfe00 == 0x9600:
        a = 24+2*((x >> 4) & 3)
        delta = (x & 15) | ((x >> 2) & 48)
        v = calc(lambda p: p+(-delta if x & 256 else delta), pair(s, a))
        s[a], s[a+1] = lo(v), hi(v)
    elif x >> 12 in (4, 5, 6, 7, 14):
        a = 16+(d & 15)
        if x >> 12 == 14:
            s[a] = imm
        elif x >> 12 in (4, 5):
            v = calc(lambda b, c: b-imm-c, s[a], s[32] if x >> 12 == 4 else 0)
            s[a], carry = lo(v), calc(lambda b: int(b < 0), v)
        else:
            s[a] = None
    elif group in (0x0c00, 0x1c00):
        v = calc(lambda a, b, c: a+b+c, s[d], s[src], s[32] if group == 0x1c00 else 0)
        s[d], carry = lo(v), calc(lambda b: int(b >= 256), v)
    elif group in (0x0800, 0x1800, 0x2000, 0x2400, 0x2800) or op in (
            0x9400, 0x9401, 0x9402, 0x9403, 0x9405, 0x9406, 0x9407, 0x940a) or x & 0xfe08 == 0xf800:
        s[d] = 0 if group == 0x2400 and d == src else None
    s[32] = carry
    return tuple(s)


def target(x, s):
    if x & 0xd208 in (0x8200, 0x8208):
        offset = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
        r = 28 if x & 8 else 30
    else:
        assert x & 0xfe0f in (0x920c, 0x920e)
        r, offset = 26, -1 if x & 2 else 0
    return calc(lambda v: (v+offset) & 65535, pair(s, r))


def walk(code, v):
    edges = {}
    _, sites, _, _, indirect = irq.audit(code, v, edges=edges)
    root = (irq.VECTORS[v], ())
    rows = {root: (None,)*33}
    todo = deque([root])
    while todo:
        key = todo.popleft()
        out = transfer(code, key[0], rows[key], key[1])
        for child in edges[key]:
            q = out
            if key[0] == 0x2c97c:
                # The fixed call sites pass 0 for direct, 1 for queue.
                # Select only the CPSE outcome proven for the caller.
                queued = key[1][-1][0] in (0x2d0ae, 0x2d194, 0x2d23a)
                assert word(code, 0x2c97c) == 0x1161 and out[22] == int(queued)
                assert {k[0] for k in edges[key]} == {0x2c97e, 0x2c980}
                if (child[0] == 0x2c97e) != queued:
                    continue
            # Value refinements below must all pass the separate guard
            # checks after convergence. Unrelated paths remain in scope.
            if child[0] == 0x30de8:
                q = out[:24]+(Values(child, tuple(range(40))),)+out[25:]
            if (key[0], child[0]) == (0x2d102, 0x2d112):
                values = Values(key, SLOTS)
                q = out[:14]+(lo(values), hi(values))+out[16:]
            if (key[0], child[0]) == (0x313d8, 0x313da):
                values = Values(key, SLOTS)
                q = out[:28]+(lo(values), hi(values))+out[30:]
            old = rows.get(child)
            if old is not None:
                if old == q:
                    continue
                q = tuple(a if a == b else None for a, b in zip(old, q, strict=True))
                if q == old:
                    continue
            rows[child] = q
            todo.append(child)
    if v == 17:
        assert rows.keys() < edges.keys()
    else:
        assert rows.keys() == edges.keys()
    check_sources(code, v, edges, rows)
    result = defaultdict(set)
    for (pc, calls), row in rows.items():
        if pc in indirect - irq.FRAME_STORES:
            addr = target(word(code, pc), row)
            assert addr is not None, (hex(pc), calls)
            result[pc].update(addr.values if isinstance(addr, Values) else (addr,))
    assert result.keys() == indirect - irq.FRAME_STORES
    return result


def check_sources(code, v, edges, rows):
    pred = defaultdict(set)
    by_pc = defaultdict(list)
    for u, children in edges.items():
        by_pc[u[0]].append(u)
        for t in children:
            pred[t[0]].add(u[0])

    def chain(start, raw):
        pattern = bytes.fromhex(raw)
        assert code[start:start+len(pattern)] == pattern
        p = start
        while p < start+len(pattern):
            q = p+irq.width(word(code, p))
            assert p in by_pc
            if q != start+len(pattern):
                assert pred[q] == {p}, (hex(q), pred[q])
            p = q
        assert p == start+len(pattern)

    # A list of alternative values carries a common origin only for
    # bytes of one read. No such origin repeats on a single path.
    sources = {pc for pc in by_pc if word(code, pc) & 0xfe0f == 0x9000 and
               word(code, pc+2) in (0x168d, 0x4cc, 0x626)}
    if v == 17:
        sources |= {0x313d8, 0x2d102, 0x28464, 0x30de8}
    for origin in (key for pc in sources for key in by_pc[pc]):
        seen, todo = set(), [origin]
        while todo:
            u = todo.pop()
            if u not in seen:
                seen.add(u)
                assert origin not in edges[u], (origin, u)
                todo.extend(edges[u])
    writes = {(pc, word(code, pc+2)) for pc in by_pc if word(code, pc) & 0xfe0f == 0x9200
              and word(code, pc+2) in (0x4cc, 0x168b, 0x168c, 0x168d)}
    if v == 22:
        assert writes == {(0xe10e, 0x4cc)}
        # Valid ADC position 0..2 advances or wraps back to zero.
        chain(0xe106, "123008f017c1")
        chain(0xe33a, "10e0e8ce")
        assert pred[0xe10c] == {0xe108} and pred[0xe33a] == {0xe10a}
        assert pred[0xe10e] == {0xe10c, 0xe33c}
        assert code[0xe10c:0xe112].hex() == "1f5f1093cc04"
        assert all(rows[k][17] == Values((0xe042, k[1]), (0, 1, 2)) for k in by_pc[0xe106])
    if v != 17:
        assert v == 22 or not writes
        return
    assert writes == {(0x28460, 0x168d)} | {
        (p + 4*i, 0x168c-i) for p in (0x28472, 0x2d1a4, 0x31404, 0x31426) for i in range(2)}
    for pc in (0x28472, 0x2d1a4, 0x31404, 0x31426):
        assert pred[pc+4] == {pc}
        assert all({t[0] for t in edges[u]} == {pc+4} for u in by_pc[pc])
    for pc, source in ((0x2d1a4, 0x2d194), (0x31404, 0x313f4)):
        for i in range(2):
            k, = by_pc[pc+4*i]
            r = (word(code, k[0]) >> 4) & 31
            assert rows[k][r] == (lo if i else hi)(Values((source, k[1]), SLOTS))
    for pc in (0x28472, 0x28476, 0x31426, 0x3142a):
        assert word(code, pc) == 0x9210
    # Valid active pointer or null. The edge to 0x313da is non-null.
    chain(0x313ce, "c0918b16d0918c16209709f05ac0")
    # The null/non-null state at the active-slot write is checked below.
    chain(0x28464, "e0918b16f0918c16e05cff4f")
    chain(0x28456, "80918d168732a0f4")
    chain(0x28486, "80e0ebcf")
    assert pred[0x2845e] == pred[0x28486] == {0x2845c}
    assert pred[0x28460] == {0x2845e, 0x28488}
    assert code[0x2845e:0x28464].hex() == "8f5f80938d16"

    # readyQueuedSuccessor: CPI 39, BRCC to zero, else increment.
    # All forty results reach MUL 65. Every non-null return retains
    # the computed slot in r25:r24. Check its individual bytes below.
    chain(0x30dca, "80918b1690918c160097e1f1")
    chain(0x30dde, "80918d168732a8f5")
    chain(0x30e50, "80e0cacf")
    assert pred[0x30de6] == pred[0x30e50] == {0x30de4}
    assert pred[0x30de8] == {0x30de6, 0x30e52} and word(code, 0x30de6) == 0x5f8f
    chain(0x30de8, "21e4829fc00111248d59934f009759f1")
    assert word(code, 0x30e48) == 0xf410
    chain(0x30e4a, "90e080e0")
    assert pred[0x30e4e] == {0x30dd4, 0x30df6, 0x30e48, 0x30e4c}
    assert all(pair(rows[k], 24) == Values((0x30de8, k[1]), SLOTS) for k in by_pc[0x30e48])
    # CALL, MOVW r14,r24, OR low and high, BRNE to 0x2d112.
    assert code[0x2d0fa:0x2d0fe].hex() == "0f94e586"
    chain(0x2d0fe, "7c01892b39f4")
    assert pred[0x2d0fe] == {0x30e4e} and pred[0x2d112] == {0x2d102}
    check_owner(edges, rows)


def check_owner(edges, rows):
    root = (irq.VECTORS[17], ())
    todo = [(root, active) for active in (False, True)]
    seen = set()
    while todo:
        key, active = todo.pop()
        if (key, active) in seen:
            continue
        seen.add((key, active))
        if key[0] == 0x28464:
            assert active, key
        if key[0] in (0x2d1a8, 0x31408):
            active = True
        if key[0] in (0x28476, 0x3142a):
            active = False
        for child in edges[key]:
            if child not in rows:
                continue
            if key[0] == 0x313d8 and active != (child[0] == 0x313da):
                continue
            todo.append((child, active))
    assert any(k[0] == 0x28464 for k, active in seen)


def allocation(path):
    # Read each ELF's own object addresses. Ignore the numeric LTO suffix.
    expected = {
        "_ZN9UsbSerial3rx_E": (0x526, 258),
        "_ZN7Printer10idleStatusE": (0x70f, 5),
        "_ZN7Printer15extrusionOutputE": (0xa35, 17),
        "_ZN9PrintLine6directE": (0x816, 65),
        "_ZN9PrintLine5queueE": (QUEUE, 40*65+5)}
    for name, addr, length in (
            ("temperatureAdcPosition", 0x4cc, 1), ("requestedDuty", 0x7ec, 4),
            ("temperatureAdcPublishedAt", 0x871, 12), ("temperatureAdcReady", 0x87d, 3),
            ("temperatureAdcValues", 0x880, 6), ("heaterSampleStamp", 0x886, 6),
            ("heaterSampleState", 0x88c, 3)):
        expected[f"_ZN12_GLOBAL__N_1{len(name)}{name}E"] = (addr, length)
    with ZipFile(path) as z:
        elf = z.read(BOARD+"/build/Repetier.ino.elf")
    off, = unpack_from("<I", elf, 32)
    size, count = unpack_from("<HH", elf, 46)
    assert size == 40
    table = [unpack_from("<10I", elf, off+i*size) for i in range(count)]
    syms, = [h for h in table if h[1] == 2]
    strings = table[syms[6]][4]
    found = {}
    assert syms[9] == 16
    for p in range(syms[4], syms[4]+syms[5], 16):
        ix, address, length, info, _, sec = unpack_from("<IIIBBH", elf, p)
        if info & 15 != 1:
            continue
        name = elf[strings+ix:elf.index(b"\0", strings+ix)].decode().split(".lto_priv.")[0]
        if name in expected:
            assert name not in found
            section = table[sec]
            assert section[2] & 3 == 3 and section[3] <= address < address+length <= section[3]+section[5]
            found[name] = address-0x800000, length
    assert found == expected


def expected():
    # Key each bound by the exact store, not just its containing object.
    fixed = {0xda46: 0xa36, 0xda48: 0xa35, 0xdb60: 0x7ec, 0xdb62: 0x7ed,
             0x1ec90: 0xa45, 0x1ec96: 0xa36, 0x1ec98: 0xa35, 0x1ec9a: 0xa38,
             0x1ec9c: 0xa37, 0x1ec9e: 0xa43, 0x375f2: 0x31}
    fixed.update({pc: 0x70f+i for i, pc in enumerate((0x16b32, 0x16b34, 0x16b36, 0x16b38, 0x16b3c))})
    result = {pc: {a} for pc, a in fixed.items()}
    result[0x29fca] = set(range(0x526, 0x626))
    for base, stride, count, pcs in (
            (0x88c, 1, 2, (0xdc56,)), (0x88c, 1, 2, (0xdc5c,)), (0x7ec, 1, 2, (0xdc7c,)),
            (0x88c, 1, 3, (0xe066,)), (0x88c, 1, 3, (0xe078,)), (0x88c, 1, 3, (0xe332,)),
            (0x880, 2, 3, (0xe0d4, 0xe0d2)), (0x886, 2, 3, (0xe320, 0xe31e)),
            (0x871, 4, 3, (0xe0e8, 0xe0ea, 0xe0ec, 0xe0ee)), (0x87d, 1, 3, (0xe0f8,))):
        for i, pc in enumerate(pcs):
            result[pc] = {base+i+j*stride for j in range(count)}
    assert len(result) == 32
    lines = {0x28470: 64, 0x2c88c: 0, 0x2c97a: 3, 0x2ca22: 64, 0x2d002: 1,
             0x2d644: 3, 0x2d782: 3, 0x2d948: 3}
    for base in (0x2c988, 0x2ca16, 0x2d01e, 0x2d958):
        lines.update({base+2*i: 60+i for i in range(4)})
    assert len(lines) == 24
    for pc, offset in lines.items():
        bases = SLOTS+(0x816,) if pc == 0x2c97a else (0x816,) if 0x2c97a < pc <= 0x2ca22 else SLOTS
        result[pc] = {a+offset for a in bases}
    assert max(a for addresses in result.values() for a in addresses) == 0x168a
    return result


def verify(path, pins):
    code = irq.image(path, pins)
    allocation(path)
    result = defaultdict(set)
    for v in irq.VECTORS:
        for pc, destinations in walk(code, v).items():
            result[pc].update(destinations)
    assert result == expected()
    return code, result


def run(arduino, native):
    code, a = verify(arduino, irq.PINS[0])
    _, n = verify(native, irq.PINS[1])
    assert n == a
    # Change one low-byte constant after archive validation. SRAM
    # is still reached, but the object or field no longer matches.
    for v, pc, store in ((21, 0xda40, 0xda48), (25, 0x29fc6, 0x29fca),
                         (22, 0xe0cc, 0xe0d4), (17, 0x2ca1e, 0x2ca22)):
        copy = bytearray(code)
        copy[pc] ^= 1
        assert walk(copy, v)[store] != a[store]
    print("IRQ_OBJECTS", len(a), "slots", len(SLOTS), "RX", len(a[0x29fca]),
          "last", hex(max(a[0x28470])), "controls", 4, "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
