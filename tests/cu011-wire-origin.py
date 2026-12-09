#!/usr/bin/env python3
"""CU-011: reserved primary bit and stale decoded-origin replay.

Reuse the canonical serial receiver extraction and its actual RX ISR,
ACK publication, FIFO, ResendPolicy and outer dispatcher. Extend only
a temporary copy of the shared test fixture; no production edits or
shared fixture modifications during independent preparation.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new, 1)


def main():
    driver = (TESTS / "serial-protocol.py").read_text(encoding="utf-8")
    fixture = (TESTS / "serial-protocol.cpp").read_text(encoding="utf-8")
    extra = (TESTS / "cu011-wire-origin.inc").read_text(encoding="utf-8")
    baseline = "bool internalCommand;" in (ROOT / "Repetier/GCode.h").read_text(encoding="utf-8")
    # Keep extraction, compiler flags and real receiver unchanged.
    # Run only our scenarios in this separately compiled test executable.
    anchor = '        subprocess.run([str(replay), "z-offset-host-barrier"], check=True, timeout=10)'
    assert driver.count(anchor) == 1
    driver = driver[:driver.index(anchor)] + '''
        for mode in ("ascii", "v1", "v2", "marked-v1", "marked-v2",
                     "resend-v1", "resend-v2", "full-stop-v1", "full-stop-v2",
                     "full-marked-stop-v1", "full-marked-stop-v2",
                     "free-marked-stop-v1", "free-marked-stop-v2"):
            subprocess.run([str(replay), "cu011-" + mode], check=True, timeout=10)

if __name__ == "__main__":
    main()
'''
    fixture = once(fixture, "int main(int argc, char** argv) {",
                   extra + "\nint main(int argc, char** argv) {")
    fixture = once(fixture, '    UsbSerial::begin();',
                   '    UsbSerial::begin();\n'
                   '    if (scenario.compare(0,6,"cu011-")==0) {\n'
                   '        cu011Wire(scenario.substr(6));\n'
                   '        return 0;\n'
                   '    }')
    fixture = "#define CU011_BASELINE_ORIGIN " + str(int(baseline)) + "\n" + fixture

    with TemporaryDirectory(prefix="cu011-wire-") as directory:
        root = Path(directory)
        tests = root / "tests"
        tests.mkdir()
        (root / "Repetier").symlink_to(ROOT / "Repetier", target_is_directory=True)
        for path in TESTS.glob("*.inc"):
            (tests / path.name).symlink_to(path)
        (tests / "serial-protocol.cpp").write_text(fixture, encoding="utf-8")
        (tests / "serial-protocol.py").write_text(driver, encoding="utf-8")
        subprocess.run([sys.executable, str(tests / "serial-protocol.py")],
                       check=True, timeout=120)


if __name__ == "__main__":
    main()
