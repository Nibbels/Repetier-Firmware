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
from planner_foreground import PlannerForeground, tune_stamps


def validate_lookahead_guard_binding(binding):
    """Decode the linked CLI/count/threshold gate, not a report decision."""
    assert binding['function'].startswith('MotionPlanner::updateLookahead(')
    start, size, pc = binding['start'], binding['bytes'], binding['readPc']
    assert all(type(v) is int for v in (start, size, pc, binding['countAddress']))
    assert start <= pc-2 and pc+10 <= start+size
    raw = bytes.fromhex(binding['gateBytes'])
    assert len(raw) == 12 and raw[:2] == bytes.fromhex('f894'), 'guard CLI'
    load = int.from_bytes(raw[2:4], 'little')
    assert load & 0xfe0f == 0x9000, 'guard LDS'
    register = (load >> 4) & 31
    assert int.from_bytes(raw[4:6], 'little') == binding['countAddress']
    compare = int.from_bytes(raw[6:8], 'little')
    assert compare & 0xf000 == 0x3000 and ((compare >> 4) & 15)+16 == register
    assert (((compare >> 4) & 0xf0) | (compare & 15)) == 3, 'guard threshold'
    assert raw[8:10] == bytes.fromhex('08f4'), 'guard BRCC skips denial jump'
    jump = int.from_bytes(raw[10:12], 'little')
    assert jump & 0xf000 == 0xc000
    offset = jump & 0xfff
    if offset & 0x800:
        offset -= 0x1000
    assert start <= pc+10+2*offset < start+size
    return binding


def lookahead_guard_layout(img, name):
    start, size = img.symbols[name], img.sizes[name]
    address = img.addr('PrintLine::queue') + pl.QUEUE_METADATA + 4
    sites = [pc for pc, (length, op, args, _) in img.code.items()
             if start <= pc < start+size and length == 4 and op == 'lds'
             and int(args[1], 0) == address]
    assert len(sites) == 1, ('one linked Lookahead count read', name, sites)
    pc, = sites
    assert [img.code[p][1] for p in (pc-2, pc, pc+4, pc+6, pc+8)] == ['cli', 'lds', 'cpi', 'brcc', 'rjmp']
    return validate_lookahead_guard_binding(dict(function=name, start=start, bytes=size,
        readPc=pc, countAddress=address, gateBytes=bytes(img.flash[pc-2:pc+10]).hex()))


