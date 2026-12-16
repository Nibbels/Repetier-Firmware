"""Passive generation and physical-motion witness for declared G1 workloads.

No operation here writes firmware memory, supplies a profile or executes an
instruction. The measured foreground publishes real moves; the existing
linked timer/peripheral owners execute them. Negative generations identify
explicitly prepared prehistory, positive generations identify manifest lines.
"""
from collections import Counter, deque
from copy import deepcopy
import struct

import printline_layout as pl
from grid_publication import GridWrites, PostStoreQueue, EXIT as GRID_EXIT, GRID
from planner_foreground import PlannerForeground, tune_stamps


LOOKAHEAD_SCHEMA = 'pair-snapshot-commit-v1'
LOOKAHEAD_PHASES = ('selection', 'commit')


def validate_lookahead_guard_binding(binding):
    """Decode the linked CLI/count/threshold gate, not a report decision."""
    assert binding['schema'] == LOOKAHEAD_SCHEMA
    assert binding['phase'] in LOOKAHEAD_PHASES
    return _validate_count_gate(binding)


def validate_legacy_lookahead_guard_binding(binding):
    """Only the explicitly selected historical single-read schema uses this."""
    assert 'schema' not in binding and 'phase' not in binding
    assert len(bytes.fromhex(binding['gateBytes'])) == 12
    return _validate_count_gate(binding)


def _validate_count_gate(binding):
    assert binding['function'].startswith('MotionPlanner::updateLookahead(')
    start, size, pc = binding['start'], binding['bytes'], binding['readPc']
    assert all(type(v) is int for v in (start, size, pc, binding['countAddress']))
    assert start <= pc-2 and pc+8 <= start+size
    raw = bytes.fromhex(binding['gateBytes'])
    assert len(raw) in (10, 12) and raw[:2] == bytes.fromhex('f894'), 'guard CLI'
    assert pc-2+len(raw) <= start+size, 'complete guard lies inside the linked function'
    load = int.from_bytes(raw[2:4], 'little')
    assert load & 0xfe0f == 0x9000, 'guard LDS'
    register = (load >> 4) & 31
    assert int.from_bytes(raw[4:6], 'little') == binding['countAddress']
    compare = int.from_bytes(raw[6:8], 'little')
    assert compare & 0xf000 == 0x3000 and ((compare >> 4) & 15)+16 == register
    assert (((compare >> 4) & 0xf0) | (compare & 15)) == 3, 'guard threshold'
    if len(raw) == 12:
        assert raw[8:10] == bytes.fromhex('08f4'), 'guard BRCC skips denial jump'
        jump = int.from_bytes(raw[10:12], 'little')
        assert jump & 0xf000 == 0xc000
        offset = jump & 0xfff
        if offset & 0x800:
            offset -= 0x1000
        denied = pc+10+2*offset
    else:
        branch = int.from_bytes(raw[8:10], 'little')
        assert branch & 0xfc07 == 0xf000, 'short guard BRCS denies count below three'
        offset = (branch >> 3) & 127
        if offset & 64:
            offset -= 128
        assert offset != 0
        denied = pc+8+2*offset
    assert start <= denied < start+size
    return binding


def lookahead_guard_layout(img, name):
    start, size = img.symbols[name], img.sizes[name]
    address = img.addr('PrintLine::queue') + pl.QUEUE_METADATA + 4
    sites = [pc for pc, (length, op, args, _) in img.code.items()
             if start <= pc < start+size and length == 4 and op == 'lds'
             and int(args[1], 0) == address]
    assert len(sites) == 2, ('two linked Lookahead count reads', name, sites)
    result = {}
    for phase, pc in zip(LOOKAHEAD_PHASES, sorted(sites)):
        assert [img.code[p][1] for p in (pc-2, pc, pc+4)] == ['cli', 'lds', 'cpi']
        branch = img.code[pc+6][1]
        assert branch in ('brcc', 'brcs')
        if branch == 'brcc':
            assert img.code[pc+8][1] == 'rjmp'
        length = 12 if branch == 'brcc' else 10
        result[phase] = validate_lookahead_guard_binding(dict(schema=LOOKAHEAD_SCHEMA,
            phase=phase, function=name, start=start, bytes=size, readPc=pc,
            countAddress=address, gateBytes=bytes(img.flash[pc-2:pc-2+length]).hex()))
    return result


def pair_compatible(previous, newest):
    """The finite stream domain has the same decision in both Advance modes.

    Do not guess a global setting from a profile. A future workload whose
    ownership decision differs between modes needs an actual setting witness.
    """
    a, b = previous['direction'], newest['direction']
    same_kind = ((a & 240) == 128) == ((b & 240) == 128)
    advance = same_kind and not ((previous['joinFlags'] ^ newest['joinFlags']) & 24)
    plain = same_kind and not (a & 128 and b & 128 and ((a & 136) == 136) != ((b & 136) == 136))
    assert bool(advance) == bool(plain), 'Advance-dependent pair outside the declared witness domain'
    return bool(advance)


def selection_skip(record):
    """Explain a missing candidate from the coherent first-lock snapshot."""
    if record['selection']['value'] < 3:
        assert record['candidate'] is None
        return 'protected-count'
    candidate = record['candidate']
    assert candidate is not None
    newest, tail = record['newestBefore'], candidate['snapshot']
    if newest['joinFlags'] & 2:
        return 'fixed-newest'
    if tail['task'] or tail['flags'] & (1 | 128) or tail['joinFlags'] & 2 or not tail['joinFlags'] & 1:
        return 'ineligible-tail'
    return None


def lookahead_outcome(record):
    """Validate the new protocol, including deliberately absent second reads.

    Retirement can change the one-byte direction before compatibility is
    tested. It cannot change the planner's multi-byte inputs or reuse a slot.
    A count3->2 transition alone never excuses a missing commit read.
    """
    assert record['schema'] == LOOKAHEAD_SCHEMA
    first, second = record['selection'], record['commit']
    assert first['binding']['phase'] == 'selection'
    skip = selection_skip(record)
    candidate = record['candidate']
    newest, result = record['newestBefore'], record['newestAfter']
    assert newest['startRate'] == newest['endRate'] == result['endRate'] == 0
    assert result['joinFlags'] == newest['joinFlags'] | 5
    assert result['flags'] == newest['flags'] & ~128
    assert all(result[k] == v for k, v in newest.items()
               if k not in ('startRate', 'joinFlags', 'flags'))
    if candidate is not None:
        before, after = candidate['snapshot'], record['tailAfter']
        # immutableHex includes dir as byte1 and task as its final byte;
        # execution may clear dir and retirement clears task. All geometry,
        # floats, maximum and gain stay exact.
        old, new = bytes.fromhex(before['immutableHex']), bytes.fromhex(after['immutableHex'])
        assert len(old) == len(new) == 55 and old[:1] + old[2:-1] == new[:1] + new[2:-1]
        assert after['direction'] & before['direction'] == after['direction']
        assert 0 <= after['remaining'] <= before['remaining']
        published = record['publication']['after'] if record['publication'] is not None else before
        assert after['startRate'] == before['startRate'] and after['endRate'] == published['endRate']
        assert after['flags'] == before['flags']
        assert after['joinFlags'] == published['joinFlags'] | (6 if record['tailActivatedDuringCall'] else 0)
        if not record['tailActivatedDuringCall']:
            assert after['direction'] == before['direction'] and after['remaining'] == before['remaining']
    if second is None:
        assert record['publication'] is None
        if skip is None:
            before, after = candidate['snapshot'], record['tailAfter']
            if not pair_compatible(before, newest):
                skip = 'incompatible-pair'
            else:
                assert record['tailActivatedDuringCall'] is True
                assert after['direction'] != before['direction'] and not pair_compatible(after, newest), (
                    'missing second Lookahead count read')
                skip = 'retired-before-compatibility'
        assert result['startRate'] == 0
        return dict(admitted=False, reason=skip)
    assert skip is None, 'commit read without an eligible first snapshot'
    assert second['binding']['phase'] == 'commit'
    assert first['cycle'] < second['cycle'] and 0 <= second['value'] <= first['value']
    assert pair_compatible(candidate['snapshot'], newest) or (
        record['tailActivatedBeforeCommit'] and pair_compatible(record['tailAfter'], newest)), (
            'commit read without a compatible pair')
    admitted = second['value'] >= 3
    if admitted:
        assert record['publication'] is not None and not record['tailActivatedBeforeCommit']
    else:
        assert record['publication'] is None and result['startRate'] == 0
    return dict(admitted=admitted, reason='committed' if admitted else 'lost-admission')


