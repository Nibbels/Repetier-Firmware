"""Optional whole-byte power cuts for RF2000-X44 Arduino #2990.

Same arguments and model limits as recovery_panel.py. Reboot after every
completed byte program of ACK and X44 Off -> Auto, including both endpoints.
ACK 6/6 is also X44 0/15. Exercise it once. Each reboot uses a fresh CPU
from the same stock bootloader timeout and the real 4096-byte snapshot.
After the X44 3/15 repair, repeat the menu operation from that EEPROM.
No host commands, partial bytes, interrupted repairs or physical time model.
"""

from pathlib import Path
import struct
import sys

from recovery_panel import ALERTS, BED, PORTS, PRESSES, RECOVERY, Panel, integrity
import startup_serial as startup


ACK = (0x817, 0x818, 0x819, 0x81B, 0x81C, 0x81D)
PORT = (0x816, 0x81F, 0x810, 0x814, 0x816, 0x81F, 0xAE5, 0xAE0,
        0xAE1, 0x80A, 0x80B, 0x80C, 0x80D, 0x816, 0x81F)
ADMIN = 1
ACTIVE = ALERTS ^ ADMIN


def snapshots(loader):
    test = Panel(loader, PRESSES)
    f = test.play()
    assert test.ack == [3] and test.save == [(25, 2, 2)] and not test.fan
    assert test.programs == 331 + len(ACK) + len(PORT)
    assert f[2].rows == RECOVERY and f[4].rows[3] == b"Bed max unset"
    assert f[24].rows[2] == b"\0X44 Off" and f[26].rows[2] == b"\0X44 Auto"
    banks = [f[-1].bank]
    for (stage, address, bank), at in zip(test.programmed, ACK + PORT, strict=True):
        assert address == at and stage == (3 if len(banks) <= len(ACK) else 25)
        before = banks[-1]
        assert [i for i in range(4096) if before[i] != bank[i]] == [address]
        banks.append(bank)
    assert len(set(banks)) == 22
    assert banks[0] == f[2].bank and banks[6] == f[3].bank == f[24].bank
    assert banks[21] == f[25].bank == f[26].bank
    integrity(banks[0], ALERTS, 0)
    integrity(banks[6], BED, 0)
    integrity(banks[21], BED, 2)
    return banks


def expected(i, banks):
    """Independent expectations, never fed into the AVR."""
    if i < 6:  # no ACK yet, or mismatched alert complement
        return ALERTS, i, banks[0]
    if i in (6, 21):  # completed transactions
        return BED, 0, banks[i]
    n = i - 6
    want = bytearray(banks[0])
    if n in (1, 5, 14):  # inconsistent state pair, all blocks uncertain
        alerts = ALERTS
        want[0x80E:0x816] = struct.pack("<II", ACTIVE, ACTIVE ^ 0xFFFFFFFF)
        writes = {1: 16, 5: 15, 14: 22}[n]
    elif n in (2, 3, 4):  # Preparing, no feature byte touched
        alerts = ADMIN | BED
        # The inactive intent is ignored even with a torn pair at n=3.
        want[0x80E:0x816] = banks[i][0x80E:0x816]
        writes = 4
    else:  # Writing, intent and its inverse designate Ports
        assert 6 <= n <= 13
        alerts = ADMIN | BED | PORTS
        want[0x80E:0x816] = struct.pack("<II", PORTS, PORTS ^ 0xFFFFFFFF)
        writes = n
    want[0x817:0x81F] = struct.pack("<II", alerts, alerts ^ 0xFFFFFFFF)
    return alerts, writes, bytes(want)


class Reboot(Panel):
    def __init__(self, loader, bank, admitted, mode):
        super().__init__(loader, "-", bank)
        self.admitted = admitted
        self.mode = mode

    def write(self, a, v):
        # Catch even transient publication before the first loop.
        if a == 0x7C3:
            assert v in (0, self.admitted)
        if a == 0x7FE:
            assert v in (0, self.mode)
        super().write(a, v)


def check(loader, banks, i):
    alerts, writes, want = expected(i, banks)
    admit = int(i in (6, 21))
    mode = 2 if i == 21 else 0
    test = Reboot(loader, banks[i], admit, mode)
    frames = test.play()
    assert not test.actions and not test.ack and not test.save
    assert test.programs == writes, (i, test.programs, writes)
    assert test.fan == ([(0, 1), (391, 0)] if mode else [])
    for f in frames.values():
        assert (f.admit, f.alerts, f.mode) == (admit, alerts, mode)
        assert f.bank == want
    integrity(frames[0].bank, alerts, mode)
    if admit:
        assert b"EEPROM recovery" not in test.output and frames[0].level == 0
    else:
        assert frames[0].rows == RECOVERY
        assert b"EEPROM alert mask: %d\r\n" % alerts in test.output
    label = f"ACK {i}/6" if i <= 6 else f"X44 {i - 6}/15"
    if i == 6:
        label += " = X44 0/15"
    print("PANEL_CUT", label, "repairs", writes, "alerts", hex(alerts),
          "admit", admit, "X44", "Auto" if mode else "Off", flush=True)
    if i == 6 + 3:
        retry_intent(loader, frames[0].bank, banks[21])


def retry_intent(loader, repaired, complete):
    # The interruption after byte 3 left a stale inverse of the intended
    # Ports mask. It has no authority once Clean. Exercise the next save.
    assert struct.unpack_from("<II", repaired, 0x80E) == (PORTS, 0xFFFFFFFF)
    test = Panel(loader, PRESSES, repaired)
    f = test.play()
    assert test.ack == [3] and test.save == [(25, 2, 2)] and not test.fan
    assert f[2].bank == repaired and f[2].rows == RECOVERY and not f[2].admit
    assert f[3].admit and f[3].alerts == BED and not f[3].mode
    assert [s for s, _, _ in test.programmed] == [3] * 2 + [25] * 14
    assert test.programs == 16 and f[26].mode == 2
    assert f[25].bank == f[26].bank == complete
    print("PANEL_RETRY X44 3/15 ACK 2 SAVE 14 same final EEPROM", flush=True)


def exercise(loader):
    loader.candidate = True
    banks = snapshots(loader)
    for i in range(len(banks)):
        check(loader, banks, i)
    print("PANEL_ALL 19 interrupted, 3 controls PASS releaseProof=False", flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("Supply Arduino ZIP, Mega2560 bootloader HEX and avr-objdump")
    archive, boot, objdump = map(Path, sys.argv[1:])
    img = startup.candidate_image(archive)
    startup.attach(img, boot, objdump)
    exercise(startup.timeout(img))