class ManifestPlannerForeground:
    EXTRA_CALLS = PlannerForeground.EXTRA_CALLS
    COST_CALLS = PlannerForeground.COST_CALLS
    CALIBRATION_CALLS = PlannerForeground.CALIBRATION_CALLS
    INLINE_CALIBRATION = PlannerForeground.INLINE_CALIBRATION
    CALIBRATION_WAIT = PlannerForeground.CALIBRATION_WAIT
    calibration_observation = PlannerForeground.calibration_observation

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
        assert self.c.get(self.queue, 2) == 0
        assert self.count == len(prefixes) and 0 < self.count <= 24
        self.fifo, self.slots, self.generations = deque(), {}, {}
        self.publications, self.activations, self.retirements = [], [], []
        self.selections, self.releases, self.tail_transactions = [], [], []
        self.calls, self.logical_commits, self.physical_edges = [], [], []
        self.count_events = [dict(cycle=0, count=self.count, kind='declared-prefix')]
        self.store_counts = Counter()
        self.blocked = {}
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
            assert slot == (self.read_index + offset) % 24
            snapshot = self.snapshot(slot)
            self.check_geometry(snapshot, spec)
            assert snapshot['remaining'] == spec['primarySteps']
            self.add_generation(generation, slot, spec, snapshot, cycle=0)
        assert self.write_index == (self.read_index + self.count) % 24
        has_e = any('e' in entry.fields for entry in foreground.commands.manifest.entries)
        self.calibration_calls, self.calibration_sites = (self.calibration_observation(self.c.img) if has_e else ((), {}))
        tokens = self.EXTRA_CALLS + self.COST_CALLS + self.calibration_calls
        self.kinds = {pc: next((token for token in tokens if token in item['name']), None)
                      for pc, item in foreground.calls.items()}
        self.kinds = {pc: kind for pc, kind in self.kinds.items() if kind is not None}
        for token in self.EXTRA_CALLS[1:3] + self.COST_CALLS + self.calibration_calls:
            assert sum(kind == token for kind in self.kinds.values()) == 1, token
        lookahead, = [pc for pc, kind in self.kinds.items() if kind == self.EXTRA_CALLS[3]]
        self.lookahead_binding = lookahead_guard_layout(self.c.img, foreground.calls[lookahead]['name'])
        self.lookahead_original_read = self.c.read
        self.c.read = self.observe_lookahead_count_read

    def observe_lookahead_count_read(self, address):
        # Forward exactly once. get() below only checks the existing SRAM
        # mirror; it never performs another peripheral/CPU read.
        value = self.lookahead_original_read(address)
        binding = self.lookahead_binding
        if self.clock.instruction_pc == binding['readPc']:
            assert self.clock.vector is None and address == self.queue+4
            assert not self.c.flag(7), 'Lookahead count read must be IRQ protected'
            calls = [row for row in self.fg.active
                     if row.get('planner', {}).get('kind') == self.EXTRA_CALLS[3]]
            assert len(calls) == 1
            call, = calls
            assert call['function'] == binding['start']
            item = call['planner']
            assert item['line'] == self.current_line() and 'lookaheadCountRead' not in item
            assert value == self.count == self.c.get(self.queue+4)
            item['lookaheadCountRead'] = dict(cycle=self.clock.now(), pc=self.clock.instruction_pc,
                address=address, value=value, interruptsEnabled=False, binding=binding)
        return value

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
        if kind == self.EXTRA_CALLS[1]:
            assert self.expected[line]['primarySteps'] >= 0
            assert not any(item['line'] == line for item in self.logical_commits)
            row['planner']['publicationsBefore'] = len(self.publications)
        elif kind == self.EXTRA_CALLS[2]:
            assert self.expected[line]['primarySteps'] > 0
            assert c.pair(24) == self.base + self.write_index * pl.SLOT_SIZE
            # Exact non-cloned signature uses r10:r11 for the last pointer.
            name = self.fg.calls[row['function']]['name']
            assert name == 'MotionPlanner::prepareCheckedMove(PrintLine&, float const*, float, unsigned char, bool, unsigned int, float const*)', name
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
        if kind == self.EXTRA_CALLS[3]:
            assert 'lookaheadCountRead' in item, 'missing executed Lookahead count read'
            assert row['start'] < item['lookaheadCountRead']['cycle'] < row['end']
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
        assert slot == (self.write_index - 1) % 24
        assert any(row.get('planner', {}).get('kind') == self.EXTRA_CALLS[3] for row in self.fg.active)
        state = self.generations[generation]
        assert state['activationCycle'] is None
        if generation not in self.blocked:
            assert offset == 1 and value == old | 128 and not old & 128
            assert not self.c.flag(7) and self.count >= 3
            latest = state['latest']
            assert latest['task'] == 0 and not old & 1 and latest['joinFlags'] & 1 and not latest['joinFlags'] & 2
            assert not self.snapshot(self.write_index)['joinFlags'] & 2
            self.blocked[generation] = dict(generation=generation, line=line, start=now,
                                           before=deepcopy(latest), stores=1,
                                           countAtAcquire=self.count, becameFollowing=False)
            return
        transaction = self.blocked[generation]
        assert transaction['line'] == line
        flags = old if offset == 1 else self.c.get(self.base + slot * pl.SLOT_SIZE + 1)
        assert flags & 128, 'old-tail transaction lost its block'
        transaction['stores'] += 1
        if offset == 1:
            assert old & 128 and value == old & ~128
            latest = self.snapshot(slot)
            assert latest['immutableHex'] == transaction['before']['immutableHex']
            assert latest['startRate'] == transaction['before']['startRate']
            assert latest['remaining'] == transaction['before']['remaining']
            assert 0 <= latest['endRate'] <= latest['maximumRate']
            assert latest['joinFlags'] in (transaction['before']['joinFlags'], transaction['before']['joinFlags'] | 2)
            self.check_geometry(latest, state['expected'])
            state['latest'] = latest
            transaction.update(end=now, after=deepcopy(latest), countAtRelease=self.count)
            self.tail_transactions.append(transaction)
            del self.blocked[generation]
        elif offset == 0:
            assert value == old | 2
        else:
            assert offset in (pl.V_END, pl.V_END + 1), ('illegal old-tail field', generation, offset)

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
                following = (c.get(q+2) + 1) % 24 if active and self.count >= 2 else None
                assert self.base + slot * pl.SLOT_SIZE != active, ('foreground overwrote active move', slot)
                if slot == following:
                    # The count>=3 acquisition excludes the reserved successor.
                    # Earlier entries may then retire while this same blocked
                    # tail is computed; Timer1 cannot reserve or activate it.
                    generation = self.slots.get(slot)
                    assert generation in self.blocked, ('foreground overwrote reserved move', slot)
                    self.blocked[generation]['becameFollowing'] = True
                if slot in self.slots:
                    self._old_tail_store(slot, offset, old, value, line, now)
                    self.store_counts['oldTail'] += 1
                else:
                    assert slot == self.write_index, ('unexpected unpublished slot', slot, self.write_index)
                    assert any(row.get('planner', {}).get('kind') == self.EXTRA_CALLS[1] for row in self.fg.active)
                    self.store_counts['unpublished'] += 1
            else:
                assert self.clock.vector == 17
            return
        if address == q+3:
            assert self.clock.vector is None and self.pending_write is None
            assert value == (self.write_index + 1) % 24
            self.pending_write = (self.write_index, self.current_line())
            self.write_index = value
        elif address == q+2:
            assert self.clock.vector == 17 and self.pending_read is None and self.fifo
            assert value == (self.read_index + 1) % 24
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
                assert value == old + 1 and old < 24 and not c.flag(7)
                assert self.pending_write is not None
                slot, line = self.pending_write
                assert line == self.current_line() and slot == (self.write_index - 1) % 24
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
                assert self.fifo and self.pending_read == self.fifo[0] == self.last_selected_generation
                generation = self.fifo.popleft()
                state = self.generations[generation]
                assert state['activationCycle'] is not None and state['retirementCycle'] is None
                assert self.snapshot(state['slot'])['remaining'] == 0
                assert generation not in self.blocked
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
            state = self.generations[generation]
            assert state['activationCycle'] is None and generation not in self.blocked
            snapshot = self.snapshot(state['slot'])
            self.check_geometry(snapshot, state['expected'])
            assert snapshot['immutableHex'] == state['latest']['immutableHex']
            assert snapshot['startRate'] == state['latest']['startRate'] and snapshot['endRate'] == state['latest']['endRate']
            assert snapshot['remaining'] == state['expected']['primarySteps']
            state['activationCycle'] = now
            self.activations.append(dict(cycle=now, generation=generation, **snapshot))

    def before_vector(self):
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
        assert motor == [a+b for a, b in zip(self.initial_motor, self.physical_xyz)]
        for retirement in self.retirements[before['retirementCount']:]:
            state = self.generations[retirement['generation']]
            assert state['consumed'] == state['expected']['primarySteps']
            assert state['nominal'] == state['expected']['deltaSigned']
            assert state['physicalXYZ'] == state['expected']['deltaSigned'][:3]
        active = self.active_generation
        active_gain = self.generations[active]['latest']['leadGain'] if active is not None else 0
        self.vector_before = None
        return dict(generation=generation, primarySlots=consumed, nominalEDelta=delta[3],
                    nominalXYZ=delta[:3], physicalXYZ=observed,
                    activeGeneration=active, activeLeadGain=active_gain)

    def can_finish(self):
        return (not self.fifo and self.count == 0 and self.active_generation is None
                and len(self.logical_commits) == len(self.expected)
                and not self.blocked and self.pending_read is None and self.pending_write is None)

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
        slots = [row['slot'] for row in self.publications]
        return dict(publications=self.publications, activations=self.activations,
            retirements=self.retirements, pointerSelections=self.selections, pointerReleases=self.releases,
            oldTailTransactions=self.tail_transactions, logicalCommits=self.logical_commits,
            completedCalls=self.calls, foregroundStoreCounts=dict(self.store_counts),
            physicalXYZEdges=self.physical_edges, signedNominalXYZ=self.nominal_xyz,
            signedPhysicalXYZ=self.physical_xyz, nominalESteps=self.nominal_e,
            generations=[self.generations[key] for key in order], countEvents=self.count_events,
            occupancyCycles=dict(occupancy), coverage=dict(maximumCount=max(row['count'] for row in self.count_events),
                sawAtLeastTen=any(row['count'] >= 10 for row in self.count_events),
                sawFull=any(row['count'] == 24 for row in self.count_events),
                sawWrap=any(a == 23 and b == 0 for a, b in zip(slots, slots[1:])),
                reusedSlots=len(slots)-len(set(slots))),
            releaseProof=False,
            scope='Finite declared warm G1 generations, actual publication/activation/retirement and legal tail ownership; signed unclipped XYZ pulses and independent nominal E; prepared prefix is declared prehistory, no global or release proof')