def validate_tail_publication(transaction, record, intervals):
    """All three byte stores share the commit read's continuous IRQ mask."""
    assert transaction['schema'] == record['schema'] == LOOKAHEAD_SCHEMA
    sample = record['commit']
    assert sample is not None and sample['value'] >= 3
    candidate = record['candidate']
    assert transaction['generation'] == candidate['generation']
    assert transaction['slot'] == candidate['snapshot']['slot']
    assert transaction['start'] == sample['cycle']
    assert transaction['countAtSelection'] == record['selection']['value']
    assert transaction['countAtCommit'] == sample['value']
    stores = transaction['stores']
    assert len(stores) == 3 and {s['offset'] for s in stores} == {0, pl.V_END, pl.V_END + 1}
    cycles = [sample['cycle']] + [s['cycle'] for s in stores]
    assert cycles == sorted(set(cycles)) and transaction['end'] == cycles[-1]
    masks = [(a, b) for a, b in intervals if all(a <= cycle < b for cycle in cycles)]
    assert len(masks) == 1, 'endpoint publication must share the second continuous IRQ mask'
    before, after = transaction['before'], transaction['after']
    assert before == candidate['snapshot']
    assert after['joinFlags'] == before['joinFlags'] | 2
    assert all(after[k] == v for k, v in before.items() if k not in ('endRate', 'joinFlags'))
    assert 0 <= after['endRate'] <= after['maximumRate']
    for store in stores:
        assert store['interruptsEnabled'] is False
        assert store['address'] == int(before['address'], 16) + store['offset']
        assert sample['binding']['start'] <= store['pc'] < sample['binding']['start'] + sample['binding']['bytes']
        if store['offset'] == 0:
            assert store['old'] == before['joinFlags'] and store['value'] == after['joinFlags']
        else:
            shift = 8 * (store['offset'] - pl.V_END)
            assert store['old'] == (before['endRate'] >> shift) & 255
            assert store['value'] == (after['endRate'] >> shift) & 255
    return masks[0]


