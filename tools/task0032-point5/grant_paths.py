#!/usr/bin/env python3
"""Check linked heater grant paths of Canonical #2935 with Z3 on PATH.

Run python3 grant_paths.py firmware.zip. This is a local instruction proof.
The archive digest pins the disassembly and symbols. Use the actual
target bytes for relative branches and require ELF bytes at each visited PC.
Assume valid live, nonaliasing SRAM objects, balanced stack, AVR ABI, masked
calls returning masked, and coherent peripheral snapshots. The sample, index,
state after synchronize, timestamps, old duty, flags and call outcomes are
symbolic. The proof does not establish those callers' lifetimes, physical
time between snapshots, or the absence of writes by unrelated instructions.
Z3 checks the negation of the postconditions over the acyclic control flow.
Each helper is checked independently. The setter treats its calls' Boolean
results as arbitrary, with fresh volatile registers and flags after calls.
Flag bits in the multi-channel check model the value at each bit's own read.
"""
from collections import defaultdict
from graphlib import TopologicalSorter
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from zipfile import ZipFile

DIGEST = 'a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400'
MERGE = '6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880'
BOARDS = {'RF1000': 2, 'RF2000': 3, 'RF2000v2': 3, 'RF2000-X44': 2}
SET, CHECK, LEASE, PROGRESS = 'setHeaterDuty', 'checkHeaterLeases', 'leaseLive', 'watchdogProgressLive'
FAIL, REVOKE, SNAP, INHIBIT = 'failHeaterLease', 'revokeHeaterLocked', 'heaterClockSnapshot', 'heatingInhibited'


def read_image(z, board, row, *, include_revoke=False):
    files = [z.read(board + '/' + p) for p in ('build/Repetier.ino.elf', 'disassembly.txt', 'symbols.txt')]
    elf, dis, symbols = files
    for p, data in zip(('build/Repetier.ino.elf', 'disassembly.txt'), files):
        assert sha256(data).hexdigest() == row['hashes'][p]
    assert elf[:6] == b'\x7fELF\1\1' and struct.unpack_from('<H', elf, 18)[0] == 83
    base, = struct.unpack_from('<I', elf, 32)
    stride, count = struct.unpack_from('<HH', elf, 46)
    text, = (elf[o:o+n] for _, tp, flags, address, o, n, *_ in
             (struct.unpack_from('<10I', elf, base+i*stride) for i in range(count))
             if tp == 1 and flags & 6 == 6 and address == 0)
    symbols = [(int(a, 16) & 0x7fffff, int(n, 16), name) for a, n, name in re.findall(
        r'^([0-9a-f]{8}) ([0-9a-f]{8}) \w (.+)$', symbols.decode(), re.M)]
    addr, ranges = {}, {}
    for key in (SET, CHECK, LEASE, PROGRESS, FAIL, REVOKE, SNAP, INHIBIT):
        (p, size), = [(a, n) for a, n, name in symbols if re.search(r'(?:^|::)' + key + r'\(', name)]
        addr[key] = p
        if key in (SET, CHECK, LEASE, PROGRESS) or (include_revoke and key == REVOKE):
            ranges[key] = (p, p+size)
    for key, size in [('heaterLeaseFailed', 1), ('heaterLeaseReady', 1), ('watchdogActive', 1),
                      ('heaterGrantProgress', 1), ('heaterResetCookie', 4),
                      ('heaterSampleState', BOARDS[board]), ('requestedDuty', BOARDS[board]+2)]:
        (p, n), = [(a, n) for a, n, name in symbols if key in name]
        assert 0x200 <= p < p+n <= 0x2200 and n >= size
        addr[key] = p
    code = {key: {} for key in ranges}
    for match in re.finditer(r'^ +([0-9a-f]+):\t([0-9a-f ]+)\t([a-z]+)(?:\t([^;\n]*))?', dis.decode(), re.M):
        pc = int(match[1], 16)
        for key, (a, end) in ranges.items():
            if not a <= pc < end:
                continue
            raw, op, args = bytes.fromhex(match[2]), match[3], (match[4] or '').strip()
            assert raw == text[pc:pc+len(raw)] and len(raw) in (2,4)
            if op.startswith('br') or op == 'rjmp':
                w = int.from_bytes(raw, 'little')
                offset = ((w+2048) % 4096 - 2048 if op == 'rjmp' else
                          ((w >> 3)+64) % 128 - 64)
                assert args.startswith('.') and int(args[1:]) == 2*offset
                args = str(pc+2+2*offset)
            if op == 'call':
                assert raw[:2] in (b'\x0e\x94', b'\x0f\x94')
                assert int(args, 0) == 2*int.from_bytes(raw[2:], 'little') + (raw[0] & 1)*131072
            code[key][pc] = (pc+len(raw), op, args.split(', '))
    for key, (start, end) in ranges.items():
        assert list(code[key]) + [end] == [start] + [nxt for nxt, _, _ in code[key].values()]
    return addr, code


