"""Task0043: join actual M3912 producer and exit to a detached setter.

Queue admissions, numerical reference validity and IRQ service are fixtures;
this is not an executed-motion or physical extrusion replay.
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


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    source = instrument((fw / "StartLine.cpp").read_text(encoding="utf-8"))
    with TemporaryDirectory(prefix="rfx-task0043-producer-exit-") as temp:
        build = Path(temp)
        (build / "prime.inc").write_text(source, encoding="utf-8")
        for tools in (1, 2):
            exe = build / f"prime-{tools}"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), f"-DNUM_EXTRUDER={tools}", str(tests / "task0043-prime-producer-exit.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
