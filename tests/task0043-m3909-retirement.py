"""Task0043 M3909 retirement: exercise the installed dispatch and wire contract.

The maintained CU034 fixture owns the full shared route/deadline oracle and
its explicit retired-M3909 payload/admission cases. No production overlay.
"""
import os
from pathlib import Path
import subprocess
import sys


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    for name in ("GCodeCommands.cpp", "GCodeCommands.h", "GCodeMotion.cpp",
                 "QueueTask.h", "StepExecutor.cpp", "Printer.cpp", "Printer.h"):
        source = (fw / name).read_text()
        assert "setSenseOffsetParameters" not in source, name
        assert "EnableSenseOffset" not in source, name
        assert "enableSenseOffsetnow" not in source, name
    subprocess.run([sys.executable, str(tests / "cu034-dispatch-contract.py")],
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), check=True, timeout=180)


if __name__ == "__main__":
    main()
