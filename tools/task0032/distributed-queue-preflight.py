#!/usr/bin/env python3
"""Disposable queue-slot distribution counterfactual, never a release image.

Retain the logical legacy pack size and one ramp/Advance publication per
completed logical group. Split non-Z-nominal groups into physical batches
of a fixture-selected size (default one). Never select a production limit
from this counterfactual alone.
"""
import argparse
from pathlib import Path

def change(path, edits):
    text = path.read_text()
    for before, after in edits:
        assert text.count(before) == 1, (path, before, text.count(before))
        text = text.replace(before, after)
    path.write_text(text)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    a = p.parse_args()
    root = a.source
    change(root/"Repetier/StepExecutor.h", [
        ("    static uint8_t stepsPerTimerCall;",
         "    static uint8_t stepsPerTimerCall;\n"
         "    // Experimental Timer1-owned continuation of a logical group.\n"
         "    static uint8_t distributedRemaining;\n"
         "    static uint16_t distributedPeriod;\n"
         "    static volatile uint8_t distributedBatchLimit;"),
    ])
    change(root/"Repetier/StepExecutor.cpp", [
        ("uint8_t StepExecutor::stepsPerTimerCall = 1;",
         "uint8_t StepExecutor::stepsPerTimerCall = 1;\n"
         "uint8_t StepExecutor::distributedRemaining = 0;\n"
         "uint16_t StepExecutor::distributedPeriod = 0;\n"
         "volatile uint8_t StepExecutor::distributedBatchLimit = 1;"),
        ("        stepsPerTimerCall = 1;\n\n        HAL::forbidInterrupts();",
         "        stepsPerTimerCall = 1;\n"
         "        distributedRemaining = 0;\n\n        HAL::forbidInterrupts();"),
        ("    fast8_t max_loops = (guarded || energyDirect || zPrimary) ? 1 : stepsPerTimerCall;",
         "    const bool distributed = forQueue && distributedRemaining;\n"
         "    const uint8_t physicalLimit = forQueue ? distributedBatchLimit : 1;\n"
         "    const uint8_t batch = distributedRemaining < physicalLimit ? distributedRemaining : physicalLimit;\n"
         "    fast8_t max_loops = (guarded || energyDirect || zPrimary) ? 1 : (distributed ? batch : stepsPerTimerCall);"),
        ("    const uint32_t previousPeriod = forQueue ? stepIntervalTicks : guardedIntervalTicks;",
         "    // Only the completed logical group owns the time-clock update.\n"
         "    // Ordinary direct moves and CMP events leave the suspended\n"
         "    // queue continuation alone. A new queue activation resets it.\n"
         "    if (distributed) {\n"
         "        distributedRemaining -= completed;\n"
         "        if (distributedRemaining && move->stepsRemaining > 0) {\n"
         "            const uint8_t nextBatch = distributedRemaining < physicalLimit ? distributedRemaining : physicalLimit;\n"
         "            return uint32_t(distributedPeriod) * nextBatch;\n"
         "        }\n"
         "        completed = stepsPerTimerCall - distributedRemaining;\n"
         "        distributedRemaining = 0;\n"
         "    }\n"
         "    const uint32_t previousPeriod = forQueue ? stepIntervalTicks : guardedIntervalTicks;"),
        ("    // Packing keeps the legacy threshold",
         "    const uint32_t distributedCandidatePeriod = interval;\n"
         "    // Packing keeps the legacy threshold"),
        ("    if (move->isNoMove() || (move->stepsRemaining <= 0 &&",
         "    // Split only after the unchanged logical packing arithmetic.\n"
         "    // Retain its complete existing source-extraction replay.\n"
         "    if (forQueue && stepsPerTimerCall > physicalLimit && !move->isZMove()) {\n"
         "        distributedRemaining = stepsPerTimerCall;\n"
         "        distributedPeriod = uint16_t(distributedCandidatePeriod);\n"
         "        interval = distributedCandidatePeriod * physicalLimit;\n"
         "    }\n"
         "    if (move->isNoMove() || (move->stepsRemaining <= 0 &&"),
    ])
    # The source-extraction host fixtures must define the extra owner
    # state too. Keep all existing tests/assertions, not altered criteria.
    change(root/"tests/task0034-guarded-drive.cpp", [
        ("StepExecutor::StepClock StepExecutor::stepClocks[2];",
         "StepExecutor::StepClock StepExecutor::stepClocks[2];\n"
         "uint8_t StepExecutor::distributedRemaining = 0;\n"
         "uint16_t StepExecutor::distributedPeriod = 0;\n"
         "volatile uint8_t StepExecutor::distributedBatchLimit = 1;"),
    ])

if __name__ == "__main__":
    main()
