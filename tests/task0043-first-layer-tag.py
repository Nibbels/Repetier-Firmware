"""Private first-layer admission comparison on actual queue/flag owners.
No physical deposition or IRQ timing claim. No production modification.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(s, first, last):
    i = s.index(first)
    return s[i:s.index(last, i)]


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    motion, planner, line = read("Motion.cpp"), read("MotionPlanner.cpp"), read("Motion.h")
    # The proposal attaches only to the successful published-slot path.
    # Preserve the existing geometric layer detection independently.
    publish = section(motion, "    if (!Printer::startLine.active()) {", "    MotionPlanner::updateLookahead(queue);")
    assert motion.index("if (noMotion) return QueueMoveResult::NoMotion;") < motion.index(publish)
    assert motion.index(publish) < motion.index("    queue.publish(true);", motion.index(publish))
    assert motion.count("p->joinFlags = 0;") == 1
    assert line.count("uint8_t joinFlags;") == 1
    flags = section(line, "constexpr int FLAG_WARMUP", "enum DirectMovePhase")
    # Current join bit 0x20 is unused. Fail closed on new flag definitions.
    assert "FLAG_JOIN_FIRST_LAYER" not in line
    for row in flags.splitlines():
        if row.startswith("constexpr int FLAG_JOIN_"):
            assert int(row.split("=")[1].split(";")[0].strip()) in (1, 2, 4, 8, 16, 64, 128)
    flow = section(planner, "    move.joinFlags &= ~(FLAG_JOIN_EXTRUDING", "    // Both calibrated")
    assert planner.count("move.joinFlags &= ~(FLAG_JOIN_EXTRUDING | FLAG_JOIN_RETRACTING);") == 1
    queue = section(read("MoveQueue.h"), "class MoveQueue {", "inline const MoveQueue&")
    warmup = section(motion, "uint8_t PrintLine::insertWaitMovesIfNeeded(", "bool PrintLine::waitForXFreeLines(")
    phase = section(read("StepExecutor.h"), "    struct StepErrors {", "    enum class DirectionOwner")
    assert read("StepExecutor.cpp").count("move->stepsRemaining--;") == 1
    parts = {"flags.inc": flags, "queue.inc": queue, "flow.inc": flow,
             "layer.inc": publish, "warmup.inc": warmup, "phase.inc": phase,
             "axis.inc": section(line, "    inline bool isXPositiveMove()", "    static const MoveQueue& queuedMoves()"),
             "lookahead.inc": section(line, "    inline void setStartSpeedFixed(", "    inline bool isWarmUp()"),
             "axis-set.inc": section(motion, "void PrintLine::setAxisSteps(", "void PrintLine::setSegmentGeometry(")}
    with TemporaryDirectory(prefix="rfx-task0043-first-layer-tag-") as temp:
        build = Path(temp)
        for name, value in parts.items():
            (build / name).write_text(value, encoding="utf-8")
        exe = build / "first-layer"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-first-layer-tag.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
