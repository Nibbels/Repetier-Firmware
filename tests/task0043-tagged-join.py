"""Task0043: actual segment transfer and final E suffix, scoped host proof."""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def section(s, first, last):
    start = s.index(first)
    return s[start:s.index(last, start)]


def replace(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new, 1)


def fragments(fw, hook):
    src = hook((fw / "StepExecutor.cpp").read_text())
    # The actual transfer, before retirement clears direction and before
    # initialization of the next slot. Only immutable tags and attained
    # entry rate are passed; no mutable foreground layer height read.
    join = section(src, "uint32_t StepExecutor::finishQueuedSegment(", "\ntemplate<uint8_t forQueue>")
    join = replace(join, "            finishMove(move,true);",
                   "            task0043TagJoin(move,*next,entry);\n            finishMove(move,true);")
    tail = section(src, "        if (finished) {\n            queuedRate=completedRate;", "        updateAdvanceSteps(*move,completedRate);")
    tail = replace(tail, "            if (pendingNominalExtrusion()) return 1000;",
                   "            if (pendingNominalExtrusion()) { task0043TagGap(); return 1000; }")
    exhausted = section(src, "    if (move->stepsRemaining<=0 || move->isNoMove()) {", "    auto& clock=stepClocks[FOR_QUEUE];")
    line = (fw / "Motion.h").read_text()
    return {
        "flags.inc": section(line, "constexpr int FLAG_WARMUP", "enum DirectMovePhase"),
        "axis.inc": section(line, "    inline bool isXPositiveMove()", "    static const MoveQueue& queuedMoves()"),
        "queue.inc": section((fw / "MoveQueue.h").read_text(), "class MoveQueue {", "inline const MoveQueue&"),
        "ready.inc": section(src, "static bool queuedBrakeRequested()", "uint32_t StepExecutor::reserveQueuedExit("),
        "finish.inc": section(src, "inline void StepExecutor::finishMove(", "void StepExecutor::initializeQueuedPath("),
        "init.inc": section(src, "void StepExecutor::initializeQueuedPath(", "uint32_t StepExecutor::finishQueuedSegment("),
        "phase.inc": section((fw / "StepExecutor.h").read_text(), "    struct StepErrors {", "    enum class DirectionOwner"),
        "exhausted.inc": "static uint32_t exhaustedVisit(PrintLine* move) {\n" + exhausted + "    assert(false);return 0;\n}\n",
        "join.inc": join,
        "tail.inc": "static uint32_t completedTail(PrintLine* move,uint16_t completedRate,uint16_t directAnchor) {\n"
                    "    const bool finished=move->isNoMove() || move->stepsRemaining<=0;\n" + tail + "    assert(false);return 0;\n}\n",
    }


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    hook = runpy.run_path(str(tests.parent / "research/task0043/motion-boundary-hooks.py"))
    with TemporaryDirectory(prefix="rfx-task0043-tagged-join-") as temp:
        build = Path(temp)
        for name, value in fragments(fw, hook["mark_boundary_events"]).items():
            (build / name).write_text(value)
        exe = build / "tagged-join"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-tagged-join.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
