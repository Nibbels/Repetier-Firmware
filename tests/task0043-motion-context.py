#!/usr/bin/env python3
"""Task0043 research-only window yield on the real M3912 motion replay.

Reuse the canonical start-line-motion runner and its assertions. The private
overlay adds a lead-write oracle and observes every ideal Timer1 interval.
No production source, actual motion algorithm or shared replay is changed.
"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review Task0043 motion-context source anchor: {old!r}")
    return source.replace(old, new, 1)


def main():
    tests = Path(__file__).resolve().parent
    root = tests.parent
    case = (tests / "start-line-motion-case.inc").read_text(encoding="utf-8")
    case = replace_once(case,
        "void primeTimerTick() {\n    assert(++timer1Calls < 500000);",
        '#include "task0043-motion-context.inc"\n\n'
        'void primeTimerTick() {\n    assert(++timer1Calls < 500000);')
    case = replace_once(case,
        "    serviceEUntil(nextTimer1);\n    HAL::forbidInterrupts();",
        "    const auto contextBefore = capturePrimeContext();\n"
        "    serviceEUntil(nextTimer1);\n    HAL::forbidInterrupts();")
    case = replace_once(case,
        "    nextTimer1 = uint32_t(delay);\n    peakLead",
        "    observePrimeInterval(contextBefore);\n"
        "    nextTimer1 = uint32_t(delay);\n    peakLead")
    case = replace_once(case,
        "    Printer::startLine.run(prime);\n    assert(!Printer::startLine.active()",
        "    contextCounterexamples();\n"
        "    startPrimeObservation();\n"
        "    Printer::startLine.run(prime);\n"
        "    reportPrimeContext(skip, pauseMode);\n"
        "    assert(!Printer::startLine.active()")
    header = (root / "Repetier" / "ExtrusionOutput.h").read_text(encoding="utf-8")
    header = replace_once(header, "#include <stdint.h>",
                          "#include <stdint.h>\nextern uint32_t task0043LeadChanges;"
                          "\nextern int64_t task0043AddedSteps, task0043DiscardedSteps;")
    header = replace_once(header, "    INLINE void addSteps(int16_t steps) {\n",
                          "    INLINE void addSteps(int16_t steps) {\n"
                          "        task0043AddedSteps += steps;\n")
    header = replace_once(header, "        pendingSteps_ = 0;\n",
                          "        task0043DiscardedSteps += pendingSteps_;\n"
                          "        pendingSteps_ = 0;\n")
    header = replace_once(header, "        leadSteps_ = 0;\n",
                          "        if (leadSteps_) ++task0043LeadChanges;\n"
                          "        leadSteps_ = 0;\n")
    header = replace_once(header, "            leadSteps_ = steps;\n",
                          "            ++task0043LeadChanges;\n"
                          "            leadSteps_ = steps;\n")
    with TemporaryDirectory(prefix="rfx-task0043-motion-context-") as directory:
        temp = Path(directory)
        fw = temp / "Repetier"
        fw.mkdir()
        for source in (root / "Repetier").iterdir():
            if source.name != "ExtrusionOutput.h":
                (fw / source.name).symlink_to(source, target_is_directory=source.is_dir())
        (fw / "ExtrusionOutput.h").write_text(header, encoding="utf-8")
        (temp / "research").symlink_to(root / "research", target_is_directory=True)
        overlay = temp / "tests"
        overlay.mkdir()
        for source in tests.iterdir():
            if source.name not in ("start-line-motion.py", "start-line-motion-case.inc"):
                (overlay / source.name).symlink_to(source, target_is_directory=source.is_dir())
        (overlay / "start-line-motion-case.inc").write_text(case, encoding="utf-8")
        # Must be a real copy: the reused runner resolves __file__ to find
        # its firmware and test tree, and makes its own temporary overlay.
        runner = overlay / "start-line-motion.py"
        runner.write_text((tests / runner.name).read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.run([sys.executable, str(runner)], check=True)


if __name__ == "__main__":
    main()