class ManifestPlannerForeground:
    EXTRA_CALLS = PlannerForeground.EXTRA_CALLS
    COST_CALLS = PlannerForeground.COST_CALLS
    CALIBRATION_CALLS = PlannerForeground.CALIBRATION_CALLS
    INLINE_CALIBRATION = PlannerForeground.INLINE_CALIBRATION
    CALIBRATION_WAIT = PlannerForeground.CALIBRATION_WAIT
    calibration_observation = PlannerForeground.calibration_observation
    GRID_CALL = 'MoveQueue::extendLookahead('
    REPEAT_CALL = 'MoveQueue::storeRepeat('
    REPEAT, REPEAT_DONE = 32, 64

    def __init__(self, foreground, initial, expected, prefixes):
        self.fg, self.c, self.clock = foreground, foreground.c, foreground.clock
        self.initial = deepcopy(initial)
        self.expected = {row['line']: deepcopy(row) for row in expected}
        assert tuple(self.expected) == foreground.commands.manifest.lines
        self.base = self.c.img.addr('PrintLine::queue')
        self.queue = self.base + pl.QUEUE_METADATA
        assert self.c.img.sizes['PrintLine::queue'] == pl.QUEUE_SIZE
        assert self.c.img.sizes['Printer::xyMotion'] == 36
        assert self.c.img.sizes['Printer::zMotion'] == 43
        self.shadow = bytearray(self.c.mem[self.base:self.queue])
        self.count = self.c.get(self.queue + 4)
        self.read_index = self.c.get(self.queue + 2)
        self.write_index = self.c.get(self.queue + 3)
        assert self.read_index < pl.QUEUE_CAPACITY and self.write_index < pl.QUEUE_CAPACITY
        assert self.c.get(self.queue, 2) == 0
        assert self.count == len(prefixes) and 0 < self.count <= pl.QUEUE_CAPACITY
        self.fifo, self.slots, self.generations = deque(), {}, {}
        self.publications, self.activations, self.retirements = [], [], []
        self.selections, self.releases, self.tail_transactions = [], [], []
        self.calls, self.logical_commits, self.physical_edges = [], [], []
        self.count_events = [dict(cycle=0, count=self.count, kind='declared-prefix')]
        self.store_counts = Counter()
        self.pending_tail_commit = None
        self.repeats = {}  # physical slot -> second logical generation
        self.grid = GridWrites(self.slot_identity)
        self.grid_transactions, self.pending_grid = [], None
        self.repeat_transactions, self.pending_repeat = [], None
        self.repeat_handoff = None
        self.active_bytes = set()
        self.active_generation = self.last_selected_generation = None
        self.pending_read = self.pending_write = None
        self.initial_tune = tune_stamps(self.c)
        self.initial_nominal, self.initial_motor = self.positions()
        self.nominal_xyz = [0, 0, 0]
        self.physical_xyz = [0, 0, 0]
        self.nominal_e = 0
        self.vector_before = None
        self.vector_edges = []
        self.direction_owner = self.c.img.addr('StepExecutor::directionOwner')
        name, = [name for name in self.c.img.symbols
                 if name.startswith('StepExecutor::initializeQueuedPath(') and self.c.img.sizes[name]]
        self.activation_range = (self.c.img.symbols[name], self.c.img.symbols[name] + self.c.img.sizes[name])
        # Current supported boards share PF1/PF7/PL1 directions. The driver
        # binds this source/layout domain to the exact four linked images.
        assert self.c.img.board in ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
        self.direction_pins = {'X': (0x31, 1, True), 'Y': (0x31, 7, False), 'Z': (0x10b, 1, False)}
        self.step_pins = {key: axis for key, axis in self.c.img.step_pins.items() if axis in ('X', 'Y', 'Z')}
        self.gpio_shadow = {address: self.c.mem[address] for address, _ in self.step_pins}
        for offset, prefix in enumerate(prefixes):
            spec = deepcopy(prefix)
            generation, slot = spec['generation'], spec['slot']
            assert generation < 0 and generation not in self.generations
            assert slot == (self.read_index + offset) % pl.QUEUE_CAPACITY
            snapshot = self.snapshot(slot)
            self.check_geometry(snapshot, spec)
            assert snapshot['remaining'] == spec['primarySteps']
            self.add_generation(generation, slot, spec, snapshot, cycle=0)
        assert self.write_index == (self.read_index + self.count) % pl.QUEUE_CAPACITY
        has_e = any('e' in entry.fields for entry in foreground.commands.manifest.entries)
        self.calibration_calls, self.calibration_sites = (self.calibration_observation(self.c.img) if has_e else ((), {}))
        tokens = self.EXTRA_CALLS + self.COST_CALLS + self.calibration_calls + (self.GRID_CALL,)
        self.kinds = {pc: next((token for token in tokens if token in item['name']), None)
                      for pc, item in foreground.calls.items()}
        self.kinds = {pc: kind for pc, kind in self.kinds.items() if kind is not None}
        for token in self.EXTRA_CALLS[1:3] + self.COST_CALLS + self.calibration_calls:
            assert sum(kind == token for kind in self.kinds.values()) == 1, token
        lookahead, = [pc for pc, kind in self.kinds.items() if kind == self.EXTRA_CALLS[3]]
        self.lookahead_binding = lookahead_guard_layout(self.c.img, foreground.calls[lookahead]['name'])
        grid, = [pc for pc, kind in self.kinds.items() if kind == self.GRID_CALL]
        name = foreground.calls[grid]['name']
        self.grid_range = (grid, grid + self.c.img.sizes[name])
        # storeRepeat can be inlined into the prepare owner by LTO.
        repeat_names = [name for name, addr in self.c.img.symbols.items()
                        if addr < 0x40000 and self.c.img.sizes[name] and
                        name.startswith(self.REPEAT_CALL)]
        if not repeat_names:
            repeat_names = [name for name, addr in self.c.img.symbols.items()
                            if addr < 0x40000 and self.c.img.sizes[name] and
                            name.startswith(self.EXTRA_CALLS[1])]
        repeat_name, = repeat_names
        start, size = self.c.img.symbols[repeat_name], self.c.img.sizes[repeat_name]
        self.repeat_range = (start, start+size)
        sites = [pc for pc,(width,op,args,_) in self.c.img.code.items()
                 if start+2 <= pc < start+size-8 and width == 4 and op == 'lds'
                 and int(args[1],0) == self.queue+4
                 and self.c.img.code.get(pc-2,(0,''))[1] == 'cli'
                 and self.c.img.code.get(pc+4,(0,''))[1] == 'cpi'
                 and self.c.img.code[pc+4][2][0] == args[0]
                 and int(self.c.img.code[pc+4][2][1],0) == 3]
        self.repeat_guard_pc, = sites
        pc = self.repeat_guard_pc
        raw = bytes(self.c.img.flash[pc-2:pc+8])
        assert raw[:2] == b'\xf8\x94'
        load = int.from_bytes(raw[2:4], 'little')
        reg = (load >> 4) & 31
        compare = int.from_bytes(raw[6:8], 'little')
        assert load & 0xfe0f == 0x9000 and int.from_bytes(raw[4:6], 'little') == self.queue+4
        assert compare & 0xf000 == 0x3000 and ((compare>>4)&15)+16 == reg
        assert ((compare>>4)&0xf0)|(compare&15) == 3
        assert self.c.img.code[pc+6][1] in ('brcs','brcc')
        finish, = [name for name, addr in self.c.img.symbols.items()
                   if addr < 0x40000 and self.c.img.sizes[name] and
                   name.startswith('StepExecutor::finishQueuedSegment(')]
        begin = self.c.img.symbols[finish]
        self.repeat_finish_range = (begin, begin+self.c.img.sizes[finish])
        self.lookahead_original_read = self.c.read
        self.c.read = self.observe_lookahead_count_read

    def observe_lookahead_count_read(self, address):
        # Forward exactly once. get() below only checks the existing SRAM
        # mirror; it never performs another peripheral/CPU read.
        value = self.lookahead_original_read(address)
        if self.clock.instruction_pc == self.repeat_guard_pc:
            self.observe_repeat_guard(address, value)
        matched = [(phase, binding) for phase, binding in self.lookahead_binding.items()
                   if self.clock.instruction_pc == binding['readPc']]
        if matched:
            phase, binding = matched[0]
            assert self.clock.vector is None and address == self.queue+4
            assert not self.c.flag(7), 'Lookahead count read must be IRQ protected'
            calls = [row for row in self.fg.active
                     if row.get('planner', {}).get('kind') == self.EXTRA_CALLS[3]]
            assert len(calls) == 1
            call, = calls
            assert call['function'] == binding['start']
            item = call['planner']
            assert item['line'] == self.current_line()
            assert value == self.count == self.c.get(self.queue+4)
            sample = dict(cycle=self.clock.now(), pc=self.clock.instruction_pc,
                address=address, value=value, interruptsEnabled=False, binding=binding)
            if phase == 'selection':
                assert 'lookahead' not in item
                candidate = None
                if value >= 3:
                    slot = (self.write_index-1) % pl.QUEUE_CAPACITY
                    generation = self.slots[slot]
                    candidate = dict(generation=generation, snapshot=self.snapshot(slot))
                item['lookahead'] = dict(schema=LOOKAHEAD_SCHEMA, selection=sample,
                    commit=None, candidate=candidate, newestBefore=self.snapshot(self.write_index),
                    publication=None, bindings=self.lookahead_binding,
                    tailActivatedBeforeCommit=False)
            else:
                assert 'lookahead' in item, 'commit read before selection read'
                record = item['lookahead']
                assert record['commit'] is None, 'duplicate commit count read'
                assert selection_skip(record) is None, 'commit without eligible first snapshot'
                assert sample['cycle'] > record['selection']['cycle']
                assert value <= record['selection']['value'], 'queue grew inside a planner call'
                record['commit'] = sample
                activation = self.generations[record['candidate']['generation']]['activationCycle']
                record['tailActivatedBeforeCommit'] = activation is not None and record['selection']['cycle'] < activation < sample['cycle']
                if value >= 3:
                    candidate = record['candidate']
                    before = candidate['snapshot']
                    generation, slot = candidate['generation'], before['slot']
                    assert self.slots[slot] == generation and self.fifo[-1] == generation
                    assert self.generations[generation]['activationCycle'] is None
                    assert self.snapshot(slot) == before
                    assert self.pending_tail_commit is None
                    self.pending_tail_commit = dict(schema=LOOKAHEAD_SCHEMA,
                        generation=generation, slot=slot, line=item['line'], start=sample['cycle'],
                        before=deepcopy(before), stores=[], countAtSelection=record['selection']['value'],
                        countAtCommit=value)
        return value

    def slot_identity(self, slot):
        first = self.slots.get(slot)
        return None if first is None else (first, self.repeats.get(slot))

    def update_latest(self, slot, snapshot):
        first, second = self.slot_identity(slot)
        self.generations[first]['latest'] = deepcopy(snapshot)
        if second is not None:
            self.generations[second]['latest'] = deepcopy(snapshot)

    def observe_repeat_guard(self, address, count):
        assert self.clock.vector is None and address == self.queue+4
        assert not self.c.flag(7) and self.fg.mask_start is not None
        assert self.pending_repeat is None and self.pending_tail_commit is None
        assert count == self.count == self.c.get(self.queue+4)
        if count < 3:
            return
        line = self.current_line()
        assert line in self.expected and line not in self.generations
        assert self.pending_write is None and not self.grid.open
        assert any(row.get('planner',{}).get('kind') == self.EXTRA_CALLS[1] for row in self.fg.active)
        slot = (self.write_index-1)%pl.QUEUE_CAPACITY
        first = self.slots[slot]
        state = self.generations[first]
        assert self.fifo[-1] == first and slot not in self.repeats
        assert state['activationCycle'] is None
        a, b = self.snapshot(slot), self.snapshot(self.write_index)
        assert a == state['latest']
        self.check_geometry(a,state['expected'])
        self.check_geometry(b,self.expected[line])
        assert a['flags'] == b['flags'] == 0 and a['joinFlags'] & b['joinFlags'] & 128
        assert a['endRate'] and b['startRate'] and b['endRate'] == 0
        assert a['direction'] == b['direction'] and a['direction'] & 48 and not a['direction'] & 64
        assert not (a['joinFlags'] ^ b['joinFlags']) & ~2
        assert a['immutableHex'] == b['immutableHex']  # includes raw lookahead, deltas and fullSpeed
        assert a['maximumRate'] == b['maximumRate'] and a['leadGain'] == b['leadGain']
        assert a['remaining'] == b['remaining'] <= 255
        self.pending_repeat = dict(line=line, generation=first, slot=slot,
            guardPc=self.repeat_guard_pc, start=self.clock.now(), maskStart=self.fg.mask_start,
            count=count, readIndex=self.read_index, writeIndex=self.write_index,
            before=deepcopy(a), draft=deepcopy(b), stores=[])

    def _repeat_store(self, slot, offset, old, value, line, now):
        rec = self.pending_repeat
        assert rec is not None and (rec['line'],rec['slot']) == (line,slot)
        assert self.slot_identity(slot) == (rec['generation'],None)
        assert not self.c.flag(7) and self.fg.mask_start == rec['maskStart']
        assert (self.count,self.read_index,self.write_index) == (rec['count'],rec['readIndex'],rec['writeIndex'])
        assert self.repeat_range[0] <= self.clock.instruction_pc < self.repeat_range[1]
        before = rec['before']
        expected = {pl.V_END:(before['endRate'] & 255,0),
                    pl.V_END+1:(before['endRate'] >> 8,0),
                    0:(before['joinFlags'],before['joinFlags'] & ~2),1:(0,self.REPEAT)}
        assert offset in expected and expected[offset] == (old,value)
        assert offset not in {x['offset'] for x in rec['stores']}
        if offset == 1:
            assert len(rec['stores']) == 3, 'repeat flag must publish the complete descriptor'
        rec['stores'].append(dict(cycle=now,pc=self.clock.instruction_pc,offset=offset,
            address=self.base+slot*pl.SLOT_SIZE+offset,old=old,value=value,interruptsEnabled=False))
        if len(rec['stores']) == 4:
            after = self.snapshot(slot)
            assert all(after[k] == v for k,v in before.items() if k not in ('endRate','joinFlags','flags'))
            assert after['endRate'] == 0 and after['joinFlags'] == before['joinFlags'] & ~2
            assert after['flags'] == self.REPEAT
            self.check_geometry(after,self.expected[line])
            first = rec['generation']
            self.repeats[slot] = line
            self.generations[line] = dict(generation=line,slot=slot,expected=self.expected[line],
                publication=deepcopy(after),latest=deepcopy(after),publicationCycle=now,
                activationCycle=None,retirementCycle=None,consumed=0,nominal=[0,0,0,0],physicalXYZ=[0,0,0],repeatOf=first)
            self.update_latest(slot,after)
            self.publications.append(dict(cycle=now,generation=line,countBefore=self.count,countAfter=self.count,
                readIndex=self.read_index,writeIndex=self.write_index,repeatOf=first,**after))
            rec.update(end=now,after=deepcopy(after))
            self.repeat_transactions.append(rec)
            self.pending_repeat = None

    def bytes(self, name):
        address = self.c.img.addr(name)
        return bytes(self.c.mem[address:address + self.c.img.sizes[name]])

    def positions(self):
        c = self.c
        nominal = [c.symget('Printer::xyMotion', 4, 4*i, signed=True) for i in range(2)]
        motor = [c.symget('Printer::xyMotion', 4, 8+4*i, signed=True) for i in range(2)]
        return nominal + [c.symget('Printer::zMotion', 4, 4, signed=True)], motor + [c.symget('Printer::zMotion', 4, 0, signed=True)]

    def snapshot(self, slot):
        c, p = self.c, self.base + slot * pl.SLOT_SIZE
        direction = c.get(p + 3)
        delta = [c.get(p + 4 + 4*i, 4, signed=True) for i in range(4)]
        return dict(slot=slot, address=hex(p), joinFlags=c.get(p), flags=c.get(p+1),
                    primaryAxis=c.get(p+2), direction=direction, delta=delta,
                    deltaSigned=[value if direction & (1 << i) else -value for i, value in enumerate(delta)],
                    remaining=c.get(p+pl.REMAINING, 4), maximumRate=c.get(p+pl.V_MAX, 2),
                    acceleration=c.get(p+pl.ACCELERATION, 4), startRate=c.get(p+pl.V_START, 2),
                    endRate=c.get(p+pl.V_END, 2), leadGain=c.get(p+pl.ADVANCE, 2), task=c.get(p+pl.TASK),
                    immutableHex=(bytes(c.mem[p+2:p+pl.V_START]) + bytes(c.mem[p+pl.ADVANCE:p+pl.REMAINING]) + bytes(c.mem[p+pl.TASK:p+pl.TASK+1])).hex())

    @staticmethod
    def check_geometry(snapshot, spec):
        assert snapshot['deltaSigned'] == spec['deltaSigned'], (snapshot, spec)
        assert snapshot['delta'] == [abs(value) for value in spec['deltaSigned']]
        assert snapshot['primaryAxis'] == spec['primaryAxis']
        assert spec['primarySteps'] == max(abs(value) for value in spec['deltaSigned']) > 0
        assert snapshot['leadGain'] == spec['leadGain']
        assert 0 < snapshot['maximumRate'] <= spec['maximumRateUpper']
        assert snapshot['acceleration'] > 0
        assert 0 <= snapshot['startRate'] <= snapshot['maximumRate']
        assert 0 <= snapshot['endRate'] <= snapshot['maximumRate']
        assert snapshot['joinFlags'] & 1 and not snapshot['flags'] & (1 | 8 | 128)
        assert snapshot['task'] == 0
        moving = sum(16 << axis for axis, value in enumerate(spec['deltaSigned']) if value)
        assert snapshot['direction'] & 0xf0 == moving

    def add_generation(self, generation, slot, spec, snapshot, cycle):
        assert slot not in self.slots and generation not in self.generations
        self.fifo.append(generation)
        self.slots[slot] = generation
        self.generations[generation] = dict(generation=generation, slot=slot, expected=spec,
            publication=deepcopy(snapshot), latest=deepcopy(snapshot), publicationCycle=cycle,
            activationCycle=None, retirementCycle=None, consumed=0,
            nominal=[0, 0, 0, 0], physicalXYZ=[0, 0, 0])

    def current_line(self):
        for row in reversed(self.fg.active):
            command = row.get('command')
            if command is not None and command['kind'] == 'execute':
                assert command['decoded']['g'] == 1
                return command['decoded']['line']
        return None

    def enter(self, row):
        kind = self.kinds.get(row['function'])
        line = self.current_line()
        if kind is None or line is None:
            return
        if kind in self.calibration_sites and row['returnPc'] not in self.calibration_sites[kind]:
            return
        c = self.c
        row['_plannerContext'] = (c.return_stack[:-1], c.sp+3)
        row['planner'] = dict(kind=kind, line=line, countAtEntry=c.get(self.queue+4),
                              activeAtEntry=hex(c.get(self.queue, 2)),
                              readAtEntry=c.get(self.queue+2), writeAtEntry=c.get(self.queue+3))
        if kind in self.calibration_sites:
            row['planner']['returnPc'] = row['returnPc']
        if kind == self.GRID_CALL:
            # Normal or shared-slot publication must precede the suffix call.
            assert line in self.generations and self.pending_write is None
            assert self.pending_tail_commit is None and self.pending_grid is None and self.pending_repeat is None
            self.grid.begin()
            row['planner']['gridBefore'] = len(self.grid_transactions)
        if kind == self.EXTRA_CALLS[1]:
            assert self.expected[line]['primarySteps'] >= 0
            assert not any(item['line'] == line for item in self.logical_commits)
            row['planner']['publicationsBefore'] = len(self.publications)
        elif kind == self.EXTRA_CALLS[2]:
            assert self.expected[line]['primarySteps'] > 0
            assert c.pair(24) == self.base + self.write_index * pl.SLOT_SIZE
            # Exact non-cloned signature keeps r10:r11 for E before the draft pointer.
            name = self.fg.calls[row['function']]['name']
            assert name == 'MotionPlanner::prepareCheckedMove(PrintLine&, float const*, float, unsigned char, bool, unsigned int, float const*, MoveTarget const*)', name
            ptr = c.pair(10)
            assert 0x200 <= ptr <= 0x21fc
            bits = bytes(c.mem[ptr:ptr+4])
            assert bits == struct.pack('<f', self.expected[line]['requestedESteps']), (line, bits.hex())
            row['planner']['requestedEStepsHex'] = bits.hex()

    def returned(self, row):
        if '_plannerContext' not in row:
            return
        frames, sp = row.pop('_plannerContext')
        assert self.c.return_stack == frames and self.c.sp == sp
        item = row['planner']
        kind, line = item['kind'], item['line']
        spec = self.expected[line]
        if kind == self.GRID_CALL:
            assert self.pending_grid is None
            self.grid.finish()
            item['gridCount'] = len(self.grid_transactions) - item['gridBefore']
        if kind == self.EXTRA_CALLS[3]:
            assert 'lookahead' in item, 'missing executed Lookahead count read'
            record = item['lookahead']
            assert row['start'] < record['selection']['cycle'] < row['end']
            assert self.pending_tail_commit is None, 'incomplete endpoint publication'
            record['newestAfter'] = self.snapshot(self.write_index)
            candidate = record['candidate']
            record['tailAfter'] = self.snapshot(candidate['snapshot']['slot']) if candidate is not None else None
            activation = self.generations[candidate['generation']]['activationCycle'] if candidate is not None else None
            record['tailActivatedDuringCall'] = activation is not None and record['selection']['cycle'] < activation < row['end']
            record['outcome'] = lookahead_outcome(record)
        if kind in self.EXTRA_CALLS[:3] + self.calibration_calls:
            if kind == self.EXTRA_CALLS[1]:
                value = 2 if spec['primarySteps'] else 1
            elif kind == self.EXTRA_CALLS[0]:
                # Printer::queueGCodeCoordinates reports actual publication,
                # including false for an accepted zero-step modal commit.
                value = int(spec['primarySteps'] > 0)
            else:
                value = 1
            assert self.c.r[24] == value, (line, kind, self.c.r[24], value)
            item['returnValue'] = value
        if kind == self.EXTRA_CALLS[1]:
            added = self.publications[item['publicationsBefore']:]
            assert [entry['generation'] for entry in added] == ([line] if spec['primarySteps'] else [])
            xyz = [self.c.symget('Printer::cartesianPlanner', 4, 4*i, signed=True) for i in range(3)]
            assert xyz == spec['endpointXYZ']
            assert self.bytes('Printer::extrusionPlanner').hex() == spec['ePlannerHex']
            assert self.bytes('Printer::moveTarget').hex() == spec['moveTargetHex']
            self.logical_commits.append(dict(line=line, cycle=row['end'], endpointXYZ=xyz,
                extrusionPlannerHex=spec['ePlannerHex'], moveTargetHex=spec['moveTargetHex'],
                published=bool(spec['primarySteps'])))
        self.calls.append(dict(start=row['start'], end=row['end'], callerRestored=True, **item))

    def _old_tail_store(self, slot, offset, old, value, line, now):
        generation = self.slots[slot]
        assert self.fifo and generation == self.fifo[-1]
        assert slot == (self.write_index - 1) % pl.QUEUE_CAPACITY
        calls = [row for row in self.fg.active if row.get('planner', {}).get('kind') == self.EXTRA_CALLS[3]]
        assert len(calls) == 1
        assert 'lookahead' in calls[0]['planner'], 'old-tail store without selection read'
        record = calls[0]['planner']['lookahead']
        state = self.generations[generation]
        assert state['activationCycle'] is None
        transaction = self.pending_tail_commit
        assert transaction is not None, 'old-tail store without successful second count read'
        assert transaction['line'] == line == calls[0]['planner']['line']
        assert transaction['generation'] == generation and transaction['slot'] == slot
        assert not self.c.flag(7) and self.count == transaction['countAtCommit'] >= 3
        assert offset in (0, pl.V_END, pl.V_END + 1), ('illegal old-tail field', generation, offset)
        assert offset not in {store['offset'] for store in transaction['stores']}, 'duplicate endpoint byte store'
        if offset == 0:
            assert value == old | 2
        assert not self.c.get(self.base + slot * pl.SLOT_SIZE + 1) & 128
        transaction['stores'].append(dict(cycle=now, pc=self.clock.instruction_pc,
            address=self.base + slot * pl.SLOT_SIZE + offset, offset=offset, old=old,
            value=value, interruptsEnabled=False))
        if len(transaction['stores']) == 3:
            latest = self.snapshot(slot)
            assert latest['immutableHex'] == transaction['before']['immutableHex']
            assert latest['startRate'] == transaction['before']['startRate']
            assert latest['remaining'] == transaction['before']['remaining']
            assert 0 <= latest['endRate'] <= latest['maximumRate']
            assert latest['joinFlags'] == transaction['before']['joinFlags'] | 2
            self.check_geometry(latest, state['expected'])
            self.update_latest(slot,latest)
            transaction.update(end=now, after=deepcopy(latest))
            self.tail_transactions.append(transaction)
            record['publication'] = transaction
            self.pending_tail_commit = None

    def _grid_store(self, slot, offset, old, value, line, now):
        calls = [row for row in self.fg.active
                 if row.get('planner', {}).get('kind') == self.GRID_CALL]
        call, = calls
        assert call['planner']['line'] == line
        assert self.pending_tail_commit is None and self.pending_write is None
        assert self.fifo
        tail = self.generations[self.fifo[-1]]['slot']
        assert self.repeats.get(tail,self.fifo[-1]) == line
        pc = self.clock.instruction_pc
        assert self.grid_range[0] <= pc < self.grid_range[1]
        assert self.fg.mask_start is not None and not self.c.flag(7)
        generation = self.slots[slot]
        state = self.generations[generation]
        assert state['activationCycle'] is None and state['retirementCycle'] is None
        address = self.base + slot*pl.SLOT_SIZE + offset
        assert self.c.get(address) == value
        if self.pending_grid is None:
            assert not self.grid.expected
            self.pending_grid = dict(line=line, generation=generation, slot=slot,
                callStart=call['start'], maskStart=self.fg.mask_start,
                before=deepcopy(state['latest']), stores=[])
        record = self.pending_grid
        assert (record['line'], record['generation'], record['slot']) == (line, generation, slot)
        before = record['before']
        if offset == 0:
            assert old == before['joinFlags']
        else:
            assert GRID_EXIT <= offset < GRID_EXIT+8
            assert old == bytes.fromhex(before['immutableHex'])[offset-2]
        view = PostStoreQueue(self.c, self.base, address, old)
        self.grid.store(view, address, value, mask_epoch=self.fg.mask_start)
        record['stores'].append(dict(cycle=now, pc=pc, address=address,
            offset=offset, old=old, value=value, interruptsEnabled=False))
        if not self.grid.expected:
            after = self.snapshot(slot)
            assert all(after[k] == v for k,v in before.items()
                       if k not in ('immutableHex', 'joinFlags'))
            a, b = bytes.fromhex(before['immutableHex']), bytes.fromhex(after['immutableHex'])
            lo, hi = GRID_EXIT-2, GRID_EXIT+8-2
            assert a[:lo] == b[:lo] and a[hi:] == b[hi:]
            assert after['joinFlags'] == before['joinFlags'] | GRID
            self.check_geometry(after, state['expected'])
            read, write, count, epoch, suffix = self.grid.guard
            assert epoch == record['maskStart'] and suffix[0] == (slot, self.slot_identity(slot))
            record.update(after=deepcopy(after), readIndex=read, writeIndex=write,
                          count=count, suffix=suffix)
            self.update_latest(slot,after)
            self.grid_transactions.append(record)
            self.pending_grid = None

    def _observe_gpio(self, address, value):
        if address not in self.gpio_shadow:
            return
        old = self.gpio_shadow[address]
        self.gpio_shadow[address] = value
        for (port, bit), axis in self.step_pins.items():
            if port != address or not (old ^ value) & (1 << bit):
                continue
            assert self.clock.vector == 17 and self.vector_before is not None
            generation = self.active_generation
            if axis != 'Z' or not getattr(self.fg, 'slope', None):
                assert generation is not None
                state = self.generations[generation]
                assert state['activationCycle'] is not None
            direction_port, direction_bit, inverted = self.direction_pins[axis]
            positive = bool(self.c.mem[direction_port] & (1 << direction_bit)) ^ inverted
            edge = dict(cycle=self.clock.now(), generation=generation, axis=axis,
                        value=(value >> bit) & 1, sign=1 if positive else -1)
            self.vector_edges.append(edge)
            self.physical_edges.append(edge)

    def store(self, address, value):
        c, q, now = self.c, self.queue, self.clock.now()
        self._observe_gpio(address, value)
        if self.base <= address < q:
            relative = address - self.base
            slot, offset = divmod(relative, pl.SLOT_SIZE)
            old = self.shadow[relative]
            self.shadow[relative] = value
            if self.clock.vector is None:
                line = self.current_line()
                assert line in self.expected
                active = c.get(q, 2)
                following = (c.get(q+2) + 1) % pl.QUEUE_CAPACITY if active and self.count >= 2 else None
                assert self.base + slot * pl.SLOT_SIZE != active, ('foreground overwrote active move', slot)
                assert slot != following, ('foreground overwrote reserved move', slot)
                if self.grid.open:
                    assert slot in self.slots, 'grid wrote unpublished slot'
                    self._grid_store(slot, offset, old, value, line, now)
                    self.store_counts['grid'] += 1
                elif self.pending_repeat is not None:
                    self._repeat_store(slot,offset,old,value,line,now)
                    self.store_counts['repeat'] += 1
                elif slot in self.slots:
                    self._old_tail_store(slot, offset, old, value, line, now)
                    self.store_counts['oldTail'] += 1
                else:
                    assert slot == self.write_index, ('unexpected unpublished slot', slot, self.write_index)
                    assert any(row.get('planner', {}).get('kind') == self.EXTRA_CALLS[1] for row in self.fg.active)
                    self.store_counts['unpublished'] += 1
            else:
                assert self.clock.vector == 17
                if offset == 1 and (value & self.REPEAT_DONE) and not (old & self.REPEAT_DONE):
                    assert old & self.REPEAT and value == old | self.REPEAT_DONE
                    assert slot in self.repeats and self.repeat_handoff is None
                    first, second = self.slot_identity(slot)
                    assert self.active_generation == first and self.fifo[0] == first
                    assert self.repeat_finish_range[0] <= self.clock.instruction_pc < self.repeat_finish_range[1]
                    assert self.snapshot(slot)['remaining'] == 0
                    state = self.generations[first]
                    assert state['activationCycle'] is not None and state['retirementCycle'] is None
                    self.repeat_handoff = dict(first=first,second=second,slot=slot,cycle=now)
                    state['retirementCycle'] = now
                    self.retirements.append(dict(cycle=now,generation=first,slot=slot,countAfter=self.count,sharedSlotRetained=True))
            return
        if q <= address < q+5 and self.clock.vector is None:
            assert not self.grid.open and self.pending_repeat is None, 'in-place publication changed ring metadata'
        if address == q+3:
            assert self.clock.vector is None and self.pending_write is None
            assert value == (self.write_index + 1) % pl.QUEUE_CAPACITY
            self.pending_write = (self.write_index, self.current_line())
            self.write_index = value
        elif address == q+2:
            assert self.clock.vector == 17 and self.pending_read is None and self.fifo
            assert value == (self.read_index + 1) % pl.QUEUE_CAPACITY
            self.pending_read = self.fifo[0]
            self.read_index = value
        elif address in (q, q+1):
            assert self.clock.vector == 17 and not c.flag(7) and address not in self.active_bytes
            self.active_bytes.add(address)
            if len(self.active_bytes) == 2:
                pointer = c.get(q, 2)
                if pointer:
                    assert (pointer - self.base) % pl.SLOT_SIZE == 0
                    slot = (pointer - self.base) // pl.SLOT_SIZE
                    assert slot == self.read_index and slot in self.slots
                    generation = self.slots[slot]
                    assert self.fifo[0] == generation
                    self.active_generation = self.last_selected_generation = generation
                    self.selections.append(dict(cycle=now, generation=generation, slot=slot))
                else:
                    if self.active_generation is not None:
                        self.releases.append(dict(cycle=now, generation=self.active_generation))
                    self.active_generation = None
                self.active_bytes.clear()
        elif address == q+4:
            old = self.count
            if self.clock.vector is None:
                assert value == old + 1 and old < pl.QUEUE_CAPACITY and not c.flag(7)
                assert self.pending_write is not None
                slot, line = self.pending_write
                assert line == self.current_line() and slot == (self.write_index - 1) % pl.QUEUE_CAPACITY
                assert line not in self.generations and self.expected[line]['primarySteps'] > 0
                snapshot = self.snapshot(slot)
                self.check_geometry(snapshot, self.expected[line])
                assert snapshot['remaining'] == self.expected[line]['primarySteps']
                assert snapshot['endRate'] == 0
                self.add_generation(line, slot, self.expected[line], snapshot, now)
                self.publications.append(dict(cycle=now, generation=line, countBefore=old,
                    countAfter=value, readIndex=self.read_index, writeIndex=self.write_index, **snapshot))
                self.pending_write = None
                kind = 'publish'
            else:
                assert self.clock.vector == 17 and value == old - 1 and not c.flag(7)
                assert self.fifo and self.pending_read == self.fifo[0]
                first = self.fifo.popleft()
                slot = self.generations[first]['slot']
                generation = self.repeats.get(slot,first)
                assert generation == self.last_selected_generation
                state = self.generations[generation]
                if generation != first:
                    assert self.generations[first]['retirementCycle'] is not None
                    assert self.snapshot(slot)['flags'] & self.REPEAT_DONE
                    del self.repeats[slot]
                assert state['activationCycle'] is not None and state['retirementCycle'] is None
                assert self.snapshot(state['slot'])['remaining'] == 0
                assert self.pending_tail_commit is None
                state['retirementCycle'] = now
                self.retirements.append(dict(cycle=now, generation=generation, slot=state['slot'], countAfter=value))
                del self.slots[state['slot']]
                self.pending_read = None
                kind = 'retire'
            self.count = value
            assert len(self.fifo) == len(self.slots) == value
            if self.fifo:
                assert self.generations[self.fifo[0]]['slot'] == self.read_index
            self.count_events.append(dict(cycle=now, count=value, kind=kind))
        elif address == self.direction_owner and value == 1:
            assert self.clock.vector == 17
            assert self.activation_range[0] <= self.clock.instruction_pc < self.activation_range[1]
            generation = self.active_generation
            assert generation is not None
            if self.repeat_handoff is not None and generation == self.repeat_handoff['first']:
                rec = self.repeat_handoff
                assert self.c.get(q,2) == self.base+rec['slot']*pl.SLOT_SIZE
                generation = rec['second']
                self.active_generation = self.last_selected_generation = generation
            state = self.generations[generation]
            assert state['activationCycle'] is None and self.pending_tail_commit is None
            snapshot = self.snapshot(state['slot'])
            self.check_geometry(snapshot, state['expected'])
            assert snapshot['immutableHex'] == state['latest']['immutableHex']
            assert snapshot['startRate'] == state['latest']['startRate'] and snapshot['endRate'] == state['latest']['endRate']
            assert snapshot['remaining'] == state['expected']['primarySteps']
            state['activationCycle'] = now
            self.activations.append(dict(cycle=now, generation=generation, **snapshot))

    def before_vector(self):
        assert self.pending_grid is None and not self.grid.expected, 'IRQ interrupted grid publication'
        assert self.pending_repeat is None and self.repeat_handoff is None
        assert self.vector_before is None and not self.active_bytes and self.pending_read is None
        generation = self.active_generation
        snapshot = self.snapshot(self.generations[generation]['slot']) if generation is not None else None
        before = dict(generation=generation, snapshot=snapshot,
                      retirementCount=len(self.retirements), physicalOffset=len(self.physical_edges))
        self.vector_before = before
        self.vector_edges = []
        return before

    def after_vector(self, before, entry, clock):
        assert before is self.vector_before and clock is self.clock
        assert not self.active_bytes and self.pending_read is None
        generation = before['generation']
        delta = [0, 0, 0, 0]
        consumed = 0
        if generation is not None:
            state = self.generations[generation]
            after = self.snapshot(state['slot'])
            if self.repeat_handoff is not None:
                rec = self.repeat_handoff
                assert generation == rec['first'] and state['slot'] == rec['slot']
                second = self.generations[rec['second']]
                assert second['activationCycle'] is not None and self.active_generation == rec['second']
                assert after['remaining'] == second['expected']['primarySteps']
                consumed = before['snapshot']['remaining']  # observed zero before the reload
            else:
                consumed = before['snapshot']['remaining'] - after['remaining']
            assert consumed in (0, 1)
            assert not consumed or clock.vector == 17
            if consumed:
                assert state['activationCycle'] is not None
                total = state['expected']['primarySteps']
                state['consumed'] += consumed
                assert state['consumed'] <= total
                for axis, signed in enumerate(state['expected']['deltaSigned']):
                    phase = 0 if axis == 3 else total // 2
                    count = (state['consumed'] * abs(signed) + total - 1 - phase) // total
                    count *= 1 if signed >= 0 else -1
                    delta[axis] = count - state['nominal'][axis]
                    state['nominal'][axis] = count
                assert all(abs(amount) <= 1 for amount in delta)
            # Geometry/rate/acceleration/lead are immutable during execution.
            for field in ('primaryAxis', 'delta', 'maximumRate', 'acceleration', 'leadGain'):
                assert after[field] == state['latest'][field], (generation, field)
        observed = [0, 0, 0]
        for axis_index, axis in enumerate(('X', 'Y', 'Z')):
            edges = [edge for edge in self.vector_edges if edge['axis'] == axis]
            assert [edge['value'] for edge in edges] in ([], [1, 0])
            if axis == 'Z' and getattr(self.fg, 'slope', None):
                assert delta[2] == 0
                self.fg.slope.observe(edges)
                continue
            if edges:
                assert consumed == 1 and all(edge['generation'] == generation for edge in edges)
                assert edges[0]['cycle'] < edges[1]['cycle'] and edges[0]['sign'] == edges[1]['sign']
                observed[axis_index] = edges[0]['sign']
                self.generations[generation]['physicalXYZ'][axis_index] += observed[axis_index]
        actual = [(axis, value, entry+stamp) for axis, value, stamp in self.c.edges if axis in ('X', 'Y', 'Z')]
        assert actual == [(edge['axis'], edge['value'], edge['cycle']) for edge in self.vector_edges]
        assert observed == delta[:3], (generation, observed, delta)
        self.nominal_xyz = [a+b for a, b in zip(self.nominal_xyz, delta[:3])]
        self.physical_xyz = [a+b for a, b in zip(self.physical_xyz, observed)]
        self.nominal_e += delta[3]
        nominal, motor = self.positions()
        assert nominal == [a+b for a, b in zip(self.initial_nominal, self.nominal_xyz)]
        if getattr(self.fg, 'slope', None):
            self.physical_xyz[2] = self.fg.slope.balance
        assert motor == [a+b for a, b in zip(self.initial_motor, self.physical_xyz)]
        for retirement in self.retirements[before['retirementCount']:]:
            state = self.generations[retirement['generation']]
            assert state['consumed'] == state['expected']['primarySteps']
            assert state['nominal'] == state['expected']['deltaSigned']
            assert state['physicalXYZ'] == state['expected']['deltaSigned'][:3]
        active = self.active_generation
        active_gain = self.generations[active]['latest']['leadGain'] if active is not None else 0
        self.repeat_handoff = None
        self.vector_before = None
        return dict(generation=generation, primarySlots=consumed, nominalEDelta=delta[3],
                    nominalXYZ=delta[:3], physicalXYZ=observed,
                    activeGeneration=active, activeLeadGain=active_gain)

    def can_finish(self):
        return (not self.fifo and self.count == 0 and self.active_generation is None
                and len(self.logical_commits) == len(self.expected)
                and self.pending_tail_commit is None and self.pending_read is None and self.pending_write is None
                and self.pending_grid is None and not self.grid.open
                and not self.repeats and self.pending_repeat is None and self.repeat_handoff is None)

    def report(self, foreground):
        assert self.can_finish() and not self.active_bytes and self.vector_before is None
        assert [row['line'] for row in self.logical_commits] == list(self.expected)
        nonzero = [line for line, row in self.expected.items() if row['primarySteps']]
        assert [row['generation'] for row in self.publications] == nonzero
        order = list(self.generations)
        assert [row['generation'] for row in self.activations] == order
        assert [row['generation'] for row in self.retirements] == order
        assert tune_stamps(self.c) == self.initial_tune
        for line, spec in self.expected.items():
            calls = [row for row in self.calls if row['line'] == line]
            assert sum(row['kind'] == self.EXTRA_CALLS[1] for row in calls) == 1
            assert sum(row['kind'] == self.EXTRA_CALLS[2] for row in calls) == bool(spec['primarySteps'])
            if self.calibration_calls and 'e' in self.fg.commands.manifest.entry(line).fields:
                guards = [row for row in calls if row['kind'] == self.calibration_calls[0]]
                assert len(guards) == 2 and all(row['returnValue'] == 1 for row in guards)
                prepare, = [row for row in calls if row['kind'] == self.EXTRA_CALLS[1]]
                assert guards[0]['end'] <= guards[1]['start'] < guards[1]['end'] <= prepare['start']
                if self.calibration_sites:
                    assert tuple(row['returnPc'] for row in guards) == self.calibration_sites[self.INLINE_CALIBRATION]
                    wait, = [row for row in calls if row['kind'] == self.CALIBRATION_WAIT]
                    assert guards[0]['end'] <= wait['start'] < wait['end'] <= guards[1]['start']
        for row in self.calls:
            row['ownBodyCycles'] = sum(max(0, min(end, row['end']) - max(start, row['start']))
                                      for start, end in foreground['foregroundSlices'])
            row['inclusiveBodyCycles'] = row['end'] - row['start']
            assert 0 < row['ownBodyCycles'] <= row['inclusiveBodyCycles']
        occupancy = Counter()
        for a, b in zip(self.count_events, self.count_events[1:]):
            occupancy[a['count']] += b['cycle'] - a['cycle']
        slots = [row['slot'] for row in self.publications if 'repeatOf' not in row]
        for call in self.calls:
            if call['kind'] == self.EXTRA_CALLS[3] and call['lookahead']['publication'] is not None:
                validate_tail_publication(call['lookahead']['publication'], call['lookahead'],
                                          foreground['observedIclearIntervals'])
        intervals = foreground['observedIclearIntervals']
        grid_calls = [c for c in self.calls if c['kind'] == self.GRID_CALL]
        assert sum(c['gridCount'] for c in grid_calls) == len(self.grid_transactions)
        for record in self.grid_transactions:
            call, = [c for c in grid_calls if c['line'] == record['line'] and c['start'] == record['callStart']]
            cycles = [s['cycle'] for s in record['stores']]
            assert cycles == sorted(set(cycles)) and call['start'] < cycles[0] <= cycles[-1] < call['end']
            mask, = [(a,b) for a,b in intervals if all(a <= cycle < b for cycle in cycles)]
            assert mask[0] == record['maskStart']
        for record in self.repeat_transactions:
            cycles = [record['start']] + [s['cycle'] for s in record['stores']]
            assert cycles == sorted(set(cycles)) and record['end'] == cycles[-1]
            mask, = [(a,b) for a,b in intervals if all(a <= cycle < b for cycle in cycles)]
            assert mask[0] == record['maskStart']
        return dict(lookaheadSchema=LOOKAHEAD_SCHEMA,
            repeatSchema='shared-slot-logical-generations-v1',repeatTransactions=self.repeat_transactions,
            gridSchema='live-suffix-generation-mask-v1', gridTransactions=self.grid_transactions,
            publications=self.publications, activations=self.activations,
            retirements=self.retirements, pointerSelections=self.selections, pointerReleases=self.releases,
            oldTailTransactions=self.tail_transactions, logicalCommits=self.logical_commits,
            completedCalls=self.calls, foregroundStoreCounts=dict(self.store_counts),
            physicalXYZEdges=self.physical_edges, signedNominalXYZ=self.nominal_xyz,
            signedPhysicalXYZ=self.physical_xyz, nominalESteps=self.nominal_e,
            generations=[self.generations[key] for key in order], countEvents=self.count_events,
            occupancyCycles=dict(occupancy), coverage=dict(maximumCount=max(row['count'] for row in self.count_events),
                sawAtLeastTen=any(row['count'] >= 10 for row in self.count_events),
                sawFull=any(row['count'] == pl.QUEUE_CAPACITY for row in self.count_events),
                sawWrap=any(a == pl.QUEUE_CAPACITY-1 and b == 0 for a, b in zip(slots, slots[1:])),
                reusedSlots=len(slots)-len(set(slots))),
            releaseProof=False,
            scope='Finite declared warm G1 generations, actual publication/activation/retirement and legal tail ownership; signed unclipped XYZ pulses and independent nominal E; prepared prefix is declared prehistory, no global or release proof')
