"""Verify the linked per-channel PWM and lease cancellation after the expiry check.

Run from the paired workflow with TARGET_SHA and ZIP_SHA. Use valid fitted
channels, coherent sample flags and disjoint live objects, the AVR ABI
(including zero r1) and masked execution. The check is an opaque call here:
its result is immaterial, the postconditions are relative to its return.
The time to the pin write and arbitration between owners are separate.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

from grant_paths import BOARDS, CHECK, REVOKE, read_image

PINS = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'task0032-p0-cut.py'))['PINS']


def check(code, address, pins):
    """Match the entire path for each channel and each post-check sample case."""
    visited = set()

    def expect(op, *args):
        nonlocal pc
        nxt, actual, operands = code[pc]
        def normalize(x):
            return int(x, 0) if x and x[0].isdecimal() else x
        assert actual == op and [normalize(v) for v in operands] == [
            normalize(v) for v in args or ('',)], (hex(pc), op, args, actual, operands)
        visited.add(pc)
        pc = nxt

    def branch(op, taken):
        nonlocal pc
        target, = code[pc][2]
        expect(op, target)
        if taken:
            pc = int(target)

    def locate(lo, hi, base):
        # SUBI then SBCI subtract a two-byte negative offset from the
        # zero-extended channel in the indicated register pair.
        neg = (-address[base]) & 0xffff
        expect('subi', lo, f'0x{neg & 255:02X}')
        expect('sbci', hi, f'0x{neg >> 8:02X}')

    state, duty, grant = [address[k] for k in ('heaterSampleState', 'requestedDuty', 'heaterGrantProgress')]
    used = [*range(state, state+len(pins)), *range(duty, duty+len(pins)+2), grant]
    assert len(used) == len(set(used)) and all(0x200 <= x < 0x2200 for x in used)
    for channel, pin in enumerate(pins):
        for matched in (False, True):
            pc = address[REVOKE]
            saved = ('r16', 'r17', 'r28', 'r29')
            for r in saved:
                expect('push', r)
            expect('mov', 'r29', 'r24')
            expect('ldi', 'r28', '0x02')
            expect('and', 'r24', 'r24')
            branch('breq', channel == 0)
            if channel:
                if len(pins) == 3:
                    expect('ldi', 'r28', '0x04')
                    expect('cpi', 'r24', '0x01')
                    branch('breq', channel == 1)
                if channel == len(pins)-1:
                    expect('ldi', 'r28', '0x00')
                    expect('cpi', 'r24', f'0x{channel:02X}')
                    branch('brne', False)
                    expect('ldi', 'r28', f'0x{2 << channel:02X}')

            # r28 = compare bit 2<<channel, r16 = grant bit 1<<channel.
            # Only callee-saved registers and zero r1 survive the call.
            expect('mov', 'r16', 'r28')
            expect('ldi', 'r17', '0x00')
            expect('asr', 'r17')
            expect('ror', 'r16')
            expect('call', hex(address[CHECK]))
            expect('mov', 'r24', 'r29')
            expect('ldi', 'r25', '0x00')
            expect('movw', 'r30', 'r24')
            locate('r30', 'r31', 'heaterSampleState')
            expect('ld', 'r18', 'Z')
            expect('sbrs', 'r18', '4')
            if matched:
                assert code[pc][1] == 'rjmp'
                pc = code[pc][0]
                expect('ld', 'r18', 'Z')
                expect('andi', 'r18', '0xFD')  # matched reservation consumes Fresh
                expect('st', 'Z', 'r18')
            else:
                branch('rjmp', True)
            expect('ld', 'r18', 'Z')
            expect('andi', 'r18', '0xA7')  # clear Reserved, Match, ReservationPrevious
            expect('st', 'Z', 'r18')

            for addr, mask in ((0x71, 'r28'), (grant, 'r16')):
                cell = f'0x{addr:04X}'
                expect('lds', 'r18', cell)
                expect('com', mask)
                expect('and', mask, 'r18')
                expect('sts', cell, mask)
            locate('r24', 'r25', 'requestedDuty')
            expect('movw', 'r30', 'r24')
            expect('st', 'Z', 'r1')

            if len(pins) == 3:
                expect('cpi', 'r29', '0x01')
                branch('breq', channel == 1)
                if channel != 1:
                    branch('brcs', channel == 0)
                if channel == 2:
                    expect('cpi', 'r29', '0x02')
                    branch('breq', True)
            else:
                expect('and', 'r29', 'r29')
                branch('breq', channel == 0)
                if channel == 1:
                    expect('cpi', 'r29', '0x01')
                    branch('breq', True)
            if pin in ('PB4', 'PE2'):
                expect('cbi', *{'PB4': ('0x05', '4'), 'PE2': ('0x0e', '2')}[pin])
            else:
                expect('lds', 'r24', '0x0102')
                expect('andi', 'r24', {'PH5': '0xDF', 'PH6': '0xBF'}[pin])
                expect('sts', '0x0102', 'r24')
            branch('rjmp', True)
            for r in reversed(saved):
                expect('pop', r)
            expect('ret')
    assert set(code) == visited


def audit(z, report):
    assert set(report['boards']) == set(BOARDS) == set(PINS)
    for board, channels in BOARDS.items():
        address, image = read_image(z, board, report['boards'][board], include_revoke=True)
        code, pins = image[REVOKE], PINS[board]
        assert len(pins) == channels
        check(code, address, pins)
        # Perturb every decoded operation, including the two arms of the
        # reservation test. Also perturb register addresses and mask values.
        mutations = 0
        for pc, (nxt, op, args) in code.items():
            variants = [('nop', [''])]
            if op in ('ldi', 'andi', 'sbci', 'subi', 'cpi', 'lds', 'sbrs', 'cbi'):
                variants.append((op, [args[0], str(int(args[1], 0) ^ 1)]))
            if op in ('sts', 'call', 'breq', 'brcs', 'rjmp'):
                variants.append((op, [str(int(args[0], 0) ^ 2), *args[1:]]))
            for change in variants:
                try:
                    check({**code, pc: (nxt, *change)}, address, pins)
                except (AssertionError, KeyError, ValueError):
                    mutations += 1
                else:
                    raise AssertionError((board, hex(pc), change))
        print(board, channels*2, 'channel / reservation paths,', len(code), 'instructions,',
              mutations, 'mutations rejected. Local revoke after check only. releaseProof=false')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source = Path(sys.argv[1])
    assert sha256(source.read_bytes()).hexdigest() == os.environ['ZIP_SHA']
    with ZipFile(source) as archive:
        report = json.loads(archive.read('a73-linked.json'))
        assert report['merge'] == os.environ['TARGET_SHA'] and not report['archiveFailures']
        audit(archive, report)
