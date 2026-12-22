"""Conservative register ranges for indirect ST/STD on the linked AVR images.

Inputs are the pinned instrument checkout and a canonical or solo ZIP.
The raw IRQ walks include the Timer3 aliases. The foreground graph includes
all paths through each local frame. Both use a union at each PC, clobber
call results and overestimate the carry of every SBC/ADC. Unresolved loads
stay open. This inventory never certifies valid C++ addresses or MMIO safety.
"""
from collections import Counter, defaultdict, deque
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from bisect import bisect_right
import json
import re
import runpy
import sys

# Reviewed .text plus normalized listing and symbols. The two X44 builds
# agree after dropping debug metadata. This is separate from the ELF pin
# for a particular compiler and artifact in the main software gate.
INPUTS = {
    'RF1000': '420f571dbddb9e7268776451bf32ce4a43b641e76dbe70d41a65c9456e428a43',
    'RF2000': '2275a122f81ab5995e1fed3b5f55478a80b0491558c922c1889ba814970a7602',
    'RF2000-Single': 'ec4980d3cec2d1c78ff842d5fa96282833336d92f03febd00db94eab5b3a2549',
    'RF2000-X44': '26c6014366b5507344877db33107d8c0871646ec2f9fc692d73a1a969e3665db',
    'RF2000v2': 'deeb7fc801ef97aec36f95e7178d50321a1d5c16f6333a168f502b54a4193d4c',
}

# Additional canonical .text/listing/symbol fingerprints for #2983.
# Only the last digit of the M115 day changed in each complete ELF.
# Keep both exact sets. No unchecked date edits or detached listings.
DEC22 = {
    'RF1000': '39d2739818771ff18f2bd8cbcf6538053b84b5e6c470c490c32730f8f1f9f5b3',
    'RF2000': '1722ea68a8dc4c61cd6aaf4472320ab8b835a1479e2c45fabce566d761a5cad8',
    'RF2000v2': '2f9e1390a917f1770ee3179533778f48983822da4d717ef54659ce59e1160e3d',
    'RF2000-X44': '9a532d8b96b885b97bdfccae8346db4748c1d29c5533e0b47c56b5a9b7c7a4ef',
}

# Displayed ST/STD, switch data, startup, shared foreground/IRQ sites,
# four foreground classes (frame, other SRAM, IO, unknown), IRQ SRAM
# via ranges, and the number of indirect PORTH cuts.
COUNTS = {
    'RF1000': (4780, 17, 51, 21, 3206, 186, 23, 1252, 31, 1),
    'RF2000': (4895, 0, 49, 22, 3271, 160, 27, 1341, 34, 1),
    'RF2000-Single': (4791, 8, 49, 20, 3217, 175, 26, 1271, 31, 0),
    'RF2000-X44': (4789, 0, 49, 20, 3224, 174, 26, 1271, 31, 0),
    'RF2000v2': (4895, 0, 49, 22, 3271, 160, 27, 1341, 34, 1),
}

U = (0, 255)
TOP = (U,)*32
PAIR = dict(X=26, Y=28, Z=30)
KEEP = set('bst cbi cli clt cp cpc cpi cpse jmp nop out push ret reti rjmp sbi sbic sbis sbrc sbrs sec sei set sts wdr'.split())
UNKNOWN = set('asr bld com in lds lsr neg pop ror swap'.split())
CALLS = ('call', 'rcall')


def narrow(lo, hi):
    assert lo <= hi
    return (lo % 256, hi % 256) if lo//256 == hi//256 else U


def interval(regs, r, delta=0):
    a, b = regs[r]
    c, d = regs[r+1]
    lo, hi = 256*c + a + delta, 256*d + b + delta
    return (lo % 65536, hi % 65536) if lo//65536 == hi//65536 else (0, 65535)


