"""Finite Task0043 branches in the actual linked Timer1, not a WCET model.

Reuse the admitted slot/AVR interpreter and its independent GPIO/energy
checks. These additional warm snapshots declare minimum/observation
prehistory; they do not simulate ADC, thermal admission or a complete job.
The separate unpruned same-image CFG remains the conditional upper bound.
"""
import hashlib
import json
import math
import re
import struct
from pathlib import Path

import printline_layout as pl
from advance_chain_linked import MotionPathCharge


CONTROL = 'Printer::senseOffsetControl'
MINIMUM = 'Printer::senseOffsetMinimum'
OUTPUT = 'Printer::extrusionOutput'
CONTROL_LAYOUT = (26, {
    'thresholdDigits_': 0, 'maxMicrometers_': 2, 'storedDigits_': 4,
    'observation_': 6, 'evidence_': 7, 'positiveSteps_': 8,
    'inLearningRange_': 9, 'zStage_': 10, 'expectedOffset_': 11,
    'settledAt_': 15, 'sum_': 19, 'previousAverage_': 23, 'count_': 25})
MINIMUM_LAYOUT = (10, {'minimum_': 0, 'oneMillimeter_': 4,
                       'resetPending_': 8, 'unused_': 9})
IDLE, COLLECTING, PREPARED, REVOKED = range(4)
DIRTY, INTERRUPTED, COUNTING, SUBMITTED, CONFIRMED = 1, 2, 4, 8, 16
OPEN = 4
READY, EXTRUDING, TAG = 1, 8, 32


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_binding(evidence, board, dwarf_layout, img):
    folder = Path(evidence) / board / 'build'
    names = ('SenseOffsetControl.h', 'SenseOffsetMinimum.h', 'StepExecutor.cpp',
             'Motion.h', 'ExtrusionOutput.h', 'XYMotion.h', 'HAL.cpp')
    raw = {name: (folder / 'sketch' / name).read_bytes() for name in names}
    source = {name: re.sub(r'^#line .*\n', '', data.decode(), flags=re.M)
              for name, data in raw.items()}
    anchors = {
        'SenseOffsetControl.h': (
            'enum class Observation : uint8_t { Idle, Collecting, Prepared, Revoked };',
            'enum Evidence : uint8_t { NumericDirty = 1, CallInterrupted = 2, Counting = 4, Submitted = 8, Confirmed = 16 };',
            'enum class ZStage : uint8_t { Editing, Publish, Apply, Fresh, Open };',
            'if ((evidence_ & Counting) && positiveSteps_ != UINT8_MAX) ++positiveSteps_;'),
        'SenseOffsetMinimum.h': ('constexpr uint8_t FLAG_JOIN_FIRST_LAYER = 32;',
            'minimum_=executedZ;resetPending_=true;return Change::Lower;',
            'return !resetPending_&&minimum_>0&&z==minimum_&&candidate(move)&&move->primaryAxis<=Y_AXIS;'),
        'Motion.h': ('constexpr int FLAG_JOIN_EXTRUDING = 8;',
                     'constexpr int FLAG_JOIN_STEP_PROFILE_READY = 1;'),
        'StepExecutor.cpp': ('void StepExecutor::initializeQueuedPath(PrintLine& move)',
            'Printer::senseOffsetControl.positiveBaseStepLocked();',
            'const fast8_t max_loops = 1;',
            'if (directionOwner != DirectionOwner::Direct) {'),
    }
    for name, required in anchors.items():
        for text in required:
            assert source[name].count(text) == 1, (board, name, 'unreviewed observer ABI/source', text)
    layouts = dwarf_layout(folder / 'Repetier.ino.elf', {
        'SenseOffsetControl': CONTROL_LAYOUT, 'FirstModelLayer': MINIMUM_LAYOUT})
    assert img.sizes[CONTROL] == CONTROL_LAYOUT[0]
    assert img.sizes[MINIMUM] == MINIMUM_LAYOUT[0]
    return dict(elfSha256=sha((folder / 'Repetier.ino.elf').read_bytes()),
        stagedSourceSha256={n: sha(v) for n, v in raw.items()},
        normalizedSourceSha256={n: sha(v.encode()) for n, v in source.items()},
        dwarf=layouts)


