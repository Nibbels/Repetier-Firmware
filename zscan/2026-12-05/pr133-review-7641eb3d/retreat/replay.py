"""Inspect the 5 mm retreat argument on a source-interleaved RFx000 AVR image."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
import zipfile


class AtMove(Exception):
    pass


class BreakAtMove(dict):
    def __init__(self, source, move_entry):
        super().__init__(source)
        self.move_entry = move_entry

    def __getitem__(self, pc):
        if pc == self.move_entry:
            raise AtMove
        return super().__getitem__(pc)


def run(source_root, board_directory, fixed):
    sys.path.insert(0, str(source_root / "tools/avr-motion-diagnostics"))
    from linked_motion import CPU, Image

    board = board_directory.name
    listing = (board_directory / "disassembly.txt").read_text()
    cast = "int32_t" if fixed else "int"
    pattern = (r"Calibration::moveZ\(" + cast + r"\(Printer::stepsPerMm\(Z_AXIS\) \* 5\)"
               r"[^\n]*\n\s*([0-9a-f]+):")
    starts = [int(pc, 16) for pc in re.findall(pattern, listing)]
    assert len(set(starts)) == len(starts) == 4, (board, starts)
    with tempfile.TemporaryFile() as tmp:
        with zipfile.ZipFile(tmp, "w") as archive:
            for name in ("symbols.txt", "disassembly.txt", "build/Repetier.ino.hex"):
                archive.write(board_directory / name, board + "/" + name)
        image = Image(tmp, board)
    image.code = BreakAtMove(image.code, image.symbols["Calibration::moveZ(long, bool)"])
    result = {"board": board, "fixed": fixed, "observations": []}
    for scale in (1280, 6553, 6554, 8000, 12000):
        observations = []
        for pc in starts:
            cpu = CPU(image)
            cpu.symput("Printer::axisStepsPerMM_", int.from_bytes(struct.pack("<f", scale), "little"), 4, 8)
            try:
                cpu.run(pc)
            except AtMove:
                observations.append({"callSite": hex(pc), "requestedSteps": int.from_bytes(cpu.r[22:26], "little", signed=True),
                                     "mechanicalEmergency": bool(cpu.r[20])})
            else:
                raise AssertionError("Execution did not enter moveZ")
        expected = 5 * scale if fixed else (5 * scale + 32768) % 65536 - 32768
        assert all(item["requestedSteps"] == expected for item in observations)
        assert sum(item["mechanicalEmergency"] for item in observations) == 1
        result["observations"].append({"stepsPerMm": scale, "calls": observations})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("firmware_checkout", type=Path)
    parser.add_argument("board_evidence_directory", type=Path, help="directory named after the board containing symbols, annotated disassembly and build/Repetier.ino.hex")
    parser.add_argument("--fixed", action="store_true", help="the four expressions in this scratch image use int32_t")
    args = parser.parse_args()
    print(json.dumps(run(args.firmware_checkout.resolve(), args.board_evidence_directory, args.fixed), indent=2))
