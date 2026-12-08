"""Task0043: real Z publication/settlement counterexamples.

Use the maintained Z-motion replay and its unchanged assertions first.
The added accessor and effect-site witness exist in a scratch source tree,
not in firmware. This is a fixed-context chronology experiment, not a
selected production gate, a physical force response or a timing proof.
"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-z-settle-") as directory:
        root = Path(directory)
        fw, ts = root / "Repetier", root / "tests"
        fw.mkdir()
        ts.mkdir()
        for source in firmware.iterdir():
            if source.name not in ("ZMotion.h", "BedMesh.cpp"):
                (fw / source.name).symlink_to(source, target_is_directory=source.is_dir())
        header = (firmware / "ZMotion.h").read_text(encoding="utf-8")
        anchor = "    bool correctionCleared() const {"
        header = replace_once(header, anchor,
            "    bool task0043CorrectionSettled() const { InterruptProtectedBlock lock; return correctionTarget_ == appliedCorrection_; }\n" + anchor)
        (fw / "ZMotion.h").write_text(header, encoding="utf-8")
        mesh = (firmware / "BedMesh.cpp").read_text(encoding="utf-8")
        anchor = "    Printer::zMotion.requestCorrection(result.zCorrectionSteps);"
        mesh = replace_once(mesh, anchor,
            anchor + "\n    task0043CmpPublication(Printer::zOffset.effectiveSteps());")
        (fw / "BedMesh.cpp").write_text(mesh, encoding="utf-8")
        for source in tests.iterdir():
            if source.name not in ("z-motion.cpp", "z-motion.py"):
                (ts / source.name).symlink_to(source, target_is_directory=source.is_dir())
        case = (tests / "z-motion.cpp").read_text(encoding="utf-8")
        case = replace_once(case, '#include "z-motion-firmware.inc"',
            'void task0043CmpPublication(int32_t offset);\n#include "z-motion-firmware.inc"')
        case = replace_once(case, "int main() {",
            '#include "task0043-z-settle.inc"\n\nint main() {')
        case = replace_once(case, "    correctionWaits();\n    scanTravel();\n}",
            "    correctionWaits();\n    scanTravel();\n    task0043Settlement();\n}")
        (ts / "z-motion.cpp").write_text(case, encoding="utf-8")
        (ts / "z-motion.py").write_text(
            (tests / "z-motion.py").read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.run([sys.executable, str(ts / "z-motion.py")], check=True)


if __name__ == "__main__":
    main()
