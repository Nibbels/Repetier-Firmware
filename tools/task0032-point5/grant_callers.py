#!/usr/bin/env python3
"""Check HeaterSample frame use in the four linked #2935 caller sets.

Together with grant_paths.py. All local branches are nondeterministic.
Assume the reviewed AVR calling convention, valid frames, ordinary call
returns and no unreviewed alias writes through other pointers or callees.
Tracks constructor stores, read attempts, use and release on every local
path, not what sensor value a read returned. No hardware qualification.
"""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from grant_paths import DIGEST, BOARDS

MANAGE = 'Extruder::manageTemperatures'
TUNE = 'TemperatureController::autotunePIDPrepared'
CLEAR = 'TemperatureController::clearTargetTemperatureState'
TARGET = 'TemperatureController::setTargetTemperature'
SET = 'HAL::setHeaterDuty'
READ = 'TemperatureController::sampleForControl'
RELEASE = 'HAL::HeaterSample::release'


def parse(z, board):
    symbols = z.read(board+'/symbols.txt').decode()
    syms = {}
    for key in (MANAGE,TUNE,CLEAR,TARGET,SET,READ,RELEASE):
        (start, n), = [(int(a,16), int(size,16)) for a,size,fn in
                       re.findall(r'^([0-9a-f]{8}) ([0-9a-f]{8}) [tT] (.+)$', symbols, re.M)
                       if fn.startswith(key+'(') and ')::' not in fn]
        syms[key] = (start, start+n)
    code = {name:{} for name in (MANAGE,TUNE,CLEAR,TARGET)}
    all_sites = set()
    for m in re.finditer(r'^ +([0-9a-f]+):\t([0-9a-f ]+)\t([a-z]+)(?:\t([^;\n]*))?',
                         z.read(board+'/disassembly.txt').decode(), re.M):
        pc = int(m[1],16)
        op, arg = m[3], (m[4] or '').strip()
        nxt = pc+len(bytes.fromhex(m[2]))
        if op in ('call','jmp','rcall','rjmp'):
            dest = nxt+int(arg[1:]) if arg.startswith('.') else int(arg,0)
            if dest == syms[SET][0]:
                assert op == 'call'
                all_sites.add(pc)
        for key in code:
            if syms[key][0] <= pc < syms[key][1]:
                code[key][pc] = (nxt,op,arg)
    for k,data in code.items():
        assert list(data)+[syms[k][1]] == [syms[k][0]]+[n for n,_,_ in data.values()]
    return code, syms, all_sites


