"""Declared Binary V2 G1 inputs and passive checked-command observations.

This module describes a workload. It neither executes firmware nor supplies
ACKs, motion, timestamps or credit. CommandForeground retains ownership of
the existing actual FIFO, parser, ACK publication and retirement witnesses.
Only the old one-G1 payload and execution-return assumptions are specialized.
"""
from dataclasses import dataclass
import math
import struct
from types import MappingProxyType

from command_foreground import (
    CommandForeground, GCODE_SLOT_BYTES,
    INACTIVITY_ACTIVITY_OFFSET, INACTIVITY_ACTIVITY_BYTES,
)
from g1_activity_witness import G1ActivityWitness


AXES = ('x', 'y', 'z', 'e')
WIRE_FIELDS = AXES + ('f',)
FIELD_BITS = dict(zip(AXES, (8, 16, 32, 64)), f=0x0100)
FIELD_OFFSETS = dict(zip(AXES, (10, 14, 18, 22)), f=26)
BASE_PARAMS = 0x1085  # Binary V2, N, G; permitted axis/feed bits are separate.


def _line_number(line):
    if type(line) is not int or not 1 <= line <= 65535:
        raise ValueError('Binary V2 manifest line must be an integer in 1..65535')
    return line


def _fields(fields):
    if (not hasattr(fields, 'keys') or not set(fields).intersection(AXES)
            or set(fields) - set(WIRE_FIELDS)):
        # A feed-only G1 returns before prepareQueueMove. The linked manifest
        # deliberately retains its existing at-least-one-axis contract.
        raise ValueError('G1 fields require x/y/z/e, with optional f')
    normalized = {}
    for axis in WIRE_FIELDS:
        if axis not in fields:
            continue
        value = fields[axis]
        if type(value) not in (int, float):
            raise ValueError('G1 field must be a finite binary32 number')
        try:
            encoded = struct.pack('<f', value)
            decoded, = struct.unpack('<f', encoded)
        except (OverflowError, struct.error):
            raise ValueError('G1 field is outside binary32') from None
        if not math.isfinite(decoded):
            raise ValueError('G1 field must be finite')
        normalized[axis] = decoded
    return normalized


def encode_binary_v2_g1(line, fields):
    """Encode declared axes and optional F; every value normalizes to binary32."""
    line = _line_number(line)
    fields = _fields(fields)
    params = BASE_PARAMS | sum(FIELD_BITS[axis] for axis in fields)
    payload = struct.pack('<HHHH', params, 0, line, 1)
    payload += b''.join(struct.pack('<f', fields[axis]) for axis in WIRE_FIELDS if axis in fields)
    first = second = 0
    for byte in payload:
        first = (first + byte) % 255
        second = (second + first) % 255
    return payload + bytes((first, second))


def decode_binary_v2_g1(frame):
    """Validate independently: fixed header/mask/length and weighted Fletcher sums."""
    if type(frame) is not bytes or len(frame) < 14:
        raise ValueError('G1 frame must contain immutable bytes and at least one axis')
    payload, checksum = frame[:-2], frame[-2:]
    # Independent formula, not the encoder's rolling accumulator.
    expected = bytes((sum(payload) % 255,
                      sum((len(payload) - i) * byte for i, byte in enumerate(payload)) % 255))
    if checksum != expected:
        raise ValueError('G1 frame checksum mismatch')
    params, params2, line, code = struct.unpack('<HHHH', payload[:8])
    present = tuple(field for field in WIRE_FIELDS if params & FIELD_BITS[field])
    expected_params = BASE_PARAMS | sum(FIELD_BITS[field] for field in present)
    if params != expected_params or params2 != 0 or code != 1 or not set(present).intersection(AXES):
        raise ValueError('Frame is not the declared Binary V2 N/G1/axis/optional-F domain')
    _line_number(line)
    if len(frame) != 10 + 4 * len(present):
        raise ValueError('G1 frame length does not match its field mask')
    values = struct.unpack('<' + 'f' * len(present), payload[8:])
    fields = dict(zip(present, values))
    if not all(math.isfinite(value) for value in values):
        raise ValueError('Decoded G1 field must be finite')
    return line, MappingProxyType(fields)


@dataclass(frozen=True)
class G1Entry:
    line: int
    fields: object
    frame: bytes


