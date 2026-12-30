"""RF2000-X44. Simulated loader timeout, panel and whole-byte repairs."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from joint import wait_coldpair as pair
import startup_serial as serial
import recovery_panel as panel
import recovery_panel_all as cuts


@contextmanager
def observers(img):
    """Reuse the previous panel suite, moving only Python observer PCs."""
    for module, pinned in (
            (serial, '4e32f9b1522ea5d63398e15fb75ff2189dc4dc06e86a42a09dccc32c4428385e'),
            (panel, '05e6811b5cf85385bb916332ee7a5ddbe5760e5a9170256fd4103bae087c2238'),
            (cuts, 'd49a85e2abecd97676f811cc0cc5f8bc134907c944313878c30daf5e02f359c6')):
        assert pair.digest(Path(module.__file__).read_bytes()) == pinned
    assert img.code[0x35aa2][:3] == (4, 'sts', ('0x00C1', 'r1'))
    boundary = pair.observer(img)
    with ExitStack() as stack:
        def relocate(f, sites):
            code = f.__code__
            assert all(code.co_consts.count(k) == 1 for k in sites)
            constants = tuple(sites.get(k, k) for k in code.co_consts)
            stack.callback(setattr, f, '__code__', code)
            f.__code__ = code.replace(co_consts=constants)
        stack.enter_context(patch.object(serial, 'candidate_boundary', lambda _: boundary))
        relocate(serial.Serial.__init__, {0x62C2: 0x35aa6, 0x664A: pair.BEGIN, 0x6B20: pair.LOOP})
        for f in (panel.Panel.__init__, panel.Panel.boundary):
            relocate(f, {0x3454A: 0x2a4e2, 0x3006C: 0x11e12, 0x9440: 0x38c24, 0x12FA0: 0x15700})
        yield


class Trace(cuts.Reboot):
    """Observe every completed EEPROM write, including before the first loop."""

    def write(self, a, v):
        program = a == 0x3f and v & 2
        if program:
            assert not self.started
            address = self.get(0x41, 2)
            assert self.ee[address] != self.mem[0x40]
        super().write(a, v)
        if program:
            assert self.ee[address] == self.mem[0x40]
            self.programmed.append(bytes(self.ee))


def recover(bank):
    trial = Trace(boot, bank, 0, 0)
    frames = trial.play()
    assert not (trial.actions or trial.ack or trial.save or trial.fan)
    assert len(trial.programmed) == trial.programs
    end = trial.programmed[-1] if trial.programmed else bank
    alert = frames[0].alerts
    assert alert in (panel.ALERTS, panel.BED | 1, panel.BED | 1 | panel.PORTS)
    assert frames[0].rows == panel.RECOVERY
    assert b"EEPROM alert mask: %d\r\n" % alert in trial.output
    for frame in frames.values():
        assert not frame.admit and not frame.mode and frame.alerts == alert and frame.bank == end
    panel.integrity(end, alert, 0)
    return trial.programmed, alert


def closure(banks, batch):
    old = {bank: i for i, bank in enumerate(banks)}
    pending = set(banks) - {banks[6], banks[21]}
    seen = set()
    totals = []
    while pending:
        n = count = 0
        new = set()
        for bank, (writes, alert) in zip(sorted(pending), batch(recover, sorted(pending)), strict=True):
            end = writes[-1] if writes else bank
            if bank in old:
                assert (alert, len(writes), end) == cuts.expected(old[bank], banks)
            assert end[:0x80e] == banks[0][:0x80e] and end[0x820:] == banks[0][0x820:]
            new.update(writes)
            n += bool(writes)
            count += len(writes)
        assert not new.intersection((banks[6], banks[21]))
        seen.update(pending)
        totals.append((len(pending), n, count))
        pending = new - seen
        print('REPAIR', len(totals), totals[-1], 'new', len(pending), flush=True)
    return totals


def run(archive, loader, objdump, *, startup=False):
    from multiprocessing import get_context
    global boot
    img = pair.image(archive, '3000')
    with observers(img):
        serial.attach(img, loader, objdump)
        boot = serial.timeout(img)
        if startup:
            serial.exercise(boot, candidate=True)
            panel.exercise(boot)
            cuts.exercise(boot)
            return
        boot.candidate = True
        banks = cuts.snapshots(boot)
        print('SNAPSHOTS', len(banks), flush=True)
        with get_context('fork').Pool(3) as pool:
            result = closure(banks, pool.map)
        for i in (6, 21):
            cuts.check(boot, banks, i)
        print('WAIT_COLDREPAIR', result, 'releaseProof=False')


if __name__ == '__main__':
    startup = sys.argv[4:] == ['--startup']
    if (len(sys.argv) != 4 and not startup) or not __debug__:
        raise SystemExit('wait_coldrepair.py ARDUINO_3000_ZIP MEGA2560_HEX AVR_OBJDUMP [--startup]')
    run(*map(Path, sys.argv[1:4]), startup=startup)
