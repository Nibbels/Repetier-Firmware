#!/usr/bin/env python3
"""Finite input/observer controls for the manifest, not linked firmware proof."""
from dataclasses import FrozenInstanceError
from pathlib import Path
from copy import deepcopy
import math
import struct
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'task0032'))
from g1_manifest import (
    AXES, WIRE_FIELDS, BASE_PARAMS, FIELD_BITS, FIELD_OFFSETS, G1Manifest,
    ManifestCommandForeground, decode_binary_v2_g1, encode_binary_v2_g1,
    expected_motion, expected_feed_sequence,
)
from command_foreground import CommandForeground, GCODE_SLOT_BYTES, required_layout


def rejects(action, exception=ValueError):
    try:
        action()
    except exception:
        return
    raise AssertionError('negative control was accepted')


def sealed_frame(payload):
    return payload + bytes((sum(payload) % 255,
                            sum((len(payload) - i) * byte for i, byte in enumerate(payload)) % 255))


class Memory:
    def __init__(self):
        self.mem = bytearray(256)

    def get(self, address, size=1):
        return int.from_bytes(self.mem[address:address + size], 'little')

    def put(self, address, value, size):
        self.mem[address:address + size] = value.to_bytes(size, 'little')


def feed_controls():
    """Concrete additive F cases; literal feed states, no firmware execution."""
    negative_count = 0
    def reject(action, exception=ValueError):
        nonlocal negative_count
        rejects(action, exception)
        negative_count += 1

    assert AXES == ('x', 'y', 'z', 'e') and WIRE_FIELDS == AXES + ('f',)
    assert FIELD_BITS['f'] == 0x0100 and FIELD_OFFSETS['f'] == 26
    assert required_layout()['GCode'][1]['F'] == 26
    # Fixed wire golden: N1/G1/X1/F1200, Fletcher sums calculated by hand.
    golden = bytes.fromhex('8d110000010001000000803f000096443b9f')
    assert len(golden) == 18
    assert encode_binary_v2_g1(1, {'f': 1200.0, 'x': 1.0}) == golden
    line, decoded = decode_binary_v2_g1(golden)
    assert line == 1 and dict(decoded) == {'x': 1.0, 'f': 1200.0}
    # The input mapping order must not change the protocol's XYZEF order.
    all_fields = {'f': 1200.0, 'e': 4.0, 'z': 3.0, 'y': 2.0, 'x': 1.0}
    all_wire = sealed_frame(bytes.fromhex('fd11000001000100')
                            + struct.pack('<5f', 1., 2., 3., 4., 1200.))
    assert encode_binary_v2_g1(1, all_fields) == all_wire
    assert dict(decode_binary_v2_g1(all_wire)[1]) == all_fields
    minus_zero = G1Manifest((dict(line=1, fields={'x': 1.0, 'f': -0.0}),))
    assert struct.pack('<f', decode_binary_v2_g1(minus_zero.frames[0])[1]['f']) == bytes.fromhex('00000080')
    reject(lambda: G1Manifest((dict(line=1, fields={'x': 1.0, 'f': 0.0}),), minus_zero.frames))
    for invalid in (math.inf, math.nan, 1e100, True):
        reject(lambda invalid=invalid: encode_binary_v2_g1(1, {'x': 1.0, 'f': invalid}))
    malformed = [sealed_frame(golden[:-6]),
                 sealed_frame(golden[:-2] + b'\0\0\0\0'),
                 sealed_frame(golden[:-6] + struct.pack('<f', math.nan)),
                 sealed_frame(golden[:-6] + struct.pack('<f', math.inf)),
                 sealed_frame(bytes.fromhex('851100000100010000009644'))]
    for bad in malformed:
        reject(lambda bad=bad: decode_binary_v2_g1(bad))
    wrong_f = bytearray(golden[:-2]); wrong_f[12] ^= 1
    reject(lambda: G1Manifest((dict(line=1, fields={'x': 1.0, 'f': 1200.0}),),
                             (sealed_frame(bytes(wrong_f)),)))
    wrong_mask = bytearray(golden[:-2]); wrong_mask[1] |= 2  # T is still outside this domain.
    reject(lambda: decode_binary_v2_g1(sealed_frame(bytes(wrong_mask))))

    rows = (dict(line=1, fields={'x': 1.0, 'f': 1200.0}),
            dict(line=2, fields={'x': 1.0}),
            dict(line=3, fields={'x': 1.0, 'f': 660.0}),
            dict(line=4, fields={'x': 2.0, 'f': 900.0}))
    manifest = G1Manifest(rows)
    # Independent literal values: 10->20, retain20, NoMotion20->11, then11->15.
    declared = [dict(line=1, primarySteps=1, feedrateBeforeHex='00002041', feedrateAfterHex='0000a041'),
                dict(line=2, primarySteps=0, feedrateBeforeHex='0000a041', feedrateAfterHex='0000a041'),
                dict(line=3, primarySteps=0, feedrateBeforeHex='0000a041', feedrateAfterHex='00003041'),
                dict(line=4, primarySteps=1, feedrateBeforeHex='00003041', feedrateAfterHex='00007041')]
    mutable = deepcopy(declared)
    sequence = expected_feed_sequence(manifest, mutable)
    mutable[0]['feedrateAfterHex'] = '00002041'
    assert sequence[1] == ('00002041', '0000a041')
    reject(lambda: sequence.__setitem__(1, ('00002041', '00002041')), AttributeError)
    reject(lambda: expected_feed_sequence(manifest, [dict(line=i) for i in range(1, 5)]))
    reject(lambda: expected_feed_sequence(manifest, declared[:-1]))
    bad = deepcopy(declared); del bad[2]['feedrateBeforeHex']
    reject(lambda: expected_feed_sequence(manifest, bad))
    for invalid in ('00000000', '0000807f', '0000c07f', '000020c1', '0000A041', 'zzzzzzzz', 20.0):
        bad = deepcopy(declared); bad[0]['feedrateBeforeHex'] = invalid
        reject(lambda bad=bad: expected_feed_sequence(manifest, bad))
    bad = deepcopy(declared); bad[1]['feedrateBeforeHex'] = '00002041'
    reject(lambda: expected_feed_sequence(manifest, bad))
    bad = deepcopy(declared); bad[1]['feedrateAfterHex'] = '00003041'
    reject(lambda: expected_feed_sequence(manifest, bad))
    for f in (0.0, -0.0, -1.0):
        unchanged = G1Manifest((dict(line=1, fields={'x': 1.0, 'f': f}),))
        keep = [dict(line=1, feedrateBeforeHex='00002041', feedrateAfterHex='00002041')]
        assert expected_feed_sequence(unchanged, keep)[1] == ('00002041', '00002041')
        reject(lambda unchanged=unchanged: expected_feed_sequence(unchanged, declared[:1]))
    old_manifest = G1Manifest((dict(line=1, fields={'x': 1.0}),))
    assert expected_feed_sequence(old_manifest, [dict(line=1, primarySteps=1)]) is None

    observer = ManifestCommandForeground.__new__(ManifestCommandForeground)
    observer.manifest, observer.expected_feeds = manifest, sequence
    observer.expected_motion = expected_motion(manifest.lines, declared)
    observer.c = c = Memory(); observer.queue = 16
    for entry in manifest.entries:
        for slot in (0, 1):
            ptr = observer.queue + slot * GCODE_SLOT_BYTES
            c.put(ptr, BASE_PARAMS | sum(FIELD_BITS[k] for k in entry.fields), 2)
            c.put(ptr + 2, 0, 2); c.put(ptr + 4, entry.line, 4); c.put(ptr + 8, 1, 2)
            # The reused slot may contain any stale F, including a NaN.
            c.mem[ptr + 26:ptr + 30] = bytes.fromhex('0000c07f')
            for key, value in entry.fields.items():
                address = ptr + FIELD_OFFSETS[key]
                c.mem[address:address + 4] = struct.pack('<f', value)
            actual = observer.command(ptr)
            assert ('f' in actual) == ('f' in entry.fields)
            if 'f' in actual:
                assert struct.pack('<f', actual['f']) == struct.pack('<f', entry.fields['f'])
                c.mem[ptr + 26] ^= 1
                reject(lambda ptr=ptr: observer.command(ptr), AssertionError)
                c.mem[ptr + 26] ^= 1

    initial = {'Printer::gcodeModes': '0000', 'Printer::feedrate': '00002041',
               'Printer::feedrateMultiply': '6400'}
    current = dict(initial)
    observer.initial_modal = dict(initial)
    observer.modal = lambda: dict(current)
    observer.inactivity = 200
    observer.fg = SimpleNamespace(peripherals=SimpleNamespace(get=lambda name, size: 12))
    observer.activity = SimpleNamespace(returned=lambda row: None,
        finish=lambda row: (row['command']['activityStores'], row['command']['startActivityMs']))
    observer.executed = []
    c.return_stack, c.sp = [1234], 8000
    activity = 9
    templates = []
    for spec in declared:
        before = dict(initial, **{'Printer::feedrate': spec['feedrateBeforeHex']})
        current['Printer::feedrate'] = spec['feedrateAfterHex']
        prior = activity
        if spec['primarySteps']:
            activity += 1
        c.put(observer.inactivity, activity, 4)
        row = dict(start=100 * spec['line'], end=100 * spec['line'] + 50,
            _commandContext=([1234], 8000), command=dict(kind='execute',
            decoded=dict(g=1, line=spec['line']), modal=before, startMs=10,
            startActivityMs=prior,
            activityStores=[dict(offset=i) for i in range(4)] if spec['primarySteps'] else []))
        templates.append(deepcopy(row))
        observer.returned(row)
        assert observer.executed[-1]['modalAfter'] == current
    assert len(observer.executed) == 4
    assert observer.executed[1]['expectedMotionPublication'] is False
    assert observer.executed[2]['expectedMotionPublication'] is False
    assert observer.executed[2]['modalAfter']['Printer::feedrate'] == '00003041'
    # Use the real F-bearing NoMotion return to reject changed entry/exit
    # feeds, mode/multiplier drift and an invented activity write.
    good_after = dict(initial, **{'Printer::feedrate': '00003041'})
    for key, wrong in (('Printer::feedrate', '00002041'),
                       ('Printer::gcodeModes', '0100'),
                       ('Printer::feedrateMultiply', 'c800')):
        for phase in ('before', 'after'):
            bad = deepcopy(templates[2]); current.clear(); current.update(good_after)
            if phase == 'before':
                bad['command']['modal'][key] = wrong
            else:
                current[key] = wrong
            c.put(observer.inactivity, bad['command']['startActivityMs'], 4)
            count = len(observer.executed)
            reject(lambda: observer.returned(bad), AssertionError)
            assert len(observer.executed) == count
    bad = deepcopy(templates[2]); bad['command']['activityStores'] = [dict(offset=i) for i in range(4)]
    current.clear(); current.update(good_after)
    c.put(observer.inactivity, bad['command']['startActivityMs'], 4)
    reject(lambda: observer.returned(bad), AssertionError)

    # Complete one-command report fixture exercises the existing FIFO/ACK
    # reporter, its unchanged default, and the explicit declared final state.
    report = ManifestCommandForeground.__new__(ManifestCommandForeground)
    report.c = memory = Memory(); memory.mem.extend(b'\0' * 144)
    report.manifest = old_manifest
    report.lines, report.mode, report.motion_x = (1,), 'binary-v2', 0.0
    report.input_frames = old_manifest.frames
    report.initial_modal = dict(initial)
    current.clear(); current.update(initial)
    report.modal = lambda: dict(current)
    report.count = report.pending = 0
    report.session, report.recovery, report.checked, report.frame = 140, 170, 200, 220
    memory.put(140, 1, 4); memory.put(144, 1, 4)
    memory.put(156, 255, 1); memory.put(157, 1, 1); memory.put(200, 2, 1)
    # ReceiveSession ends after lastCommandWasBinary. A following owner's
    # nonzero byte must not be interpreted as retired format-error state.
    memory.put(158, 0xa5, 1)
    report.admitted = [dict(line=1, cycle=1)]
    report.staged = [dict(line=1, cycle=2)]
    report.published = [dict(line=1, cycle=3, payloadHex='6f6b20310d0a')]
    report.cleared = [dict(line=1, cycle=4)]
    report.executed = [dict(start=5, end=6, decoded=dict(line=1))]
    report.retired = [dict(line=1, cycle=7)]
    report.spans, report.frames, report.parsed = [dict(line=1)], [dict(decoded=dict(line=1))], []
    tx = dict(wireBytes=list(b'ok 1\r\n'), completedFrames=[
        dict(accepted=10+i*100, start=11+i*100, complete=12+i*100) for i in range(6)])
    old_report = report.report(tx)
    assert old_report['modalState'] == initial
    assert 'initialModalState' not in old_report and 'declaredFeedTransitions' not in old_report
    current['Printer::feedrate'] = '0000a041'
    reject(lambda: report.report(tx), AssertionError)  # Original default stays strict.
    expected_final = dict(initial, **{'Printer::feedrate': '0000a041'})
    explicit = CommandForeground.report(report, tx, expected_modal=expected_final)
    assert explicit['modalState'] == expected_final
    report.manifest = G1Manifest((rows[0],))
    report.input_frames = report.manifest.frames
    report.expected_feeds = expected_feed_sequence(report.manifest, declared[:1])
    new_report = report.report(tx)
    assert new_report['initialModalState'] == initial and new_report['modalState'] == expected_final
    assert new_report['declaredFeedTransitions'] == [dict(line=1,
        feedrateBeforeHex='00002041', feedrateAfterHex='0000a041')]
    bad_tx = deepcopy(tx); bad_tx['wireBytes'][3] = ord('2')
    reject(lambda: report.report(bad_tx), AssertionError)  # End-state opt-in preserves ACK checks.
    current['Printer::feedrateMultiply'] = 'c800'
    reject(lambda: report.report(tx), AssertionError)
    print(f'G1 F extension: fixed 18 B / XYZEF goldens, 8 FIFO decodes, 4 declared feed returns including 2 NoMotion, '
          f'{negative_count} targeted rejection controls and strict shared-report default PASS; no linked execution claimed')


