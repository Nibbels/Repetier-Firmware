"""Task0043: separate selected limits from physical compensation context.

Private source extraction only. Use actual ZMotion/ECMP/ZOffset/PrintLayers,
Printer CMP transactions, Z-home preparation, pressure service and decoder.
Physical homing, EEPROM validation/transport and IRQ chronology are fixtures.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    selection = runpy.run_path(str(tests / "task0043-m3909-selection.py"))
    replace, section = shared["replace"], shared["section"]
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    header = selection["selection_header"](read("SenseOffsetControl.h"), shared)
    header = replace(header, "    bool disable() {", """    // Context loss is not a user setting edit. Only the foreground CMP
    // transaction calls this scratch method, with interrupts protected.
    void suspendMeasurementLocked() {
        revokePresetLocked();
        resetWindow();
    }

    bool disable() {""")
    disable = section(read("Printer.h"), "    static inline void disableCMPnow() {", "    static void disableCMPnow(bool wait);")
    disable = replace(disable, "    static inline void disableCMPnow() {", "void Printer::disableCMPnow() {")
    disable = replace(disable, "        extrusionCompensation.publishRatio(0);", "        extrusionCompensation.publishRatio(0);\n        senseOffsetControl.suspendMeasurementLocked();")
    enable = section(read("Printer.cpp"), "void Printer::enableCMPnow(", "\nvoid Printer::admitPrintMotion(")
    home = section(read("Homing.cpp"), "        // Homing ausschalten und zCMP (...) auch.", "\n        //1. Schnelles Fahren")
    home = replace(home, "        senseOffsetControl.setThresholdDigits(0);\n", "")
    service = section(read("PressureFeatures.cpp"), "static void serviceSenseOffset(", "\nvoid handleStrainGaugeFeatures(")
    service = replace(service, "        const bool wasEnabled = controller.disable();\n", "")
    service = replace(service, "        if (wasEnabled)\n            Com::printFLN(Com::tSenseOffsetDisabled);\n", "")
    service = replace(service, "const bool canLearn = limits.thresholdDigits && Printer::zMotion.compensationEnabled()", "const bool canLearn = limits.thresholdDigits > 0 && limits.maxMicrometers > 0\n        && Printer::printJob.isPrinting() && Printer::areAxisHomed() && !Printer::blockAll\n        && Printer::zMotion.compensationEnabled()")
    service = replace(service, "    const uint8_t step = controller.observe(", "    if (offset.senseMicrometers() >= limits.maxMicrometers) {\n        controller.resetWindow();\n        return;\n    }\n\n    const uint8_t step = controller.observe(")
    service = replace(service, "if (Printer::pause.allowsSenseOffsetLearning() && Printer::zMotion.compensationEnabled() && controller.limitsMatch(limits))", "if (controller.inLearningRange() && Printer::printJob.isPrinting() && Printer::areAxisHomed()\n        && !Printer::blockAll && !Printer::startLine.active()\n        && Printer::pause.allowsSenseOffsetLearning() && Printer::zMotion.compensationEnabled()\n        && controller.limitsMatch(limits))")
    decoder = section(read("EepromZoneLive.cpp").split("bool LiveSettings::applyBlock(", 1)[1], "    case SenseOffset: {", "    case Pressure: {")
    decoder = replace(decoder, "Printer::senseOffsetControl.setMaxMicrometers(limit);", "")
    # The boot and partial-block paths share this actual decoder. Full reload
    # selection retirement is still a separate boundary decision.
    fragments = {"SenseOffsetControl.h": header, "disable.inc": disable, "enable.inc": enable,
                 "home.inc": home, "service.inc": service, "decoder.inc": decoder}
    with TemporaryDirectory(prefix="rfx-task0043-cmp-selection-") as temp:
        build = Path(temp)
        for name, content in fragments.items():
            (build / name).write_text(content, encoding="utf-8")
        exe = build / "cmp-selection"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), str(tests / "task0043-cmp-selection.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
