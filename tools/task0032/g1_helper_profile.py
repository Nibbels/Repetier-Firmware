#!/usr/bin/env python3
"""Passive direct-call costs in the existing finite linked one-G1 witness.

Run the maintained checked-command replay without changing its input, CPU,
peripheral model or event order. Observe only after Foreground.boundary has
accepted an instruction. Attribute a direct helper's call instruction and
body (including RET) by intersecting its lifetime with real foreground
slices. Nested IRQ work is excluded. These are observed costs, not WCETs.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import time
from zipfile import ZipFile

PARENTS = ('MotionPlanner::prepareCheckedMove(',
           'Printer::prepareDestinationSteps(')
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                         separators=(',', ':')).encode()).hexdigest()


def file_digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(1024*1024), b''):
            h.update(data)
    return h.hexdigest()


def own(slices, start, end):
    return sum(max(0, min(b, end)-max(a, start)) for a, b in slices)


def instruction_rows(disassembly):
    # Data rows can end in ASCII words beginning with hex-looking letters.
    # Only the opcode TAB is a delimiter between bytes and a mnemonic.
    pattern = re.compile(r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+) *\t([a-z]+)\s*')
    for line in disassembly.splitlines():
        match = pattern.match(line)
        if match:
            yield int(match[1], 16), bytes.fromhex(match[2]), match[3]


def direct_target(image, pc):
    size, op, args, _ = image.code[pc]
    if op not in ('call', 'rcall'):
        return None
    target = int(args[0], 0) if op == 'call' else pc+size+int(args[0][1:])
    if target == pc+size:
        assert op == 'rcall' and args == ('.+0',)
        return None  # AVR-GCC frame allocation, not a logical subroutine.
    word = int.from_bytes(image.flash[pc:pc+2], 'little')
    if op == 'call':
        assert size == 4 and word & 0xfe0e == 0x940e
        encoded = (((word & 0x1f0) << 13) | ((word & 1) << 16) |
                   int.from_bytes(image.flash[pc+2:pc+4], 'little'))*2
    else:
        assert size == 2 and word & 0xf000 == 0xd000
        offset = word & 0xfff
        if offset & 0x800:
            offset -= 0x1000
        encoded = pc+2+offset*2
    assert encoded == target and target in image.code, (hex(pc), op, target, encoded)
    return target


class DirectHelpers:
    """Independent passive caller/stack witness for the two named parents."""
    def __init__(self, foreground):
        self.fg = foreground
        self.c = foreground.c
        self.image = self.c.img
        self.specs = {}
        for kind in PARENTS:
            matches = [(name, pc) for name, pc in self.image.symbols.items()
                       if name.startswith(kind) and pc < 0x40000 and self.image.sizes[name]]
            name, pc = matches[0] if len(matches) == 1 else (None, None)
            assert name is not None, (kind, matches)
            self.specs[pc] = (kind, name, pc+self.image.sizes[name])
        self.parents = []
        self.active = []
        self.pending = None
        self.child = None

    def boundary(self, pc):
        c = self.c
        assert pc in self.image._helperAuthenticatedCode, ('unverified executed opcode', hex(pc))
        now = self.fg.clock.now()
        frames = tuple(c.return_stack)
        if self.child is not None:
            call = self.child
            if pc == call['returnPc'] and len(frames) == len(call['_frames']):
                assert frames == call['_frames'] and c.sp == call['callerSp']
                call.update(end=now, returnedDepth=len(frames), returnedSp=c.sp,
                            callerRestored=True, returnedR22To25Hex=bytes(c.r[22:26]).hex())
                self.child = None
        if self.pending is not None:
            call = self.pending
            assert self.child is None
            assert pc == call['target'] and frames == call['_frames']+(call['returnPc'],)
            assert c.sp == call['callerSp']-3
            assert bytes(c.r[18:26]).hex() == call['argumentR18To25Hex']
            call.update(entry=now, entrySp=c.sp, entryDepth=len(frames))
            self.pending = None
            self.child = call
        while self.active:
            parent = self.active[-1]
            if pc != parent['returnPc'] or len(frames) != len(parent['_callerFrames']):
                break
            assert frames == parent['_callerFrames'] and c.sp == parent['callerSp']
            assert self.child is None and self.pending is None
            parent.update(end=now, returnedSp=c.sp, returnedDepth=len(frames),
                          callerRestored=True)
            self.active.pop()
        if pc in self.specs:
            # A same-frame backward branch is not another function call.
            if not any(p['_frames'] == frames and p['address'] == pc for p in self.active):
                kind, name, end = self.specs[pc]
                assert frames
                parent = dict(kind=kind, function=name, address=pc, functionEnd=end,
                              start=now, entrySp=c.sp, entryDepth=len(frames),
                              callerSp=c.sp+3, returnPc=frames[-1],
                              _frames=frames, _callerFrames=frames[:-1], helpers=[])
                self.parents.append(parent)
                self.active.append(parent)
        if not self.active or self.child is not None:
            return
        parent = self.active[-1]
        if not (parent['address'] <= pc < parent['functionEnd'] and frames == parent['_frames']):
            return
        target = direct_target(self.image, pc)
        if target is None:
            return
        assert self.pending is None
        size, op, _, _ = self.image.code[pc]
        name = self.image.labels.get(target)
        assert name is not None, ('unlabelled direct helper', hex(pc), hex(target))
        call = dict(callSite=pc, opcode=op, target=target, function=name,
                    start=now, returnPc=pc+size, callerSp=c.sp,
                    callerDepth=len(frames), argumentR18To25Hex=bytes(c.r[18:26]).hex(),
                    _frames=frames)
        parent['helpers'].append(call)
        self.pending = call

    def report(self, row):
        from g1_cost_partition import partition_case
        assert self.fg.finished and not self.active and self.pending is self.child is None
        slices = row['actualForeground']['foregroundSlices']
        assert list(map(tuple, slices)) == self.fg.slices
        assert Counter(p['kind'] for p in self.parents) == {
            PARENTS[0]: 1, PARENTS[1]: 3}
        partition = partition_case(row, detailed=True)
        totals = Counter()
        observed = row['actualPlanner']['completedCalls']
        parents = []
        for parent in self.parents:
            matches = [p for p in observed if p['kind'] == parent['kind'] and
                       p['start'] == parent['start']]
            expected, = matches
            # The original observer can close a call before suspending at
            # its return PC. Our post-boundary witness may resume later;
            # any such difference must contain zero foreground work.
            assert expected['end'] <= parent['end']
            assert own(slices, expected['end'], parent['end']) == 0
            inclusive = own(slices, parent['start'], parent['end'])
            assert inclusive == expected['ownBodyCycles']
            calls = []
            for call in parent['helpers']:
                assert call['callerRestored'] and parent['start'] <= call['start'] < call['entry'] < call['end'] <= parent['end']
                dispatch = own(slices, call['start'], call['entry'])
                body = own(slices, call['entry'], call['end'])
                assert dispatch == (5 if call['opcode'] == 'call' else 4)
                assert body >= 5
                calls.append({k: v for k, v in call.items() if not k.startswith('_')} |
                             dict(callOwnCycles=dispatch, bodyOwnCycles=body,
                                  chargedOwnCycles=dispatch+body))
            assert all(a['end'] <= b['start'] for a, b in zip(calls, calls[1:]))
            helpers = sum(c['chargedOwnCycles'] for c in calls)
            residual = inclusive-helpers
            assert residual >= 0
            divisions = {}
            for call in calls:
                if call['function'] == '__divsf3':
                    key = call['argumentR18To25Hex'], call['returnedR22To25Hex']
                    divisions.setdefault(key, []).append(call)
            repeated = [dict(argumentR18To25Hex=key[0], returnedR22To25Hex=key[1],
                             callSites=[c['callSite'] for c in rows],
                             chargedOwnCycles=[c['chargedOwnCycles'] for c in rows])
                        for key, rows in divisions.items() if len(rows) > 1]
            totals[parent['kind']] += inclusive
            parents.append({k: v for k, v in parent.items()
                            if not k.startswith('_') and k != 'helpers'} |
                           dict(ownCycles=inclusive, helperOwnCycles=helpers,
                                residualOwnCycles=residual, helpers=calls,
                                repeatedFloatDivisions=repeated))
        for kind in PARENTS:
            assert totals[kind] == partition['exclusiveObservedCycles'][kind]
        by_site = {}
        for parent in parents:
            for call in parent['helpers']:
                key = (parent['kind'], call['callSite'], call['function'])
                bucket = by_site.setdefault(key, dict(parent=parent['kind'],
                    callSite=call['callSite'], function=call['function'], calls=0,
                    callOwnCycles=0, bodyOwnCycles=0, chargedOwnCycles=0))
                bucket['calls'] += 1
                for field in ('callOwnCycles', 'bodyOwnCycles', 'chargedOwnCycles'):
                    bucket[field] += call[field]
        case, ads_order, tx_order = case_key(row)
        return dict(case=case, adsStatusOrder=ads_order, txStoreOrder=tx_order,
                    originalRowSha256=digest(row), partition=partition,
                    parents=parents, helperSites=sorted(by_site.values(),
                        key=lambda r: (-r['chargedOwnCycles'], r['callSite'])),
                    releaseProof=False)


@contextmanager
def observe_helpers():
    from foreground_fixture import Foreground
    original = Foreground.boundary
    observers = []
    def boundary(fg, pc):
        original(fg, pc)  # Can suspend; never observe an unexecuted boundary.
        observer = getattr(fg, '_g1HelperObserver', None)
        if observer is None:
            observer = DirectHelpers(fg)
            fg._g1HelperObserver = observer
            observers.append(observer)
        observer.boundary(pc)
    Foreground.boundary = boundary
    try:
        yield observers
    finally:
        Foreground.boundary = original


def case_key(row):
    from g1_cost_partition import status_axis
    tx = (row['actualTx'].get('emptyCompletionStore') or {}).get('order')
    return row['commandCase'], status_axis(row)[0], tx


def original_cases(archive, board):
    """Read only two board groups from the large report, not its whole JSON."""
    groups = {'jointPlannerCases', 'jointPlannerExtrusionCases'}
    current = None
    selected = None
    chunks = []
    result = []
    with ZipFile(archive) as z, z.open('task0032/linked-advance-debt.json') as f:
        for line in f:
            if selected is not None:
                chunks.append(line)
                if re.match(rb'^      \],?\s*$', line):
                    raw = b''.join(chunks).rstrip().rstrip(b',')
                    rows = json.loads(raw)
                    result.extend(r for r in rows if r['actualCommands']['mode'] == 'binary-v2')
                    groups.remove(selected)
                    chunks = []
                    selected = None
                    if not groups:
                        break
                continue
            match = re.match(rb'^    "([^"]+)": \{\s*$', line)
            if match:
                current = match[1].decode()
            if current == board:
                match = re.match(rb'^      "([^"]+)": \[\s*$', line)
                if match and match[1].decode() in groups:
                    selected = match[1].decode()
                    chunks = [b'[\n']
    assert not groups and len(result) >= 3, (board, groups, len(result))
    keyed = {case_key(r): digest(r) for r in result}
    assert len(keyed) == len(result), 'duplicate canonical case, ADS and TX order'
    return keyed


def authenticate_image(archive, board, image, summary, evidence):
    with ZipFile(archive) as z:
        elf = z.read(board+'/build/Repetier.ino.elf')
        assert hashlib.sha256(elf).hexdigest() == summary['targets'][board]['elf_sha256']
        assert elf == (evidence/board/'build/Repetier.ino.elf').read_bytes()
        assert elf[:6] == b'\x7fELF\x01\x01'
        header = struct.unpack_from('<16sHHIIIIIHHHHHH', elf)
        sections = [struct.unpack_from('<IIIIIIIIII', elf, header[6]+i*header[11])
                    for i in range(header[12])]
        names = sections[header[13]]
        strings = elf[names[4]:names[4]+names[5]]
        text, = [s for s in sections if strings[s[0]:].split(b'\0', 1)[0] == b'.text']
        assert bytes(image.flash[text[3]:text[3]+text[5]]) == elf[text[4]:text[4]+text[5]]
        verified = set()
        for pc, raw, op in instruction_rows(z.read(board+'/disassembly.txt').decode()):
            if text[3] <= pc < text[3]+text[5]:
                assert pc in image.code and len(raw) in (2, 4)
                assert image.code[pc][:2] == (len(raw), op)
                assert bytes(image.flash[pc:pc+len(raw)]) == raw
                assert pc not in verified
                verified.add(pc)
        assert verified
        image._helperAuthenticatedCode = verified
    return dict(elfSha256=summary['targets'][board]['elf_sha256'],
                authenticatedInstructionCount=len(verified), elfTextMatchesHex=True,
                dwarfLayouts='same required foreground/DMS/command/planner layouts as replay_board')


def replay_board(evidence, archive, board, summary):
    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location('g1_helper_debt', here/'advance-debt-linked.py')
    debt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(debt)
    el = debt.load_energy()
    mod = el.load_interpreter(evidence)
    from foreground_fixture import required_layout
    from dms_foreground import required_layout as dms_layout
    from command_foreground import required_layout as command_layout
    from planner_foreground import required_layout as planner_layout
    from nested_e_linked import replay_checked_commands
    el.original_layout(evidence/board/'build/Repetier.ino.elf',
                       {**required_layout(board), **dms_layout(), **command_layout(), **planner_layout()})
    image = mod.Image(archive, board)
    provenance = authenticate_image(archive, board, image, summary, evidence)
    irq = json.loads((evidence/'task0032/irq-cpu.json').read_text())
    transport = json.loads((evidence/'task0032/linked-transport.json').read_text())
    assert irq['testedMerge'] == transport['candidate_sha'] == summary['sha']
    board_irq = irq['boards'][board]
    board_transport = transport['boards'][board]
    assert board_irq['17']['conditionalOwnCpuBudget']['elfSha256'] == provenance['elfSha256']
    assert board_transport['elf_sha256'] == provenance['elfSha256']
    original = original_cases(archive, board)
    result = []
    for extrusion, order in ((0, 'reject'), (4, 'cancel-old-match'), (4, 'retain-old-match')):
        print(f'{board}: canonical Binary V2 E={extrusion}, old equality={order}', flush=True)
        with observe_helpers() as observers:
            rows = replay_checked_commands(mod, image, board_irq, board_transport, True,
                    planner_e_steps=extrusion, command_start=1936000,
                    e_old_equality=order, command_modes=('binary-v2',))
        successful = [o for o in observers if o.fg.finished]
        assert len(successful) == len(rows)
        for observer, row in zip(successful, rows):
            key = case_key(row)
            assert digest(row) == original.pop(key), ('passive observer changed canonical row', key)
            report = observer.report(row)
            report['canonicalRowIdentical'] = True
            result.append(report)
            print(f'{board}: PASS {key}, disjoint own={report["partition"]["observedDisjointOwnCycles"]}', flush=True)
    assert not original
    return dict(provenance=provenance, cases=result, releaseProof=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--archive-sha256', required=True)
    parser.add_argument('--tested-sha', required=True)
    parser.add_argument('--board', choices=BOARDS, default='RF1000')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.unlink(missing_ok=True)
    started = time.monotonic()
    assert file_digest(args.archive) == args.archive_sha256
    with ZipFile(args.archive) as z:
        summary = json.loads(z.read('summary.json'))
    assert summary['sha'] == args.tested_sha and not summary['failures']
    assert summary == json.loads((args.evidence/'summary.json').read_text())
    result = dict(testedSha=args.tested_sha, archiveSha256=args.archive_sha256,
                  board=args.board, releaseProof=False, scope=__doc__,
                  result=replay_board(args.evidence, args.archive, args.board, summary))
    result['elapsedSeconds'] = time.monotonic()-started
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(f'PASS {args.board}; {result["elapsedSeconds"]:.1f}s; report {args.output}', flush=True)


if __name__ == '__main__':
    main()
