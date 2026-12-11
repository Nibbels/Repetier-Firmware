"""Task0043: actual old SenseOffset commit versus test-only sticky fence.

Use real controller, offset, PrintPause and job fragments. No real ADC or
motion is executed; every revocation is a directed fixture event.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    pressure = (firmware / "PressureFeatures.cpp").read_text(encoding="utf-8")
    original = section(pressure, "static void serviceSenseOffset(", "\nvoid handleStrainGaugeFeatures(")
    anchor = "    // A queued pause or settings change can arrive while calculating the increment.\n"
    assert original.count(anchor) == 1
    candidate = original.replace(anchor, "    const bool witnessed=fence.takeLocked();\n" + anchor)
    anchor = "    if (Printer::pause.allowsSenseOffsetLearning() &&"
    assert candidate.count(anchor) == 1
    candidate = candidate.replace(anchor, "    if (witnessed && Printer::pause.allowsSenseOffsetLearning() &&")
    # Compose the earlier actual commit with the same private layer policy.
    # The slot/context events are still supplied, not a sensor/motion proof.
    def replace(text, old, new):
        assert text.count(old) == 1, old
        return text.replace(old, new, 1)
    layer = replace(candidate, "        const bool wasEnabled = controller.disable();\n", "")
    layer = replace(layer, "        if (wasEnabled)\n            Com::printFLN(Com::tSenseOffsetDisabled);\n", "")
    layer = replace(layer, "const bool canLearn = limits.thresholdDigits && Printer::zMotion.compensationEnabled()",
                    "const bool canLearn = limits.thresholdDigits > 0 && limits.maxMicrometers > 0 && layerEligibleNow()")
    layer = replace(layer, "    if (Printer::zMotion.nominalSteps() > Printer::layers.fadeStartSteps()) {\n        controller.leaveLearningRange();\n        return;\n    }", "    if (offset.senseMicrometers() >= limits.maxMicrometers) {\n        controller.resetWindow();\n        return;\n    }")
    layer = replace(layer, "    if (witnessed && Printer::pause.allowsSenseOffsetLearning() && Printer::zMotion.compensationEnabled() && controller.limitsMatch(limits))\n        offset.applySenseIncrement(increment);", """    if (witnessed && layerEligibleLocked() && controller.inLearningRange() && controller.limitsMatch(limits))
        offset.applySenseIncrement(increment);
    else
        controller.resetWindow();""")
    motion = (firmware / "Motion.h").read_text(encoding="utf-8")
    flags = section(motion, "constexpr int FLAG_WARMUP", "enum DirectMovePhase")
    for row in flags.splitlines():
        if row.startswith("constexpr int FLAG_JOIN_"):
            assert int(row.split("=")[1].split(";")[0].strip()) in (1, 2, 4, 8, 16)
    axis = section(motion, "    inline bool isXPositiveMove()", "    static const MoveQueue& queuedMoves()")
    guards = (section(motion, "    inline bool isWarmUp()", "    inline uint8_t getWaitForXLinesFilled()")
              + section(motion, "    inline bool isBlocked()", "    inline bool isNominalMove()"))
    pause = (firmware / "PrintPause.cpp").read_text(encoding="utf-8")
    fragments = [section(pause, "bool PrintPause::acceptsPauseRequest()", "\nvoid PrintPause::queueRequest("),
                 section(pause, "void PrintPause::cancelLocked()", "\nvoid PrintPause::serviceMotion("),
                 section(pause, "PrintPause::SenseOffsetSample PrintPause::beginSenseOffsetSample()", "\nvoid PrintPause::waitUntilSettled(")]
    with TemporaryDirectory(prefix="rfx-task0043-commit-fence-") as temp:
        build = Path(temp)
        for name, value in (("commit-original.inc", original), ("commit-fenced.inc", candidate),
                            ("commit-pause-firmware.inc", "\n".join(fragments)),
                            ("commit-layer.inc", layer), ("commit-layer-flags.inc", flags),
                            ("commit-layer-axis.inc", axis), ("commit-layer-guards.inc", guards)):
            (build / name).write_text(value, encoding="utf-8")
        exe = build / "commit-fence"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware), "-DNUM_EXTRUDER=2",
                        str(tests / "task0043-commit-fence.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    main()
