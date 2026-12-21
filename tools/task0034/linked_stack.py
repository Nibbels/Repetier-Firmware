"""Second, conservative stack walk for the reviewed Task0032 links.

Use only the four foreground exclusion flags and one level of message
expansion. In particular allow scan and panel dispatch during homing.
The local frame decoder and the C++ object/ABI assumptions are shared
with A73. No phase pruning, no assumption about remaining CPU time.
"""
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import re
import struct

# Flash, static, original foreground, independent foreground, IRQ, state count.
LIMITS = {
    'RF1000': (246110, 5590, 1672, 1722, 143, 8681),
    'RF2000': (253120, 5722, 1686, 1741, 144, 8826),
    'RF2000v2': (253080, 5742, 1686, 1741, 144, 8826),
    'RF2000-X44': (247912, 5590, 1684, 1734, 144, 8762),
}

# Pin the symbol table and complete annotated listing for the stack walk.
# Only the temporary directory in the objdump header varies across runs.
INPUTS = {
    'RF1000': 'beb1856d8fb2969a71647f7f99e663b5f086c544ee014625315c1c87cae12f35',
    'RF2000': 'f044b892838e6a8e53f12877adc07ffabf2423938fff1387fe610bb573659f37',
    'RF2000v2': '9a5a7cb4d0d94225b8adb7bcaff7091342a61213ea71b754af7af8953dc0a0a4',
    'RF2000-X44': 'eb1bd1817c1287854933f9c4f447a0f4790f2db0ea37890a44b5888e75bb2fc8',
}

GUARDS = {
    # Caller, object, byte offset, number of linked calls.
    'dispatchScanWork(': ('handleScanWorkTasks(', 'Calibration::scanSession', 3, 1),
    'servicePrintFeatures(': ('loopFeatures(', 'loopFeatures()::nEntered', 0, 1),
    'PrintPause::dispatchPendingMotion(': ('loopFeatures(', 'Printer::pause', 2, 1),
    'UIDisplay::executeAction(': ('UIDisplay::slowAction(', 'uid', 0, 3),
}
CONSTRUCTOR = 'UIDisplay::ScopedActionExclusion::ScopedActionExclusion('
DESTRUCTOR = 'UIDisplay::ScopedActionExclusion::~ScopedActionExclusion('


def local_graph(trace):
    # Union of edge successors at each PC preserves all alternatives even
    # where the stack model distinguishes multiple states at that PC.
    edges = defaultdict(set)
    for state, targets in trace['edges'].items():
        edges[state[0]].update(t[0] for t in targets)
    return edges


def branches(edges, start, excluded=None):
    seen = set()
    todo = [start]
    while todo:
        pc = todo.pop()
        if pc in seen:
            continue
        seen.add(pc)
        todo.extend(nxt for nxt in edges[pc] if (pc, nxt) != excluded)
    return seen


