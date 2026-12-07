#!/usr/bin/env python3
"""CU-050: actual-source old-vs-isolated-proposal lifecycle replay, not an AVR proof.
Only test translation units are transformed. Production owner/hunk clearance is
required before adopting the proposal. Device/EEPROM/queue/IRQ are fixture premises.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent

def function(text, sig):
    begin = text.index(sig)
    at = text.index("{", begin) + 1
    depth = 1
    while depth:
        depth += (text[at] == "{") - (text[at] == "}")
        at += 1
    return text[begin:at]

def replace_once(text, old, new):
    assert text.count(old) == 1, ("review changed source before replay", old)
    return text.replace(old, new)

def extract(fw, out, candidate):
    read = lambda name: (fw / name).read_text()
    h, g, e, p, r = map(read, ("PrintPause.h", "GCodeMotion.cpp", "Extruder.cpp",
                               "PrintPause.cpp", "EepromZoneRuntime.cpp"))
    config = read("Configuration.h")
    default = re.search(r"^#define SCRIPT_RETRACT_MM\s+([^\s/]+)", config, re.M)[1]
    parts = {
        "pause-class.inc": h.replace("#pragma once", ""),
        "m3105.inc": function(g, "void setPauseParkingOffsets("),
        "apply.inc": function(e, "void Extruder::applyCurrentSettings("),
        "select.inc": function(e, "bool Extruder::selectExtruderById("),
        "factory.inc": function(r, "void EEPROM::restoreEEPROMSettingsFromConfiguration("),
        "pause.inc": "\n".join(function(p, sig) for sig in (
            "void PrintPause::restoreDefaultParking(", "void PrintPause::retract(",
            "bool PrintPause::moveBackToPrintPosition(", "int32_t PrintPause::stepsToReturn(",
            "void PrintPause::finishManualExtrusion(", "bool PrintPause::moveWhile(")),
    }
    # Keep the existing default's source-configurability without a second
    # mutable float: 255 denotes the factory constant, 0..5 denote M3105.
    if candidate:
        parts["pause-class.inc"] = replace_once(parts["pause-class.inc"],
            "    void restoreDefaultParking();",
            "    void restoreDefaultParking();\n"
            "    void setRetractMm(uint8_t mm) { if (mm <= 5) retractMm_ = mm; }\n"
            "    void restoreDefaultRetract() { retractMm_ = 255; }")
        parts["pause-class.inc"] = replace_once(parts["pause-class.inc"],
            "    int32_t parkSteps_[4] = {};",
            "    int32_t parkSteps_[3] = {};\n    uint8_t retractMm_ = 255;")
        parts["m3105.inc"] = replace_once(parts["m3105.inc"],
            "        Printer::pause.setParkSteps(axis,target[axis]);",
            "        if (axis == E_AXIS) Printer::pause.setRetractMm(uint8_t(eMM));\n"
            "        else Printer::pause.setParkSteps(axis,target[axis]);")
        parts["apply.inc"] = replace_once(parts["apply.inc"],
            "    Printer::pause.setParkSteps(E_AXIS, long(Printer::stepsPerMm(E_AXIS) * SCRIPT_RETRACT_MM));\n",
            "")
        parts["pause.inc"] = replace_once(parts["pause.inc"],
            "    phase_ = Phase::Retracting;\n"
            "    if (!moveWhile(Phase::Retracting, 0, 0, 0, -RMath::absolute(parkSteps_[E_AXIS])))",
            "    const float mm = retractMm_ == 255 ? float(SCRIPT_RETRACT_MM) : float(retractMm_);\n"
            "    int32_t retractSteps;\n"
            "    if (!MotionNumericDomain::timerTicks(mm * Printer::stepsPerMm(E_AXIS), retractSteps)) {\n"
            "        Printer::latchMotionFault();\n        return;\n    }\n"
            "    phase_ = Phase::Retracting;\n"
            "    if (!moveWhile(Phase::Retracting, 0, 0, 0, -retractSteps))")
        parts["factory.inc"] = replace_once(parts["factory.inc"], "loadFull(true,false);",
            "if (loadFull(true,false)) Printer::pause.restoreDefaultRetract();")
    for name, body in parts.items():
        (out / name).write_text(body + "\n")
    return default

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE.parent)
    args = parser.parse_args()
    fw = args.source.resolve() / "Repetier"
    for name in ("PrintPause.h", "GCodeMotion.cpp", "Extruder.cpp", "PrintPause.cpp",
                 "EepromZoneRuntime.cpp", "Configuration.h", "MotionNumericDomain.h",
                 "PhysicalEClock.h", "RMathBounds.h"):
        print("source", name, hashlib.sha256((fw / name).read_bytes()).hexdigest())
    compiler = shlex.split(os.environ.get("CXX", "c++"))
    with tempfile.TemporaryDirectory(prefix="cu050-") as tmp:
        out = Path(tmp)
        for candidate in (False, True):
            default = extract(fw, out, candidate)
            # Also prove preservation of source-configured fractional and >5 defaults.
            for tools in (1, 2):
                for factory in (default, "2.5f", "10.0f"):
                    exe = out / "replay"
                    subprocess.run(compiler + ["-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all",
                        "-I" + str(out), "-I" + str(fw), "-DNUM_EXTRUDER=" + str(tools),
                        "-DSCRIPT_RETRACT_MM=" + factory, "-DCANDIDATE=" + str(int(candidate)),
                        str(HERE / "cu050-pause-retract-lifetime.cpp"), "-o", str(exe)], check=True)
                    subprocess.run([str(exe)], check=True)

if __name__ == "__main__":
    main()
