"""Task0043: actual current settings consumers and a detached lifetime candidate.

No production edits. EEPROM persistence and IRQ exclusion are fixture
premises; real UI actions, admission and command bodies are extracted.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review Task0043 preset anchor {old!r}")
    return source.replace(old, new, 1)


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    header = read("SenseOffsetControl.h")
    actions = section(read("UiActions.cpp"), "namespace {\nconstexpr double modMenuSenseLimit", "\nvoid UIDisplay::zOffsetPlusAction()")
    printer = read("Printer.cpp")
    admission = section(printer, "void Printer::admitPrintMotion()", "\nbool Printer::needsCMPwait(")
    activation = section(printer, "void Printer::enableSenseOffsetnow(", "\nvoid Printer::enableCMPnow(")
    persist = section(read("EepromZoneRuntime.cpp"), "void EEPROM::storeSenseOffsetSettings(", "\nbool EEPROM::storePressureLimits(")
    command = section(read("GCodeMotion.cpp"), "void setSenseOffsetParameters(", "\nvoid setDigitFlowParameters(")
    # Detached experiment: reuse existing fields, retain explicit AutoStart
    # for comparison, reset the active pair once at job admission, not on CMP.
    candidate_header = replace_once(header, "    bool disable() {", """    void initializeJobLimits() {
        InterruptProtectedBlock lock;
        thresholdDigits_ = autoStart_ ? storedDigits_ : 0;
        maxMicrometers_ = storedMicrometers_;
    }

    bool disable() {""")
    candidate_admission = replace_once(admission,
        "        if (zMotion.compensationEnabled() && senseOffsetControl.autoStart())\n            enableSenseOffsetnow();",
        "        senseOffsetControl.initializeJobLimits();")
    candidate_actions = replace_once(actions,
        "    // The Mod Menu remembers ordinary adjustments from 500 digits upwards.\n    if (digits >= 500)\n        EEPROM::storeSenseOffsetSettings(digits, 0, true, false);",
        "    // Detached candidate: the live adjustment never writes EEPROM.")
    with TemporaryDirectory(prefix="rfx-task0043-preset-") as temp:
        for variant, sources in enumerate([(header, actions, admission),
                                            (candidate_header, candidate_actions, candidate_admission)]):
            build = Path(temp) / str(variant)
            build.mkdir()
            for name, content in zip(("SenseOffsetControl.h", "actions.inc", "admission.inc"), sources):
                (build / name).write_text(content, encoding="utf-8")
            for name, content in (("activate.inc", activation), ("persist.inc", persist), ("command.inc", command)):
                (build / name).write_text(content, encoding="utf-8")
            exe = build / "preset"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                            *(["-DPRESET_CANDIDATE"] if variant else []), str(tests / "task0043-sense-preset.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
