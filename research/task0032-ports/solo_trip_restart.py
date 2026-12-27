"""Fresh Mega2560 model, same full SRAM as the N169 terminal return.

Keep the live-heat marker across the first loader. Compare a subsequent
startup with clean SRAM. All starts use identical X44 Auto test EEPROM. No actual peripheral, watchdog or reset
transition, no elapsed-time claim across the two independent fixtures.
"""
from contextlib import ExitStack
from typing import NamedTuple
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import joint_auto
import joint_dated
from joint_reach_capture import validate
from solo_trip_capture import check as ring_check
import joint_three_start as base
from joint_three_start import s, start, recovery_panel
from solo_resume import RX, LOSS, TERMINAL, FRAME, SLOTS, QUEUE, VERSION

class Profile(NamedTuple):
    motion: str
    loader: str
    after_fault: str
    second_loader: str
    fault_at: int
    first_loop: int
    end: int
    fan_on: int
    fan_off: int
    dispatch_pc: int
    x4_on: int
    x4_off: int


PRIOR = Profile(
    '5a5681a35501fe73f8975006fb0a371b86a2c33b41a636a307e5a4ac3a6ef86c',
    '0953ab791774e1f64c8ca345f81dd5bfd4a8697b512852eb4e7f87b5d9510ee8',
    'd046c38c08e95f15601d7d16ce91cbb06d74b3b83721402515640661262ecdd7',
    '50a8814bd1db147a1baeb484587ed6845c94be6a5f408c46babfc991d91998a4',
    10341970, 10342626, 29842764, 10325783, 11952704, 0x1f410, 12443259, 27134842)
M400 = Profile(
    '385f35ddc926048c26de0a21d728e27bb891c737e42550a2a3534425920970e3',
    '586f25ad90a6fe022633b4167cc5400c07f4a8c8aa3362bba972c6117f5cfe3e',
    'b9fcdd637b92d37212f86426d7759fde2e8c0861488757e13ccfc647baef8a9f',
    'd5aab90c4e127ed85e3245414d9800cec947792ec4e2b16db0a3cfc5ea50a519',
    10341587, 10342323, 29842343, 10325480, 11952394, 0x341e8, 12443258, 27131797)


def bootloader(image, payload):
    class Retained(s.Loader):
        def __init__(self, img):
            super().__init__(img)
            assert len(payload) == len(self.mem) - 0x200 == 8192
            self.mem[0x200:] = payload

    with patch.object(s, 'Loader', Retained):
        boot = s.timeout(image)
    boot.candidate = True
    return boot


