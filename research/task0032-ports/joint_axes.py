"""Offline X44 first outputs and byte-complete recovery cuts on the 27 Dec Solo.

Run after joint_dated.py prepare. In order supply the #2992 reference
ZIP, stock Mega2560 bootloader HEX, avr-objdump and prepared Solo directory.
The application, including CRT, runs from byte zero for every restart.
Synthetic peripherals and grouped COMPB in the panel test, no plant model,
no proof for partially programmed bytes, interrupted repairs or hardware.
"""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import sys
from unittest.mock import patch

import joint_dated as dated
import joint_three_start as test
import startup_axes as axes
import recovery_panel_all as cuts

BOARD = 'RF2000-X44'
HANDOFF = 'bf2c1550570be9e55b27aa872ffd2f1b6e71377c445f24932df21ab7f34298f0'


# (application PC of explicit PORT clear, PC of DDR assertion, width)
# CPU.write receives the post-instruction PC. An earlier PORTD update
# during TWI setup must NOT count as the X-specific CBI.
SITES = {1: (0x35b10, 0x35b12, 2), 2: (0x35b14, 0x35b16, 2),
         4: (0x35b1e, 0x35b28, 4)}


def observe(cpu, addr, value):
    """Check the explicit low latch, then first DDR enable for X/Y/Z."""
    if addr == 0x3f and value & 3:  # no internal EEPROM input before this
        assert len(cpu.axis_order) == 6
    if addr in axes.ENABLE:
        mask, axis = axes.ENABLE[addr]
        assert not value & mask
        low, _, width = SITES[axis]
        if cpu.pc == low + width:
            assert axis not in cpu.axis_order and not cpu.mem[addr - 1] & mask
            cpu.axis_order[axis] = low
    if addr + 1 in axes.ENABLE:
        mask, axis = axes.ENABLE[addr + 1]
        if value & mask:
            assert axis in cpu.axis_order and not cpu.mem[addr + 1] & mask
            if -axis not in cpu.axis_order:
                _, high, width = SITES[axis]
                assert cpu.pc == high + width
                cpu.axis_order[-axis] = high


def check_order(cpu):
    assert set(cpu.axis_order) == {-4,-2,-1,1,2,4}
    for port, (mask, _) in axes.ENABLE.items():
        assert cpu.mem[port-1] & mask and not cpu.mem[port] & mask
    assert not cpu.edges
    return [(hex(cpu.axis_order[i]), hex(cpu.axis_order[-i])) for i in (1,2,4)]


def controls():
    def reject(cpu, addr, value):
        try:
            observe(cpu, addr, value)
        except AssertionError:
            return
        raise AssertionError('unexpected motor-enable sequence accepted')

    for port, (mask, axis) in axes.ENABLE.items():
        low, high, width = SITES[axis]
        cpu = SimpleNamespace(mem=bytearray(0x110), axis_order={}, pc=0x35aac)
        observe(cpu, port, 0)
        assert not cpu.axis_order
        cpu.pc = high+width
        reject(cpu, port-1, mask)
        cpu.pc = low+width
        reject(cpu, port, mask)
        observe(cpu, port, 0)
        reject(cpu, port-1, mask)  # wrong DDR instruction
        cpu.pc = high+width
        observe(cpu, port-1, mask)
        reject(cpu, 0x3f, 1)  # remaining axes still missing
    print('AXES_CONTROLS 12 rejected', flush=True)


def first_outputs(loader):
    class Checked(axes.Startup):
        def __init__(self, img, new, bank):
            super().__init__(img, new, bank)
            self.axis_order = {}
            self.r[:] = loader.r
            self.sp, self.sreg = loader.sp, loader.sreg
            self.mem[:] = loader.mem
            for pin in test.cold_boot.PINS:
                self.mem[pin] = 255
            for port, (mask, _) in axes.ENABLE.items():
                assert not (self.mem[port-1] | self.mem[port]) & mask

        def write(self, addr, value):
            observe(self, addr, value)
            return super().write(addr, value)

    bank = bytes([255])*4096
    first_order = None
    with patch.object(axes, 'Startup', Checked):
        for repeat in (False, True):
            cpu = axes.run(loader.img, True, bank)
            order = check_order(cpu)
            assert cpu.latches == cpu.outputs == 7 and not cpu.before
            before, after = cpu.snapshots
            assert before['Printer::senseOffsetControl'][7] == 0
            assert cpu.programs == (0 if repeat else 331)
            if repeat:
                assert bytes(cpu.ee) == bank and order == first_order
            first_order = order
            bank = bytes(cpu.ee)
            test.recovery_panel.integrity(bank, cuts.ALERTS, 0)
            print('AXES', BOARD, 'repeat', repeat, 'writes', cpu.programs,
                  'fields', len(before), len(after), 'XYZ low then DDR', order,
                  'bank', sha256(bank).hexdigest(), flush=True)
    return bank, first_order


def panel(loader, original, first_order):
    # The same axis order checks also apply before and during every
    # actual restart, including the two menu sequences using the panel.
    original_init = cuts.Panel.__init__
    original_write = cuts.Panel.write
    original_play = cuts.Panel.play
    completed = 0

    def init(cpu, *args, **kwargs):
        cpu.axis_order = {}
        original_init(cpu, *args, **kwargs)

    def write(cpu, addr, value):
        observe(cpu, addr, value)
        return original_write(cpu, addr, value)

    def play(cpu):
        nonlocal completed
        frames = original_play(cpu)
        assert check_order(cpu) == first_order
        completed += 1
        return frames

    with patch.object(cuts.Panel, '__init__', init), patch.object(cuts.Panel, 'write', write), \
            patch.object(cuts.Panel, 'play', play):
        banks = cuts.snapshots(loader)
        assert banks[0] == original and len(banks) == 22
        print('PANEL_SNAPSHOTS', len(banks), 'saved', sha256(banks[-1]).hexdigest(), flush=True)
        for i in range(len(banks)):
            cuts.check(loader, banks, i)
        assert completed == 24  # original, 22 restart points, one retry
    print('PANEL_ALL 19 interrupted, 3 controls, 1 retry, XYZ checked on all 24 starts',
          'PASS releaseProof=False', flush=True)


def run(archive, loader, objdump, root):
    assert sha256(archive.read_bytes()).hexdigest() == '12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1'
    assert sha256((root/BOARD/'build/Repetier.ino.elf').read_bytes()).hexdigest() == dated.ELF
    controls()
    ref = test.s.candidate_image(archive)
    with ExitStack() as stack:
        stack.enter_context(patch.dict(test.joint_auto.PINS, dated.PINS))
        img = test.image(root, objdump, ref)
        assert img.board == BOARD and sha256(img.flash).hexdigest() == dated.FLASH
        assert [img.addr(s) for s in img.symbols if 'outputsAdmitted' in s] == [0x7C3]
        assert [(img.addr(s), img.sizes[s]) for s in img.symbols
                if 'AccessoryOutputs' in s and 'statesE.' in s] == [(0x7FA, 5)]
        assert img.flash[0x35b10:0x35b2c] == bytes.fromhex(
            '5f98 579a 8a98 829a 80910801 8e7f 80930801 80910701 8160 80930701')
        test.observers(stack, ref, img)
        test.s.attach(img, loader, objdump)
        state = test.s.timeout(img)
        state.candidate = True
        assert sha256(bytes(state.r)+bytes(state.mem)).hexdigest() == HANDOFF
        original, order = first_outputs(state)
        panel(state, original, order)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit('Supply #2992 ZIP, bootloader HEX, avr-objdump and dated Solo root')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
