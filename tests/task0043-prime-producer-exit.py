"""Task0043: actual M3912 producer/exit with a supplied optional proposal.

Queue admissions, numerical reference validity and IRQ service are fixtures;
this is not installed recognition or an executed physical extrusion replay.
The actual logical-E/quantization owner and zero-preview exit oracle execute.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review prime producer exit anchor {old!r}")
    return source.replace(old, new, 1)


def instrument(source):
    source = replace(source, '#include "Repetier.h"\n', '')
    source = replace(source, "        phase_ = Phase::Running;", "        phase_ = Phase::Running;\n        beginRecognition(command);")
    source = replace(source,
        "    if (!PrintLine::waitForXFreeLines(1) || Printer::startLine.skipRequested()) return;",
        "    if (!PrintLine::waitForXFreeLines(1) || Printer::startLine.skipRequested()) { rejectProducer(); return; }")
    source = replace(source,
        "    if (PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,false,axes & (PrimeX | PrimeY))\n"
        "        != QueueMoveResult::Rejected)",
        "    const auto result = PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,false,axes & (PrimeX | PrimeY));\n"
        "    observeAdmission(result);\n"
        "    if (result != QueueMoveResult::Rejected)")
    source = replace(source, "        phase_ = Phase::Idle;", "        finishRecognition(settled, skipRequested());\n        phase_ = Phase::Idle;")
    return source


def e_position_fragment(firmware):
    source = (firmware / "Printer.h").read_text()
    begin = source.index("    static INLINE void setEPositionMM(")
    return source[begin:source.index("    static INLINE void stopDirectAxis(", begin)]


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    source = instrument((fw / "StartLine.cpp").read_text(encoding="utf-8"))
    with TemporaryDirectory(prefix="rfx-task0043-producer-exit-") as temp:
        build = Path(temp)
        (build / "prime.inc").write_text(source, encoding="utf-8")
        (build / "e-position.inc").write_text(e_position_fragment(fw))
        for tools in (1, 2):
            exe = build / f"prime-{tools}"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), f"-DNUM_EXTRUDER={tools}", str(tests / "task0043-prime-producer-exit.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], cwd=build, check=True, timeout=30)
        # Same displayed target is insufficient: omit only the actual
        # logical-planner restore, leaving every other exit store intact.
        broken = replace(source,
            "            Printer::setEPositionMM(savedE.position, savedE.positionRemainder);",
            "            Printer::moveTarget.setMachineMM(E_AXIS,savedE.position,savedE.positionRemainder);")
        (build / "prime.inc").write_text(broken)
        exe = build / "missing-logical-E-restore"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), "-DNUM_EXTRUDER=1", str(tests / "task0043-prime-producer-exit.cpp"), "-o", str(exe)], check=True)
        result = subprocess.run([str(exe)], cwd=build, capture_output=True, text=True, timeout=30)
        assert result.returncode == -6 and "logical E owner diverged" in result.stderr, result.stderr
        print("Task0043 actual producer exit: missing logical-E restore negative control rejected PASS")


if __name__ == "__main__":
    main()