def check_guards(board, ins, labels, symbols, trace, row, target):
    syms = {m[3]:(int(m[1], 16)&0x7fffff, int(m[2], 16)) for m in re.finditer(
        r'^([0-9a-f]{8}) ([0-9a-f]{8}) \w (.+)$', symbols, re.M)}

    def function(prefix):
        result, = {v for k, v in syms.items()
                   if (k == prefix if prefix == 'main' else k.startswith(prefix))
                   and '::__' not in k and '::nEntered' not in k}
        return result

    def inst(pc):
        _, op, arg = ins[pc]
        return op, arg.split(';')[0].strip()

    def seq(pc, items):
        for expected in items:
            assert inst(pc) == expected, (board, hex(pc), inst(pc), expected)
            pc += ins[pc][0]
        return pc

    def writes(obj):
        return {pc for pc, (_, op, arg) in ins.items() if op == 'sts' and int(arg.split(',')[0], 0) == obj}

    def inside(pc, prefix):
        start, length = function(prefix)
        return start <= pc < start+length

    fg = row['foreground']
    assert not fg['reviewedLifetimeCallers'] and not fg['phaseHypothesesApplied']
    assert not fg['programWorkerCallers'] and set(fg['guardCallers']) == set(GUARDS)
    checked = 0
    for worker, (caller, owner, offset, n) in GUARDS.items():
        start, _ = function(caller)
        dest, _ = function(worker)
        assert fg['guardCallers'][worker] == [labels[start]]
        obj = syms[owner][0]+offset
        assert offset < syms[owner][1]
        edges = local_graph(trace[start])
        hits = {state[0] for state, callee in trace[start]['calls'].items() if callee == dest}
        assert len(hits) == n
        sites = writes(obj)
        setpc, clear = sorted(pc for pc in sites if inside(pc, caller))
        extra = sites-{setpc, clear}
        addr = f'0x{obj:04X}'
        if owner == 'uid':
            assert len(extra) == 2 and sum(inside(pc, CONSTRUCTOR) for pc in extra) == 1
            assert sum(inside(pc, 'main') and inst(pc)[1].endswith(', r1') for pc in extra) == 1
            # The scoped owner may acquire only a previously clear flag.
            # Its destructor clears only the bits recorded by that owner.
            ctor, size = function(CONSTRUCTOR)
            assert size == 42
            seq(ctor, [('movw', 'r30, r24'), ('ldi', f'r24, 0x{obj&255:02X}'),
                      ('ldi', f'r25, 0x{obj>>8:02X}'), ('std', 'Z+1, r25'), ('st', 'Z, r24'),
                      ('and', 'r22, r22')])
            assert inst(ctor+12)[0] == 'breq' and target(ins[ctor+12][2]) == ctor+38
            seq(ctor+14, [('lds', 'r24, '+addr), ('sbrc', 'r24, 2')])
            assert inst(ctor+20)[0] == 'rjmp' and target(ins[ctor+20][2]) == ctor+38
            seq(ctor+22, [('ldi', 'r24, 0x04'), ('std', 'Z+2, r24'), ('lds', 'r24, '+addr),
                         ('ori', 'r24, 0x04'), ('sts', addr+', r24'), ('ret', ''), ('std', 'Z+2, r1'), ('ret', '')])
            dtor, size = function(DESTRUCTOR)
            assert size == 24
            seq(dtor, [('movw', 'r30, r24'), ('ldd', 'r25, Z+2'), ('and', 'r25, r25')])
            assert inst(dtor+6)[0] == 'breq' and target(ins[dtor+6][2]) == dtor+22
            seq(dtor+8, [('ld', 'r0, Z+'), ('ld', 'r31, Z'), ('mov', 'r30, r0'), ('ld', 'r24, Z'),
                        ('com', 'r25'), ('and', 'r25, r24'), ('st', 'Z, r25'), ('ret', '')])
            test = setpc-10
            seq(test-4, [('lds', 'r24, '+addr), ('sbrc', 'r24, 2')])
            seq(setpc-6, [('lds', 'r24, '+addr), ('ori', 'r24, 0x04'), ('sts', addr+', r24')])
            seq(clear-6, [('lds', 'r24, '+addr), ('andi', 'r24, 0xFB'), ('sts', addr+', r24')])
        else:
            if owner == 'Printer::pause':
                assert len(extra) == 2 and all(inside(pc, 'UIDisplay::executeCommandAction(') for pc in extra)
            else:
                assert not extra
            load, = [pc for pc in edges if inst(pc)[0] == 'lds' and inst(pc)[1].endswith(', '+addr) and start <= pc < setpc]
            test = load+4
            reg = inst(load)[1].split(',')[0]
            assert inst(test) == ('cpse', reg+', r1')
            seq(setpc-2, [('ldi', 'r24, 0x01'), ('sts', addr+', r24')])
            if owner == 'loopFeatures()::nEntered':
                seq(clear-6, [('lds', 'r24, '+addr), ('subi', 'r24, 0x01'), ('sts', addr+', r24')])
            else:
                assert inst(clear) == ('sts', addr+', r1')
        # A nonzero guard executes the jump, zero skips it. Verify every
        # edge in the local CFG, not just lexical order of the calls.
        assert ins[test+2][:2] == (2, 'rjmp') and edges[test] == {test+2, test+4}
        assert not hits & branches(edges, start, (test-4, test))
        assert not hits & branches(edges, start, (test, test+4))
        assert not hits & branches(edges, start, (setpc-2, setpc))
        assert not hits & branches(edges, start, (setpc, setpc+4))
        assert not hits & branches(edges, clear)
        assert not hits & branches(edges, test+2)
        assert hits <= branches(edges, start)
        for pc in hits:
            outstanding = branches(edges, pc, (clear, clear+4))
            assert clear in outstanding and all(edges[q] for q in outstanding)
        checked += len(hits)
    # Resolve the LCD expansion guard: a nested parse is passed false and
    # cannot take the branch that would permit a further recursive call.
    root, _ = function('UIDisplay::parse(')
    edges = local_graph(trace[root])
    site, = {state[0] for state, callee in trace[root]['calls'].items() if callee == root}
    save, = [p for p in edges if inst(p) == ('std', 'Y+29, r22')]
    load, = [p for p in edges if inst(p)[0] == 'ldd' and inst(p)[1].endswith(', Y+29')]
    assert sum(inst(p)[0] == 'std' and inst(p)[1].startswith('Y+29,') for p in edges) == 1
    reg = inst(load)[1].split(',')[0]
    assert inst(load+2) == ('and', reg+', '+reg) and inst(load+4)[0] == 'brne'
    take = target(ins[load+4][2])
    assert inst(site-2) == ('ldi', 'r22, 0x00')
    for edge in [(save, save+2), (load, load+2), (load+4, take), (site-2, site)]:
        assert site not in branches(edges, root, edge)
    return checked


