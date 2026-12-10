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
    AXES, BASE_PARAMS, FIELD_BITS, FIELD_OFFSETS, G1Manifest,
    ManifestCommandForeground, decode_binary_v2_g1, encode_binary_v2_g1,
    expected_motion,
)
from command_foreground import GCODE_SLOT_BYTES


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


if __name__ == '__main__':
    main()
