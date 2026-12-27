"""Re-run the Solo checks on the 27 December Arduino executable.

Same source and automatic layout as joint_three. All program data come
from the actual Arduino output. Preserve the earlier day as a control.
Each run still requires the separate reference archive for the fixture.
"""
import hashlib
import json
from zipfile import ZipFile
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import joint_auto
import joint_packet_log

ELF = "044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0"
FLASH = "3896e5ce44b12cecdc7e1ac22b267f2eeeb933acc81129c5a7f4f9281ce337dc"
PINS = {
    "disassembly.txt": "ce63254c059b0115fec8ea3788ff798190bffb5d934a120708eb3a759715b03a",
    "build/Repetier.ino.hex": "371b1308dbf4d10de69b83b02c73d3fcfcc1a9cc68a41cc1a322e3591d3c12eb",
}


def prepare(archive, digest, output):
    """Derive the small input directory from a complete, verified CI ZIP."""
    commit = "92c853c816a87ebafe1fb12def40e025cdf3eb31"
    with archive.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == digest
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        info = json.loads(z.read("summary.json"))
        irq = json.loads(z.read("task0032/irq-cpu.json"))
        assert info["sha"] == irq["testedMerge"] == commit
        assert info["build_profile"] == "standard-recovery" and not info["failures"]
        board = joint_auto.BOARD
        q = irq["boards"][board]
        assert q["17"]["conditionalOwnCpuBudget"]["elfSha256"] == ELF
        assert info["targets"][board]["elf_sha256"] == ELF
        members = {name: z.read(board + "/" + name) for name in (*joint_auto.PINS, "build/Repetier.ino.elf")}
        assert hashlib.sha256(members["build/Repetier.ino.elf"]).hexdigest() == ELF
        for name, pin in (joint_auto.PINS | PINS).items():
            data = members[name]
            if name == "disassembly.txt":
                _, data = data.split(b"Disassembly of section .text:\n")
            assert hashlib.sha256(data).hexdigest() == pin
        output.mkdir()
        (output / board / "build").mkdir(parents=True)
        for name, data in members.items():
            (output / board / name).write_bytes(data)
        (output / "irq.json").write_text(json.dumps(q))
    print("ARDUINO SOLO", ELF, "releaseProof=False")


def run(script, args):
    if script == "prepare":
        archive, digest, output = args
        return prepare(Path(archive), digest, Path(output))
    root = Path(__file__).resolve().parent
    if script in ("three", "supply", "trip", "three_start"):
        output = Path(args[4])
        binary = output / joint_auto.BOARD / "build/Repetier.ino.elf"
        assert hashlib.sha256(binary.read_bytes()).hexdigest() == ELF
        print("ARDUINO SOLO", ELF, flush=True)
    else:
        assert script in ("packet_log", "ledger")
    path = root / ("joint_" + script + ".py")
    with patch.dict(joint_auto.PINS, PINS), patch.object(joint_packet_log, "IMAGE", FLASH), \
            patch.object(sys, "argv", [str(path), *args]):
        runpy.run_path(str(path), run_name="__main__")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 3:
        raise SystemExit("Supply prepare, three, supply, trip, three_start, packet_log or ledger and its arguments")
    run(sys.argv[1], sys.argv[2:])