def main():
    # Literal wire expectations independently calculated from field bytes.
    assert encode_binary_v2_g1(1, {'x': 1.0}).hex() == '8d100000010001000000803f5fa1'
    assert encode_binary_v2_g1(2, {'e': -0.0}).hex() == 'c51000000200010000000080598c'
    values = (0.0, -0.0, 1.0, -1.0,
              struct.unpack('<f', bytes.fromhex('01000000'))[0],
              struct.unpack('<f', bytes.fromhex('ffff7f7f'))[0])
    encoded_cases = 0
    for mask in range(1, 16):
        for value in values:
            fields = {axis: value for i, axis in enumerate(AXES) if mask & (1 << i)}
            frame = encode_binary_v2_g1(1, fields)
            line, decoded = decode_binary_v2_g1(frame)
            assert line == 1 and set(decoded) == set(fields)
            assert all(struct.pack('<f', decoded[axis]) == struct.pack('<f', val)
                       for axis, val in fields.items())
            manifest = G1Manifest((dict(line=1, fields=fields),), (frame,))
            assert manifest.frames == (frame,) and manifest.lines == (1,)
            encoded_cases += 1
    assert encoded_cases == 90

    mutable = {'line': 1, 'fields': {'x': 1.0}}
    manifest = G1Manifest((mutable,))
    mutable['fields']['x'] = 2.0
    mutable['line'] = 2
    assert manifest.entries[0].fields['x'] == 1.0 and manifest.lines == (1,)
    rejects(lambda: manifest.entries[0].fields.__setitem__('x', 2.0), AttributeError)
    rejects(lambda: setattr(manifest, 'lines', (2,)), FrozenInstanceError)

    invalid_rows = (
        (), ({'line': 0, 'fields': {'x': 1.0}},),
        ({'line': True, 'fields': {'x': 1.0}},),
        ({'line': 2, 'fields': {'x': 1.0}},),
        ({'line': 65536, 'fields': {'x': 1.0}},),
        ({'line': 1, 'fields': {'x': 1.0}}, {'line': 1, 'fields': {'x': 2.0}}),
        ({'line': 1, 'fields': {}},),
        ({'line': 1, 'fields': {'f': 10.0}},),
        ({'line': 1, 'fields': {'x': math.inf}},),
        ({'line': 1, 'fields': {'x': math.nan}},),
        ({'line': 1, 'fields': {'x': 1e100}},),
        ({'line': 1, 'fields': {'x': True}},),
        ({'line': 1, 'fields': {'x': 1.0}, 'g': 21},),
        ({'line': 1},),
    )
    for rows in invalid_rows:
        rejects(lambda rows=rows: G1Manifest(rows))
    frame = manifest.frames[0]
    rejects(lambda: G1Manifest((dict(line=1, fields={'x': 1.0}),), ()))
    rejects(lambda: G1Manifest((dict(line=1, fields={'x': 2.0}),), (frame,)))
    rejects(lambda: G1Manifest((dict(line=1, fields={'x': -0.0}),),
                              (encode_binary_v2_g1(1, {'x': 0.0}),)))
    rejects(lambda: G1Manifest((dict(line=1, fields={'x': 1.0}),),
                              (encode_binary_v2_g1(1, {'y': 1.0}),)))
    rejects(lambda: G1Manifest((dict(line=1, fields={'x': 1.0}),),
                              (encode_binary_v2_g1(2, {'x': 1.0}),)))
    rejects(lambda: decode_binary_v2_g1(bytearray(frame)))
    rejects(lambda: decode_binary_v2_g1(frame[:-1] + bytes((frame[-1] ^ 1,))))
    # Malformed frames with repaired checksums must still fail semantic checks.
    malformed = []
    for offset, value in ((0, 0x8f), (2, 1), (6, 21)):
        payload = bytearray(frame[:-2]); payload[offset] = value
        malformed.append(sealed_frame(bytes(payload)))
    malformed.append(sealed_frame(frame[:-6]))
    malformed.append(sealed_frame(frame[:-2] + b'\0\0\0\0'))
    malformed.append(sealed_frame(frame[:-6] + struct.pack('<f', math.nan)))
    malformed.append(sealed_frame(frame[:-6] + struct.pack('<f', math.inf)))
    for bad in malformed:
        rejects(lambda bad=bad: decode_binary_v2_g1(bad))

    rows = tuple(dict(line=mask, fields={axis: (-0.0 if axis == 'e' else float(mask + i))
                                        for i, axis in enumerate(AXES) if mask & (1 << i)})
                 for mask in range(1, 16))
    manifest = G1Manifest(rows)
    observer = ManifestCommandForeground.__new__(ManifestCommandForeground)
    observer.manifest = manifest
    observer.expected_motion = expected_motion(manifest.lines,
        tuple(dict(line=line, primarySteps=1) for line in manifest.lines))
    observer.c = c = Memory()
    observer.queue = 16
    decoded_cases = 0
    for entry in manifest.entries:
        for slot in (0, 1):
            ptr = observer.queue + slot * GCODE_SLOT_BYTES
            c.mem[ptr:ptr + GCODE_SLOT_BYTES] = b'\x7d' * GCODE_SLOT_BYTES
            params = BASE_PARAMS | sum(FIELD_BITS[axis] for axis in entry.fields)
            c.put(ptr, params, 2); c.put(ptr + 2, 0, 2)
            c.put(ptr + 4, entry.line, 4); c.put(ptr + 8, 1, 2)
            for axis, value in entry.fields.items():
                offset = ptr + FIELD_OFFSETS[axis]
                c.mem[offset:offset + 4] = struct.pack('<f', value)
            decoded = observer.command(ptr)
            assert decoded['line'] == entry.line and decoded['origin'] == 'host-fifo'
            assert decoded['fifoSlot'] == slot and decoded['address'] == hex(ptr)
            assert set(decoded) == {'line', 'params', 'params2', 'g', 'fifoSlot', 'origin', 'address'} | set(entry.fields)
            decoded_cases += 1
            # A corrupted low mantissa bit must not become an approximate match.
            axis = next(iter(entry.fields)); address = ptr + FIELD_OFFSETS[axis]
            c.mem[address] ^= 1
            rejects(lambda: observer.command(ptr), AssertionError)
            c.mem[address] ^= 1
            # High N bytes, unknown fields and a different G code remain invalid.
            for offset, bit in ((ptr + 6, 1), (ptr, 2), (ptr + 8, 4)):
                c.mem[offset] ^= bit
                rejects(lambda: observer.command(ptr), AssertionError)
                c.mem[offset] ^= bit
    assert decoded_cases == 30
    rejects(lambda: observer.command(observer.queue + 1), AssertionError)

    # The specialized return must accept later G1 lines while retaining
    # actual caller restoration, immutable modal state and activity writes.
    observer.inactivity = 200
    observer.initial_modal = {'mode': 'absolute', 'feed': 'declared'}
    observer.modal = lambda: dict(observer.initial_modal)
    observer.fg = SimpleNamespace(peripherals=SimpleNamespace(get=lambda name, size: 12))
    # This test isolates the manifest return contract; the full passive
    # activity ownership contract is exercised by task0032-g1-activity.py.
    observer.activity = SimpleNamespace(returned=lambda row: None,
        finish=lambda row: (row['command']['activityStores'], row['command']['startActivityMs']))
    c.return_stack = [1234]
    c.sp = 8000
    c.put(observer.inactivity, 11, 4)
    row = dict(start=100, end=200, _commandContext=([1234], 8000),
               command=dict(kind='execute', decoded=dict(g=1, line=2),
                            modal=dict(observer.initial_modal), startMs=10, startActivityMs=9,
                            activityStores=[dict(offset=i) for i in range(4)]))
    observer.executed = []
    observer.returned(deepcopy(row))
    assert len(observer.executed) == 1 and observer.executed[0]['decoded']['line'] == 2
    assert observer.executed[0]['callerRestored'] and observer.executed[0]['lastActivityMs'] == 11
    mutations = []
    bad = deepcopy(row); bad['_commandContext'] = ([4321], 8000); mutations.append(bad)
    bad = deepcopy(row); bad['_commandContext'] = ([1234], 7999); mutations.append(bad)
    bad = deepcopy(row); bad['command']['modal']['feed'] = 'changed'; mutations.append(bad)
    bad = deepcopy(row); bad['command']['activityStores'].pop(); mutations.append(bad)
    bad = deepcopy(row); bad['command']['activityStores'][3]['offset'] = 2; mutations.append(bad)
    bad = deepcopy(row); bad['command']['startMs'] = 12; mutations.append(bad)
    bad = deepcopy(row); bad['command']['decoded']['line'] = 16; mutations.append(bad)
    bad = deepcopy(row); bad['command']['decoded']['g'] = 21; mutations.append(bad)
    for bad in mutations:
        before = len(observer.executed)
        rejects(lambda bad=bad: observer.returned(bad), AssertionError)
        assert len(observer.executed) == before
    # Independently declared NoMotion must preserve activity exactly, even
    # when the existing timestamp predates execution. Same-value writes are
    # forbidden too; absence of motion does not excuse a lost real-motion write.
    observer.expected_motion = expected_motion(manifest.lines,
        tuple(dict(line=line, primarySteps=0 if line == 2 else 1) for line in manifest.lines))
    no_motion = deepcopy(row)
    no_motion['command']['activityStores'] = []
    no_motion['command']['startActivityMs'] = 0
    c.put(observer.inactivity, 0, 4)
    observer.returned(deepcopy(no_motion))
    assert observer.executed[-1]['expectedMotionPublication'] is False
    bad = deepcopy(no_motion)
    bad['command']['activityStores'] = [dict(offset=i, value=0) for i in range(4)]
    rejects(lambda: observer.returned(bad), AssertionError)
    c.put(observer.inactivity, 1, 4)
    rejects(lambda: observer.returned(deepcopy(no_motion)), AssertionError)
    c.put(observer.inactivity, 0, 4)
    lost_motion = deepcopy(no_motion)
    lost_motion['command']['decoded']['line'] = 1
    rejects(lambda: observer.returned(lost_motion), AssertionError)
    rejects(lambda: expected_motion((1, 2), (dict(line=1, primarySteps=1),)))
    rejects(lambda: expected_motion((1,), (dict(line=1, primarySteps=-1),)))
    rejects(lambda: expected_motion((1,), (dict(line=1, primarySteps=True),)))
    print('G1 manifest: 90 binary32/mask frames, 30 FIFO slot/line decodes, 11 execution-return mutants, independent NoMotion activity/immutability/corruption controls PASS; no linked execution claimed')
    feed_controls()


if __name__ == '__main__':
    main()
