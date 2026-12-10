#!/usr/bin/env python3
"""Independent controls for passive G1 call attribution, not an AVR replay."""
from pathlib import Path
import sys
from types import SimpleNamespace

# Keep the qualification checkout unchanged when importing maintained tools.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools/task0032'))
from g1_helper_profile import DirectHelpers, direct_target, instruction_rows, observe_helpers, own


def rejected(function):
    try:
        function()
    except AssertionError:
        return
    raise AssertionError('invalid helper witness was accepted')


# Actual #2736 data-row spelling: the printable ASCII "ed" is not a byte.
data = '    2a68:\t65 64 20 72 65 61 64 69 6e 67 20 00                 ed reading .'
code = '    0100:\t0e 94 80 01 \tcall\t0x300\t; helper'
assert list(instruction_rows(data)) == []
assert list(instruction_rows(code)) == [(0x100, bytes.fromhex('0e948001'), 'call')]

flash = bytearray(0x40000)
flash[0x100:0x104] = bytes.fromhex('0e948001')
flash[0x104:0x106] = bytes.fromhex('fedf')  # RCALL back by four bytes.
flash[0x106:0x108] = bytes.fromhex('00d0')  # Frame allocation.
image = SimpleNamespace(flash=flash, code={
    0x100: (4, 'call', ('0x300',), ''),
    0x104: (2, 'rcall', ('.-4',), ''),
    0x106: (2, 'rcall', ('.+0',), ''),
    0x102: (2, 'ret', (), ''), 0x300: (2, 'ret', (), '')})
assert direct_target(image, 0x100) == 0x300
assert direct_target(image, 0x104) == 0x102
assert direct_target(image, 0x106) is None
image.code[0x100] = (4, 'call', ('0x302',), '')
rejected(lambda: direct_target(image, 0x100))
image.code[0x100] = (4, 'call', ('0x300',), '')

# One actual CALL/RET, with an IRQ hole at the helper entry. The full call
# spans 40 wall cycles; only 12 foreground cycles belong to it (5+7).
names = ('MotionPlanner::prepareCheckedMove(fake)',
         'Printer::prepareDestinationSteps(fake)')
image.symbols = dict(zip(names, (0x100, 0x200)))
image.sizes = dict.fromkeys(names, 8)
image.labels = {0x300: 'helper'}
image._helperAuthenticatedCode = {0x100, 0x104, 0x200, 0x300, 0x999}
image.code[0x104] = (2, 'ret', (), '')
now = 10
cpu = SimpleNamespace(img=image, return_stack=[0x888, 0x999], sp=1000, r=bytearray(32))
fg = SimpleNamespace(c=cpu, clock=SimpleNamespace(now=lambda: now))
observer = DirectHelpers(fg)
observer.boundary(0x100)
now = 43
cpu.return_stack.append(0x104)
cpu.sp = 997
observer.boundary(0x300)
now = 50
cpu.return_stack.pop()
cpu.sp = 1000
observer.boundary(0x104)
now = 55
cpu.return_stack.pop()
cpu.sp = 1003
observer.boundary(0x999)
parent, = observer.parents
helper, = parent['helpers']
slices = [(10, 15), (43, 55)]
assert own(slices, helper['start'], helper['entry']) == 5
assert own(slices, helper['entry'], helper['end']) == 7
assert own(slices, parent['start'], parent['end']) == 17
assert not observer.active and observer.child is observer.pending is None
assert helper['callerRestored'] and parent['callerRestored']

# A correct program counter with a corrupted stack is not a return witness.
now = 60
cpu.return_stack = [0x888, 0x999]
cpu.sp = 1000
bad = DirectHelpers(fg)
bad.boundary(0x100)
now = 65
cpu.return_stack.append(0x104)
cpu.sp = 997
bad.boundary(0x300)
now = 72
cpu.return_stack.pop()
cpu.sp = 999
rejected(lambda: bad.boundary(0x104))

# A pending interrupt can suspend the same PC. The observer must not run
# until the maintained boundary accepts that instruction for execution.
from foreground_fixture import Foreground
original = Foreground.boundary
class Suspended(Exception):
    pass
def suspend(fg, pc):
    raise Suspended
try:
    Foreground.boundary = suspend
    with observe_helpers() as observers:
        try:
            Foreground.boundary(SimpleNamespace(), 0x100)
        except Suspended:
            pass
        else:
            raise AssertionError('original IRQ suspension was lost')
        assert not observers
    assert Foreground.boundary is suspend
finally:
    Foreground.boundary = original
print('G1 helper observer: opcode authentication, flash-data regression, IRQ exclusion, suspended-boundary and stack controls PASS')