@dataclass(frozen=True, init=False)
class G1Manifest:
    """Immutable consecutive G1 rows, starting at line 1, plus exact wire frames.

The caller supplies rows containing exactly ``line`` and ``fields``. Optional
frames must independently decode to those rows, including signed-zero bits.
The manifest is sealed before any measured firmware instruction executes.
"""
    entries: tuple
    lines: tuple
    frames: tuple

    def __init__(self, rows, frames=None):
        rows = tuple(rows)
        if not rows or len(rows) > 65535:
            raise ValueError('G1 manifest must contain 1..65535 rows')
        supplied = None if frames is None else tuple(frames)
        if supplied is not None and len(supplied) != len(rows):
            raise ValueError('Frame count differs from manifest row count')
        entries = []
        for expected_line, row in enumerate(rows, 1):
            if not hasattr(row, 'keys') or set(row) != {'line', 'fields'}:
                raise ValueError('Each G1 row must contain exactly line and fields')
            line = _line_number(row['line'])
            if line != expected_line:
                raise ValueError('G1 lines must be consecutive, starting at 1')
            fields = _fields(row['fields'])
            canonical = encode_binary_v2_g1(line, fields)
            frame = canonical if supplied is None else supplied[expected_line - 1]
            decoded_line, decoded_fields = decode_binary_v2_g1(frame)
            if decoded_line != line or set(decoded_fields) != set(fields):
                raise ValueError('Frame identity differs from declared G1 row')
            for axis, value in fields.items():
                if struct.pack('<f', decoded_fields[axis]) != struct.pack('<f', value):
                    raise ValueError('Frame coordinate differs from declared binary32 bits')
            if frame != canonical:
                raise ValueError('Frame bytes differ from the canonical declared G1')
            entries.append(G1Entry(line, MappingProxyType(fields), frame))
        object.__setattr__(self, 'entries', tuple(entries))
        object.__setattr__(self, 'lines', tuple(entry.line for entry in entries))
        object.__setattr__(self, 'frames', tuple(entry.frame for entry in entries))

    def entry(self, line):
        if type(line) is not int or not 1 <= line <= len(self.entries):
            raise AssertionError(('unexpected G1 line', line))
        entry = self.entries[line - 1]
        assert entry.line == line
        return entry


def expected_motion(lines, expected):
    """Seal the independently derived zero/nonzero motion decision per line."""
    expected = tuple(expected)
    if tuple(row.get('line') for row in expected) != lines:
        raise ValueError('Motion expectations must cover the exact manifest lines')
    if any(type(row.get('primarySteps')) is not int or row['primarySteps'] < 0 for row in expected):
        raise ValueError('Expected primary steps must be nonnegative integers')
    return MappingProxyType({row['line']: row['primarySteps'] > 0 for row in expected})


def expected_feed_sequence(manifest, expected):
    """Seal external binary32 feed expectations before any execution.

    Positive-F scaling belongs to the independent input oracle, never to this
    observer or observed SRAM. Absent/nonpositive F must retain the prior feed.
    No supplied feed fields and no F preserves the original constant-feed path.
    """
    expected = tuple(expected)
    if tuple(row.get('line') for row in expected) != manifest.lines:
        raise ValueError('Feed expectations must cover the exact manifest lines')
    keys = ('feedrateBeforeHex', 'feedrateAfterHex')
    if (not any('f' in entry.fields for entry in manifest.entries)
            and not any(key in row for row in expected for key in keys)):
        return None
    result = {}
    previous = None
    for entry, row in zip(manifest.entries, expected):
        values = []
        for key in keys:
            value = row.get(key)
            if type(value) is not str or len(value) != 8:
                raise ValueError('Feed expectation must be four canonical little-endian bytes')
            raw = bytes.fromhex(value)
            if raw.hex() != value:
                raise ValueError('Feed expectation must use canonical lowercase hex')
            number, = struct.unpack('<f', raw)
            if not math.isfinite(number) or number <= 0:
                raise ValueError('Expected modal feed must be positive finite binary32')
            values.append(value)
        before, after = values
        if previous is not None and before != previous:
            raise ValueError('Declared feed sequence is discontinuous')
        if entry.fields.get('f', 0.0) <= 0 and before != after:
            raise ValueError('Absent or nonpositive F must retain the declared feed')
        result[entry.line] = (before, after)
        previous = after
    return MappingProxyType(result)


