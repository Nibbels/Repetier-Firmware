"""Inject status only for N169, stop, and retain actual SRAM on Arduino #2995."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import joint_auto
import joint_extra
import joint_trip
import joint_z
import packet_phase as pp
from solo_endpoint_inputs import PINS, ELF
from solo_endpoint_stream import BUDGET
from solo_trip_capture import controls
from timer3_prefix import CANDIDATE, IMAGES

SITES = (0x1EC6E, 0xDC66, 0xDC92, 0xDC96, 0x27406, 0x2780A, 0x711E)


def capture(root, target):
    assert not target.exists() and IMAGES[sys.argv[4]] is CANDIDATE
    assert sha256((root / joint_auto.BOARD / 'build/Repetier.ino.elf').read_bytes()).hexdigest() == ELF
    joint_auto.local_root = root
    with TemporaryDirectory() as work:
        saved = Path(work)/'motion.bin'
        stopped = joint_trip.stopped

        def retain(c):
            stopped(c)
            if c.flag(7):
                assert c.pc == SITES[-1] and not saved.exists()
                with saved.open('xb') as f:
                    f.write(bytes(c.mem[0x200:0x2200]))

        with (patch.dict(joint_auto.PINS, PINS), patch.object(joint_auto, 'PATH_BUDGET', BUDGET),
              patch.object(joint_trip, 'SITES', SITES), patch.object(joint_trip, 'stopped', retain),
              patch.object(joint_extra, 'replace_inputs', joint_auto.replace_inputs),
              patch.object(pp, 'choose', joint_trip.choose)):
            joint_z.run(19, 0, 14528, sweep='local-stop')
        payload = saved.read_bytes()
    controls(payload)
    print('MOTION_RETURN', sha256(payload).hexdigest(), 'releaseProof=False')
    with target.open('xb') as f:
        f.write(payload)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 7:
        raise SystemExit('Supply FW2992 OBS ZIP2992 SHA2992 prepared-Solo-dir new-SRAM-file')
    out = Path(sys.argv.pop()).resolve()
    capture(Path(sys.argv.pop()).resolve(), out)
