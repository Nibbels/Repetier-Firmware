"""Task0043: source-backed E cursor arithmetic, not a physical rate proof."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    source = (fw / "StepExecutor.h").read_text(encoding="utf-8")
    first = "    struct StepErrors {"
    last = "    enum class DirectionOwner"
    assert source.count(first) == source.count(last) == 1
    body = source[source.index(first):source.index(last, source.index(first))]
    # The tested formula depends on the real E zero phase and completed
    # queue-slot decrement. Fail closed if these source premises change.
    assert body.count("value[3] = 0;") == 1
    executor = (fw / "StepExecutor.cpp").read_text(encoding="utf-8")
    assert executor.count("stepErrors[FOR_QUEUE].start(queuedPrimarySteps);") == 1
    assert executor.count("move->stepsRemaining--;") == 1
    planner = (fw / "Motion.cpp").read_text(encoding="utf-8")
    assert planner.count("if (!Printer::startLine.active()) {") == 1
    assert planner.index("if (!Printer::startLine.active()) {") < planner.index("Printer::layers.recordPlannedMove(move,")
    prime = (fw / "StartLine.cpp").read_text(encoding="utf-8")
    assert prime.count("Printer::layers.resetTracking(calibratedOneMM);") == 2
    with TemporaryDirectory(prefix="rfx-task0043-queue-cursor-") as temp:
        build = Path(temp)
        (build / "step-errors.inc").write_text(body, encoding="utf-8")
        exe = build / "cursor"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
            str(tests / "task0043-queue-cursor.cpp"), "-o", str(exe),
        ], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
