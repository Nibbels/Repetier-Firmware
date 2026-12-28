"""Linked X44 #2997 and #1433, LCD row index and indirect writes."""
from collections import defaultdict, deque
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzstatic as st
import solo_qual_report as report
from solo_qual_posttext import block, decimal
from solo_qual_startup import startup
from solo_qual_offset import straight, transitive
from solo_qual_offset import frame, irq, reach, word

COL, ROW = 0xbcf, 0xbf9
TERMINATORS = {0x2f0ac, 0x35de6}


def scope(code, graph):
    _, edges, _, calls = graph
    roots = {frame.fg.MAIN, *calls.values()}
    irq_set = set().union(*(irq.audit(code, v)[1] for v in irq.VECTORS))
    stores = {k for k in set(edges) | irq_set if word(code, k) & 0xfe0f == 0x9200
              and word(code, k+2) == COL}
    assert len(stores) == 32 and not irq_set & stores
    groups = st.post.inventory(code, edges)
    indirect = set().union(*(groups[m][0] for m in st.EXPECTED))
    active, targets = set(), set()
    for root in roots:
        body = reach(root, edges)
        if body & stores:
            active.add(root)
            targets.update({0x35de6} if root == frame.fg.MAIN else body & indirect)
    assert active == {frame.fg.MAIN, frame.fg.PARSE, frame.fg.ROW, 0x2e0d0, 0x2e1ce, 0x2e1e0, 0x2ef30}
    assert len(targets) == 30
    # A call may change col if it reaches any direct writer. Include
    # the row's final jump into the parser in that closure.
    back = defaultdict(set)
    for k, succ in edges.items():
        for p in succ:
            back[p].add(k)
    for k, target in calls.items():
        back[target].add(k)
    work, modified = list(stores), set(stores)
    while work:
        for p in back[work.pop()]:
            if p not in modified:
                work.append(p)
                modified.add(p)
    return stores, targets, active, roots & modified


def ptr(r, i):
    if r[i] is not None and r[i+1] is not None:
        return r[i]+256*r[i+1]


def add(r, i, delta):
    v = ptr(r, i)
    if v is None:
        r[i] = r[i+1] = None
    else:
        r[i], r[i+1] = (v+delta) & 255, ((v+delta) >> 8) & 255


