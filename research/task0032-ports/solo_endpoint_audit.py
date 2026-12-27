"""Repeat the RF2000-X44 archive checks after the M400 change.

Run in a new process per selection. Keep the #2994 controls separate.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_compare
from solo_compare import BOARD, verify
from solo_endpoint_inputs import PINS, FLASH, ELF

COMMIT = "1b16d0320fe91624862b47eaf07987b5c74c0f00"
CI_SHA = "c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61"
NATIVE_SHA = "811db3bf902b9e6ddee4b51e8bfe77f30b800e5fb6398bee209967a8ed2effde"
LISTING = "d175cd2be4d14b8853822f1f3a341b790753414395d04a70e8aa6d009ec368ca"


def prepare(archive, output):
    import solo_route_stack
    from cold_boot import linked
    verify(archive, CI_SHA)
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        status = json.loads(z.read("summary.json"))
        irq = json.loads(z.read("task0032/irq-cpu.json"))
        assert status["sha"] == irq["testedMerge"] == COMMIT
        assert status["build_profile"] == "standard-recovery" and not status["failures"]
        board = irq["boards"][BOARD]
        assert status["targets"][BOARD]["elf_sha256"] == ELF
        assert board["17"]["conditionalOwnCpuBudget"]["elfSha256"] == ELF
        members = {}
        for name, pin in (PINS | {"build/Repetier.ino.elf": ELF}).items():
            data = members[name] = z.read(BOARD + "/" + name)
            if name == "disassembly.txt":
                assert sha256(data.split(b"\n", 2)[2]).hexdigest() == LISTING
                _, data = data.split(b"Disassembly of section .text:\n")
            assert sha256(data).hexdigest() == pin, name
        img = linked.Image(archive, BOARD)
        assert sha256(img.flash).hexdigest() == FLASH
        solo_route_stack.exercise(img)
        output.mkdir()
        (output / BOARD / "build").mkdir(parents=True)
        for name, data in members.items():
            (output / BOARD / name).write_bytes(data)
        (output / "irq.json").write_text(json.dumps(board))
        print("ARDUINO M400", COMMIT, BOARD, ELF, FLASH, "releaseProof=False")


def host(source, archive):
    import solo_direct_brake
    import solo_mesh_codec
    import solo_z_deadline as z
    verify(archive, CI_SHA)
    with patch.object(solo_mesh_codec, "ZIP", CI_SHA), patch.object(solo_direct_brake, "ZIP", CI_SHA):
        solo_mesh_codec.run(archive)
        solo_direct_brake.run(source, archive)
    with patch.multiple(z, ELF=ELF, FLASH=FLASH, PREP=0x27C9C, RISE=0x375C8):
        z.host(source, archive)
        z.exercise(archive)


def math(args):
    import joint_arithmetic as ar
    pins = PINS | {"build/Repetier.ino.elf": ELF, "disassembly.txt": LISTING}
    with patch.multiple(ar, INPUTS=pins, COMMIT=COMMIT), \
            patch.object(sys, "argv", [ar.__file__, *args, "--sha256", CI_SHA]):
        ar.main()


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 3:
        raise SystemExit("Supply prepare ZIP DIR | pair FW ZIP NATIVE | host FW ZIP | math FW OBS ZIP REPORT")
    command, *args = sys.argv[1:]
    paths = [Path(p).resolve() for p in args]
    if command == "prepare":
        prepare(*paths)
    elif command == "host":
        host(*paths)
    elif command == "pair":
        solo_compare.compare(*paths, COMMIT, CI_SHA, NATIVE_SHA, 247996, 530)
    elif command == "math":
        math(args)
    else:
        raise SystemExit("Unknown selection")