def foreground(frames):
    """Prefix costs through the whole reachable multigraph, retaining tail entries."""
    assert not frames['errors'] and not frames['weakGuardDiagnostics']
    names = {f['address']: f['name'] for f in frames['frames']}
    local = {f['address']: f['localPeakBytes'] for f in frames['frames']}
    parse = 'UIDisplay::parse('
    boundaries = (*GUARDS, parse)
    entries = {}
    for prefix in boundaries:
        root, = [a for a, name in names.items() if name.startswith(prefix)]
        entries[root] = prefix
    assert len(entries) == len(boundaries)
    assert not any(t['physicalTarget'].startswith(boundaries) for t in frames['tailTransfers'])
    out = defaultdict(list)
    calls = Counter()
    for edge in frames['calls']:
        a, b = edge['caller'], edge['callee']
        for site in edge['sites']:
            if b in entries:
                prefix = entries[b]
                if prefix == parse:
                    assert site['physicalCaller'].startswith(
                        (parse, 'UIDisplay::renderNormalRow(', 'UIDisplay::renderField('))
                else:
                    assert site['physicalCaller'].startswith(GUARDS[prefix][0])
                    calls[prefix] += 1
            cost = site['callerBytes']
            assert 0 <= cost <= local[a]
            if cost == 0:
                assert names[a].startswith('UIDisplay::renderNormalRow(') and names[b].startswith(parse)
            out[a].append((b, cost))
    assert calls == {prefix: data[-1] for prefix, data in GUARDS.items()}
    initial = (frames['main'], 0, 0)
    todo, seen = [initial], set()
    edges, degree = defaultdict(list), Counter()
    masks = {prefix: 1 << i for i, prefix in enumerate(GUARDS)}
    while todo:
        node = todo.pop()
        if node in seen:
            continue
        seen.add(node)
        a, flags, depth = node
        for b, cost in out[a]:
            label = entries.get(b)
            bit = masks.get(label, 0)
            if depth and label == parse:
                # The recursive call is the only one proved to pass false.
                assert names[a].startswith(parse)
            if flags & bit or (depth == 2 and label == parse):
                continue
            child = b, flags | bit, depth + (label == parse)
            edges[node].append((child, cost))
            degree[child] += 1
            todo.append(child)
    assert {node[0] for node in seen} == set(names) and not degree[initial]
    # No recursion is silently cut off. Every reachable node must be
    # removed by the topological sort, including parallel call sites.
    todo = [initial]
    prefix = {initial: 0}
    peak = visited = 0
    while todo:
        node = todo.pop()
        visited += 1
        peak = max(peak, prefix[node] + local[node[0]])
        for child, cost in edges[node]:
            prefix[child] = max(prefix.get(child, 0), prefix[node]+cost)
            degree[child] -= 1
            if not degree[child]:
                todo.append(child)
    assert visited == len(seen)
    return peak, visited


def allocated(elf, symbols):
    """Check all writable allocations, not just the sizes of known sections."""
    assert elf[:6] == b'\x7fELF\1\1' and struct.unpack_from('<H', elf, 18)[0] == 83
    off, = struct.unpack_from('<I', elf, 32)
    stride, count, strings = struct.unpack_from('<HHH', elf, 46)
    assert stride == 40
    headers = [struct.unpack_from('<10I', elf, off+i*stride) for i in range(count)]
    names = headers[strings][4]
    spans = []
    for name, _, flags, addr, _, size, *_ in headers:
        if flags & 3 == 3 and size:
            label = elf[names+name:].split(b'\0', 1)[0].decode()
            spans.append((addr, size, label))
    spans.sort()
    assert [s[-1] for s in spans] == ['.data', '.bss', '.noinit']
    end = 0x800200
    for start, size, name in spans:
        assert start == end
        end += size
    assert end < 0x802200
    assert re.search(r'^000021ff W __stack$', symbols, re.M)
    assert re.search(f'^{end:08x} B _end$', symbols, re.M)
    assert not re.search(r'\b(malloc|calloc|realloc|free|alloca|__brkval|__malloc_heap_start|_?sbrk|'
                         r'operator new|operator delete|_Zn[aw]\w*|_Zd[al]\w*)\b', symbols)
    return end - 0x800200