class Interrupted(start.Trial):
    delay = 400000

    def __init__(self, boot, bank):
        super().__init__(boot, bank, 0, True)
        self.at_loop = self.loop
        self.loop = None  # own host schedule, first loop precedes the first B
        self.dispatch_pc = self.img.symbols['Commands::executeGCode(GCode*)']
        self.commands = []
        self.pending = b'M115\nG1 X1\nM104 S160\nM105\n'
        self.cleared = []
        self.saved = self.mem[0x17d6:0x17da]
        assert self.saved == bytes.fromhex("516c9ad3")
        assert self.img.addr('heaterResetCookie') == 0x17d6
        assert self.img.addr('heaterWatchdogResetCause') == 0x17d5
        assert self.img.addr('Printer::printJob') + 5 == TERMINAL
        assert self.img.addr('UsbSerial::lossFlags_') == LOSS
        assert self.img.addr('UsbSerial::rx_') == RX
        assert self.img.addr('ThermalEmergency::(anonymous namespace)::liveChannel') == 0x79c
        keys = [k for k in self.img.symbols if 'N_16ledgerE.' in k and 'ThermalEmergency' in k]
        assert len(keys) == 1 and self.img.addr(keys[0]) == 0x89e

    def write(self, a, v):
        if a in (LOSS, TERMINAL) and self.mem[a] != v:
            self.cleared.append((self.cy, a, self.mem[a], v))
        if a == 0x25:
            assert not v & 16
        if a == 0x2e:
            assert not v & 4
        if a in (0x31, 0x22):
            assert not v & (0x49 if a == 0x31 else 0x10)
        super().write(a, v)

    def check_thermal_stop(self):
        assert self.mem[LOSS] == self.mem[QUEUE] == 0 and self.mem[TERMINAL] == 4
        assert self.mem[0x8bf:0x8c1] == bytes([11, 2])  # first cause, system
        assert not any(self.mem[0x17d5:0x17da])
        assert not any(self.mem[0x168b:0x1690]) and not self.mem[0x6cc]
        assert not self.get(0xa35, 4) and not self.get(0x7ec, 2)
        assert not self.get(0x2c8, 4) and not self.get(0x362, 4)
        assert not self.mem[0x71] and not self.grants and not self.x4
        assert not self.commands and not self.edges

    def boundary(self, pc):
        if pc == self.at_loop:
            self.loops.append(self.cy)
            if not self.started:
                self.started = True
                self.check_thermal_stop()
                assert not any(self.mem[RX:RX+258]) and not any(self.mem[FRAME:FRAME+101])
                assert not any(self.mem[SLOTS:QUEUE+1]) and not self.received
                print('INTERRUPTED', self.cy, self.cleared, flush=True)
                assert not self.host and not self.commands
                self.host.extend((self.cy+self.delay+640*i,v) for i,v in enumerate(self.pending))
            elif self.cy >= self.loops[0]+19500000:
                raise base.cold_boot.Done
        interrupted = super().boundary(pc)
        if pc == self.dispatch_pc and not interrupted:
            self.commands.append(self.cy)
        return interrupted

    def confirm(self, bank, profile):
        self.check_thermal_stop()
        assert self.cleared == [(2345, LOSS, 8, 0), (9215, TERMINAL, 3, 0),
                                (profile.fault_at, TERMINAL, 0, 4)]
        assert self.loops[0] == profile.first_loop and self.cy == profile.end
        assert self.ee == bank and not self.programs and not self.udr_writes
        assert self.received == [(t, v) for t, _, v in self.reads]
        assert bytes(v for t, v in self.received) == self.pending
        assert self.mem[RX+256:RX+258] == bytes([26,26]) and not self.fifo and not self.host
        assert not self.irq and self.tx_end <= self.cy
        assert not self.symget("UsbSerial::blockingTxFailed_")
        assert self.fan == [(profile.fan_on, True), (profile.fan_off, False)]
        assert self.output.count(b"ok 0\r\n") == 4 and VERSION not in self.output
        assert self.output.count(b"Error: THERMAL EMERGENCY\r\n") == 3
        assert (b"RequestStop:\r\n// action:cancel\r\nError: THERMAL EMERGENCY\r\n"
                b"Thermal first SYSTEM HEATING INTERRUPTED\r\n") in self.output
        print("INTERRUPTED_END", self.cy, "RX", len(self.reads), "dispatch", self.commands,
              "X4", self.x4, "X44", self.fan, "releaseProof=False", flush=True)


class FullCredit(Interrupted):
    """One fresh, full credit window while a retained heat fault blocks commands."""
    delay = 640

    def __init__(self, boot, bank):
        super().__init__(boot, bank)
        # 17 moves, one heater command and three queries, all newline terminated.
        self.pending += b'G1 X1\n' * 16 + b'M105\n'
        assert len(self.pending) == 127 and self.pending.count(b'\n') == 21
        self.backlog = 0

    def write(self, a, v):
        super().write(a, v)
        if a == RX + 256 and getattr(self, 'started', False):
            self.backlog = max(self.backlog, (v - self.mem[RX+257]) & 255)

    def verify_burst(self, bank, profile):
        self.check_thermal_stop()
        assert self.loops[0] == profile.first_loop and self.cy >= profile.first_loop + 19500000
        assert self.ee == bank and not self.programs and not self.udr_writes
        expected = [(profile.first_loop + 640*(i+1), b) for i, b in enumerate(self.pending)]
        assert self.received == expected == [(t, b) for t, _, b in self.reads]
        assert len(self.rows[25]) == 127 and not self.fifo and not self.host
        for (t, r, _), (due, start, end) in zip(self.reads, self.rows[25]):
            assert t == due and 33 <= r-t < 1280 and start+33 == r < end
        assert not self.irq and self.tx_end <= self.cy
        assert not self.symget("UsbSerial::blockingTxFailed_")
        print('CREDIT_END', self.cy, 'peak', self.backlog, 'RX indices', list(self.mem[RX+256:RX+258]),
              'acks', self.output.count(b"ok 0\r\n"), 'dispatch', self.commands,
              'RX age', max(t-d for d,t,_ in self.reads), 'releaseProof=False', flush=True)
        assert 0 < self.backlog <= 127 and self.mem[RX+256:RX+258] == bytes([127, 127])
        assert self.output.count(b"ok 0\r\n") == 21 and VERSION not in self.output
        assert b"Thermal first SYSTEM HEATING INTERRUPTED\r\n" in self.output


def first_restart(img, payload, bank, profile):
    assert sha256(payload).hexdigest() == profile.motion
    ring_check(payload)
    boot = bootloader(img, payload)
    assert sha256(bytes(boot.r)+bytes(boot.mem)).hexdigest() == profile.loader
    assert boot.mem[0x4a8:0x17da] == payload[0x2a8:0x15da]
    test = Interrupted(boot, bank)
    test.execute()
    test.confirm(bank, profile)
    result = bytes(test.mem[0x200:])
    assert sha256(result).hexdigest() == profile.after_fault
    print('POST_FAULT_SRAM', sha256(result).hexdigest(), flush=True)
    if profile is M400:
        burst = FullCredit(boot, bank)
        burst.execute()
        burst.verify_burst(bank, profile)
    return result