def byte(n): return f'#x{n:02x}'
def word(n): return f'#x{n:04x}'
def eq(x, y): return f'(= {x} {y})'
def neg(x): return f'(not {x})'
def nz(x): return neg(eq(x, '#x00'))
def bit(x, b): return nz(f'(bvand {x} {byte(1 << b)})')
def cat(h, l): return f'(concat {h} {l})'
def lo(x): return f'((_ extract 7 0) {x})'
def hi(x): return f'((_ extract 15 8) {x})'
def add(a, b): return f'(bvadd {a} {b})'
def sub(a, b): return f'(bvsub {a} {b})'
def choose(c, a, b): return a if a == b else f'(ite {c} {a} {b})'
def both(*xs): return '(and ' + ' '.join(xs) + ')'
def either(*xs): return '(or ' + ' '.join(xs) + ')'


def live(deadline, now, flag):
    left = sub(deadline, now)
    return both(f'(bvugt {left} #x0004)', f'(bvule {left} {word(12500)})', neg(flag))


def cfg(code):
    graph = {}
    for pc, (nxt, op, args) in code.items():
        if op == 'ret':
            edges = []
        elif op == 'rjmp':
            edges = [int(args[0])]
        elif op.startswith('br'):
            edges = [nxt, int(args[0])]
        elif op in ('sbrs', 'cpse', 'sbic', 'sbis'):
            edges = [nxt, code[nxt][0]]
        else:
            edges = [nxt]
        assert all(q in code for q in edges)
        graph[pc] = edges
    return graph