def verify(z, board, row, elf, symbols, instructions, labels, fg):
    if not __debug__:
        raise RuntimeError('stack analysis requires enabled assertions')
    _, static, old, bound, irq, states = LIMITS[board]
    first, header, body = z.read(board+'/disassembly.txt').split(b'\n', 2)
    assert not first and header.endswith((board+'/build/Repetier.ino.elf:     file format elf32-avr').encode())
    fingerprint = hashlib.sha256(symbols.encode() + b'\0' + body).hexdigest()
    assert fingerprint == INPUTS[board]
    assert allocated(elf, symbols) == static
    trace = {}
    raw = fg.inventory(z, board, True, trace=trace)
    assert not raw['errors'] and not raw['weakGuardDiagnostics']
    checked = check_guards(board, instructions, labels, symbols, trace, row, fg.target)
    assert checked == 6
    frame = fg.inventory(z, board, True, split_lcd_row_tail=True)
    total, n = foreground(frame)
    assert (total, n) == (bound, states)
    assert row['foreground']['diagnosticBytes'] == old <= total
    assert row['conditionalInterruptBytes'] == irq
    return dict(inputDigest=fingerprint, guardSites=checked, contextStates=n, foregroundBytes=total,
                noHomingExclusions=True, interruptBytes=irq, staticBytes=static,
                remainingBytes=8192-static-total-irq)


def accepted(board, row, vectors):
    _, static, old, bound, irq, n = LIMITS[board]
    peaks = {17:103, 21:19, 22:40 if board == 'RF1000' else 41, 23:12, 25:12, 26:11, 32:22}
    return (row.get('conservativeStack') ==
            dict(inputDigest=INPUTS[board], guardSites=6, contextStates=n, foregroundBytes=bound,
                 noHomingExclusions=True, interruptBytes=irq, staticBytes=static,
                 remainingBytes=8192-static-bound-irq)
            and {v:d['stackBytesIncludingPc'] for v, d in vectors.items()} == peaks
            and {v for v, d in vectors.items() if d['interruptOpenSites']} == {17}
            and vectors[17]['selfMask']['statePairs'] > 0
            and row['foreground']['completionOwnerWithoutExtraPruning']
            and not row['foreground']['programWorkerCallers']
            and row['crt']['preMainStackBytes'] <= old <= bound < 8192-static-irq)


def self_test(row, check):
    key = 'conservativeStackAndSram'
    assert check(row)[key] is True
    v = 17 if 17 in row['interrupts'] else '17'
    for i, change in enumerate((
        lambda r: r.pop('conservativeStack'),
        lambda r: r['conservativeStack'].update(inputDigest=''),
        lambda r: r['conservativeStack'].update(foregroundBytes=r['foreground']['diagnosticBytes']),
        lambda r: r['conservativeStack'].update(noHomingExclusions=False),
        lambda r: r['conservativeStack'].update(remainingBytes=0),
        lambda r: r['conservativeStack'].update(guardSites=5),
        lambda r: r['conservativeStack'].update(contextStates=0),
        lambda r: r['foreground'].update(phaseHypothesesApplied=True),
        lambda r: r['foreground'].update(reviewedLifetimeCallers={'unreviewed':['entry']}),
        lambda r: r['interrupts'][v].update(stackBytesIncludingPc=102),
        lambda r: r['interrupts'][type(v)(25)].update(stackBytesIncludingPc=13),
        lambda r: r.update(staticFree=r['staticFree']+1),
        lambda r: r.update(sourceOwnershipFingerprint=''),
        lambda r: r['hashes'].update({'build/Repetier.ino.elf':'0'*64}),
    ), 1):
        damaged = deepcopy(row)
        change(damaged)
        assert check(damaged)[key] is False, ('accepted stack mutation', i)
    return i
