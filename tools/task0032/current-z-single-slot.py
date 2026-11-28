#!/usr/bin/env python3
"""Disposable experiment: eliminate full-group scheduling for Z-primary moves.

Not the final adaptive governor. No new persistent state or changed physical
admission floor; the legacy rate clamp still applies. Isolate Z-primary
single-slot scheduling before changing mixed-axis group distribution.
"""
import argparse
from pathlib import Path


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    path = args.root / "Repetier" / "StepExecutor.cpp"
    text = path.read_text()
    text = replace_once(text,
        "        nominalFeedrate_ = move->fullSpeed;\n\n        HAL::forbidInterrupts();",
        """        nominalFeedrate_ = move->fullSpeed;

        // A Z-primary move is not a legacy burst: its next physical
        // rising edge has its own compare opportunity. Do not inherit
        // the previous XY group's base period at fresh activation.
        if (move->primaryAxis == Z_AXIS) {
            const speed_t start = move->stepProfile.vStart ? move->stepProfile.vStart : 1;
            stepIntervalTicks = HAL::CPUDivU2(start);
            if (stepIntervalTicks < minimumStepIntervalTicks)
                stepIntervalTicks = minimumStepIntervalTicks;
            stepsPerTimerCall = 1;
        }

        HAL::forbidInterrupts();""")
    text = replace_once(text,
        "    fast8_t max_loops = (guarded || energyDirect) ? 1 : stepsPerTimerCall;",
        """    const bool zPrimary = forQueue && move->primaryAxis == Z_AXIS;
    fast8_t max_loops = (guarded || energyDirect || zPrimary) ? 1 : stepsPerTimerCall;""")
    text = replace_once(text,
        "    if (!guarded && interval < packingInterval) {",
        """    // A group cannot be considered delivered merely because its
        // intended duration was scheduled. Z-primary paths are deliberately
        // single-slot here; mixed-axis selection remains under investigation.
    if (!guarded && !zPrimary && interval < packingInterval) {""")
    path.write_text(text)

    # Canonical extraction must know the new path parameter. Preserve
    # every old assertion and exercise the additional path over exactly
    # the same thresholds and all tested 32-bit periods.
    test = args.root / "tests" / "task0027-packing.py"
    replay = test.read_text()
    replay = replace_once(replay,
        "bool guarded = false) {",
        "bool guarded = false, bool zPrimary = false) {")
    old = "            assert(pack(single, threshold, pulses, true) == single && pulses == 1);"
    assert replay.count(old) == 2
    replay = replay.replace(old, old + """
            ++count;
            assert(pack(single, threshold, pulses, false, true) == single && pulses == 1);""")
    test.write_text(replay)
    print("Z-primary single-slot experiment prepared; no adaptive or concurrent budget claim")


if __name__ == "__main__":
    main()
