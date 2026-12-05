#!/usr/bin/env python3
"""Inspect/replay the actual linked Beta pressure fit in selected recovery images.

No recompilation or host replacement of AVR arithmetic, peripheral simulation,
hardware timing claim, or global stack/WCET proof. Without --abi-manifest this
only inventories the actual entry candidates, DWARF layouts and callsites.

After reviewing that inventory, a manifest binds each board's exact ELF and
entry digest to the observed argument locations. It contains source_sha and
boards[board] = {elf_sha256, entry, entry_sha256, owner, owner_register,
epoch_register, output_register, review}. For the cooperative implementation,
boards[board] has mode="cooperative", begin={entry ABI}, advance={entry ABI};
elf_sha256 remains at board level. owner is trace or pressure;
owner_register may be null for a reviewed global-object specialization, and
epoch_register may be null when the entry reads ScanPressure::traceEpoch_.
Do not infer a clone ABI merely from its demangled name. A finishClearance-only
image is inventoried but deliberately not invoked by this fit-only harness.

Default input must contain all four successful boards. Repeat --board to inspect
or execute an explicitly partial artifact; missing boards and source failures
remain in the output, and a partial result is never a four-image qualification.
Canonical standard-recovery and native-avr-recovery summaries are supported.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
# Same instruction semantics pinned by the active linked_timer1.py loader.
INTERPRETER_BLOB = '8728ea63b8cfac7ceceff04021787e742ac9b6dc'
INCOMPLETE, READY, INVALID, OVERFLOW, NO_KINK, UNSUPPORTED, UNSTABLE, OUT_OF_RANGE, PENDING = range(9)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_boards(summary, requested):
    profile = summary.get('build_profile') or summary.get('profile')
    assert profile in ('standard-recovery', 'native-avr-recovery'), ('unreviewed build profile', profile)
    available = set(summary['targets'])
    assert available <= set(BOARDS), ('unknown artifact targets', available-set(BOARDS))
    if requested is None:
        assert available == set(BOARDS) and not summary['failures'], \
            'Incomplete input; select explicit --board values for a partial diagnostic'
        selected = BOARDS
    else:
        assert requested and len(requested) == len(set(requested)), 'duplicate/empty board selection'
        assert set(requested) <= set(BOARDS)
        assert set(requested) <= available, ('selected board has no successful image metadata', set(requested)-available)
        selected = tuple(board for board in BOARDS if board in requested)
    return profile, selected


class Dwarf:
    """Read exact ELF types; never use guessed host or historical offsets."""
    def __init__(self, elf):
        raw = subprocess.check_output(['readelf', '--debug-dump=info', str(elf)], text=True)
        pattern = re.compile(r'^\s*<(\d+)><([0-9a-f]+)>: Abbrev Number: \d+(?: \((DW_TAG_\w+)\))?', re.M)
        blocks = list(pattern.finditer(raw))
        self.nodes = {}
        stack = []
        for i, block in enumerate(blocks):
            depth, offset, tag = int(block[1]), int(block[2], 16), block[3]
            stack = stack[:depth]
            if tag is None:
                continue
            body = raw[block.end():blocks[i+1].start() if i+1 < len(blocks) else len(raw)]
            attrs = dict(re.findall(r'DW_AT_(\w+)\s*:\s*([^\n]+)', body))
            node = {'offset': offset, 'tag': tag, 'attrs': attrs,
                    'children': [], 'parent': stack[-1] if stack else None}
            self.nodes[offset] = node
            if stack:
                stack[-1]['children'].append(node)
            stack.append(node)

    def attribute(self, node, key):
        if key in node['attrs']:
            return node['attrs'][key]
        for indirect in ('abstract_origin', 'specification'):
            if indirect in node['attrs']:
                return self.attribute(self.reference(node['attrs'][indirect]), key)
        return None

    def name(self, node):
        return (self.attribute(node, 'name') or '').rsplit(': ', 1)[-1]

    def qualified(self, node):
        name = self.name(node)
        if '::' in name:
            return name
        parent = node['parent']
        while parent:
            if parent['tag'] in ('DW_TAG_namespace', 'DW_TAG_class_type', 'DW_TAG_structure_type'):
                name = self.name(parent) + '::' + name
            parent = parent['parent']
        return name

    def reference(self, raw):
        match = re.fullmatch(r'<0x([0-9a-f]+)>', raw.strip())
        assert match, ('unrecognized DWARF reference', raw)
        return self.nodes[int(match[1], 16)]

    def target(self, node):
        result = self.reference(self.attribute(node, 'type'))
        while result['tag'] in ('DW_TAG_typedef', 'DW_TAG_const_type', 'DW_TAG_volatile_type'):
            result = self.reference(self.attribute(result, 'type'))
        return result

    def size(self, node):
        return int(self.attribute(node, 'byte_size'), 0)

    def members(self, node):
        result = {}
        for child in node['children']:
            if child['tag'] != 'DW_TAG_member' or 'data_member_location' not in child['attrs']:
                continue
            raw = child['attrs']['data_member_location']
            match = re.search(r'DW_OP_plus_uconst: (\d+)', raw)
            assert match or raw.isdecimal(), ('member location', raw)
            result[self.name(child)] = (int(match[1] if match else raw), child)
        return result

    def complete_types(self, qualified):
        records = [node for node in self.nodes.values()
                   if node['tag'] in ('DW_TAG_class_type', 'DW_TAG_structure_type')
                   and self.qualified(node) == qualified and 'byte_size' in node['attrs']
                   and self.members(node)]
        assert records, ('missing complete linked type', qualified)
        return records

    def layouts(self, source_capacity=None):
        outputs = []
        for pressure in self.complete_types('Calibration::ScanPressure'):
            pm = self.members(pressure)
            trace = self.target(pm['trace_'][1])
            assert self.qualified(trace) == 'PressureMeasurement::ProbeTrace'
            tm = self.members(trace)
            array = self.target(tm['points_'][1])
            assert array['tag'] == 'DW_TAG_array_type'
            dimensions = [c for c in array['children'] if c['tag'] == 'DW_TAG_subrange_type']
            assert len(dimensions) == 1
            capacity = int(self.attribute(dimensions[0], 'upper_bound'), 0) + 1
            assert capacity == 24, ('unreviewed trace capacity', capacity)
            if source_capacity is not None:
                assert capacity == source_capacity, 'source/linked capacity mismatch'
            point = self.target(array)
            assert self.qualified(point) == 'PressureMeasurement::ProbeTrace::Point'
            assert self.size(point) == 4
            assert {k: v[0] for k, v in self.members(point).items()} == {'z': 0, 'digits': 2}
            for _, member in self.members(point).values():
                scalar = self.target(member)
                assert self.size(scalar) == 2 and 'signed' in self.attribute(scalar, 'encoding')
                assert 'unsigned' not in self.attribute(scalar, 'encoding')
            end = 4 * capacity
            extra = {}
            expected = {'points_': 0}
            if 'work_' in tm:
                work = self.target(tm['work_'][1])
                wm = self.members(work)
                work_members = {'best': 0, 'scale': 16, 'inverseScale': 20,
                                'affineLoss': 24, 'nullLoss': 28,
                                'coordinateTolerance': 32, 'freeSum': 36,
                                'index': 40, 'phase': 41, 'ambiguous': 42}
                assert self.size(work) == 43
                assert {k: v[0] for k, v in wm.items()} == work_members
                candidate = self.target(wm['best'][1])
                assert self.size(candidate) == 16
                assert {k: v[0] for k, v in self.members(candidate).items()} == dict(c=0, b=4, slope=8, sse=12)
                expected['work_'] = end
                extra = dict(work_offset=end, work_size=43, work_members=work_members)
                end += 43
            expected.update({'beganAt_': end, 'lastReadAt_': end+4,
                             'epoch_': end+8, 'lastSequence_': end+10,
                             'count_': end+12, 'status_': end+13, 'active_': end+14})
            assert {k: v[0] for k, v in tm.items()} == expected
            assert self.size(trace) == end+15
            outputs.append({'pressure_size': self.size(pressure), 'trace_offset': pm['trace_'][0],
                            'trace_epoch_offset': pm['traceEpoch_'][0], 'trace_size': self.size(trace),
                            'trace_members': expected, 'capacity': capacity, **extra})
        assert all(record == outputs[0] for record in outputs), 'inconsistent linked ScanPressure types'
        expected_fit = {'zSteps': 0, 'zUnroundedSteps': 4, 'slopeDigitsPerStep': 8,
                        'baselineDigits': 12, 'residualSse': 16, 'loadedCount': 20, 'freeCount': 21}
        for fit in self.complete_types('PressureMeasurement::ProbeTrace::Fit'):
            assert self.size(fit) == 22
            assert {k: v[0] for k, v in self.members(fit).items()} == expected_fit
        return dict(outputs[0], fit_size=22, fit_members=expected_fit)

    def parameters(self, address):
        result = []
        for node in self.nodes.values():
            if node['tag'] != 'DW_TAG_subprogram' or 'low_pc' not in node['attrs']:
                continue
            if int(node['attrs']['low_pc'], 0) != address:
                continue
            params = [dict(name=self.name(c), attrs=c['attrs']) for c in node['children']
                      if c['tag'] == 'DW_TAG_formal_parameter']
            result.append({'name': self.name(node), 'attrs': node['attrs'], 'parameters': params})
        return result


def source_capacity(header):
    body = header.read_text().split('class PressureMeasurement::ProbeTrace {', 1)[1]
    match = re.search(r'static constexpr uint8_t capacity = (\d+);', body)
    assert match
    return int(match[1])


def entry_code(img, name):
    start, size = img.symbols[name], img.sizes[name]
    assert size > 0 and start < 0x40000
    return [(pc, img.code[pc]) for pc in sorted(img.code) if start <= pc < start+size]


def entry_digest(img, name):
    return hashlib.sha256(json.dumps(entry_code(img, name), separators=(',', ':')).encode()).hexdigest()


def branch_target(pc, instruction):
    width, op, args, _ = instruction
    if op in ('call', 'jmp'):
        return int(args[0], 0)
    if op in ('rcall', 'rjmp'):
        return pc + width + int(args[0][1:])
    return None


def inventory(img, dwarf):
    rows = []
    for name in sorted(img.symbols):
        if not any(token in name for token in ('ProbeTrace::fit(', 'ProbeTrace::beginFit(', 'ProbeTrace::advanceFit(',
                                                     'ScanPressure::fitTrace(', 'ScanPressure::beginFitTrace(',
                                                     'ScanPressure::advanceFitTrace(', 'ScanProbe::finishClearance(')):
            continue
        if not img.sizes.get(name) or img.symbols[name] >= 0x40000:
            continue
        address = img.symbols[name]
        sites = []
        pcs = sorted(img.code)
        for i, pc in enumerate(pcs):
            if branch_target(pc, img.code[pc]) == address:
                sites.append([(p, img.code[p]) for p in pcs[max(0, i-8):i+3]])
        rows.append({'entry': name, 'address': address, 'bytes': img.sizes[name],
                     'entry_sha256': entry_digest(img, name),
                     'first_instructions': entry_code(img, name)[:24],
                     'callsite_windows': sites, 'dwarf': dwarf.parameters(address)})
    assert rows, 'no fit or enclosing finishClearance entry found; inspect inlining before execution'
    return rows


def fixtures(capacity):
    assert capacity >= 16
    rows = []
    for n in range(5, capacity+1):
        span = 50 * (n-1)
        for origin, baseline in ((-32768, -28000), (-span, 650), (32767-span, 28000)):
            knot = origin + 50 * (n-3) + 25.25
            points = [(origin+50*i, round(baseline-4*max(0, knot-origin-50*i))) for i in range(n)]
            rows.append({'name': f'n{n}-origin{origin}', 'points': points, 'expected': READY})
    rows.extend([
        {'name': 'affine', 'points': [(i*20, -1000+i*50) for i in range(capacity)], 'expected': NO_KINK},
        {'name': 'flat', 'points': [(i*20, 650) for i in range(capacity)], 'expected': NO_KINK},
        {'name': 'tensile', 'points': [(i, 100-10*min(i, 2)) for i in range(6)], 'expected': NO_KINK},
        {'name': 'strict-support', 'points': [(i*50, 650-4*max(0, 100-i*50)) for i in range(5)], 'expected': UNSUPPORTED},
        # A distinct near-tie is deliberately rejected at binary32 precision.
        {'name': 'near-tied', 'points': list(enumerate((3,-5,0,-1,1,3,4,4,2,1,-5,5,2))), 'expected': UNSTABLE},
        {'name': 'empty', 'points': [], 'expected': INCOMPLETE},
        {'name': 'short', 'points': [(i, i*10) for i in range(4)], 'expected': INCOMPLETE},
    ])
    base = next(row['points'] for row in rows if len(row['points']) == capacity)
    for name, changes, expected in (
            ('stale-epoch', {'requested_epoch': 8}, INVALID),
            ('inactive', {'active': False}, INVALID),
            ('capture-invalid', {'capture_status': INVALID}, INVALID),
            ('capture-overflow', {'capture_status': OVERFLOW}, OVERFLOW),
            ('capture-out-of-range', {'capture_status': OUT_OF_RANGE}, OUT_OF_RANGE)):
        rows.append(dict(name=name, points=base, expected=expected, **changes))
    # Full signed-16 coordinate span and irregular spacing, still valid input.
    z = [-32768,-30000,-25000,-20000,-15000,-10000,-1000,0,500,2000,5000,10000,15000,20000,25000,32767]
    rows.append({'name': 'full-coordinate-span', 'points': [(p, round(650-max(0, -10000.25-p))) for p in z], 'expected': READY})
    for row in rows:
        assert len(row['points']) <= capacity
        assert all(-32768 <= z <= 32767 and -32768 <= p <= 32767 for z, p in row['points'])
        assert all(a[0] < b[0] for a, b in zip(row['points'], row['points'][1:]))
    return rows


def oracle(reference, fixture):
    if fixture['expected'] != READY:
        return None
    result = reference.fit_hinge([(-z, -p) for z, p in fixture['points']], model='A', min_left_distinct=2)
    assert result['status'] == 'fitted', (fixture['name'], result)
    assert result['support']['distinct_strictly_below_c'] >= 2
    assert result['support']['distinct_strictly_above_c'] >= 3
    return result


def decode_result(data, status, fixture, reference):
    result = None
    if status == READY:
        z, mark, slope, baseline, sse, loaded, free = struct.unpack('<iffffBB', data)
        expected = oracle(reference, fixture)
        assert abs(mark+expected['c']) < 0.01, (fixture['name'], 'mark', mark, expected['c'])
        assert math.isclose(slope, expected['q'], abs_tol=0.0001, rel_tol=0.0001)
        assert math.isclose(baseline, -expected['b'], abs_tol=0.02, rel_tol=0.00001)
        assert math.isclose(sse, expected['sse'], abs_tol=0.02, rel_tol=0.005)
        assert z == int(mark+0.5 if mark >= 0 else mark-0.5)
        assert loaded >= 3 and free >= 2 and loaded+free <= len(fixture['points'])
        result = dict(z_steps=z, mark=mark, slope=slope, baseline=baseline, sse=sse,
                      loaded=loaded, free=free, reference_mark=-expected['c'])
    else:
        assert data == bytes([0xa5])*22, 'rejected fit mutated output'
    return result


def invoke(mod, img, layout, abi, fixture, reference):
    entry = abi['entry']
    assert 'ProbeTrace::fit(' in entry or 'ScanPressure::fitTrace(' in entry, 'finishClearance requires its own reviewed fixture'
    assert abi['entry_sha256'] == entry_digest(img, entry)
    assert abi['owner'] in ('trace', 'pressure') and len(abi['review'].strip()) >= 20
    registers = [abi.get(key) for key in ('owner_register', 'epoch_register', 'output_register')]
    registers = [value for value in registers if value is not None]
    assert len(set(registers)) == len(registers), 'overlapping reviewed arguments'
    c = mod.CPU(img)
    pressure = img.addr('Calibration::scanPressure')
    assert img.sizes['Calibration::scanPressure'] == layout['pressure_size']
    trace = pressure + layout['trace_offset']
    c.mem[pressure:pressure+layout['pressure_size']] = bytes(layout['pressure_size'])
    fields = layout['trace_members']
    for index, (z, p) in enumerate(fixture['points']):
        c.put(trace+4*index, z, 2)
        c.put(trace+4*index+2, p, 2)
    c.put(trace+fields['epoch_'], 7, 2)
    c.put(trace+fields['count_'], len(fixture['points']))
    c.put(trace+fields['status_'], fixture.get('capture_status', INCOMPLETE))
    c.put(trace+fields['active_'], int(fixture.get('active', True)))
    epoch = fixture.get('requested_epoch', 7)
    c.put(pressure+layout['trace_epoch_offset'], epoch, 2)
    output = img.addr('__bss_end') + 16
    assert output + layout['fit_size'] + 16 < 0x2100
    c.mem[output-8:output+layout['fit_size']+8] = bytes([0xa5]) * (layout['fit_size']+16)
    # Nonzero, distinct sentinels detect accidental ABI register clobbering.
    for register in (*range(2, 18), 28, 29):
        c.r[register] = (register * 37 + 19) & 255
    for key, value in (('owner_register', trace if abi['owner'] == 'trace' else pressure),
                       ('epoch_register', epoch), ('output_register', output)):
        register = abi.get(key)
        if register is None:
            assert key != 'output_register'
            continue
        assert register in range(8, 25, 2), ('unreviewed argument register', key, register)
        c.setpair(register, value)
    c.sreg = 128
    saved = bytes(c.r[2:18])+bytes(c.r[28:30])
    globals_before = bytes(c.mem[0x200:img.addr('__bss_end')])
    c.run(img.symbols[entry], limit=2000000)
    status = c.r[24]
    assert status == fixture['expected'], (img.board, fixture['name'], 'status', status, fixture['expected'])
    assert saved == bytes(c.r[2:18])+bytes(c.r[28:30]) and c.r[1] == 0
    assert c.flag(7) and not c.edges and c.sp == 0x21ff and not c.return_stack
    assert bytes(c.mem[0x200:img.addr('__bss_end')]) == globals_before, 'fit mutated published globals'
    assert c.mem[output-8:output] == bytes([0xa5])*8
    assert c.mem[output+layout['fit_size']:output+layout['fit_size']+8] == bytes([0xa5])*8
    assert c.minsp > output+layout['fit_size']+8, 'stack overlaps fixture/output'
    result = decode_result(bytes(c.mem[output:output+22]), status, fixture, reference)
    calls = Counter(name for name, _ in c.calls)
    softfloat = {name: count for name, count in calls.items() if re.search(r'__\w*sf\w*|lround|roundf', name)}
    return dict(name=fixture['name'], count=len(fixture['points']), status=status,
                own_cycles=c.cy, stack_bytes_including_entry_return=0x21ff-c.minsp,
                maximum_observed_mask_cycles=c.maxirq,
                instructions=sum(c.hit.values()), calls=dict(calls), softfloat_calls=softfloat,
                result=result)


def invoke_cooperative(mod, img, layout, abi, fixture, reference):
    """Run the selected state machine, returning through the real ABI per slice.

    Interrupts are enabled but no peripherals are simulated here. Slice cycles
    are own instruction demand, not elapsed time under interrupt interference.
    Caller scheduling, cancellation and raw guards have their separate replay.
    """
    assert abi['mode'] == 'cooperative' and layout['work_size'] == 43
    c = mod.CPU(img)
    pressure = img.addr('Calibration::scanPressure')
    assert img.sizes['Calibration::scanPressure'] == layout['pressure_size']
    trace = pressure + layout['trace_offset']
    c.mem[pressure:pressure+layout['pressure_size']] = bytes(layout['pressure_size'])
    fields = layout['trace_members']
    for index, (z, p) in enumerate(fixture['points']):
        c.put(trace+4*index, z, 2)
        c.put(trace+4*index+2, p, 2)
    c.put(trace+fields['epoch_'], 7, 2)
    c.put(trace+fields['count_'], len(fixture['points']))
    c.put(trace+fields['status_'], fixture.get('capture_status', INCOMPLETE))
    c.put(trace+fields['active_'], int(fixture.get('active', True)))
    epoch = fixture.get('requested_epoch', 7)
    c.put(pressure+layout['trace_epoch_offset'], epoch, 2)
    output = img.addr('__bss_end') + 16
    assert output + layout['fit_size'] + 16 < 0x2100
    c.mem[output-8:output+layout['fit_size']+8] = bytes([0xa5]) * (layout['fit_size']+16)
    original_globals = bytes(c.mem[0x200:img.addr('__bss_end')])
    mutable = ((trace+layout['work_offset'], layout['work_size']),
               (trace+fields['status_'], 1))
    slices = []

    def run_entry(reviewed, kind):
        entry = reviewed['entry']
        token = '::beginFit(' if kind == 'begin' else '::advanceFit('
        assert token in entry, ('unreviewed cooperative wrapper', entry)
        assert reviewed['entry_sha256'] == entry_digest(img, entry)
        assert reviewed['owner'] in ('trace', 'pressure') and len(reviewed['review'].strip()) >= 20
        register_bytes = []
        for key in ('owner_register', 'epoch_register', 'output_register'):
            register = reviewed.get(key)
            if register is not None:
                assert register in range(8, 25, 2), ('argument register', key, register)
                register_bytes.extend((register, register+1))
        assert len(register_bytes) == len(set(register_bytes)), 'overlapping reviewed arguments'
        # Arbitrary caller-saved state and distinct callee-saved sentinels keep
        # a hidden reliance on a previous slice's registers from passing.
        for register in range(32):
            c.r[register] = (register * 37 + 19 + len(slices) * 11) & 255
        c.r[1] = 0
        for key, value in (('owner_register', trace if reviewed['owner'] == 'trace' else pressure),
                           ('epoch_register', epoch), ('output_register', output)):
            register = reviewed.get(key)
            if register is not None:
                c.setpair(register, value)
            else:
                assert key != 'output_register' or kind == 'begin'
        c.sreg = 128
        saved = bytes(c.r[2:18])+bytes(c.r[28:30])
        before = c.cy
        phase = c.get(trace+layout['work_offset']+layout['work_members']['phase'])
        index = c.get(trace+layout['work_offset']+layout['work_members']['index'])
        c.run(img.symbols[entry], limit=2000000)
        status = c.r[24]
        assert saved == bytes(c.r[2:18])+bytes(c.r[28:30]) and c.r[1] == 0
        assert c.flag(7) and not c.edges and c.sp == 0x21ff and not c.return_stack
        observed_globals = bytearray(c.mem[0x200:img.addr('__bss_end')])
        for start, count in mutable:
            relative = start-0x200
            observed_globals[relative:relative+count] = original_globals[relative:relative+count]
        assert bytes(observed_globals) == original_globals, 'fit mutated capture or unrelated globals'
        assert c.mem[output-8:output] == bytes([0xa5])*8
        assert c.mem[output+layout['fit_size']:output+layout['fit_size']+8] == bytes([0xa5])*8
        assert c.minsp > output+layout['fit_size']+8, 'stack overlaps fixture/output'
        if status != READY or kind == 'begin':
            assert c.mem[output:output+22] == bytes([0xa5])*22, 'pending/rejected fit mutated output'
        slices.append(dict(kind=kind, phase_before=phase, index_before=index,
                           status=status, own_cycles=c.cy-before))
        return status

    status = run_entry(abi['begin'], 'begin')
    while status == PENDING:
        assert len(slices) <= 2*layout['capacity']-5, 'fit failed its finite slice bound'
        status = run_entry(abi['advance'], 'advance')
    assert status == fixture['expected'], (img.board, fixture['name'], 'status', status, fixture['expected'])
    if fixture['expected'] in (READY, NO_KINK, UNSUPPORTED, UNSTABLE):
        assert len(slices) == 1 + 2*len(fixture['points'])-5, ('changed phase count', fixture['name'], slices)
    result = decode_result(bytes(c.mem[output:output+22]), status, fixture, reference)
    calls = Counter(name for name, _ in c.calls)
    softfloat = {name: count for name, count in calls.items() if re.search(r'__\w*sf\w*|lround|roundf', name)}
    return dict(name=fixture['name'], count=len(fixture['points']), status=status,
                own_cycles=c.cy, maximum_observed_slice_cycles=max(s['own_cycles'] for s in slices),
                stack_bytes_including_entry_return=0x21ff-c.minsp,
                maximum_observed_mask_cycles=c.maxirq,
                instructions=sum(c.hit.values()), calls=dict(calls), softfloat_calls=softfloat,
                slices=slices, result=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--abi-manifest', type=Path)
    parser.add_argument('--board', action='append', choices=BOARDS,
                        help='explicit partial selection; repeat for multiple boards (default: all four successful boards)')
    args = parser.parse_args()
    # Clear previous success before validating even the input manifest.
    args.out.write_text(json.dumps({'selection_completed': False, 'all_four_executed': False,
                                    'partial_diagnostic': True, 'release_proof': False})+'\n')
    summary = json.loads((args.evidence/'summary.json').read_text())
    profile, selected = select_boards(summary, args.board)
    abi = json.loads(args.abi_manifest.read_text()) if args.abi_manifest else None
    if abi:
        assert abi['source_sha'] == summary['sha']
        assert set(selected) <= set(abi['boards']) <= set(BOARDS)
    interpreter = ROOT/'tools/avr-motion-diagnostics/linked_motion.py'
    data = interpreter.read_bytes()
    assert hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest() == INTERPRETER_BLOB
    mod = load('scan_linked_avr', interpreter)
    reference = load('scan_double_reference', ROOT/'tools/scan-hinge-fit.py')
    result = {'source_sha': summary['sha'], 'scope': __doc__, 'execution_requested': bool(abi),
              'selection_completed': False,
              'release_proof': False, 'interpreter_sha256': digest(ROOT/'tools/avr-motion-diagnostics/linked_motion.py'),
              'artifact_profile': profile, 'requested_boards': list(selected),
              'unselected_boards': [board for board in BOARDS if board not in selected],
              'unavailable_boards': [board for board in BOARDS if board not in summary['targets']],
              'input_failures': summary['failures'],
              'partial_diagnostic': True,
              'all_four_inspected': False, 'all_four_executed': False,
              'boards': {}}
    # Replace any earlier result before examining an image. An exception must
    # leave an explicitly incomplete diagnostic, not stale successful output.
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    with tempfile.TemporaryDirectory(prefix='scan-beta-linked-fit-') as td:
        archive = Path(td)/'firmware.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            for board in selected:
                directory = args.evidence/board
                assert digest(directory/'build/Repetier.ino.elf') == summary['targets'][board]['elf_sha256']
                assert digest(directory/'build/Repetier.ino.hex') == summary['targets'][board]['image_sha256']['Repetier.ino.hex']
                for path in ('symbols.txt', 'disassembly.txt', 'build/Repetier.ino.hex'):
                    z.write(directory/path, board+'/'+path)
        for board in selected:
            directory = args.evidence/board
            img = mod.Image(archive, board)
            # The interpreted instruction bytes must belong to the hashed HEX,
            # not a stale disassembly accidentally placed beside the ELF.
            for line in (directory/'disassembly.txt').read_text().splitlines():
                match = re.match(r'^\s*([0-9a-f]+):\s*(.*)$', line)
                if match:
                    # Objdump's raw-byte column is separated by a tab or at
                    # least two spaces. A data ASCII tail can start with a
                    # hex-looking word (for example 'ed reading'); never
                    # consume that tail as an extra instruction byte.
                    raw_column = re.split(r'\t| {2,}', match[2], maxsplit=1)[0].strip()
                    if not re.fullmatch(r'[0-9a-f]{2}(?: [0-9a-f]{2})*', raw_column):
                        continue
                    address, raw = int(match[1], 16), bytes.fromhex(raw_column)
                    assert img.flash[address:address+len(raw)] == raw, ('disassembly/HEX mismatch', board, address)
            dwarf = Dwarf(directory/'build/Repetier.ino.elf')
            header = directory/'build/sketch/PressureMeasurement.h'
            if profile == 'standard-recovery':
                assert header.is_file(), 'canonical artifact missing captured fit source'
            layout = dwarf.layouts(source_capacity(header) if header.is_file() else None)
            rows = fixtures(layout['capacity'])
            for row in rows:
                oracle(reference, row)
            record = {'elf_sha256': summary['targets'][board]['elf_sha256'], 'layout': layout,
                      'entries': inventory(img, dwarf), 'fixture_count': len(rows),
                      'source_header_sha256': digest(header) if header.is_file() else None,
                      'disassembly_sha256': digest(directory/'disassembly.txt'),
                      'symbols_sha256': digest(directory/'symbols.txt'),
                      'hex_sha256': digest(directory/'build/Repetier.ino.hex')}
            if abi:
                reviewed = abi['boards'][board]
                assert reviewed['elf_sha256'] == record['elf_sha256']
                execute = invoke_cooperative if reviewed.get('mode') == 'cooperative' else invoke
                record['cases'] = [execute(mod, img, layout, reviewed, row, reference) for row in rows]
                record['maximum_observed_own_cycles'] = max(r['own_cycles'] for r in record['cases'])
                record['maximum_observed_stack_bytes'] = max(r['stack_bytes_including_entry_return'] for r in record['cases'])
                if reviewed.get('mode') == 'cooperative':
                    record['maximum_observed_slice_cycles'] = max(r['maximum_observed_slice_cycles'] for r in record['cases'])
            result['boards'][board] = record
            result['selection_completed'] = set(result['boards']) == set(selected)
            result['all_four_inspected'] = set(result['boards']) == set(BOARDS)
            result['all_four_executed'] = bool(abi) and result['all_four_inspected']
            result['partial_diagnostic'] = not result['all_four_inspected'] or bool(summary['failures'])
            args.out.write_text(json.dumps(result, indent=2)+'\n')
            print(board, 'executed' if abi else 'inspected', len(rows), 'cases', flush=True)


if __name__ == '__main__':
    main()
