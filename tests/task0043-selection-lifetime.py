"""Task0043: real idle/job transitions and a detached selection overlay.

Explicit job-boundary notification is a fixture premise, not new firmware.
No physical motion, EEPROM transport or linked interrupt timing is modeled.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(s, first, last):
    start = s.index(first)
    return s[start:s.index(last, start)]


def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"review Task0043 lifetime anchor {old!r}")
    return s.replace(old, new, 1)


def standby_fragment(source):
    # CU034 added a terminal guard before the same idle transition and
    # moved inactivity processing into a new owner. Keep both in scope.
    return section(source, "    if (Printer::blockAll || Printer::printJob.emergencyLocked()) return;\n\n    if (!Printer::pause.isPaused() && !Printer::startLine.active()) {",
                   "\n\n    const auto active = [] {")


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    controller = read("SenseOffsetControl.h")
    printer = read("Printer.cpp")
    admission = section(printer, "void Printer::admitPrintMotion()", "\nbool Printer::needsCMPwait(")
    activation = section(printer, "void Printer::enableSenseOffsetnow(", "\nvoid Printer::enableCMPnow(")
    idle = read("IdleStatus.cpp").replace('#include "HAL.h"\n', "")
    finish = section(read("StepExecutor.cpp"), "    if (queue.count() == 0 && !isAnyScanRunning()) {", "\n}\n\nvoid StepExecutor::initializeQueuedPath(")
    standby = standby_fragment(read("RF.cpp"))
    # Detached experiment: one overlay bit per existing active field. The
    # explicit preset owner is independent of observed Idle/Printing status.
    candidate = replace(controller, "return {thresholdDigits_, maxMicrometers_};", "return selectedLocked();")
    candidate = replace(candidate, "return thresholdDigits_ == limits.thresholdDigits && maxMicrometers_ == limits.maxMicrometers;", "const auto selected = selectedLocked();\n        return selected.thresholdDigits == limits.thresholdDigits && selected.maxMicrometers == limits.maxMicrometers;")
    candidate = replace(candidate, "        thresholdDigits_ = digits;", "        thresholdDigits_ = digits;\n        selectionMask_ |= 1;")
    candidate = replace(candidate, "        maxMicrometers_ = micrometers;", "        maxMicrometers_ = micrometers;\n        selectionMask_ |= 2;")
    candidate = replace(candidate, "    bool disable() {", """    void clearSelectionAtBoundary() {
        InterruptProtectedBlock lock;
        selectionMask_ = 0;
    }

    bool disable() {""")
    candidate = replace(candidate, "    static constexpr uint32_t sampleIntervalMs = 50;", """    Limits selectedLocked() const {
        return {selectionMask_ & 1 ? thresholdDigits_ : storedDigits_,
                selectionMask_ & 2 ? maxMicrometers_ : storedMicrometers_};
    }
    uint8_t selectionMask_ = 0;
    static constexpr uint32_t sampleIntervalMs = 50;""")
    detached_admission = replace(admission, "        if (zMotion.compensationEnabled() && senseOffsetControl.autoStart())\n            enableSenseOffsetnow();", "        // An idle-status gap is not a new job boundary.")
    with TemporaryDirectory(prefix="rfx-task0043-lifetime-") as temp:
        for variant, h, admit in [(0, controller, admission), (1, candidate, detached_admission)]:
            build = Path(temp) / str(variant)
            build.mkdir()
            for name, content in (("SenseOffsetControl.h", h), ("admission.inc", admit), ("activate.inc", activation), ("idle.inc", idle), ("finish.inc", finish), ("standby.inc", standby)):
                (build / name).write_text(content, encoding="utf-8")
            exe = build / "lifetime"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), *(["-DOVERLAY_CANDIDATE"] if variant else []), str(tests / "task0043-selection-lifetime.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
