#!/usr/bin/env python3
"""CU-050 actual-source physical park/retract lifetime replay.

The released XYZ/E float-mm implementation is compiled without substituting
candidate bodies. Hardware, completed drains and durable EEPROM transport are
fixture premises; existing motion, storage and linked gates remain required.
The historical integer-E loss proof is pinned at 7e4c8b21.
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

def extract(fw, out):
    read = lambda name: (fw / name).read_text()
    h, g, e, p, r, live = map(read, (
        "PrintPause.h", "GCodeMotion.cpp", "Extruder.cpp", "PrintPause.cpp",
        "EepromZoneRuntime.cpp", "EepromZoneLive.cpp"))
    config = read("Configuration.h")
    default = re.search(r"^#define SCRIPT_RETRACT_MM\s+([^\s/]+)", config, re.M)[1]
    parts = {
        "pause-class.inc": h.removeprefix("#pragma once\n"),
        "m3105.inc": function(g, "void setPauseParkingOffsets("),
        "apply.inc": function(e, "void Extruder::applyCurrentSettings("),
        "select.inc": function(e, "bool Extruder::selectExtruderById("),
        "factory.inc": function(r, "void EEPROM::restoreEEPROMSettingsFromConfiguration("),
        "live.inc": function(live, "void LiveSettings::finishMotion("),
        "pause.inc": "\n".join(function(p, sig) for sig in (
            "bool PrintPause::deriveParkingSteps(", "bool PrintPause::configureParking(",
            "void PrintPause::restoreDefaultParking(", "void PrintPause::retract(",
            "void PrintPause::park(", "bool PrintPause::moveBackToPrintPosition(",
            "int32_t PrintPause::stepsToReturn(", "void PrintPause::finishManualExtrusion(",
            "bool PrintPause::moveWhile(", "void PrintPause::cancelLocked(")),
    }
    for name, body in parts.items():
        (out / name).write_text(body + "\n")
        print("fragment", name, hashlib.sha256((out / name).read_bytes()).hexdigest())
    return default

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE.parent)
    args = parser.parse_args()
    fw = args.source.resolve() / "Repetier"
    for name in ("PrintPause.h", "GCodeMotion.cpp", "Extruder.cpp", "PrintPause.cpp",
                 "EepromZoneRuntime.cpp", "EepromZoneLive.cpp", "Configuration.h",
                 "MotionNumericDomain.h", "PhysicalEClock.h", "RMathBounds.h"):
        print("source", name, hashlib.sha256((fw / name).read_bytes()).hexdigest())
    compiler = shlex.split(os.environ.get("CXX", "c++"))
    with tempfile.TemporaryDirectory(prefix="cu050-") as tmp:
        out = Path(tmp)
        default = extract(fw, out)
        for tools in (1, 2):
            for factory in (default, "2.5f", "10.0f"):
                exe = out / "replay"
                subprocess.run(compiler + ["-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
                    "-I" + str(out), "-I" + str(fw), "-DNUM_EXTRUDER=" + str(tools),
                    "-DSCRIPT_RETRACT_MM=" + factory,
                    str(HERE / "cu050-pause-retract-lifetime.cpp"), "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True)
    retired = re.compile(r"\b(?:parkSteps_|parkSteps|setParkSteps|scaleParkSteps)\b")
    inspected = 0
    hits = []
    for path in sorted(fw.rglob("*")):
        if path.is_file() and path.suffix in (".h", ".hpp", ".cpp", ".c", ".ino"):
            inspected += 1
            for n, line in enumerate(path.read_text().splitlines(), 1):
                if retired.search(line):
                    hits.append(f"{path.name}:{n}:{line}")
    assert not hits, hits
    print(f"CU-050: {inspected} production source/header files, retired step-storage API absent")

if __name__ == "__main__":
    main()
