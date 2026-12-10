"""Task0043: separate selected limits from physical compensation context.

Private source extraction only. Use actual ZMotion/ECMP/ZOffset/PrintLayers,
Printer CMP transactions, Z-home preparation, pressure service and decoder.
Physical homing, EEPROM validation/transport and IRQ chronology are fixtures.
The selected comparison reuses the single-P/one-shot policy; its nominal/fade
eligibility is not a composition with the separate first-actual-layer owner.
"""
import os
from pathlib import Path
import runpy
import signal
import subprocess
from tempfile import TemporaryDirectory


def fragments(fw, header, shared, selected=False):
    replace, section = shared["replace"], shared["section"]
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    header = replace(header, "    bool inLearningRange() const { return inLearningRange_; }", """    // Context loss is not a user setting edit. Only the foreground CMP
    // transaction calls this scratch method, with interrupts protected.
    void suspendMeasurementLocked() {
        revokePresetLocked();
        resetWindow();
    }

    bool inLearningRange() const { return inLearningRange_; }""")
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
    if selected:
        decoder = replace(decoder, "        Printer::senseOffsetControl.setMaxMicrometers(limit);Printer::senseOffsetControl.setAutoStart(d.u8(Field::F_RF_MOD_SENSEOFFSET_AUTOSTART));\n", "")
    else:
        decoder = replace(decoder, "Printer::senseOffsetControl.setMaxMicrometers(limit);", "")
    # The boot and partial-block paths share this actual decoder. Full reload
    # selection retirement is still a separate boundary decision.
    return {"SenseOffsetControl.h": header, "disable.inc": disable, "enable.inc": enable,
            "home.inc": home, "service.inc": service, "decoder.inc": decoder}


def compile_fixture(build, tests, fw, pieces, name, selected=False):
    for path, content in pieces.items():
        (build / path).write_text(content, encoding="utf-8")
    exe = build / name
    mode = ["-DTASK0043_SELECTED_CMP"] if selected else []
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", *mode, "-I", str(build), "-I", str(fw), str(tests / "task0043-cmp-selection.cpp"), "-o", str(exe)], check=True)
    return exe


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    selection = runpy.run_path(str(tests / "task0043-m3909-selection.py"))
    standard = runpy.run_path(str(tests / "task0043-standard-selection.py"))
    epoch = runpy.run_path(str(tests / "task0043-selection-epoch.py"))
    replace, section = shared["replace"], shared["section"]
    original = (fw / "SenseOffsetControl.h").read_text(encoding="utf-8")
    historical = fragments(fw, selection["selection_header"](original, shared), shared)
    selected = fragments(fw, epoch["once_per_epoch"](
        standard["single_threshold_header"](original, shared), replace), shared, True)
    with TemporaryDirectory(prefix="rfx-task0043-cmp-selection-") as temp:
        build = Path(temp)
        exe = compile_fixture(build, tests, fw, historical, "historical")
        subprocess.run([str(exe)], check=True, timeout=30, cwd=build)
        exe = compile_fixture(build, tests, fw, selected, "selected", True)
        subprocess.run([str(exe)], check=True, timeout=30, cwd=build)

        # Restore the latent context-only Applied -> Revoked transition.
        # Manual writes still use the unchanged selected policy, so only
        # the physical event can make cleanup incorrectly rearm recognition.
        rearm = dict(selected)
        rearm["SenseOffsetControl.h"] = replace(rearm["SenseOffsetControl.h"],
            "    void suspendMeasurementLocked() {\n        revokePresetLocked();",
            "    void suspendMeasurementLocked() {\n        if (preset_ != PresetPhase::Idle) preset_ = PresetPhase::Revoked;")
        home_clear = dict(selected)
        home_clear["home.inc"] = section((fw / "Homing.cpp").read_text(encoding="utf-8"),
            "        // Homing ausschalten und zCMP (...) auch.", "\n        //1. Schnelles Fahren")
        controls = (("rearm", rearm, "consumed CMP cleanup rearmed recognition"),
                    ("home-clear", home_clear, "selected P survives physical context loss"))
        for name, pieces, assertion in controls:
            exe = compile_fixture(build, tests, fw, pieces, name, True)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30, cwd=build)
            assert result.returncode == -signal.SIGABRT, (name, result.returncode, result.stderr)
            assert assertion in result.stderr, (name, result.stderr)
        print("Task0043 selected CMP negative controls: 2 compiled regressions rejected PASS")


if __name__ == "__main__":
    main()
