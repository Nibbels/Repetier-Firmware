"""Detached automatic preset fence at actual SenseOffset settings writers.

Use the real controller, LCD actions, M3909, queue dispatch and persistence
wrapper. Physical EEPROM, queue storage and interrupt timing are fixtures.
No production changes or selected M3909/AutoStart semantics.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review Task0043 writer anchor {old!r}")
    return source.replace(old, new, 1)


def candidate(header):
    for writer in ("void setThresholdDigits(int16_t digits)",
                   "void setMaxMicrometers(int16_t micrometers)",
                   "void publishStoredLimits(int16_t digits, int16_t micrometers)",
                   "void activateStoredLimits()", "bool disable()"):
        anchor = "    " + writer + " {\n        InterruptProtectedBlock lock;"
        header = replace(header, anchor, anchor + "\n        revokePresetLocked();")
    header = replace(header, "    void setAutoStart(bool enabled) { autoStart_ = enabled; }", """    void setAutoStart(bool enabled) {
        InterruptProtectedBlock lock;
        revokePresetLocked();
        autoStart_ = enabled;
    }""")
    header = replace(header, "    bool inLearningRange() const { return inLearningRange_; }", """    bool inLearningRange() const { return inLearningRange_; }

    // Test-only one-shot selection ownership. Caller separately establishes
    // reference, producer, job, force and physical completion eligibility.
    bool beginPreset() {
        InterruptProtectedBlock lock;
        if (preset_ != PresetPhase::Idle) return false;
        preset_ = PresetPhase::Collecting;
        return true;
    }
    bool preparePreset() {
        InterruptProtectedBlock lock;
        if (preset_ != PresetPhase::Collecting) return false;
        preset_ = PresetPhase::Prepared;
        return true;
    }
    // Called at the final locked owner boundary, with prevalidated scalar.
    bool finishPresetLocked(bool exitAdmitted, int16_t digits) {
        const bool apply = exitAdmitted && preset_ == PresetPhase::Prepared;
        preset_ = PresetPhase::Idle;
        if (apply) thresholdDigits_ = digits;
        return apply;
    }""")
    return replace(header, "private:\n    static constexpr uint32_t sampleIntervalMs", """private:
    enum class PresetPhase : uint8_t { Idle, Collecting, Prepared, Revoked };
    void revokePresetLocked() {
        if (preset_ != PresetPhase::Idle) preset_ = PresetPhase::Revoked;
    }
    PresetPhase preset_ = PresetPhase::Idle;
    static constexpr uint32_t sampleIntervalMs""")


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    actions = read("UiActions.cpp")
    runtime = read("EepromZoneRuntime.cpp")
    auto_action = actions.count("    case UI_ACTION_SENSEOFFSET_AUTOSTART: {")
    auto_store = runtime.count("void EEPROM::storeSenseAutoStart(")
    # The retired UI writer is historical only when both real owners are
    # absent. Partial retirement must fail instead of silently losing a test.
    assert auto_action in (0, 1) and auto_store == auto_action, "review AutoStart UI/persistence owner pair"
    assert ("UI_ACTION_SENSEOFFSET_AUTOSTART" in read("Ui.h")) == bool(auto_action)
    assert ("storeSenseAutoStart(" in read("Eeprom.h")) == bool(auto_store)
    printer = read("Printer.cpp")
    fragments = {
        "SenseOffsetControl.h": candidate(read("SenseOffsetControl.h")),
        "actions.inc": section(actions, "namespace {\nconstexpr double modMenuSenseLimit", "\nvoid UIDisplay::zOffsetPlusAction()"),
        "menu.inc": section(read("UiSettings.cpp"), "    case UI_ACTION_SENSEOFFSET_DIGITS: {", "\n\n    }\n}"),
        "command.inc": section(read("GCodeMotion.cpp"), "void setSenseOffsetParameters(", "\nvoid setDigitFlowParameters("),
        "persist.inc": section(read("EepromZoneRuntime.cpp"), "void EEPROM::storeSenseOffsetSettings(", "\nbool EEPROM::storePressureLimits("),
        "activate.inc": section(printer, "void Printer::enableSenseOffsetnow(", "\nvoid Printer::enableCMPnow("),
        "queue.inc": section(read("RF.cpp"), "void queueTask(QueueTask task)", "\nvoid cleanupEPositions("),
        "dispatch.inc": section(read("StepExecutor.cpp"), "        case QueueTask::EnableSenseOffset:", "\n        default:"),
        "load.inc": section(read("EepromZoneLive.cpp").split("bool LiveSettings::applyBlock(", 1)[1], "    case SenseOffset: {", "    case Pressure: {"),
    }
    fragments["writer-features.inc"] = f"#define TASK0043_HAS_AUTO_MENU_WRITER {auto_action}\n"
    if auto_action:
        fragments["auto.inc"] = section(actions, "    case UI_ACTION_SENSEOFFSET_AUTOSTART: {", "    case UI_ACTION_RF_DO_MHIER_BED_SCAN:")
        fragments["persist-auto.inc"] = section(runtime, "void EEPROM::storeSenseAutoStart(", "\nvoid EEPROM::storeScanPoint(")
    with TemporaryDirectory(prefix="rfx-task0043-preset-writers-") as temp:
        build = Path(temp)
        for name, content in fragments.items():
            (build / name).write_text(content, encoding="utf-8")
        exe = build / "writers"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), str(tests / "task0043-preset-writers.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