def query(code, owner, addr, count):
    """SSA over every edge. A SAT result is a counterexample to an obligation."""
    pre = ['(set-logic QF_BV)']
    checks, events = [], defaultdict(list)
    def var(name, width=8):
        typ = f'(_ BitVec {width})' if width else 'Bool'
        pre.append(f'(declare-const {name} {typ})')
        return name

    def bind(expr, flag=False):
        if not expr.startswith('('):
            return expr
        name = var('v'+str(len(pre)), 0 if flag else 8)
        pre.append(f'(assert (= {name} {expr}))')
        return name

    for name in ('channel demand idx state active duty oldmask grants ready failed flags flags5 '
                 'checked progress inhibited snapshot prior renewed savedSreg').split():
        var(name)
    for name in ('sample sp stamp sampleTime armTime recheckTime now deadline5 now5').split():
        var(name, 16)
    for i in range(3):
        var('d'+str(i))
        var('ocr'+str(i), 16)
    valid = f'(bvult channel {byte(count)})'
    positive = both(valid, nz('demand'))
    consume = both(positive, nz('checked'), nz('active'), nz('progress'), neg(nz('inhibited')),
                   neg(eq('sample', '#x0000')), eq('idx', 'channel'), nz('snapshot'), bit('state', 3))
    young = both(eq(bit('state', 6), '(bvult sampleTime stamp)'),
                 f'(bvule {sub("sampleTime","stamp")} {word(6250)})')
    candidate = both(consume, young)
    renew = both(candidate, either(neg(nz('duty')), nz('prior')))
    grant = both(renew, nz('renewed'))
    compare = '(bvshl #x02 channel)'
    offset = cat('#x00', 'channel')
    start = {f'r{i}': var('init'+str(i)) for i in range(32)}
    start.update(r1='#x00', r24='channel', r22='demand', r20=lo('sample'), r21=hi('sample'),
                 state='state', lock='false', C=var('initialC', 0), Z=var('initialZ', 0))
    if owner == LEASE:
        start.update(r22=lo('now'), r23=hi('now'))
        pre.append(f'(assert {valid})')
    if owner != SET:
        start['lock'] = 'true'

    graph = cfg(code)
    incoming = defaultdict(list)
    incoming[min(code)].append(('true', start))
    indirect = [pc for pc, (_, op, _) in code.items() if op in ('ld', 'ldd', 'st')]
    indirect_kind = ('idx idx state state stampL stampH timeL timeH state state clearFresh '
                     + ('idx ' if len(indirect) == 16 else '') + 'state clearReservation duty publish').split()
    if owner == SET:
        assert len(indirect) == len(indirect_kind)
    else:
        assert not indirect
    tick = [pc for pc, (_, op, a) in code.items() if op == 'lds' and int(a[1], 0) == 0x94]
    lease_calls = [pc for pc, (_, op, a) in code.items() if op == 'call' and int(a[0],0) == addr[LEASE]]
    if owner == SET:
        assert len(tick) == len(lease_calls) == 2
    if owner == SET:
        # Skip only the exact spill and restore frame. The first two pops
        # release the two local bytes passed to heaterClockSnapshot.
        saves = [f'r{r}' for r in (*range(9,18), 28,29)]
        pushed = [pc for pc,(_,op,_) in code.items() if op == 'push']
        popped = [pc for pc,(_,op,_) in code.items() if op == 'pop']
        assert [code[p][2][0] for p in pushed] == saves + ['r1','r1']
        assert [code[p][2][0] for p in popped] == ['r0','r0'] + saves[::-1]
        assert pushed == list(code)[:len(pushed)]
        for chain in (pushed, popped):
            for a,b in zip(chain, chain[1:]):
                assert graph[a] == [b] and [p for p in graph if b in graph[p]] == [a]
    reads = {addr['watchdogActive']: 'active', addr['heaterGrantProgress']: 'grants',
             0x71: 'oldmask', addr['heaterLeaseReady']: 'ready', addr['heaterLeaseFailed']: 'failed'}
    for i in range(3):
        reads[addr['requestedDuty']+i] = f'd{i}'
        reads[0x98+2*i], reads[0x99+2*i] = lo(f'ocr{i}'), hi(f'ocr{i}')
    for p, name in ((0x124, 'now5'), (0x128, 'deadline5')):
        reads[p], reads[p+1] = lo(name), hi(name)
    for pc in reversed(tuple(TopologicalSorter(graph).static_order())):
        paths = incoming[pc]
        assert paths, hex(pc)
        reach = bind(either(*(c for c,_ in paths)), True)
        s = paths[0][1].copy()
        for c, prev in paths[1:]:
            for k in s:
                s[k] = bind(choose(c, prev[k], s[k]), k in ('C', 'Z', 'lock'))
        def need(prop):
            checks.append(f'(=> {reach} {prop})')
        def event(key):
            events[key].append((pc, reach))
        def pair(r):
            return cat(s['r'+str(int(r[1:])+1)], s[r])
        def put(r, value):
            s[r], s['r'+str(int(r[1:])+1)] = lo(value), hi(value)
        def val(arg):
            return s[arg] if arg.startswith('r') else byte(int(arg, 0))

        nxt, op, args = code[pc]
        a, b = (args + [''])[:2]
        branch = None
        if op == 'ret':
            event('return')
            if owner == SET:
                need(neg(s['lock']))
            else:
                if owner == LEASE:
                    desired = either(*(both(eq('channel', byte(i)), live(f'ocr{i}', 'now', bit('flags', i+1)))
                                      for i in range(count)))
                elif owner == PROGRESS:
                    desired = live('deadline5','now5',bit('flags5',1))
                else:
                    desired = both(nz('ready'), neg(nz('failed')),
                                   *(either(neg(nz(f'd{i}')), live(f'ocr{i}', 'now', bit('flags', i+1)))
                                     for i in range(count)))
                need(eq(nz(s['r24']), desired))
        elif op in ('push','pop'):
            assert owner == SET
            assert (op == 'push' and pc < min(tick)) or (op == 'pop' and code[nxt][1] in ('pop','ret'))
            if op == 'pop':
                need(neg(s['lock']))
        elif op == 'rjmp':
            pass
        elif op == 'cli':
            need(neg(s['lock']))
            s['lock'] = 'true'
        elif op in ('mov','ldi'):
            s[a] = val(b)
        elif op == 'movw':
            put(a,pair(b))
        elif op in ('adiw','sbiw'):
            old, n = pair(a), word(int(b,0))
            value = (sub if op == 'sbiw' else add)(old,n)
            s['C'] = f'(bvult {old} {n})' if op == 'sbiw' else f'(bvult {value} {old})'
            s['Z'] = eq(value,'#x0000')
            put(a,value)
        elif op in ('sub','sbc','subi','sbci','cp','cpc','cpi'):
            borrow = op in ('sbc','sbci','cpc')
            rhs = val(b)
            if borrow:
                rhs = add(cat('#x00', rhs), choose(s['C'], '#x0001','#x0000'))
            else:
                rhs = cat('#x00', rhs)
            lhs = cat('#x00',s[a])
            value = lo(sub(lhs,rhs))
            s['C'] = f'(bvult {lhs} {rhs})'
            zero = eq(value, '#x00')
            s['Z'] = both(s['Z'],zero) if borrow else zero
            if op.startswith('s'):
                s[a] = value
        elif op in ('and','andi','or','eor','lsr','inc'):
            if op == 'lsr':
                s['C'] = bit(s[a],0)
                s[a] = f'(bvlshr {s[a]} #x01)'
            elif op == 'inc':
                s[a] = add(s[a], '#x01')
            else:
                cmd = {'and':'bvand','andi':'bvand','or':'bvor','eor':'bvxor'}[op]
                s[a] = f'({cmd} {s[a]} {val(b)})'
            s['Z'] = eq(s[a], '#x00')
        elif op == 'cpse':
            branch = eq(s[a], s[b])
        elif op == 'sbrs':
            branch = bit(s[a], int(b))
        elif op in ('sbis','sbic'):
            assert int(a,0) == 0x18
            branch = bit('flags', int(b))
            if op == 'sbic':
                branch = neg(branch)
        elif op.startswith('br'):
            branch = {'brcs':s['C'], 'brcc':neg(s['C']), 'breq':s['Z'], 'brne':neg(s['Z'])}[op]
        elif op == 'in':
            s[a] = {0x3d:lo('sp'), 0x3e:hi('sp'), 0x18:'flags', 0x1a:'flags5',
                    0x3f:'savedSreg'}[int(b,0)]
            if int(b,0) == 0x3f:
                assert code[nxt][1] == 'cli'
                need(neg(s['lock']))
        elif op == 'out':
            need(s['lock'])
            if int(a,0) == 0x3f:
                need(eq(s[b], 'savedSreg'))
                s['lock'] = 'false'
            else:
                assert int(a,0) == 0x18
                event('ack')
                need(eq(s[b], compare))
        elif op == 'lds':
            need(s['lock'])
            p = int(b,0)
            if p in (0x94,0x95):
                low = pc if p == 0x94 else pc-4
                assert low in tick and code[low][0] == low+4
                value = ('armTime','recheckTime')[tick.index(low)] if owner == SET else 'now'
                s[a] = (hi if p & 1 else lo)(value)
            else:
                s[a] = reads[p]
        elif op == 'call':
            need(s['lock'])
            name, = [name for name, target in addr.items() if int(a,0) == target]
            if name == LEASE:
                name = ('prior','renewed')[lease_calls.index(pc)]
                need(eq(s['r24'], 'channel'))
                need(eq(pair('r22'), 'armTime' if name == 'prior' else 'recheckTime'))
            elif name == SNAP:
                need(eq(pair('r24'), add('sp','#x0001')))
            elif name == REVOKE:
                need(eq(s['r24'], 'channel'))
            event(name)
            for reg in (0, *range(18,28), 30,31):
                s['r'+str(reg)] = var(f'clobber{pc}_{reg}')
            s['Z'], s['C'] = var(f'z{pc}',0), var(f'c{pc}',0)
            result = {CHECK:'checked', PROGRESS:'progress', SNAP:'snapshot',
                      INHIBIT:'inhibited', 'prior':'prior', 'renewed':'renewed', FAIL:None, REVOKE:None}[name]
            if result:
                s['r24'] = result
        elif op in ('ld','ldd','st'):
            need(s['lock'])
            dest = a if op == 'st' else b
            ptr = {'X':'r26','Y':'r28','Z':'r30'}[dest[0]]
            pos = pair(ptr)
            if dest in ('Y+1','Y+2'):
                pos = add(pos,word(int(dest[-1])))
            else:
                assert dest in ('X','X+','Z')
            kind = indirect_kind[indirect.index(pc)]
            if kind in ('state','clearFresh','clearReservation'):
                need(eq(pos, add(word(addr['heaterSampleState']), offset)))
            elif kind in ('duty','publish'):
                need(eq(pos, add(word(addr['requestedDuty']), offset)))
            elif kind in ('idx','stampL','stampH'):
                need(eq(pos, add('sample', word(('idx','stampL','stampH').index(kind)))))
            else:
                need(eq(pos, add('sp', word(1 if kind == 'timeL' else 2))))
            if op == 'st':
                event(kind)
                if kind == 'publish':
                    need(eq(s[b], 'demand'))
                else:
                    expected = '(bvand state #xfd)' if kind == 'clearFresh' else (
                        '(bvand state (ite ' + bit('state',4) + ' #xa5 #xa7))')
                    need(eq(s[b], expected))
                    s['state'] = s[b]
            else:
                s[a] = {'idx':'idx', 'state':s['state'],'stampL':lo('stamp'),'stampH':hi('stamp'),
                        'timeL':lo('sampleTime'),'timeH':hi('sampleTime'),'duty':'duty'}[kind]
            if dest == 'X+':
                put(ptr, add(pos, '#x0001'))
        elif op == 'sts':
            need(s['lock'])
            p = int(a,0)
            if 0x98 <= p < 0x9e:
                event('high' if p & 1 else 'low')
                need(eq('channel', byte((p-0x98)//2)))
                need(eq(s[b], (hi if p & 1 else lo)(add('armTime',word(12500)))))
                if p & 1:
                    assert code[nxt][1] == 'sts' and int(code[nxt][2][0],0) == p-1
            elif p == 0x71:
                event('enable')
                need(eq(s[b], f'(bvor oldmask {compare})'))
            elif p == addr['heaterGrantProgress']:
                event('grantbit')
                need(eq(s[b], f'(bvor grants (bvlshr {compare} #x01))'))
            else:
                i = p-addr['heaterResetCookie']
                assert 0 <= i < 4
                event(f'cookie{i}')
                need(eq(s[b], byte((0x51, 0x6c, 0x9a, 0xd3)[i])))
        else:
            raise ValueError((owner,hex(pc),op,args))
        assert len(graph[pc]) == 2 if branch is not None else len(graph[pc]) <= 1
        for k, expr in s.items():
            s[k] = bind(expr, k in ('C','Z','lock'))
        for i, nxt in enumerate(graph[pc]):
            path = reach if branch is None else bind(both(reach, branch if i else neg(branch)),True)
            incoming[nxt].append((path,s))

    def occurs(key, expected, sites=1):
        assert len(events[key]) == sites, (owner, key, events[key])
        checks.append(eq(either(*(c for _,c in events[key])), expected))
    occurs('return','true',2 if owner == PROGRESS else 1)
    if owner == CHECK:
        bad = either(*(both(nz(f'd{i}'), neg(live(f'ocr{i}', 'now', bit('flags', i+1)))) for i in range(count)))
        occurs(FAIL,both(nz('ready'),neg(nz('failed')),bad))
    if owner == SET:
        occurs(REVOKE,both(valid,neg(nz('demand'))))
        occurs(CHECK,positive)
        occurs(PROGRESS,both(positive,nz('active')))
        powered = both(positive,nz('active'),nz('progress'),nz('checked'))
        occurs(INHIBIT,powered)
        occurs(SNAP,both(powered,neg(nz('inhibited')),neg(eq('sample','#x0000')),eq('idx','channel')))
        occurs('clearFresh', both(consume,bit('state',4)))
        occurs('clearReservation', consume)
        occurs('prior', both(candidate,nz('duty')))
        occurs('high',renew,3)
        occurs('low',renew,3)
        occurs('ack',both(renew,neg(nz('duty'))))
        occurs('renewed',renew)
        occurs(FAIL,either(both(positive,neg(both(nz('active'),nz('progress')))),
                           both(candidate,nz('duty'),neg(nz('prior'))),both(renew,neg(nz('renewed')))))
        for key in ('cookie0','cookie1','cookie2','cookie3','grantbit','publish','enable'):
            occurs(key,grant)
        # Bind order along actual paths even for out-of-line branch blocks.
        order = list(reversed(tuple(TopologicalSorter(graph).static_order())))
        chain = (CHECK,PROGRESS,INHIBIT,SNAP,'clearFresh','clearReservation','prior','low',
                 'ack','renewed','cookie0','cookie1','cookie2','cookie3','grantbit','publish','enable')
        for first, last in zip(chain, chain[1:]):
            assert max(order.index(p) for p,_ in events[first]) < min(order.index(p) for p,_ in events[last])
    # Verify a satisfiable base before testing for a contract violation.
    return '\n'.join(pre+['(check-sat)','(assert (not ' + both(*checks) + '))','(check-sat)']), len(checks)


def solve(form):
    result = subprocess.run(['z3','-in'], input=form, text=True, capture_output=True,
                            timeout=60, check=True).stdout.split()
    assert result in (['sat','sat'], ['sat','unsat']), result
    return result[1]


def verify(z, board, row):
    count = BOARDS[board]
    addr, code = read_image(z, board, row)
    n = 0
    for name in (SET,CHECK,LEASE,PROGRESS):
        form, checks = query(code[name], name, addr, count)
        assert solve(form) == 'unsat', (board, name)
        n += checks
    tests = [
        (SET, 'st', 'X, r11', 'st', 'Z, r11'),
        (SET, 'ld', 'r9, Z', 'ld', 'r9, X'),
        (SET, 'out', '0x3f, r10', 'out', '0x3f, r11'),
        (SET, 'out', '0x18, r16', 'out', '0x18, r11'),
        (SET, 'sbrs', 'r24, 3', 'sbrs', 'r24, 4'),
        (SET, 'cpi', 'r24, 0x6B', 'cpi', 'r24, 0x6C'),
        (SET, 'sts', '0x0071, r16', 'sts', '0x0071, r24'),
        (CHECK, 'sbic', '0x18, 1', 'sbis', '0x18, 1'),
        (LEASE, 'sbiw', 'r24, 0x05', 'sbiw', 'r24, 0x04'),
        (PROGRESS, 'andi', 'r24, 0x01', 'andi', 'r24, 0x02')]
    for name, old, args, new, replace in tests:
        mutated = dict(code[name])
        pc, = [pc for pc, (_,op,a) in mutated.items() if op == old and a == args.split(', ')]
        mutated[pc] = (mutated[pc][0],new,replace.split(', '))
        form, _ = query(mutated, name, addr, count)
        assert solve(form) == 'sat', (board, name, old, args)
    print(board, count, 'channels,', sum(map(len,code.values())), 'instructions,', n, 'obligations,',
          len(tests), 'mutations rejected. Local grant paths only. releaseProof=false', flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source = Path(sys.argv[1])
    assert sha256(source.read_bytes()).hexdigest() == DIGEST
    with ZipFile(source) as archive:
        report = json.loads(archive.read('a73-linked.json'))
        assert report['merge'] == MERGE and not report['archiveFailures']
        assert set(report['boards']) == set(BOARDS)
        for target in BOARDS:
            verify(archive,target,report['boards'][target])