def analyze(code, graph):
    tables, edges, rev, calls = graph
    stores, targets, active, modified = scope(code, graph)
    assignments, offsets = defaultdict(set), defaultdict(set)
    # A local cursor may run ahead of the published column. Separate
    # these states at joins so the matching pointer survives the loop.
    loops = ((0x2e160, 0x2e1cc, 25), (0x2e2e4, 0x2e332, 28), (0x2ef34, 0x2ef58, 18),
             (0x2f45c, 0x2f4c6, 30), (0x306e0, 0x306f2, 24))
    split = {k: reg for a, b, reg in loops for k in range(a, b+1, 2)}
    split.update({k: word(code, k) >> 4 & 31 for k in stores})
    # Unknown registers are None. Every entry allows all 21 columns.
    entry = (None, 0)+(None,)*30
    todo = deque((root, n, entry) for root in sorted(active) for n in range(21))
    states = {}
    while todo:
        p, col, regs = todo.popleft()
        key = p, col, regs[split[p]] if p in split else None
        if key in states:
            old = states[key]
            if old == regs:
                continue
            regs = tuple(a if a == b else None for a, b in zip(old, regs))
            if regs == old:
                continue
        states[key] = regs
        assert len(states) < 300000
        x = word(code, p)
        reg, pair = x >> 4 & 31, st.overwrites(x)
        r, succ = list(regs), edges[p]
        if p in stores:
            col = regs[reg]
            assert col is not None and col <= 20, ('col', hex(p), col)
            assignments[p].add(col)
        elif p in calls:
            target = calls[p]
            r = [None, 0]+r[2:18]+[None]*14
            if target not in frame.LOOSE_Y:
                r[28:30] = regs[28:30]
            if target == 0x3c45a:
                r[8:10] = [None]*2
            if target in (0x3c51c, 0x3c552):
                r[16] = None
            if target in modified:
                col = None  # arbitrary return value in 0..20
        elif p in tables:
            r[0] = r[24] = r[30] = r[31] = None
        elif p in targets:
            fixed = x & 0xd000 == 0x8000
            assert x & 0xd208 == 0x8200 if fixed else x & 0xfe0f in (0x9201, 0x920c, 0x920d)
            i = 30 if fixed or x & 15 == 1 else 26
            base = ptr(regs, i)
            q = st.displacement(x) if fixed else 0
            assert base is not None and 0 <= base+q-ROW <= (20 if p in TERMINATORS else 19), (
                'row', hex(p), base, q, col)
            offsets[p].add(base+q-ROW)
            if p in TERMINATORS:
                assert regs[reg] == 0, ('zero', hex(p))
            if not fixed and x & 1:
                add(r, i, 1)
        elif x & 0xf800 == 0xf000 and x & 7 in (0, 1) and rev[p] == {p-2}:
            cmp = word(code, p-2)
            v = regs[16+(cmp >> 4 & 15)]
            if cmp >> 12 == 3 and v is not None and len(succ) == 2:
                flag = v == frame.immediate(cmp) if x & 1 else v < frame.immediate(cmp)
                succ = succ-{p+2} if flag != bool(x & 1024) else {p+2}
        else:
            if x & 0xfc00 == 0x9000:
                mode = st.post.MODES.get(x & 15)
                if mode and len(mode) == 2:
                    i = {'X': 26, 'Y': 28, 'Z': 30}[mode.strip('+-')]
                    add(r, i, -1 if mode.startswith('-') else 1)
                elif x & 15 in (5, 7):
                    add(r, 30, 1)
            if pair is not None:
                src = st.src(x)
                if x >> 8 == 1:
                    a = 2*(x & 15)
                    r[pair:pair+2] = regs[a:a+2]
                elif x >> 12 == 14:
                    r[reg | 16] = frame.immediate(x)
                elif x & 0xfe0f == 0x9000:
                    r[reg] = col if word(code, p+2) == COL else None
                elif x & 0xfc00 == 0x2c00:
                    r[reg] = regs[src]
                elif x & 0xfc00 == 0x2400 and reg == src:
                    r[reg] = 0
                elif x & 0xfc00 == 0x0c00 and regs[reg] is not None and regs[src] is not None:
                    r[reg] = (regs[reg]+regs[src]) & 255
                elif x & 0xfe00 == 0x9600:
                    n = (x & 15) | (x >> 2 & 48)
                    add(r, pair, -n if x & 256 else n)
                elif x & 0xfc00 == 0x9c00 or x >> 8 in (2, 3):
                    r[0] = r[1] = None
                elif x >> 12 == 5:
                    k = frame.immediate(x)
                    hi = word(code, p+2)
                    if not reg & 1 and rev[p+2] == {p} and hi & 0xf0f0 == 0x4000 | (pair-15) << 4:
                        add(r, pair, -k-256*frame.immediate(hi))
                        succ = edges[p+2]
                    else:
                        a = regs[reg | 16]
                        r[reg | 16] = None if a is None else (a-k) & 255
                else:
                    r[pair+(reg & 1)] = None
        outgoing = tuple(r)
        for k in succ:
            if col is None:
                todo.extend((k, n, outgoing) for n in range(21))
            else:
                todo.append((k, col, outgoing))
    assert assignments.keys() == stores and offsets.keys() == targets
    return assignments, offsets



def zero(code, graph, pc):
    # Every incoming path must come from a return with zero r1.
    _, _, rev, calls = graph
    seen, work = set(), [pc]
    while work:
        k = work.pop()
        if k in seen or k in calls:
            continue
        seen.add(k)
        assert k not in calls.values() and rev[k] and not frame.written(word(code, k)) & 1
        work.extend(rev[k])


