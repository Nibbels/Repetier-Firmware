"""Actual StartLine runPrepared exit and observation owner, supplied proposal.

The producer, measurement readiness, context notifications and IRQ lock are
fixture premises, not installed recognition policy. The existing full
prime-outcome replay remains separate. Logical E uses the actual owner.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review prime preset exit anchor {old!r}")
    return source.replace(old, new, 1)


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    source = (fw / "StartLine.cpp").read_text(encoding="utf-8")
    first = source.index("// Only the admitted print phase")
    source = source[first:]
    source = replace(source, "        phase_ = Phase::Running;", "        phase_ = Phase::Running;\n        beginPreset(command);")
    anchor = "    const bool settled = Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume);"
    source = replace(source, anchor, anchor + "\n    preparePreset(command);\n    lateEvent();")
    source = replace(source, "        phase_ = Phase::Idle;", "        commitPreset(settled, skipRequested());\n        phase_ = Phase::Idle;")
    with TemporaryDirectory(prefix="rfx-task0043-preset-exit-") as temp:
        build = Path(temp)
        (build / "exit.inc").write_text(source, encoding="utf-8")
        printer = (fw / "Printer.h").read_text()
        begin = printer.index("    static INLINE void setEPositionMM(")
        (build / "e-position.inc").write_text(printer[begin:printer.index("    static INLINE void stopDirectAxis(", begin)])
        exe = build / "exit"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), str(tests / "task0043-prime-preset-exit.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
