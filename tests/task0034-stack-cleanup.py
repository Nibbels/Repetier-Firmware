#!/usr/bin/env python3
"""Check AVR-GCC's short outgoing-argument cleanup in the frame inventory."""
from io import BytesIO
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

sys.dont_write_bytecode = True
tools = Path(__file__).resolve().parents[1] / 'tools/task0034'
sys.path.insert(0, str(tools))
inventory = runpy.run_path(str(tools/'foreground-stack-depth.py'))['inventory']
# RF1000 nextPreviousAction: read SP, release seven argument bytes, write SP.
cleanup = [
    ('ed b7', 'in r30, 0x3d'), ('fe b7', 'in r31, 0x3e'),
    ('37 96', 'adiw r30, 0x07'), ('0f b6', 'in r0, 0x3f'),
    ('f8 94', 'cli'), ('fe bf', 'out 0x3e, r31'),
    ('0f be', 'out 0x3f, r0'), ('ed bf', 'out 0x3d, r30'),
]


def check(seq, gate=('00 00', 'nop')):
    lines = ['00000100 <main>:']
    insns = [('0f 93', 'push r16')]*7 + [gate] + seq + [('08 95', 'ret')]
    for i, (raw, op) in enumerate(insns):
        lines.append(f'{0x100+2*i:x}:\t{raw} \t{op}')
    lines += ['00000200 <setupForPrinting()::{lambda()#1}::_FUN()>:', '200:\t08 95 \tret']
    with ZipFile(BytesIO(), 'w') as archive:
        archive.writestr('RF1000/disassembly.txt', '\n'.join(lines))
        archive.writestr('RF1000/symbols.txt', '')
        return inventory(archive, 'RF1000', canonical=True)


ok = check(cleanup)
assert not ok['errors'] and next(f for f in ok['frames'] if f['name']=='main')['localPeakBytes']==10
for i in range(len(cleanup)-1):
    seq = cleanup.copy()
    seq[i] = ('00 00', 'nop')
    assert any(err[2]=='unknown SP pair' for err in check(seq)['errors'])
for amount in (0, 8):
    seq = cleanup.copy()
    seq[2] = (('30 96', 'adiw r30, 0x00') if amount==0 else ('38 96', 'adiw r30, 0x08'))
    assert check(seq)['errors']
# A second control-flow entry must be rejected even when the eight decoded
# instructions are identical and the final address/arithmetical depth agrees.
for dest in range(0x112, 0x120, 2):
    k = (dest-0x110)//2
    opcode = 0xf401 | (k<<3)
    gate = (opcode.to_bytes(2, 'little').hex(' '), f'brne 0x{dest:x}')
    assert any(err[2]=='entry inside atomic SP cleanup' for err in check(cleanup,gate)['errors'])
print('ADIW outgoing stack cleanup and alternate entry controls PASS')