def verify(name, ins, syms, board):
    count = BOARDS[board]
    roots = {MANAGE:[103], TUNE:[147,150], CLEAR:[], TARGET:[]}[name]
    graph, prev = {}, defaultdict(set)
    calls = {}
    for pc,(nxt,op,a) in ins.items():
        assert op not in ('eijmp','ijmp','eicall','icall','rcall','reti','break')
        if op == 'ret':
            edges = []
        elif op in ('rjmp','jmp'):
            edges = [nxt+int(a[1:]) if op == 'rjmp' else int(a,0)]
        elif op.startswith('br'):
            edges = [nxt,nxt+int(a[1:])]
        elif op in ('cpse','sbrc','sbrs','sbic','sbis'):
            edges = [nxt,ins[nxt][0]]
        else:
            edges = [nxt]
        graph[pc] = edges
        for q in edges:
            assert q in ins, (name,hex(pc),hex(q))
            prev[q].add(pc)
        if op == 'call':
            for key, (first,limit) in syms.items():
                dest = int(a,0)
                assert not first < dest < limit
                if dest == first and key in (SET,READ,RELEASE):
                    calls[pc] = key

    def before(pc):
        q, = prev[pc]
        assert graph[q] == [pc]
        return q

    def args(pc):
        key = calls[pc]
        reg = {READ:22, SET:20, RELEASE:24}[key]
        # Single-predecessor block. Recover the pointer by the two actual
        # immediate operands (or the null pointer and zero duty).
        p = before(pc)
        for _ in range(7):
            _,op,a = ins[p]
            if op == 'sbci' and a == f'r{reg+1}, 0xFF':
                sub = before(p)
                assert ins[sub][1] == 'subi' and ins[sub][2].startswith(f'r{reg}, 0x')
                assert ins[before(sub)][1:] == ('movw',f'r{reg}, r28')
                offset = 256-int(ins[sub][2].split(', ')[1],0)
                assert offset in roots
                return offset
            if (op,a) == ('ldi',f'r{reg}, 0x00'):
                assert ins[before(p)][1:] == ('ldi',f'r{reg+1}, 0x00')
                if key == SET:
                    assert ins[ins[p][0]][1:] == ('ldi','r22, 0x00')
                return 0
            assert op in ('ldi','movw','mov','ld','lds','subi','sbci')
            assert a.split(',')[0] in ('r22','r24','r26','r28','r29','r30')
            if a.startswith('r22,'):
                assert key == SET and op in ('ldi','mov','lds')
            p = before(p)
        raise AssertionError((name,hex(pc)))

    events = {p:(key,args(p)) for p,key in calls.items()}
    for root in roots:
        for key in (READ,SET):
            assert list(events.values()).count((key,root)) == 1
        assert (RELEASE, root) in events.values()
    setters = {p for p,key in calls.items() if key == SET}
    assert len(setters) == {TUNE:3, MANAGE:count+3, TARGET:1, CLEAR:1}[name]
    if not roots:
        assert all(evt == (SET,0) for evt in events.values())
        return setters, 0

    # Y is SP after allocation plus a compiler-generated temporary offset.
    frame = 260 if name == TUNE else {'RF1000':140,'RF2000-X44':139}.get(board,137)
    first, = [pc for pc in ins if ins[pc][1:] == ('in','r28, 0x3d')]
    assert all(op == 'push' for pc,(_,op,_) in ins.items() if pc < first)
    prefix = [('in','r28, 0x3d'), ('in','r29, 0x3e'), ('subi',f'r28, 0x{frame%256:02X}'),
              ('sbci','r29, 0x01') if name == TUNE else ('sbc','r29, r1'),
              ('in','r0, 0x3f'), ('cli',''), ('out','0x3e, r29'),
              ('out','0x3f, r0'), ('out','0x3d, r28')]
    for expected in prefix:
        assert ins[first][1:] == expected
        first = ins[first][0]
    assert all(1 <= i <= frame-2 for i in roots)
    # Each slot moves 0 -> 1/2/3 (index, stamp H/L) -> 4 (read attempted)
    # -> optionally 5 (passed to setter) -> 6 (release). Only a fresh
    # constructor starts another iteration, even if the pointer is reused.
    states, todo = set(),[(first,0,tuple(0 for _ in roots))]
    wrote = defaultdict(set)
    while todo:
        path = todo.pop()
        if path in states:
            continue
        states.add(path)
        pc,y,slots = path
        assert len(states) < 40000 and 0 <= y <= frame
        nxt,op,a = ins[pc]
        if pc in events:
            key,pos = events[pc]
            assert not y
            if pos:
                j = roots.index(pos)
                old = slots[j]
                if key == READ:
                    assert old == 3, (name,hex(pc),pos,old)
                    new = 4
                elif key == SET:
                    assert old == 4, (name,hex(pc),pos,old)
                    new = 5
                else:
                    # An explicit release of firstSample is followed by
                    # its idempotent destructor at the end of the function.
                    assert old in (4,5) or (pos == 150 and old == 6)
                    new = 6
                slots = slots[:j]+(new,)+slots[j+1:]
        if op in ('adiw','sbiw') and a.startswith('r28,'):
            y += int(a.split(', ')[1],0) * (1 if op == 'adiw' else -1)
        elif op == 'subi' and a.startswith('r28,'):
            assert ins[nxt][1] == 'sbci' and ins[nxt][2].startswith('r29,')
            assert prev[nxt] == {pc}
            value = int(a.split(', ')[1],0) + 256*int(ins[nxt][2].split(', ')[1],0)
            y = (y-value) & 65535
        elif op == 'sbci' and a.startswith('r29,'):
            assert ins[before(pc)][1] == 'subi'
        elif a.split(',')[0] in ('r28','r29'):
            assert op == 'pop' and y == frame
        if op in ('st','std') and a.startswith('Y'):
            target,reg = a.split(', ')
            position = y + (0 if target == 'Y' else int(target.split('+')[1]))
            for j,pos in enumerate(roots):
                if not pos <= position < pos+3:
                    continue
                old = slots[j]
                wrote[pos].add(pc)
                if position == pos:
                    assert old in (0,6)
                    p = before(pc)
                    if ins[p][1] == 'sbci':
                        p = before(p)
                    assert ins[p][1] in ('adiw','subi') and ins[p][2].startswith('r28,')
                    assert ins[before(p)][1:] == ('ldi',reg+', 0xFF')
                    new = 1
                else:
                    assert reg == 'r1' and old == 3-(position-pos)
                    new = old+1
                slots = slots[:j]+(new,)+slots[j+1:]
        assert not re.search(r'(?:^| )(-Y|Y\+(?!\d))', a)
        if op == 'ret':
            assert all(x in (0,6) for x in slots)
        todo.extend((q,y,slots) for q in graph[pc])
    assert set(events) <= {pc for pc,_,_ in states}
    assert all(len(wrote[pos]) == 3 for pos in roots)
    return setters, len(states)


def controls(code, syms, board):
    def reject(k,p,op,arg):
        trial = dict(code[k])
        trial[p] = (trial[p][0],op,arg)
        try:
            verify(k,trial,syms,board)
        except AssertionError:
            return
        raise AssertionError((board,'accepted mutation',k,hex(p)))

    p, = [p for p,(_,op,a) in code[MANAGE].items()
          if op == 'call' and int(a,0) == syms[RELEASE][0]]
    reject(MANAGE,p,'call',hex(syms[CLEAR][0]))
    p, = [p for p,(_,op,a) in code[MANAGE].items() if (op,a) == ('subi','r20, 0x99')]
    reject(MANAGE,p,'subi','r20, 0x98')
    p, = [p for p,(_,op,a) in code[TUNE].items() if (op,a) == ('subi','r20, 0x6D')]
    reject(TUNE,p,'subi','r20, 0x6A')
    p, = [p for p,(_,op,a) in code[CLEAR].items() if (op,a) == ('ldi','r22, 0x00')]
    reject(CLEAR,p,'ldi','r22, 0x01')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source = Path(sys.argv[1])
    assert sha256(source.read_bytes()).hexdigest() == DIGEST
    with ZipFile(source) as z:
        for board,count in BOARDS.items():
            code,syms,all_sites = parse(z,board)
            found,states = set(),0
            for key,ins in code.items():
                hits,n = verify(key,ins,syms,board)
                found |= hits
                states += n
            assert found == all_sites
            controls(code,syms,board)
            print(board,len(found),'setter calls, 3 sample slots,',states,
                  'states, 4 controls rejected. Local frames only. releaseProof=false')
