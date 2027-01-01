"""X44 #3000 / #1436. Replay the two protected planning decisions on the linked program.

Run as parallel.c.planner_guard c48c392c 3000.zip 1436.zip. Prepared slots,
one optional retirement at a chosen instruction boundary, no peripheral time.
"""
from hashlib import sha256
from heapq import heappop, heappush
import json
from pathlib import Path
import runpy
from struct import pack_into
import sys
from unittest.mock import patch

FLOOR = (73, 584, 19)
COUNT = 0x168f
READ1, READ2 = 0x170ee, 0x175e4
TIMER = 0x28484
GUARDS = (READ1, 0x170f2, READ2, 0x175e8, 0x175ec, 0x17600, 0x17604, 0x171f4)
PROBES = GUARDS + (0x170ec, 0x17146, 0x175e2, 0x175fe, 0x171a2)
BEFORE1, BEFORE2, AFTER2 = 0x170ec, 0x175e2, 0x171a2


def program_floor(img):
    """Shortest paths in updateLookahead itself. No helper body credit."""
    from edge_floor import clocks
    name, = [s for s in img.symbols if 'MotionPlanner::updateLookahead(' in s]
    entry = img.symbols[name]
    assert (entry, img.sizes[name]) == (0x17092, 0x574)
    code = {pc: row[:3] for pc,row in img.code.items() if entry <= pc < entry+img.sizes[name]}
    assert code[READ1][1] == code[READ2][1] == 'lds'
    assert code[0x175fc][1:] == ('out', ('0x3f','r25'))

    def walk(start, stop):
        todo, seen = [(0,start)], set()
        while todo:
            elapsed, pc = heappop(todo)
            if pc == stop:
                return elapsed
            if pc in seen:
                continue
            seen.add(pc)
            size, op, args = code[pc]
            nxt = pc+size
            if op == 'ret':
                continue
            if op in ('sbrc','sbrs','cpse'):
                edges = [nxt, nxt+code[nxt][0]]
            elif op == 'rjmp' or op.startswith('br'):
                assert args[-1].startswith('.')
                edges = [nxt+int(args[-1][1:])]
                if op != 'rjmp':
                    edges.append(nxt)
            else:
                # The linked routine contains ordinary CALLs only. Charge
                # the instruction, omitting both helper and return costs.
                assert op not in ('jmp','ijmp','eijmp','rcall','icall','eicall')
                edges = [nxt]
            for dest in edges:
                cost = 1 if op == 'clt' else clocks(code, pc, dest)
                heappush(todo, (elapsed+cost,dest))
        raise AssertionError('missing planner path')

    first, between = walk(entry, READ1), walk(READ1, READ2)
    accepted = walk(READ2, 0x175ec) + walk(0x175ec, 0x175fe)
    assert (first, between, accepted) == FLOOR
    return dict(first=first, between=between, accepted=accepted,
                total=first+between+accepted)


def prepared(cpu, index):
    # Synthetic preflighted X+ E+ moves. Differing step totals disallow
    # repeat compression. No supply or segment-preparation timing claim.
    base = cpu.img.addr('PrintLine::queue')
    assert base + 40*65 + 4 == COUNT
    cpu.sreg = 128
    cpu.setpair(24, base)
    cpu.put(COUNT, 3)
    cpu.put(COUNT-1, index)
    cpu.put(COUNT-2, (index-3) % 40)
    cpu.put(COUNT-4, base+65*((index-3) % 40), 2)
    cpu.symput('Printer::extrusionOutput', 1, 1, 15)
    for i, steps in enumerate((152.38, 152.38, 1280, 280)):
        pack_into('<f', cpu.mem, cpu.img.addr('Printer::axisMMPerSteps_')+4*i, 1/steps)
    for name,value in (('Printer::maxXYJerk_', 10), ('Extruder::motionJerk_', 12)):
        pack_into('<f', cpu.mem, cpu.img.addr(name), value)
    old, new = (base + 65*(j % 40) for j in (index-1, index))
    for ptr,n,flags in ((old,80,0x8d), (new,79,8)):
        pack_into('<4B4I7fI4HIB', cpu.mem, ptr, flags, 0, 0, 0x99, n, 0, 0, 4,
                  98, 98, 0, 0, 98*152.38*4/(280*n), 1/98, n/152.38,
                  228570, 14934, 0, 0, 66, n, 0)
    return old, new


