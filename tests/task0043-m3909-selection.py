"""Task0043 detached M3909/preset lifetime comparison; not shipping code.

Reuse the actual settings-writer scratch fence and actual source owner
boundaries. Homing motion, physical storage, queue and IRQ are fixtures.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def selection_header(header, shared):
    replace = shared["replace"]
    header = shared["candidate"](header)
    header = replace(header, "return {thresholdDigits_, maxMicrometers_};", "return selectedLocked();")
    header = replace(header, "return thresholdDigits_ == limits.thresholdDigits && maxMicrometers_ == limits.maxMicrometers;",
                     "const auto selected = selectedLocked();\n        return selected.thresholdDigits == limits.thresholdDigits && selected.maxMicrometers == limits.maxMicrometers;")
    header = replace(header, "        thresholdDigits_ = digits;", "        thresholdDigits_ = digits;\n        selectionMask_ |= 1;")
    header = replace(header, "        maxMicrometers_ = micrometers;", "        maxMicrometers_ = micrometers;\n        selectionMask_ |= 2;")
    header = replace(header, "        if (apply) thresholdDigits_ = digits;", "        if (apply) { thresholdDigits_ = digits; selectionMask_ |= 1; }")
    header = replace(header, "    bool disable() {", """    // Experiment: a setting override survives observed Idle/Printing gaps.
    void selectFieldsLocked(const Limits& pair, uint8_t fields) {
        revokePresetLocked();
        if (fields & 1) thresholdDigits_ = pair.thresholdDigits;
        if (fields & 2) maxMicrometers_ = pair.maxMicrometers;
        selectionMask_ |= fields;
    }
    void resetSelection() {
        InterruptProtectedBlock lock;
        revokePresetLocked();
        selectionMask_ = 0;
    }

    bool disable() {""")
    header = replace(header, "    PresetPhase preset_ = PresetPhase::Idle;", """    Limits selectedLocked() const {
        return {selectionMask_ & 1 ? thresholdDigits_ : int16_t(autoStart_ ? storedDigits_ : 0),
                selectionMask_ & 2 ? maxMicrometers_ : storedMicrometers_};
    }
    uint8_t selectionMask_ = 0;
    PresetPhase preset_ = PresetPhase::Idle;""")
    return header


def fragments(tests, fw):
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    replace, section = shared["replace"], shared["section"]
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    header = selection_header(read("SenseOffsetControl.h"), shared)
    # The existing generic disable/legacy activation are deliberately not
    # selected by this experiment. Reclassify physical CMP/homing writers
    # separately before shipping; do not install this scratch header alone.
    old = section(read("GCodeMotion.cpp"), "void setSenseOffsetParameters(", "\nvoid setDigitFlowParameters(")
    report = section(old, "    // Statusausgabe per M3909", "\n    if (!error)")
    command = """void setSenseOffsetParameters(GCode* pCommand) {
    auto& controller = Printer::senseOffsetControl;
    const uint8_t fields = (pCommand->hasP() ? 1 : 0) | (pCommand->hasS() ? 2 : 0);
    // Validate the entire transaction before any setter or narrowing.
    if ((fields & 1) && (pCommand->P < 0 || pCommand->P >= EMERGENCY_PAUSE_DIGITS_MAX)) {
        Com::printFLN(PSTR("M3909: invalid P threshold"));
        return;
    }
    if ((fields & 2) && (pCommand->S < 1 || pCommand->S > 300)) {
        Com::printFLN(PSTR("M3909: S outside 1..300 um; calibrate first"));
        return;
    }
    {
        InterruptProtectedBlock lock;
        if (Printer::blockAll || Printer::printJob.externalChangesBlocked() ||
            (fields && (Printer::startLine.active() || isAnyScanRunning()))) return;
        if (fields) {
            // Do not access omitted/uninitialised G-code fields.
            const SenseOffsetControl::Limits pair{int16_t(fields & 1 ? pCommand->P : 0),
                                                  int16_t(fields & 2 ? pCommand->S : 0)};
            controller.selectFieldsLocked(pair, fields);
        }
    }
""" + report + "\n}\n"
    printer = read("Printer.cpp")
    admission = section(printer, "void Printer::admitPrintMotion()", "\nbool Printer::needsCMPwait(")
    admission = replace(admission, "        if (zMotion.compensationEnabled() && senseOffsetControl.autoStart())\n            enableSenseOffsetnow();", "        // A Ready gap is not a new job boundary.")
    home = read("Homing.cpp")[read("Homing.cpp").index("void Printer::homeAxesAndEnableCompensation("):]
    home = replace(home, "    if (homeAxis(xaxis, yaxis, zaxis))\n        enableCMPnow();", """    if (homeAxis(xaxis, yaxis, zaxis)) {
        // Experiment: full successful explicit home starts a new selection
        // epoch. Internal/scan homeAxis calls do not use this wrapper.
        if (xaxis && yaxis && zaxis) senseOffsetControl.resetSelection();
        enableCMPnow();
    }""")
    completion = section(read("PrintJob.cpp"), "void PrintJob::runCompletion(", "\nnamespace {")
    completion = replace(completion, "    if (beginPresentation()) {", "    if (beginPresentation()) {\n        Printer::senseOffsetControl.resetSelection();")
    stop = section(printer, "void Printer::stopPrint()", "\nvoid Printer::finishPrintStop()")
    stop = replace(stop, "    if (!printJob.beginStop())\n        return;", "    if (!printJob.beginStop())\n        return;\n    senseOffsetControl.resetSelection();")
    idle = read("IdleStatus.cpp").replace('#include "HAL.h"\n', "")
    standby = section(read("RF.cpp"), "    if (!Printer::pause.isPaused() && !Printer::startLine.active()) {", "\n\n    /**\n     * Check if the Printer should turn off")
    actions = section(read("UiActions.cpp"), "namespace {\nconstexpr double modMenuSenseLimit", "\nvoid UIDisplay::zOffsetPlusAction()")
    actions = replace(actions, "    // The Mod Menu remembers ordinary adjustments from 500 digits upwards.\n    if (digits >= 500)\n        EEPROM::storeSenseOffsetSettings(digits, 0, true, false);", "    // Live selection is never persistent.")
    persist = section(read("EepromZoneRuntime.cpp"), "void EEPROM::storeSenseOffsetSettings(", "\nbool EEPROM::storePressureLimits(")
    return {"SenseOffsetControl.h": header, "command.inc": command, "admission.inc": admission,
            "home.inc": home, "completion.inc": completion, "stop.inc": stop,
            "idle.inc": idle, "standby.inc": standby, "actions.inc": actions, "persist.inc": persist}


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    files = fragments(tests, fw)
    with TemporaryDirectory(prefix="rfx-task0043-m3909-selection-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content, encoding="utf-8")
        exe = build / "selection"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), str(tests / "task0043-m3909-selection.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