def emergency(code, graph, frames):
    _, edges, rev, calls = graph
    # The three local bytes at Y+1 are (pointer, length). Link the
    # generic appenders, including their tail jumps, to this one caller.
    owner = 0x2e334
    body = reach(owner, edges)
    assert {k for k in body if word(code, k) & 0xd208 == 0x8208} == {
        0x2e364, 0x2e366, 0x2e368, 0x2e432, 0x2e434, 0x2e436}
    helpers = {0x2a2a2, 0x280b2, 0x2a370, 0x2a3a0, 0x2a2cc}
    all_pc = set().union(body, *(reach(h, edges) for h in helpers))
    assert all(rev[h] and rev[h] <= all_pc for h in helpers)
    for k in (0x2e360, 0x2e42e):
        straight(code, rev, k, '89ef9be09a8389831b821092f90b')
        zero(code, graph, k+8)
    todo, seen = [owner], set()
    while todo:
        k = todo.pop()
        if k in seen or k in (0x2e36a, 0x2e438):
            continue
        seen.add(k)
        assert calls.get(k) not in helpers
        todo.extend(edges[k])
    for pc in (0x2a3e0, 0x2a35a):
        zero(code, graph, pc)
    for pos, pcs in ((1, (0x2a2aa, 0x2a2be)), (2, (0x2a2ac, 0x2a2c0)),
                     (3, (0x2a2a4, 0x2a2b2, 0x2a2bc, 0x280ba, 0x2a37e))):
        assert all(frames[k] == {(owner, 15, 15-pos)} for k in pcs)
    assert report.trace(code, graph, {0x280c2, 0x280c4, 0x280da, 0x280dc, 0x280e4}) == {
        (0x2e350, 3, pos) for pos in (1, 2, 3)}
    block(code, graph, 0x2a2a2, 0x2a2cc, '944c20d13880da3f7bd179dc37d3a1dbcb34ad78f51c34bb7620fc3c8e5fc98e')
    block(code, graph, 0x280b2, 0x280f6, 'e59662243df7879efe10e9c55ad806a04680b28a3f5c155751062b02fb8705f9')
    decimal(code, graph)
    for old in range(20):
        assert ROW <= ROW+old < ROW+old+1 <= ROW+20
        # The digit writer tests the exclusive end before ST X and
        # returns zero on exhaustion. The appender then chooses 20.
        for n in range(1, 11):
            result = ROW+old+n if old+n <= 20 else 0
            new = (result-ROW) & 255 if result else 20
            assert old < new <= 20
    return {0x2a2ba, 0x2a2c8, 0x280ea}


def readers(code, graph):
    _, edges, rev, calls = graph
    irq_set = set().union(*(irq.audit(code, v)[1] for v in irq.VECTORS))
    stores = {k for k in set(edges) | irq_set if word(code, k) & 0xfe0f == 0x9200}
    assert {k for k in stores if ROW <= word(code, k+2) <= ROW+20} == {
        0x2e36a, 0x2e438, 0x30608, 0x306d4, 0x30710, 0x30714, 0x3095e}
    assert {k for k in stores if word(code, k+2) == ROW+20} == {0x30714, 0x3095e}
    for pc in (0x30714, 0x3095e):
        assert word(code, pc) == 0x9210
        zero(code, graph, pc)
    # Byte 20 stays zero under the checked stores. strlen scans at
    # most 21 bytes. Padding stops before 20, STS terminates at 20.
    straight(code, rev, 0x30936, 'e9effbe0')
    straight(code, rev, 0x3093a, '01900020e9f7ea5ffb408e2fff27e750f44f90e2')
    straight(code, rev, 0x3094e, '843130f48f5f9193fbcf')
    assert rev[0x3093a] == {0x30938, 0x3093e} and rev[0x3094e] == {0x3094c, 0x30956}
    assert rev[0x3095e] == {0x30950}
    for n in range(21):
        assert ROW+n+1-0xbfa == n
        assert all(ROW <= ROW+i < ROW+20 for i in range(n, 20))
    # The boot message loads before testing the count. The 21st
    # read is valid even if the corresponding character is nonzero.
    straight(code, rev, 0x35df6, '49efe42e4be0f42e10e0')
    straight(code, rev, 0x35e00, 'f70181917f01882351f0143181f0883009f480e0')
    straight(code, rev, 0x35e14, '61e00f9494521f5ff1cf')
    assert rev[0x35e00] == {0x35e1c, 0x35dfe} and rev[0x35e14] == {0x35e10, 0x35e12}
    assert calls[0x35e16] == 0x2a528
    # Emergency display reads the same index twice around a call.
    straight(code, rev, 0x2e406, '8091e2080ee9e02e08e0f02e882321f0b1eceb2eb8e0fb2e')
    assert rev[0x2e41e] == {0x2e414, 0x2e41c} and rev[0x2e47e] == {0x2e424}
    straight(code, rev, 0x2e41e, '8091bf0881112cc0')
    straight(code, rev, 0x2e47e, 'd70192968c91823078f60f942755c82e882351f2d7019296ec91f0e0'
             'ee0fff1fec55fb4f0190f081e02d86809780a084b184')
    writers = {p for p in stores if word(code, p+2) in (0x8c0, 0x8e3)}
    assert writers == {0x1f086, 0x1f0c4} and not writers & (irq_set | transitive(graph, {0x2e488}))
    assert not any(0x4a4 <= word(code, p+2) < 0x4a8 for p in stores)
    return {0x3093a, 0x30954, 0x35e02, 0x2e4a2, 0x2e4a4, 0x2e4a8, 0x2e4aa, 0x2e4ac, 0x2e4ae}