def advance(regs, r, delta):
    lo, hi = interval(regs, r, delta)
    regs[r:r+2] = [narrow(lo, hi), (lo//256, hi//256)]


def reg(s):
    assert s[0] == 'r' and 0 <= int(s[1:]) < 32
    return int(s[1:])


def offset(operand):
    m = re.fullmatch(r'(-?)([XYZ])(?:\+(\d*))?', operand)
    assert m and not (m[1] and m[3] is not None)
    return PAIR[m[2]], (-1 if m[1] else int(m[3] or 0)), (-1 if m[1] else int(m[3] == ''))


def transfer(before, op, args):
    if op in KEEP or op.startswith('br') or op in CALLS or op in ('eicall', 'eijmp'):
        return before
    x = list(before)
    if op in ('ld', 'ldd', 'st', 'std', 'lpm'):
        load = op[0] == 'l'
        if op == 'lpm' and not args:
            x[0] = U
        else:
            r, _, inc = offset(args[int(load)])
            if inc:
                assert reg(args[1-int(load)]) not in (r, r+1)
                advance(x, r, inc)
            if load:
                x[reg(args[0])] = U
    elif op in ('mul', 'muls', 'mulsu'):
        x[0] = x[1] = U
    else:
        d = reg(args[0])
        lo, hi = x[d]
        if op in UNKNOWN:
            x[d] = U
        elif op == 'movw':
            r = reg(args[1])
            x[d:d+2] = x[r:r+2]
        elif op == 'mov':
            x[d] = x[reg(args[1])]
        elif op in ('sbiw', 'adiw'):
            advance(x, d, int(args[1], 0) * (1 if op == 'adiw' else -1))
        elif op in ('inc', 'dec'):
            delta = 1 if op == 'inc' else -1
            x[d] = narrow(lo+delta, hi+delta)
        elif op == 'ldi':
            n = int(args[1], 0)
            x[d] = n, n
        else:
            if args[1].startswith('r'):
                a, b = x[reg(args[1])]
            else:
                a = b = int(args[1], 0)
            if args[0] == args[1] and op in ('eor', 'sub'):
                x[d] = 0, 0
            elif op in ('sub', 'subi', 'sbc', 'sbci'):
                x[d] = narrow(lo-b-int(op.startswith('sbc')), hi-a)
            elif op in ('add', 'adc'):
                x[d] = narrow(lo+a, hi+b+int(op == 'adc'))
            elif op in ('and', 'andi'):
                x[d] = 0, min(hi, b)
            elif op in ('or', 'ori'):
                x[d] = max(lo, a), 255
            else:
                assert op == 'eor', (op, args)
                x[d] = U
    return tuple(x)


def decoded(ins):
    return {pc:(op, arg.split(';')[0].strip().split(', ') if arg.split(';')[0].strip() else [])
            for pc, (_, op, arg) in ins.items()}


def clean_calls(ops, graph, returning):
    """Preserve zero across calls only if the entire subtree leaves r1 alone."""
    dirty = set()
    incoming = defaultdict(list)
    for pc, children in graph.items():
        op, args = ops[pc]
        for q in children:
            incoming[q].append(pc)
        if op in ('mul', 'muls', 'mulsu') or (op == 'movw' and args[0] == 'r0'):
            dirty.add(pc)
        if args and args[0] == 'r1' and op not in KEEP and not (op == 'eor' and args[1] == 'r1'):
            dirty.add(pc)
    todo = list(dirty)
    while todo:
        for parent in incoming[todo.pop()]:
            if parent not in dirty:
                dirty.add(parent)
                todo.append(parent)
    return {(p, q) for p, q in returning if graph[p]-{q} and not (graph[p]-{q}) & dirty}


def result_at(out, clean):
    # AVR ABI preserves r2..r17 and Y. r1 may not be zero when interrupted.
    zero = (0, 0) if clean and out[1] == (0, 0) else U
    return (U, zero) + out[2:18] + TOP[18:28] + out[28:30] + TOP[30:]


def solver(ops, entry, graph, returning):
    """Fixed point including every edge. After a call retain only ABI saved pairs."""
    clean = clean_calls(ops, graph, returning)
    state = {pc: TOP for pc in entry}
    todo = deque(entry)
    updates = Counter()
    while todo:
        pc = todo.popleft()
        out = transfer(state[pc], *ops[pc])
        for child in graph[pc]:
            new = out
            if (pc, child) in returning:
                new = result_at(out, (pc, child) in clean)
            old = state.get(child)
            if old is not None:
                if new == old or old == TOP:
                    continue
                new = tuple(a if a == b else (min(a[0], b[0]), max(a[1], b[1])) for a, b in zip(old, new))
                if old == new:
                    continue
                updates[child] += 1
                if updates[child] >= 12:
                    new = TOP
            state[child] = new
            todo.append(child)
    assert state.keys() == graph.keys()
    # Check the final invariant even if widening discarded precision.
    for pc, children in graph.items():
        out = transfer(state[pc], *ops[pc])
        for child in children:
            projected = result_at(out, (pc, child) in clean) if (pc, child) in returning else out
            assert all(a <= c <= d <= b for (a, b), (c, d) in zip(state[child], projected))
    return state


def foreground(fg, z, board, ops):
    raw = {}
    frames = fg.inventory(z, board, True, trace=raw)
    assert not frames['errors'] and not frames['weakGuardDiagnostics']
    graph, returning = defaultdict(set), set()
    frame, outside = set(), set()
    for trace in raw.values():
        for state, targets in trace['edges'].items():
            pc, depth, y, pair = state
            op, args = ops[pc]
            graph[pc].update(child[0] for child in targets)
            if state in trace['calls']:
                graph[pc].add(trace['calls'][state])
                returning.update((pc, child[0]) for child in targets)
            if op in ('st', 'std'):
                r, delta, inc = offset(args[0])
                if r == 28 and inc == 0 and y is not None and pair is None and -depth < y+delta <= -3:
                    frame.add(pc)
                else:
                    outside.add(pc)
    return solver(ops, [int(frames['main'], 16)], graph, returning), frame-outside


def interrupts(stack, code, board, ops):
    pair = stack['pair']
    entries = [4*v for v in pair['active'](board)]
    graph, returning = {}, set()
    by_vector = {p//4: stack['peak'](code, p//4)[2] for p in entries}
    pcs = set().union(*by_vector.values())
    for pc in pcs:
        w = pair['word'](code, pc)
        _, children = pair['walk'](code, pc)
        if ops[pc][0] in CALLS and w != 0xd000:
            assert len(children) == 2 and children[1] == pc + pair['width'](w)
            returning.add((pc, children[1]))
        graph[pc] = set(children)
    return solver(ops, entries, graph, returning), graph, returning, by_vector


def classify(state, stores, frames):
    result = {}
    for pc in state.keys() & stores.keys():
        r, delta, _ = offset(stores[pc])
        low, high = interval(state[pc], r, delta)
        if pc in frames:
            kind = 'frame'
        elif 512 <= low <= high < 0x2200:
            kind = 'sram'
        elif low == high and 32 <= low < 512:
            kind = 'io'
        else:
            kind = 'open'
        result[pc] = kind, low, high
    return result


def closure(roots, edges):
    seen = set()
    todo = list(roots)
    while todo:
        pc = todo.pop()
        if pc not in seen:
            seen.add(pc)
            todo.extend(edges[pc])
    return seen


def check_workers(z, board, ops, graph, returning, labels, name, group):
    # For the remaining Y stores verify the full path back to a known argument or
    # allocated frame. The ABI preserves Y across calls. No assumption on
    # the value of the PrintLine* at entry is made in the *range* solver.
    def unique(prefix):
        entry, = [a for a, n in labels.items() if n.startswith(prefix) and a in graph]
        return entry

    def inside(pc, prefix):
        return name(pc).startswith(prefix)

    def inst(pc, op, *args):
        assert ops[pc] == (op, list(args)), (board, hex(pc), op, args, ops[pc])

    reverse = defaultdict(set)
    local = defaultdict(set)
    for pc, children in graph.items():
        for q in children:
            reverse[q].add(pc)
            if ops[pc][0] not in CALLS or (pc, q) in returning or children == {pc+2}:
                local[pc].add(q)

    def linear(start, last):
        for pc in range(start+2, last+1, 2):
            assert reverse[pc] == {pc-2}, (hex(pc), reverse[pc])

    def through(start, end):
        # reverse graph up to but not through start. Detect unreviewed
        # entries by checking the whole incoming slice against label ownership.
        todo = [end]
        seen = set()
        while todo:
            pc = todo.pop()
            if pc == start or pc in seen:
                continue
            seen.add(pc)
            assert name(pc) == name(start) and reverse[pc], (hex(pc), name(pc))
            for parent in reverse[pc]:
                assert pc in local[parent]
                todo.append(parent)
        assert end in closure([start], local)
        return seen

    def stable_y(start, last):
        for pc in through(start, last):
            if pc == last:
                continue
            op, args = ops[pc]
            assert op != 'pop' and not (op == 'out' and args[0] in ('0x3d', '0x3e'))
            assert op not in ('ld', 'st') or not {'Y+', '-Y'}.intersection(args)
            if args and args[0] in ('r28', 'r29') and op not in KEEP:
                # A single contiguous adjustment by 64 to the queue task id.
                assert pc in (last-4, last-2) and ops[last][1][0] == 'Y'
                inst(last-4, 'subi', 'r28', '0xC0')
                inst(last-2, 'sbci', 'r29', '0xFF')
                linear(last-4, last)

    def stack_pair(prefix, nbytes):
        root = unique(prefix)
        lo, = [p for p in graph if inside(p, prefix) and ops[p] == ('in', ['r28', '0x3d'])]
        inst(lo+2, 'in', 'r29', '0x3e')
        linear(root, lo+2)
        pc = lo
        for op, args in reversed(nbytes):
            pc -= 2
            inst(pc, op, *args)
        return lo+2

    next_boundary = 'StepExecutor::queuedNextBoundary('
    clock = '(anonymous namespace)::heaterClockSnapshot('
    adc = '__vector_22'
    frame = stack_pair(next_boundary, [('rcall', ['.+0']), ('push', ['r1'])])
    adc_frame = stack_pair(adc, [('push', ['r1']), ('push', ['r1'])])
    call, = reverse[unique(clock)]
    assert inside(call, adc)
    inst(call-4, 'movw', 'r24', 'r28')
    inst(call-2, 'adiw', 'r24', '0x01')
    linear(call-4, call)
    stable_y(adc_frame, call)

    workers = ('StepExecutor::initializeQueuedPath(', 'StepExecutor::finishMove(',
               'StepExecutor::finishQueuedSegment(', 'long StepExecutor::performMove<(unsigned char)1>')
    starts = {}
    for prefix in (*workers, clock):
        root = pc = unique(prefix)
        while ops[pc][0] == 'push':
            pc += 2
        inst(pc, 'movw', 'r28', 'r24')
        linear(root, pc)
        starts[prefix] = pc

    queue, = [(int(m[1], 16), int(m[2], 16)) for m in re.finditer(
        r'^0080([0-9a-f]{4}) ([0-9a-f]+) \w PrintLine::queue$', z.read(board+'/symbols.txt').decode(), re.M)]
    addr, length = queue
    assert 0x200 <= addr < addr+length <= 0x2200 and length == 40*65+5
    active = addr + 40*65
    # Even the widened intervals for the remaining IRQ data stores
    # exclude the active pointer and both indices. Some may overlap
    # individual slots, so this is not a general no-alias proof.
    assert all(hi < active for kind, _, hi in group.values() if kind == 'sram')
    buckets = defaultdict(list)
    for pc, (kind, low, high) in group.items():
        if kind != 'open':
            continue
        r, delta, inc = offset(ops[pc][1][0])
        assert inc == 0
        if inside(pc, 'ZMotion::guardedRise('):
            assert board == 'RF1000' and (low, high) == (11, 305)
            buckets['step'].append(pc)
        elif inside(pc, 'MoveQueue::retireFront('):
            inst(pc-12, 'lds', 'r30', f'0x{active:04X}')
            inst(pc-8, 'lds', 'r31', f'0x{active+1:04X}')
            inst(pc-4, 'subi', 'r30', '0xC0')
            inst(pc-2, 'sbci', 'r31', '0xFF')
            assert reverse[pc-8] == {pc-12} and reverse[pc-4] == {pc-8}
            linear(pc-4, pc)
            assert (r, delta) == (30, 0)
            buckets['active'].append(64)
        elif inside(pc, next_boundary):
            assert r == 28 and 1 <= delta <= 4
            stable_y(frame, pc)
            buckets['spill'].append(delta)
        else:
            assert r == 28
            prefix, = [p for p in starts if inside(pc, p)]
            stable_y(starts[prefix], pc)
            if prefix == clock:
                assert 0 <= delta <= 1
                buckets['now'].append(delta)
            else:
                extra = 64 if ops.get(pc-4) == ('subi', ['r28', '0xC0']) else 0
                assert delta+extra < 65
                buckets['line'].append(delta+extra)
    direct, = [int(m[1], 16) for m in re.finditer(
        r'^0080([0-9a-f]{4}) 00000041 \w PrintLine::direct$', z.read(board+'/symbols.txt').decode(), re.M)]

    def linked(prefix):
        root, = [pc for pc, n in labels.items() if n.startswith(prefix)]
        return root

    roots = [linked(k) for k in ('StepExecutor::performQueueMove(', 'StepExecutor::readyQueuedSuccessor(',
                                 workers[0], 'MoveQueue::retireFront(', *workers[1:], 'MoveQueue::publish(',
                                 'PrintLine::discardQueuedMoves(')]
    verify = runpy.run_path(str(Path(__file__).with_name('task0032-single-queue.py')))['verify']
    saved = {name(pc): pc for pc in starts.values()}
    buckets['queue'] = verify(ops, graph, name, addr, direct, roots, reverse, local, saved, stable_y, through)
    return buckets


def step(tools, code, elf, board, ins, tables):
    pin = runpy.run_path(str(tools/'task0032-p0-step-pin.py'))
    symbols = {k:(p, n) for k, p, n, t, _ in pin['CUT']['elf_symbols'](elf) if t&15 == 2}
    entry, size = symbols['_ZN7ZMotion11guardedRiseEPVhhjm']
    caller, = [v for k, v in symbols.items() if k.startswith('_ZN12StepExecutor11performMoveILh0EEE')]
    edges = list(pin['targets'](code, ins, tables))
    refs = pin['check'](code, board, entry, size, caller, ins, edges)
    assert len(refs) == 3
    return entry+42


def profile(code, ins, labels, syms):
    # Exclude build directory and debug-only section sizes. Bind instruction
    # decoding including operands and jump annotations to the actual .text.
    normalized = json.dumps([sorted(ins.items()), sorted(labels.items()), syms], separators=(',', ':')).encode()
    return sha256(code + b'\0' + normalized).hexdigest()


def inspect_controls(z, board, ops, graph, returning, labels, name, group):
    def one(prefix):
        return min(pc for pc in group if name(pc).startswith(prefix))

    def root(prefix):
        pc, = [pc for pc, n in labels.items() if n.startswith(prefix)]
        return pc

    target = one('MoveQueue::retireFront(')
    front = root('StepExecutor::performQueueMove(')
    ready = root('StepExecutor::readyQueuedSuccessor(')
    finish = root('StepExecutor::finishMove(')
    direct, = [p for p in graph if finish in graph[p] and name(p) == '__vector_17']
    following, = [p for p in graph if ready in graph[p] and name(p).startswith('StepExecutor::finishQueuedSegment(')]
    ctl = (
        (one('StepExecutor::queuedNextBoundary('), ('std', ['Y+5', 'r20'])),
        (one('(anonymous namespace)::heaterClockSnapshot('), ('std', ['Y+2', 'r25'])),
        (target-4, ('subi', ['r30', '0xBF'])),
        (target-12, ('lds', ['r30', '0x0000'])),
        (one('StepExecutor::finishMove('), ('st', ['X', 'r24'])),
        (root('MoveQueue::publish(')+16, ('cpi', ['r25', '0x28'])),
        (root('PrintLine::discardQueuedMoves(')+12, ('lds', ['r18', '0x0000'])),
        (root('MoveQueue::retireFront(')+6, ('cpi', ['r24', '0x28'])),
        (front+14, ('brne', ['.+2'])),
        (front+46, ('ldi', ['r24', '0x40'])),
        (front+58, ('sts', [ops[front+58][1][0], 'r28'])),
        (ready+24, ('cpi', ['r24', '0x28'])),
        (ready+128, ('ldi', ['r25', '0x01'])),
        (following+8, ('breq', ['.+14'])),
        (direct-6, ('ldi', ['r22', '0x01'])),
        (direct-2, ('ldi', ['r25', '0x00'])),
        (finish+12, ('cpse', ['r24', 'r1'])),
    )
    for pc, corrupt in ctl:
        assert ops[pc] != corrupt
        altered = dict(ops)
        altered[pc] = corrupt
        try:
            check_workers(z, board, altered, graph, returning, labels, name, group)
        except AssertionError:
            continue
        raise AssertionError(('accepted wrong owner', board, hex(pc)))
    return len(ctl)


def investigate(z, board, tools):
    sys.path.insert(0, str(tools/'task0034'))
    fg = runpy.run_path(str(tools/'task0034/contextual-stack-diagnostic.py'))['fg']
    startup = runpy.run_path(str(tools/'task0034/startup-stack.py'))
    stack = runpy.run_path(str(tools/'task0032-irq-stack.py'))
    elf = z.read(board+'/build/Repetier.ino.elf')
    listing = z.read(board+'/disassembly.txt').decode()
    syms = z.read(board+'/symbols.txt').decode()
    code = startup['elf_text'](elf)
    startup['verify'](board, code, listing, syms, fg)
    ins, tables, labels = fg.decode_linked(listing, board, code)
    identity = profile(code, ins, labels, syms)
    assert identity in (INPUTS[board], DEC22.get(board)), (board, identity)
    ops = decoded(ins)
    stores = {pc:a[0] for pc, (op, a) in ops.items() if op in ('st', 'std')}
    perm = sorted(labels)
    def name(pc):
        return labels[perm[bisect_right(perm, pc)-1]]

    fi, frames = foreground(fg, z, board, ops)
    ii, graph, returning, vectors = interrupts(stack, code, board, ops)
    f = classify(fi, stores, frames)
    i = classify(ii, stores, set())
    outside = stores.keys() - f.keys() - i.keys()
    raw = set()
    for m in re.finditer(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} ){2})\s*std?\s+', listing, re.M):
        pc = int(m[1], 16)
        assert pc not in raw and code[pc:pc+2] == bytes.fromhex(m[2])
        raw.add(pc)
    table_data = {pc+ins[pc][0]+2*j for pc, targets in tables.items() for j in range(len(targets))}
    assert stores.keys() == raw-table_data
    # A sine coefficient looks like ST Z+54 when decoded as an instruction.
    assert 0xf8 in outside and name(0xf8) == '__vectors'
    assert re.search(r'^ \.progmem\.gcc_fplib\s+0x0+e4\s+0x1e\s+.*libm\.a\(fp_sinus\.o\)$',
                     z.read(board+'/build/firmware.map').decode(), re.M)
    assert all(name(pc).startswith(('global constructors keyed to ', '__do_copy_data', '.do_clear_bss_loop'))
               for pc in outside-{0xf8})
    site = step(tools, code, elf, board, ins, tables)
    assert site in i and i[site] == (('open', 11, 305) if board == 'RF1000' else ('io', 49, 49))
    buckets = check_workers(z, board, ops, graph, returning, labels, name, i)
    assert buckets['queue'] == (21, 17)
    # No writer in another interrupt can tear or redirect an active
    # pointer while Timer1 opens its interrupt window.
    queue, = [int(m[1], 16) for m in re.finditer(r'^0080([0-9a-f]{4}) [0-9a-f]+ \w PrintLine::queue$', syms, re.M)]
    metadata = {p for p, (op, args) in ops.items() if op == 'sts' and queue+2600 <= int(args[0], 16) < queue+2605}
    assert len(metadata & vectors[17]) == 10 and len(metadata & fi.keys()) == 6
    assert not (metadata & vectors[17] & fi.keys())
    for v, pcs in vectors.items():
        if v != 17:
            assert not (metadata & pcs)
    assert sorted(buckets['line']) == [0, 1]+[3]*4+sum(([n]*4 for n in range(60, 64)), [])+[64]
    assert buckets['active'] == [64] and sorted(buckets['spill']) == [1, 2, 3, 4]
    assert sorted(buckets['now']) == [0, 0, 1, 1]
    assert buckets['step'] == ([site] if board == 'RF1000' else [])
    controls = inspect_controls(z, board, ops, graph, returning, labels, name, i)
    other_ports = [pc for pc, (kind, _, _) in i.items() if kind == 'io' and pc != site]
    if board in ('RF2000-X44', 'RF2000-Single'):
        assert not other_ports
    else:
        cut, = other_ports
        mask = '0xDF' if board == 'RF1000' else '0xBF'
        assert name(cut).startswith('(anonymous namespace)::failHeaterLease(')
        assert i[cut] == ('io', 0x102, 0x102)
        assert ops[cut-4] == ('ld', ['r24', 'Z']) and ops[cut-2] == ('andi', ['r24', mask])
        assert ops[cut] == ('st', ['Z', 'r24'])
        for q in (cut-2, cut):
            assert [src for src, t in graph.items() if q in t] == [q-2]

    fc = Counter(g[0] for g in f.values())
    ports = Counter(lo for kind, lo, hi in f.values() if kind == 'io')
    nram = sum(kind == 'sram' for kind, lo, hi in i.values())
    assert len(i) == nram + 8 + 24 + 1 + len(other_ports)
    profile_values = (len(raw), len(raw & table_data), len(outside)-1, len(i.keys() & f.keys()),
                      fc['frame'], fc['sram'], fc['io'], fc['open'], nram, len(other_ports))
    assert profile_values == COUNTS[board], (board, profile_values)
    assert sum(fc.values()) == len(f) and controls == 17
    print(board, 'queue metadata stores 21, IRQ call sites 17, conditional PrintLine range 24')
    print(board, 'foreground', dict(fc), 'IO addresses', sorted(ports.items()), flush=True)
    print(board, len(i), 'IRQ stores, bounded SRAM', nram, 'frame 8, PrintLine conditional 24,',
          'STEP 1, heater port', len(other_ports), 'mutations rejected', controls,
          'releaseProof=false', flush=True)



def arithmetic_controls():
    # Cover all operand bytes and both possible carries. Make sure a partial
    # wrap loses precision instead of ruling out an address near zero.
    for a in range(256):
        for b in range(256):
            source = ((a,a),(b,b)) + TOP[2:]
            for op, value, step in (('adc', a+b, 1), ('sbc', a-b, -1)):
                lo, hi = transfer(source, op, ('r0','r1'))[0]
                assert lo <= value % 256 <= hi and lo <= (value+step) % 256 <= hi
    for ptr in (0, 0x1ff, 0x200, 0x21ff, 0x2200, 65535):
        state = TOP[:30] + ((ptr%256,)*2, (ptr//256,)*2)
        for operand, delta, update in (('Z+',0,1), ('-Z',-1,-1), ('Z+63',63,0)):
            p,d,inc = offset(operand)
            assert p == 30 and (d,inc) == (delta,update)
            kind, low, high = classify({0:state}, {0:operand}, set())[0]
            assert low == high == (ptr+delta)%65536
            assert (kind == 'sram') == (512 <= low < 0x2200)
            assert interval(transfer(state, 'st', (operand, 'r2')), p) == ((ptr+update)%65536,)*2
    assert interval(TOP, 30, -1) == (0,65535)
    assert narrow(-1,0) == narrow(255,256) == U


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    arithmetic_controls()
    with ZipFile(sys.argv[2]) as z:
        boards = set(json.loads(z.read('summary.json'))['targets'])
        assert boards in ({'RF2000-Single', 'RF2000-X44'}, {'RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44'})
        for board in sorted(boards):
            investigate(z, board, Path(sys.argv[1])/'tools')
