#!/usr/bin/env python3
"""Replay real queued planner and timer bodies without GPIO, ISR timing or machine state."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

tests = Path(__file__).resolve().parent
fw = tests.parent / "Repetier"
executor = (fw / "StepExecutor.cpp").read_text()


def section(start, end):
    i = executor.index(start)
    return executor[i:executor.index(end, i + len(start))]


with TemporaryDirectory(prefix="rfx-grid-") as tmp:
    build = Path(tmp)
    queue = (fw / "MoveQueue.h").read_text()
    (build / "queue.inc").write_text(queue[queue.index("class MoveQueue {"):])
    plan = (fw / "MotionPlanner.cpp").read_text()
    moves = (fw / "MoveQueue.cpp").read_text()
    defaults = (fw / "RFx000Defaults.h").read_text().splitlines()
    pacing = [line for line in defaults if line.startswith(("#define MOVE_CACHE_LOW ", "#define LOW_TICKS_PER_MOVE "))]
    assert len(pacing) == 2
    # Model one admitted logical slot. Reuse production completion,
    # including when to suspend instead of arming a new step from rest.
    (build / "motion.inc").write_text("\n".join((
        moves[moves.index("bool MoveQueue::storeRepeat("):],
        *pacing,
        plan[plan.index("namespace {\nstruct ShortRun"):plan.index("bool MotionPlanner::prepareMove(")],
        plan[plan.index("void MotionPlanner::unfittedRampSteps("):],
        section("StepExecutor::StepClock StepExecutor::stepClocks", "float StepExecutor::nominalFeedrate()"),
        section("static bool queuedBrakeRequested()", "template<uint8_t forQueue>"),
        "template<> long StepExecutor::performMove<FOR_QUEUE>(PrintLine* move) {",
        # Keep the actual per-slot Bresenham phase for nominal E pulses.
        # No Timer0 service, Advance or physical pulse timing is modelled.
        "    if (move->isEMove() && stepErrors[FOR_QUEUE].advanceQueued(",
        "            E_AXIS,move->delta[E_AXIS],queuedPrimarySteps)) ++basePulses;",
        "    --move->stepsRemaining; constexpr uint16_t directAnchor = 0;",
        section("    if (energyQueued) {\n        auto& clock=stepClocks[FOR_QUEUE];",
                "    // The remaining path is a fixed-rate scan").replace("if (energyQueued) {", "{", 1),
        "}",
    )))
    exe = build / "grid"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra",
                    "-Werror", "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
                    "-I", str(fw), "-I", str(build), str(tests / "task0044-grid.cpp"),
                    "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True, timeout=30)