def snapshot(c):
    owner, minimum = c.img.addr(CONTROL), c.img.addr(MINIMUM)
    return dict(observation=c.get(owner+6), evidence=c.get(owner+7),
        positiveSteps=c.get(owner+8), learning=c.get(owner+9), zStage=c.get(owner+10),
        minimum=c.get(minimum, 4, signed=True), oneMillimeter=c.get(minimum+4, 4),
        resetPending=c.get(minimum+8), unusedOpening=c.get(minimum+9),
        numericHex=bytes(c.mem[owner+19:owner+26]).hex(),
        limitsHex=bytes(c.mem[owner:owner+6]).hex(),
        offsetHex=bytes(c.mem[c.img.addr('Printer::zOffset'):c.img.addr('Printer::zOffset')+14]).hex())


def seed_observation(c, phase=COLLECTING, count=17, counting=True):
    owner = c.img.addr(CONTROL)
    c.put(owner+6, phase)
    if phase == PREPARED:
        assert not counting
        evidence = 0  # finish closes the aperture before numeric work/prepare.
    elif phase == COLLECTING:
        evidence = SUBMITTED | CONFIRMED | (COUNTING if counting else 0)
    else:
        evidence = DIRTY | INTERRUPTED
    c.put(owner+7, evidence)
    c.put(owner+8, count)
    c.put(owner+9, int(phase in (COLLECTING, PREPARED)))
    c.put(owner+10, OPEN)
    # Prepared follows a completed ten-conversion decision and retains half;
    # Collecting/just-Revoked still holds eight. No numeric work runs in IRQ.
    c.put(owner+19, 45000 if phase == PREPARED else 72000, 4)
    c.put(owner+23, 9000 if phase == PREPARED else 0, 2)
    c.put(owner+25, 5 if phase == PREPARED else 8)


def seed_minimum(c, height=None):
    scale = struct.unpack('<f', bytes(c.mem[c.img.addr('Printer::axisStepsPerMM_')+8:
                                           c.img.addr('Printer::axisStepsPerMM_')+12]))[0]
    assert math.isfinite(scale) and 4 < scale < 100000
    one_mm = math.ceil(scale)
    z = one_mm // 3
    minimum = c.img.addr(MINIMUM)
    c.put(minimum, z if height is None else height, 4)
    c.put(minimum+4, one_mm, 4)
    c.put(minimum+8, 0)
    c.put(minimum+9, 0)
    c.symput('Printer::zMotion', z, 4, 0)
    c.symput('Printer::zMotion', z, 4, 4)
    c.symput('Printer::zMotion', 0, 4, 12)
    c.symput('Printer::zMotion', 0, 4, 16)
    c.symput('Printer::zMotion', 1, 1, 42)
    return z, one_mm