class ManifestCommandForeground(CommandForeground):
    """Use the existing checked-command witness for a declared G1 sequence."""

    expected_feeds = None

    def __init__(self, foreground, manifest, expected):
        assert isinstance(manifest, G1Manifest)
        expected = tuple(expected)
        self.manifest = manifest
        self.expected_motion = expected_motion(manifest.lines, expected)
        self.expected_feeds = expected_feed_sequence(manifest, expected)
        # The base constructor uses this sentinel only to label its legacy
        # payload. Replace that payload before any observation can run.
        # All actual command decoding below uses the sealed per-line manifest.
        super().__init__(foreground, manifest.lines, 'binary-v2', motion_x=0.0)
        if self.expected_feeds is not None:
            assert self.initial_modal == self._modal_expectation(manifest.lines[0], False), 'initial declared feed'
        self.input_frames = manifest.frames
        self.activity = G1ActivityWitness(self)

    def _modal_expectation(self, line, after):
        return dict(self.initial_modal,
                    **{'Printer::feedrate': self.expected_feeds[line][int(after)]})

    def enter(self, row):
        super().enter(row)
        self.activity.enter(row)

    def store(self, addr, value):
        super().store(addr, value)
        self.activity.store(addr, value)

    def command(self, ptr):
        c = self.c
        assert ptr in (self.queue, self.queue + GCODE_SLOT_BYTES)
        line = c.get(ptr + 4, 4)
        entry = self.manifest.entry(line)
        params = BASE_PARAMS | sum(FIELD_BITS[axis] for axis in entry.fields)
        row = dict(address=hex(ptr), origin='host-fifo',
                   fifoSlot=(ptr - self.queue) // GCODE_SLOT_BYTES,
                   params=c.get(ptr, 2), params2=c.get(ptr + 2, 2),
                   line=line, g=c.get(ptr + 8, 2))
        assert (row['params'], row['params2'], row['g']) == (params, 0, 1), row
        for axis, expected in entry.fields.items():
            offset = ptr + FIELD_OFFSETS[axis]
            actual = bytes(c.mem[offset:offset + 4])
            assert actual == struct.pack('<f', expected), ('decoded G1 coordinate', line, axis)
            row[axis], = struct.unpack('<f', actual)
        return row

    def returned(self, row):
        self.activity.returned(row)
        if '_commandContext' not in row or row['command']['kind'] != 'execute':
            return super().returned(row)
        # This is the base execute-return contract with the legacy line==1
        # restriction replaced by the already decoded immutable manifest.
        frames, sp = row.pop('_commandContext')
        assert self.c.return_stack == frames and self.c.sp == sp, 'command call did not restore its actual caller'
        d = row['command']
        d['callerRestored'] = True
        assert d['decoded']['g'] == 1
        line = d['decoded']['line']
        self.manifest.entry(line)
        if self.expected_feeds is None:
            assert self.modal() == d['modal'] == self.initial_modal
        else:
            assert d['modal'] == self._modal_expectation(line, False), ('declared entry feed/modes', line)
            after = self.modal()
            assert after == self._modal_expectation(line, True), ('declared returned feed/modes', line)
            d['modalAfter'] = after
        d['lastActivityMs'] = self.c.get(self.inactivity + INACTIVITY_ACTIVITY_OFFSET,
                                       INACTIVITY_ACTIVITY_BYTES)
        d['expectedMotionPublication'] = self.expected_motion[line]
        direct, no_motion_activity = self.activity.finish(row)
        # GCodeMotion::queueLinearMove records activity only when
        # queueGCodeCoordinates returns Published. A valid NoMotion commits
        # modal/quantization state but returns false and records no activity.
        # The independent input oracle, never the observed result, selects
        # this branch. Queue publication and NoMotion commitment are checked
        # separately by ManifestPlannerForeground.
        if self.expected_motion[line]:
            assert d['startMs'] <= d['lastActivityMs'] <= self.fg.peripherals.get('elapsedMs', 4), d
            assert [s['offset'] for s in direct] == list(range(INACTIVITY_ACTIVITY_BYTES)), d
        else:
            assert not direct and d['lastActivityMs'] == no_motion_activity, d
        self.executed.append(dict(start=row['start'], end=row['end'], **d))

    def report(self, tx_report):
        final_modal = (self._modal_expectation(self.manifest.lines[-1], True)
                       if self.expected_feeds is not None else None)
        report = super().report(tx_report, expected_modal=final_modal)
        report['manifest'] = [dict(line=entry.line, fields=dict(entry.fields),
                                   frameHex=entry.frame.hex()) for entry in self.manifest.entries]
        report['scope'] = ('Actual finite declared Binary V2 G1 parse/FIFO/ACK/dispatch; '
                           'constant modal/feed state, exact binary32 coordinates; '
                           'ACK publication is not execution, host receipt or host credit; '
                           'motion publications and physical output require the separate planner witness; '
                           'no global deadlines or release proof')
        if self.expected_feeds is not None:
            report['initialModalState'] = dict(self.initial_modal)
            report['declaredFeedTransitions'] = [dict(line=line, feedrateBeforeHex=before,
                                                     feedrateAfterHex=after)
                for line, (before, after) in self.expected_feeds.items()]
            report['scope'] = report['scope'].replace('constant modal/feed state, exact binary32 coordinates',
                'constant modes/multiplier, independently declared binary32 feed transitions and coordinates')
        return report