def verify(code, graph, objects):
    """After local.check(code) and allocation() for the pinned ZIP."""
    startup(code, graph)
    assert 0x4a8 <= COL < ROW and ROW+20 < 0x17d5
    assert objects[COL] == objects[ROW+20] == (0xbce, 149, 'uid')
    assert objects[0x8c0] == objects[0x8e3] and objects[0x4a4][:2] == (0x4a4, 4)
    for base in (0x2be, 0x358):
        assert objects[base] == objects[base+9]
    frames, _ = st.local.analyze(code, graph)
    assignments, offsets = analyze(code, graph)
    snapshot = [sorted((p, sorted(v)) for p, v in group.items()) for group in (assignments, offsets)]
    assert sha256(repr(snapshot).encode()).hexdigest() == '9ceecbc44a900855af9cbd2df87182bf962dd13c0f77ca7d5dc51e3afade2fac'
    sites = offsets.keys() | emergency(code, graph, frames) | readers(code, graph)
    groups = st.post.inventory(code, graph[1])
    counts = [sum(len(groups[m][i] & sites) for m in st.EXPECTED) for i in (0, 1)]
    assert counts == [34, 8] and len(sites) == 42 and not frames.keys() & sites
    return sites


def controls(code, graph):
    frames, _ = st.local.analyze(code, graph)
    changes = ((analyze, 0x2f04e, 0x3195, 'col'), (analyze, 0x2e1c0, 0x5f9e, 'col'),
               (analyze, 0x2f0ac, 0xa623, 'zero'), (analyze, 0x2ef3c, 0x3125, 'row'),
               (emergency, 0x2a2a6, 0x31a5, None), (emergency, 0x280ce, 0x5e6b, None),
               (readers, 0x3094e, 0x3185, None), (readers, 0x35e0a, 0x3115, None),
               (readers, 0x2e484, 0x3083, None))
    for fn, pc, op, reason in changes:
        data = bytearray(code)
        assert word(code, pc) != op
        data[pc:pc+2] = op.to_bytes(2, 'little')
        try:
            if fn == emergency:
                fn(data, graph, frames)
            else:
                fn(data, graph)
        except AssertionError as error:
            assert reason is None or error.args[0][0] == reason
            continue
        raise AssertionError(hex(pc))
    return len(changes)


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        graph, _ = st.local.check(code)
        sites = verify(code, graph, st.allocation(path))
        results.append(sites)
        print('XZ_LCD', path.name, len(sites), 'controls', controls(code, graph), flush=True)
    assert results[0] == results[1]
    print('XZ_LCD_BOTH writes=34 reads=8 columns=0..20 releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