def case(img, Cpu, index, at):
    cpu = Cpu(img)
    old, new = prepared(cpu, index)
    seen, removed = {}, []
    original = img.code

    class Worker(Cpu):
        def write(self, addr, value):
            if addr == COUNT:
                removed.append((self.pc, self.flag(7), value))
            super().write(addr, value)

    class Observer:
        def __getitem__(self, pc):
            if pc in PROBES:
                assert pc not in seen
                if pc == at:
                    # Only the queue state crosses this prepared boundary.
                    # Run the real retirement on a separate register file.
                    assert cpu.flag(7) and cpu.get(COUNT) == 3
                    worker = Worker(img)
                    worker.mem[:] = cpu.mem
                    worker.run(img.find('MoveQueue::retireFront('))
                    assert removed == [(TIMER, 0, 2)]
                    assert worker.get(COUNT) == 2 and worker.get(COUNT-4, 2) == 0
                    cpu.mem[COUNT-4:COUNT+1] = worker.mem[COUNT-4:COUNT+1]
                seen[pc] = (cpu.cy, cpu.flag(7), cpu.get(COUNT), cpu.r[24], cpu.pair(18),
                            cpu.get(new+54, 2))
            return original[pc]

    with patch.object(img, 'code', Observer()):
        cpu.run(img.find('MotionPlanner::updateLookahead('))
    assert cpu.flag(7) and (at is None or at in seen)
    assert cpu.get(COUNT) == (3 if at is None else 2)
    assert seen[READ1][0] == seen[BEFORE1][0]+1 and seen[BEFORE1][1]
    assert seen[READ1][2] == (2 if at == BEFORE1 else 3)
    assert all(not seen[pc][1] for pc in GUARDS if pc in seen)
    for read, cmp in ((READ1, 0x170f2), (READ2, 0x175e8)):
        if read in seen:
            assert seen[cmp][0] == seen[read][0]+2 and seen[cmp][3] == seen[read][2]
    selected = tuple(pc for pc in seen if pc in GUARDS)
    if at == BEFORE1:
        assert selected == (READ1, 0x170f2, 0x171f4)
        assert seen[0x171f4][0]-seen[READ1][0] == 6
        result = 'first'
        elapsed = seen[0x17146][0]-seen[READ1][0]
        assert seen[0x17146][1] and elapsed == 14
    else:
        assert seen[READ1][0] >= FLOOR[0] and seen[READ2][0]-seen[READ1][0] >= FLOOR[1]
        assert seen[READ2][0] == seen[BEFORE2][0]+1 and seen[BEFORE2][1]
        assert seen[READ2][2] == (2 if at == BEFORE2 else 3)
        assert seen[READ2][4] > 0 and seen[READ2][5] > 0
        assert seen[0x175fe][1]
        elapsed = seen[0x175fe][0]-seen[READ2][0]
        if at == BEFORE2:
            assert selected == (READ1, 0x170f2, READ2, 0x175e8, 0x17600, 0x17604)
            assert seen[0x17600][0]-seen[READ2][0] == 5 and not seen[0x17604][5]
            assert elapsed == 12
            result = 'second'
        else:
            assert selected == (READ1, 0x170f2, READ2, 0x175e8, 0x175ec)
            assert seen[0x175ec][0]-seen[READ2][0] == 4 and elapsed == 19
            assert cpu.get(old+56, 2) == seen[READ2][4] and cpu.get(new+54, 2) == seen[READ2][5]
            result = 'pair'
    assert bool(cpu.get(old)&2) == bool(cpu.get(old+56, 2)) == bool(cpu.get(new+54, 2)) == (result == 'pair')
    assert cpu.get(new) == 13
    return dict(result=result, depth=cpu.get(COUNT), toRestore=elapsed,
                exit=cpu.get(old+56, 2), entry=cpu.get(new+54, 2))


def replay(root, arduino, native):
    from solo_pair_audit_watchdog_3000 import ARDUINO, NATIVE
    script = root/'tools/avr-motion-diagnostics/linked_motion.py'
    assert sha256(script.read_bytes()).hexdigest() == 'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e'
    linked = runpy.run_path(str(script))
    reports, floors = [], []
    for path, digest in ((arduino, ARDUINO), (native, NATIVE)):
        assert sha256(path.read_bytes()).hexdigest() == digest
        img = linked['Image'](path, 'RF2000-X44')
        floors.append(program_floor(img))
        for index in (0, 1, 2, 3, 39):
            reports.append([case(img, linked['CPU'], index, mark)
                            for mark in (BEFORE1, BEFORE2, AFTER2, None)])
    assert all(r == reports[0] for r in reports)
    assert floors[0] == floors[1]
    return dict(cases=len(reports)*4, outcomes=reports[0], floor=floors[0], releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    print(json.dumps(replay(*map(Path, sys.argv[1:])), sort_keys=True))
