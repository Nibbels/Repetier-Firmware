"""Task0043 detached settings/eligibility experiment, not a shipping API.

Actual command, queue dispatch, controller, job phase, ZOffset and pressure
service source. Queue storage, periodic delivery, IRQ and EEPROM are fixtures.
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
        raise ValueError(f"review Task0043 selection anchor {old!r}")
    return s.replace(old, new, 1)


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    controller = read("SenseOffsetControl.h")
    offset = read("ZOffset.h")
    service = section(read("PressureFeatures.cpp"), "static void serviceSenseOffset(", "\nvoid handleStrainGaugeFeatures(")
    activation = section(read("Printer.cpp"), "void Printer::enableSenseOffsetnow(", "\nvoid Printer::enableCMPnow(")
    command = section(read("GCodeMotion.cpp"), "void setSenseOffsetParameters(", "\nvoid setDigitFlowParameters(")
    queue = section(read("RF.cpp"), "void queueTask(QueueTask task)", "\nvoid cleanupEPositions(")
    dispatch = section(read("StepExecutor.cpp"), "        case QueueTask::EnableSenseOffset:", "\n        default:")
    persist = section(read("EepromZoneRuntime.cpp"), "void EEPROM::storeSenseOffsetSettings(", "\nbool EEPROM::storePressureLimits(")
    proposed_controller = replace(controller, "    bool disable() {", """    // Detached candidate, foreground-only active pair publication.
    void publishActiveLimits(const Limits& pair) {
        InterruptProtectedBlock lock;
        thresholdDigits_ = pair.thresholdDigits;
        maxMicrometers_ = pair.maxMicrometers;
    }

    bool disable() {""")
    proposed_offset = replace(offset, "        const int32_t next = int32_t(senseMicrometers_) + increment;", """        // An edited cap limits future additions, not existing clearance.
        if (limit <= senseMicrometers_)
            return SenseIncrement(senseMicrometers_, effectiveSteps_);
        const int32_t next = int32_t(senseMicrometers_) + increment;""")
    proposed_service = replace(service, "        const bool wasEnabled = controller.disable();\n", "")
    proposed_service = replace(proposed_service, "        if (wasEnabled)\n            Com::printFLN(Com::tSenseOffsetDisabled);\n", "")
    proposed_service = replace(proposed_service, "const bool canLearn = limits.thresholdDigits &&", "const bool canLearn = Printer::printJob.isPrinting() && limits.thresholdDigits &&")
    proposed_service = replace(proposed_service, "if (Printer::pause.allowsSenseOffsetLearning() && Printer::zMotion.compensationEnabled() && controller.limitsMatch(limits))", "if (Printer::printJob.isPrinting() && !Printer::startLine.active() && Printer::pause.allowsSenseOffsetLearning() && Printer::zMotion.compensationEnabled() && controller.limitsMatch(limits))")
    with TemporaryDirectory(prefix="rfx-task0043-selection-") as temp:
        for variant, sources in enumerate([(controller,offset,service), (proposed_controller,proposed_offset,proposed_service)]):
            build = Path(temp) / str(variant)
            build.mkdir()
            files = list(zip(("SenseOffsetControl.h", "ZOffset.h", "service.inc"), sources))
            files += [("activation.inc",activation),("command.inc",command),("queue.inc",queue),("dispatch.inc",dispatch),("persist.inc",persist)]
            for name, content in files:
                (build / name).write_text(content, encoding="utf-8")
            exe = build / "selection"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                            *(["-DSELECTION_CANDIDATE"] if variant else []), str(tests / "task0043-sense-selection.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
