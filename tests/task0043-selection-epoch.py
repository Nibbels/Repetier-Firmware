"""Installed selection and observation authority, including writer/context ABA.

Optional prime recognition is not installed. Its historical one-success-per-
selection prototype remains at d7716e3; this runner exercises the actual owner
without generating a second controller or the retired AutoStart/P0 policy.
"""
import os
from pathlib import Path
import signal
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    original = (firmware / "SenseOffsetControl.h").read_text()
    old = "if (observation_ != Observation::Idle) return false;"
    assert original.count(old) == 1
    variants = (("actual", original, None),
        ("stale-owner-reopened", original.replace(old,
            "if (observation_ == Observation::Collecting || observation_ == Observation::Prepared) return false;"),
         "old revoked owner must retire before a fresh observation"))
    with TemporaryDirectory(prefix="rfx-task0043-selection-epoch-") as temp:
        build = Path(temp)
        for name, header, expected in variants:
            (build / "SenseOffsetControl.h").write_text(header)
            executable = build / name
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                str(tests / "task0043-selection-epoch.cpp"), "-o", str(executable)], check=True)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
            if expected:
                assert result.returncode == -signal.SIGABRT, result.stderr
                assert expected in result.stderr, result.stderr
            else:
                assert result.returncode == 0, result.stderr
                print(result.stdout, end="")
        print("Task0043 selection epoch: revoked-owner reopening regression rejected PASS")


if __name__ == "__main__":
    main()
