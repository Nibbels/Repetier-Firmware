#!/usr/bin/env python3
"""CU-041: actual cooler owner + actual cached freshness; model GPIO, not physical cooling."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory


def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def extract(source, start, end):
    assert source.count(start) == 1, start
    return source[source.index(start):source.index(end, source.index(start))]


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    tc = (fw / "TemperatureControl.cpp").read_text()
    start = tc.index("enum class ReadingState")
    end = tc.index("\n}", tc.index("ControllerReading controllerReadings", start))
    metadata = tc[start:end]
    fresh = extract(tc, "bool TemperatureController::cachedReadingFresh(", "\n}") + "\n}"
    display = extract((fw / "Extruder.h").read_text(), "bool displayReadingFresh(", "\n    }") + "\n    }"
    config = (fw / "Configuration.h").read_text()
    defaults = (fw / "RFx000Defaults.h").read_text()
    for name, value, source in (("EXTRUDER_FAN_COOL_TEMP",50,config),
                                ("EXT0_EXTRUDER_COOLER_SPEED",255,defaults),
                                ("EXT1_EXTRUDER_COOLER_SPEED",255,defaults)):
        assert re.search(r"^#define\s+"+name+r"\s+"+str(value)+r"\b", source, re.M), name
    platform = r'''
#pragma once
#include <cassert>
#include <cstdint>
#include <initializer_list>
#define HIGH 1
#define LOW 0
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#define EXTRUDER_FAN_COOL_TEMP 50
#define EXT0_EXTRUDER_COOLER_SPEED 255
#define EXT1_EXTRUDER_COOLER_SPEED 255
extern uint32_t clockMs;
namespace HAL { inline uint32_t timeInMilliseconds() { return clockMs; } }
struct TemperatureController {
    float currentTemperatureC, targetTemperatureC;
    uint8_t pwmIndex;
    bool cachedReadingFresh(uint32_t now, bool forDisplay) const;
''' + display + r'''
};
struct Extruder { TemperatureController tempControl; };
extern Extruder extruder[NUM_EXTRUDER];
extern bool fault;
namespace Printer { inline bool isAnyTempsensorDefect() { return fault; } }
void writePin(int pin, bool value);
void setOutput(int pin);
#define SET_OUTPUT(pin) setOutput(pin)
#define WRITE(pin, level) writePin(pin, level)
namespace Gpio {
template<int Number> struct Pin {
    static void setOutput() { ::setOutput(Number); }
    static void high() { writePin(Number,true); }
    static void low() { writePin(Number,false); }
};
}
'''
    with TemporaryDirectory(prefix="cu041-duty-") as tmp:
        directory = Path(tmp)
        for name in ("HotendCoolers.cpp", "HotendCoolers.h", "TemperatureReading.h"):
            data = (fw / name).read_bytes()
            print("SOURCE", name, blob(data), flush=True)
            (directory / name).write_bytes(data)
        for name, fragment in (("reading metadata",metadata),("cachedReadingFresh",fresh),("displayReadingFresh",display)):
            print("FRAGMENT", name, hashlib.sha256(fragment.encode()).hexdigest(), flush=True)
        (directory / "Repetier.h").write_text(platform)
        (directory / "cooler-freshness.inc").write_text(metadata+"\n"+fresh+"\n")
        shutil.copyfile(tests / "cu041-hotend-cooler-duty.cpp",directory / "replay.cpp")
        pins = (-1,25,32,33)
        profiles = [(1,p,-1) for p in pins] + [(2,p,q) for p in pins for q in pins]
        # Inactive second-tool configuration must not acquire its pin.
        profiles += [(1,-1,33),(1,25,32)]
        exe = directory / "replay"
        for tools,p0,p1 in profiles:
            subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror",
                            "-fsanitize=undefined","-fno-sanitize-recover=all",f"-DNUM_EXTRUDER={tools}",
                            f"-DEXT0_EXTRUDER_COOLER_PIN={p0}",f"-DEXT1_EXTRUDER_COOLER_PIN={p1}",
                            str(directory / "HotendCoolers.cpp"),str(directory / "replay.cpp"),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True,timeout=20)
        print(f"CU041 {len(profiles)} pin-routing configurations passed; existing actual board guards separate")


if __name__ == "__main__":
    main()