def queued(mod, img, delta=(100, 61, 0, 23), remaining=100):
    c, _, move, errors, offset = mod.setup(img, owner=1, delta=delta,
        rate=5000, n=1, phase='cruise', advance=False, ratio=0, zcor=0,
        remaining=remaining)
    assert offset == pl.SLOT_SIZE-103 and img.sizes['PrintLine::queue'] == pl.QUEUE_SIZE
    c.put(move, READY | 2 | 4 | EXTRUDING | TAG)
    c.put(move+pl.ACCELERATION, 228570, 4)
    c.put(move+pl.ADVANCE, 0, 2)
    c.symput('motorWake', 31, 1, 4)
    c.symput('motorWake', 31, 1, 5)
    c.symput('stepperWait', 0, 4)
    c.symput('StepExecutor::queuedCadenceScale', 65535, 2)
    c.symput('StepExecutor::queuedExitEnergy', 0, 4)
    clock = img.addr('StepExecutor::stepClocks')+11
    c.put(clock, 25000000, 4)
    c.put(clock+4, (25000000+457140-1)//457140, 4)
    c.put(clock+8, 5000, 2)
    c.put(clock+10, 0)
    seed_minimum(c)
    return c, move, errors


def function_range(img, token):
    name, = [name for name in img.symbols if token in name and img.sizes[name]
             and img.symbols[name] < 0x40000]
    return name, img.symbols[name], img.symbols[name]+img.sizes[name]


def run_vector(c, linked, charge, name, required):
    before = snapshot(c)
    owner, minimum = c.img.addr(CONTROL), c.img.addr(MINIMUM)
    reads, writes = [], []
    original_read, original_write, original_boundary = c.read, c.write, c.boundary
    instruction_pc = None

    def boundary(pc):
        nonlocal instruction_pc
        original_boundary(pc)
        instruction_pc = pc

    def field(address):
        if owner <= address < owner+CONTROL_LAYOUT[0]:
            return 'control', address-owner
        if minimum <= address < minimum+MINIMUM_LAYOUT[0]:
            return 'minimum', address-minimum
        return None

    def read(address):
        value = original_read(address)
        key = field(address)
        if key:
            reads.append((key[0], key[1], value, instruction_pc))
        return value

    def write(address, value):
        key = field(address)
        if key:
            assert not c.flag(7), (name, 'unmasked observer store', key, hex(instruction_pc))
            assert c.img.code[instruction_pc][1] in ('st', 'sts', 'std'), (name, 'not actual SRAM store', hex(instruction_pc))
            writes.append(dict(owner=key[0], offset=key[1], value=value,
                               pc=hex(instruction_pc), opcode=c.img.code[instruction_pc][1]))
        original_write(address, value)

    c.read, c.write, c.boundary = read, write, boundary
    c.timeline = []; c.edges = []; c.calls = []; c.timer_writes = []
    c.cy = 5; c.timer_live = True; c.sreg = 0; c.mem[0x6f] = 2
    c.timer0_phase = 0; c.timer0_reads = 0; c.timer0_flag_cleared_at_wrap = 0
    try:
        c.run(17*4)
    finally:
        c.read, c.write, c.boundary = original_read, original_write, original_boundary
    assert c.sp == 0x21ff and not c.return_stack
    assert all(not enabled or not ocie for _, pc, enabled, ocie, _, _ in c.timeline
               if pc != 0x3fffe)  # RETI's returned sentinel is outside Timer1.
    visited = {pc for _, pc, *_ in c.timeline}
    reached = {}
    for token in required:
        symbol, start, end = function_range(c.img, token)
        assert start in visited, (name, 'required actual writer path skipped', symbol)
        reached[symbol] = dict(start=hex(start), end=hex(end),
            visitedInstructions=sum(start <= pc < end for _, pc, *_ in c.timeline))
    after = snapshot(c)
    assert all(before[k] == after[k] for k in ('numericHex', 'limitsHex', 'offsetHex')), (
        name, 'ISR changed foreground numeric/settings/S state', before, after)
    paths, own_upper, blocked_upper = charge.classify(c.timeline, c.cy)
    windows = linked.lt.windows(c.timeline, c.cy)
    raw_mask_sum = sum(b-a for a, b in windows)
    assert raw_mask_sum <= blocked_upper, (name, 'raw I=0 subset exceeds blocked CFG bound',
                                           raw_mask_sum, blocked_upper)
    counts = {}
    for pin in ('X', 'Y', 'Z', 'E0', 'E1'):
        edges = [(v, t) for p, v, t in c.edges if p == pin]
        assert [v for v, _ in edges] == [1, 0]*(len(edges)//2), (name, pin, edges)
        assert all(edges[i+1][1]-edges[i][1] >= 31 for i in range(0, len(edges), 2))
        counts[pin] = len(edges)//2
    row = dict(case=name, ownCycles=c.cy, stackBytes=0x21ff-c.minsp,
        maximumObservedMaskCycles=max((b-a for a, b in windows), default=0),
        observedRawMaskSumCycles=raw_mask_sum,
        maskScope='Raw I=0 instruction intervals only; excludes enabling/admission delay and is not an interrupt response bound.',
        maskIntervals=windows, visitedLinkedWork=paths,
        conditionalCfgOwnUpperIncludingEntry=own_upper,
        conditionalCfgBlockedUpperIncludingEntry=blocked_upper,
        requiredFunctions=reached, before=before, after=after,
        observerReads=[dict(owner=o, offset=f, value=v, pc=hex(pc)) for o, f, v, pc in reads],
        observerStores=writes, physicalPulses=counts,
        nextTop=c.get(0x88, 2), releaseProof=False)
    return row


def stores(row, owner, offset):
    return [s for s in row['observerStores'] if s['owner'] == owner and s['offset'] == offset]


def revoked(row, count=1):
    assert row['after']['observation'] == REVOKED, (row['case'], 'old authority survived')
    assert row['after']['evidence'] == DIRTY | INTERRUPTED
    assert row['after']['learning'] == 0
    assert len(stores(row, 'control', 7)) >= count, (row['case'], 'actual revocation store skipped')


def measure(linked, mod, img, evidence, *, dwarf_layout):
    binding = source_binding(evidence, img.board, dwarf_layout, img)
    irq = json.loads((Path(evidence)/'task0032/irq-cpu.json').read_text())
    proof = irq['boards'][img.board]['17']['conditionalOwnCpuBudget']
    assert proof['elfSha256'] == binding['elfSha256'], 'observer costs require the exact candidate CFG'
    charge = MotionPathCharge(irq['boards'][img.board])
    rows = []
    activation = 'StepExecutor::initializeQueuedPath('
    queue_path = 'StepExecutor::performMove<(unsigned char)1>'

    for kind in ('first', 'one-step-lower', 'higher-revoke'):
        delta = (1, 0, 0, 1) if kind == 'one-step-lower' else (24, 7, 0, 3)
        c, move, _ = queued(mod, img, delta, max(delta))
        z, one_mm = seed_minimum(c)
        old = 0 if kind == 'first' else one_mm//2 if kind == 'one-step-lower' else one_mm//4
        c.symput(MINIMUM, old, 4)
        if kind != 'first':
            seed_observation(c, PREPARED, counting=False)
        c.put(move+pl.V_START, 0, 2); c.put(move+pl.V_END, 0, 2)
        c.put(move+pl.QUEUE_METADATA, 0, 2)
        c.symput('StepExecutor::directionOwner', 0)
        c.symput('StepExecutor::queuedRate', 0, 2)
        row = run_vector(c, linked, charge, 'minimum-'+kind, (activation,))
        assert not any(row['physicalPulses'].values())
        assert c.get(move+pl.REMAINING, 4) == max(delta)
        if kind == 'first':
            assert row['after']['minimum'] == z and row['after']['resetPending'] == 0
            assert row['after']['observation'] == IDLE
            assert not stores(row, 'control', 7)
        elif kind == 'one-step-lower':
            assert row['after']['minimum'] == z and row['after']['resetPending'] == 1
            revoked(row, 2)  # Lower and then resetPending's failed continuation.
        else:
            assert row['after']['minimum'] == old and row['after']['resetPending'] == 0
            revoked(row)
        rows.append(row)

    for zero in (False, True):
        c, move, _ = queued(mod, img, (12, 24, 0, 2), 0)
        other, src, _ = queued(mod, img, (24, 23, 0, 2), 24)
        next_move = move+pl.SLOT_SIZE
        c.mem[next_move:next_move+pl.SLOT_SIZE] = other.mem[src:src+pl.SLOT_SIZE]
        q = move+pl.QUEUE_METADATA
        c.put(q+3, 2); c.put(q+4, 2)
        end = 1700
        entry = int(end*math.hypot(12, 24)/math.hypot(24, 23))
        assert 0 < entry < end
        c.put(move+pl.V_END, end, 2)
        c.put(next_move+pl.V_START, entry, 2); c.put(next_move+pl.V_END, 0, 2)
        c.symput('StepExecutor::queuedExitEnergy', end*end, 4)
        c.symput('StepExecutor::queuedRate', 1 if zero else end, 2)
        if zero:
            c.symput('Printer::pause', 6, 1, 0)
        seed_observation(c)
        name = 'queue-join-entry-zero' if zero else 'minimum-equal-continues'
        row = run_vector(c, linked, charge, name, ('StepExecutor::finishQueuedSegment(', activation))
        assert c.get(q, 2) == next_move and c.get(q+4) == 1
        assert c.get(next_move+pl.REMAINING, 4) == 24
        assert not any(row['physicalPulses'].values())
        assert row['after']['minimum'] == row['before']['minimum'] and not row['after']['resetPending']
        if zero:
            assert c.symget('StepExecutor::queuedRate', 2) == 0
            assert c.symget('StepExecutor::stepClocks', 1, 21) == 2
            revoked(row)
        else:
            assert c.symget('StepExecutor::queuedRate', 2) == entry
            assert row['after'] == row['before']
            assert not row['observerStores']
        rows.append(row)

    for name, counting, initial in (('off', False, 17), ('254-to255', True, 254), ('saturated255', True, 255)):
        c, move, errors = queued(mod, img)
        seed_observation(c, count=initial, counting=counting)
        row = run_vector(c, linked, charge, 'base-counting-'+name, (queue_path,))
        expected = min(255, initial+int(counting))
        assert row['after']['positiveSteps'] == expected
        assert row['after']['observation'] == COLLECTING
        assert row['after']['evidence'] == row['before']['evidence']
        assert c.get(move+pl.REMAINING, 4) == 99
        assert c.symget(OUTPUT, 2, signed=True)-c.symget(OUTPUT, 2, 2, signed=True) == 1
        assert row['physicalPulses'] == dict(X=1, Y=1, Z=0, E0=0, E1=0)
        assert [c.get(errors+4*i, 4, signed=True) for i in range(4)] == [50, 89, 50, 77]
        reads = row['observerReads']
        assert any(r['owner'] == 'control' and r['offset'] == 7 for r in reads), 'Counting test instruction skipped'
        if counting:
            assert any(r['owner'] == 'control' and r['offset'] == 8 for r in reads), 'saturation test instruction skipped'
        assert len(stores(row, 'control', 8)) == int(counting and initial < 255)
        rows.append(row)

    for axis in (0, 1):
        for repay in (False, True):
            delta = tuple(100 if i == axis else 0 for i in range(4))
            c, move, _ = queued(mod, img, delta)
            c.put(move, READY | 2 | 4)  # A returning/clipped travel, not new model provenance.
            seed_observation(c, REVOKED)
            if repay:
                c.symput('Printer::xyMotion', -1, 2, 32+2*axis)
                c.symput('Printer::xyMotion', 999, 4, 4*axis)
            else:
                c.symput('Printer::maxSoftEndstopSteps_', 1000, 4, 4*axis)
            row = run_vector(c, linked, charge,
                'queued-'+('x' if axis == 0 else 'y')+('-open-repay' if repay else '-limit'), (queue_path,))
            revoked(row)
            assert c.get(move+pl.REMAINING, 4) == 99
            assert not any(row['physicalPulses'].values())
            assert c.symget('Printer::xyMotion', 4, 8+4*axis, signed=True) == 1000
            assert c.symget('Printer::xyMotion', 4, 4*axis, signed=True) == (1000 if repay else 1001)
            assert c.symget('Printer::xyMotion', 2, 32+2*axis, signed=True) == (0 if repay else 1)
            assert c.symget(OUTPUT, 2, signed=True) == c.symget(OUTPUT, 2, 2, signed=True) == 0
            rows.append(row)

    # Resume an already armed ordinary direct slot after another direction owner.
    c, _, move, _, offset = mod.setup(img, owner=0, delta=(100, 0, 0, 0),
        rate=5000, n=1, phase='cruise', advance=False, ratio=0, zcor=0, remaining=100)
    assert offset == pl.SLOT_SIZE-103
    c.put(move+pl.TASK, 6)
    c.put(move+24, 25000000, 4); c.put(move+28, 25000000, 4)
    c.put(move+32, 457140, 4); c.put(move+36, 0, 4); c.put(move+40, 1)
    c.put(move+41, 3200, 4); c.put(move+45, 457140, 4)
    c.put(move+pl.V_START, 5000, 2); c.put(move+pl.V_END, 5000, 2)
    c.symput('StepExecutor::stepClocks', 25000000, 4)
    c.symput('StepExecutor::stepClocks', 10, 4, 4)
    c.symput('StepExecutor::stepClocks', 5000, 2, 8)
    c.symput('StepExecutor::stepClocks', 0, 1, 10)
    c.symput('StepExecutor::directionOwner', 1)
    c.symput('Printer::xyMotion', 100, 4, 20)
    c.symput('motorWake', 31, 1, 4); c.symput('motorWake', 31, 1, 5)
    c.symput('stepperWait', 0, 4)
    seed_observation(c, REVOKED)
    # performDirectMove itself can be inlined into the actual vector by LTO.
    row = run_vector(c, linked, charge, 'direct-owner-reacquire',
                     ('StepExecutor::performMove<(unsigned char)0>',))
    revoked(row)
    assert c.symget('StepExecutor::directionOwner') == 255 and c.get(move+pl.REMAINING, 4) == 99
    assert row['physicalPulses'] == dict(X=1, Y=0, Z=0, E0=0, E1=0)
    assert c.symget('Printer::xyMotion', 4, 0, signed=True) == 1000
    assert c.symget('Printer::xyMotion', 4, 8, signed=True) == 1001
    assert c.symget('Printer::xyMotion', 4, 16, signed=True) == 1
    rows.append(row)
    assert len(rows) == 13 and len({r['case'] for r in rows}) == 13
    return dict(scope=__doc__, binding=binding, cases=rows,
        verifierSha256={name: sha((Path(__file__).parent/name).read_bytes()) for name in
            ('sense_offset_linked.py', 'current-direct-energy-linked.py', 'printline_layout.py')},
        maximumObservedOwnCycles=max(r['ownCycles'] for r in rows),
        maximumObservedMaskCycles=max(r['maximumObservedMaskCycles'] for r in rows),
        releaseProof=False)