class Probe(start.Trial):
    def __init__(self, boot, bank, profile):
        super().__init__(boot, bank, 0, True)
        self.commands = []
        self.ready_state = None
        self.dispatch_pc = self.img.symbols['Commands::executeGCode(GCode*)']
        assert self.dispatch_pc == profile.dispatch_pc

    def boundary(self, pc):
        if pc == self.loop and not self.started:
            assert self.ready_state is None and not self.commands
            assert not self.mem[LOSS] and not self.mem[TERMINAL] and not self.mem[QUEUE]
            assert not any(self.mem[RX:RX+258]) and not any(self.mem[FRAME:FRAME+101])
            assert not any(self.mem[SLOTS:QUEUE+1]) and not any(self.mem[0x168b:0x1690])
            assert not self.mem[0x6cc] and not self.get(0xa35, 4)
            assert not self.get(0x7ec, 2) and not self.mem[0x71] and not self.x4
            assert not self.reads and not self.received and not self.host
            self.ready_state = (self.cy, bytes(self.mem[:0x17d5]), bytes(self.r), self.sp,
                                self.sreg, bytes(self.mem[self.sp+1:]), bytes(self.output))
            print('FIRST_LOOP', self.cy, sha256(self.ready_state[1][0x200:]).hexdigest(), flush=True)
        interrupted = super().boundary(pc)
        if pc == self.dispatch_pc and not interrupted:
            self.commands.append(self.cy)
        return interrupted


def compare(control, retained):
    for attr in ('ready_state', 'cy', 'commands', 'received', 'reads', 'rows', 'trace',
                 'published', 'loops', 'grants', 'x4', 'fan', 'output', 'ee', 'external'):
        assert getattr(control, attr) == getattr(retained, attr), attr
    assert control.mem[:0x17d5] == retained.mem[:0x17d5] and control.r == retained.r
    print('MATCH', retained.commands, 'RX', len(retained.reads),
          'X4', retained.x4, 'X44', retained.fan, 'releaseProof=False')


def run(source, archive, loader, objdump, root, official, path):
    from solo_endpoint_audit import CI_SHA
    if sha256(official.read_bytes()).hexdigest() == CI_SHA:
        from solo_endpoint_packets import validate as check_m400
        from solo_endpoint_inputs import PINS as pins
        check_m400(root, official)
        profile = M400
    else:
        validate(root, official)
        profile = PRIOR
        pins = joint_dated.PINS
    assert sha256(archive.read_bytes()).hexdigest() == '12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1'
    model = Path(sys.modules['avr_peripherals'].__file__)
    assert sha256(model.read_bytes()).hexdigest() == '1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636'
    ref = s.candidate_image(archive)
    with ExitStack() as stack:
        stack.enter_context(patch.dict(joint_auto.PINS, pins))
        img = base.image(root, objdump, ref, 0x3B2EC if profile is M400 else 0x3B2C0)
        verify = base.observers(stack, ref, img, m400=profile is M400)
        s.attach(img, loader, objdump)
        clean = bootloader(img, bytes(8192))
        assert sha256(bytes(clean.r)+bytes(clean.mem)).hexdigest() == 'bf2c1550570be9e55b27aa872ffd2f1b6e71377c445f24932df21ab7f34298f0'
        saved, *_ = recovery_panel.first_boot(clean)
        bank = start.synthetic(saved, source)
        post = first_restart(img, path.read_bytes(), bank, profile)
        again = bootloader(img, post)
        assert sha256(bytes(again.r)+bytes(again.mem)).hexdigest() == profile.second_loader
        assert not any(again.mem[0x17d5:0x17da])
        assert again.mem[TERMINAL] == 4
        assert again.mem[:0x200] == clean.mem[:0x200] and again.r == clean.r
        tests = []
        for boot in (clean, again):
            test = Probe(boot, bank, profile)
            test.execute()
            verify(test, 1)
            assert test.ready_state and test.ready and not test.udr_writes
            assert test.ee == bank and test.output.count(VERSION) == 1
            assert len(test.commands) == 4 and test.commands[0] > test.reads[4][1]
            assert test.x4 == [(profile.x4_on, True), (profile.x4_off, False)]
            tests.append(test)
        compare(*tests)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit('Supply FW CI2992 BOOT OBJDUMP prepared-Solo-dir CI2994-or-CI2995 captured-SRAM')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
