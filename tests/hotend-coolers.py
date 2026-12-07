"""Replay the production hotend cooler owner and PWM edges for supported pin routings."""

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


PLATFORM = r"""
#pragma once
#include <cassert>
#include <stdint.h>

#define HIGH 1
#define LOW 0
#define EXTRUDER_FAN_COOL_TEMP 50
#define EXT0_EXTRUDER_COOLER_SPEED 83
#define EXT1_EXTRUDER_COOLER_SPEED 177

struct TemperatureController {
    float currentTemperatureC, targetTemperatureC;
    bool stale;
    bool displayReadingFresh() const { return !stale; }
};
struct Extruder { TemperatureController tempControl; };
extern Extruder extruder[NUM_EXTRUDER];
extern bool fault;
namespace Printer { inline bool isAnyTempsensorDefect() { return fault; } }
void writePin(int pin, bool level);
void setOutput(int pin);
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { writePin(Number,value); }
    static void high() { write(true); }
    static void low() { write(false); }
    static void setOutput() { ::setOutput(Number); }
};
}
"""

HARNESS = r"""
#include "Repetier.h"
#include "HotendCoolers.h"

Extruder extruder[NUM_EXTRUDER] = {};
bool fault = false;
static bool pins[2], configured[2];
constexpr int pin0 = EXT0_EXTRUDER_COOLER_PIN;
constexpr int pin1 = NUM_EXTRUDER > 1 ? EXT1_EXTRUDER_COOLER_PIN : -1;
constexpr uint8_t noTune = 255;

static unsigned indexOf(int pin) {
    // All unassigned outputs (including -1) must remain untouched.
    assert(pin == 32 || pin == 33);
    assert(pin == pin0 || pin == pin1);
    return unsigned(pin - 32);
}

void writePin(int pin, bool level) { pins[indexOf(pin)] = level; }
void setOutput(int pin) { configured[indexOf(pin)] = true; }

static void checkFrame(unsigned expected32, unsigned expected33) {
    unsigned high[2] = {};
    HotendCoolers::beginPwmFrame();
    for (unsigned phase = 0; phase < 256; ++phase) {
        HotendCoolers::applyOffEdges(uint8_t(phase));
        for (unsigned i = 0; i < 2; ++i)
            high[i] += pins[i];
    }
    assert(high[0] == expected32 && high[1] == expected33);
}

// A 255 request stays on for the entire 256-phase frame.
static unsigned ticks(uint8_t duty) { return duty == 255 ? 256U : duty; }
static void checkForTools(uint8_t t0, uint8_t t1) {
    unsigned expected[2] = {};
    if (pin0 >= 0) expected[indexOf(pin0)] = ticks(t0);
    if (pin1 >= 0) {
        const unsigned one = ticks(t1);
        unsigned& first = expected[indexOf(pin1)];
        if (one > first) first = one;
    }
    checkFrame(expected[0],expected[1]);
}

int main() {
    HotendCoolers::initialize();
    assert(configured[0] == (pin0 == 32 || pin1 == 32));
    assert(configured[1] == (pin0 == 33 || pin1 == 33));
    assert(HotendCoolers::speed(0) == EXT0_EXTRUDER_COOLER_SPEED);
    HotendCoolers::restoreSpeed(0, 41);
    assert(HotendCoolers::speed(0) == 41);
#if NUM_EXTRUDER > 1
    assert(HotendCoolers::speed(1) == EXT1_EXTRUDER_COOLER_SPEED);
    HotendCoolers::restoreSpeed(1, 119);
    assert(HotendCoolers::speed(1) == 119);
#endif
    HotendCoolers::refresh(noTune);
    checkForTools(0,0);
    extruder[0].tempControl.stale = true;
    HotendCoolers::refresh(noTune);
    checkForTools(255,0);
    extruder[0].tempControl.stale = false;
    extruder[0].tempControl.currentTemperatureC = 50;
    HotendCoolers::refresh(noTune);
    checkForTools(41,0);
    extruder[0].tempControl.currentTemperatureC = 49;
    HotendCoolers::refresh(noTune);
    checkForTools(0,0);
    HotendCoolers::refresh(NUM_EXTRUDER);  // Tuning the bed leaves cold hotends off.
    checkForTools(0,0);
    HotendCoolers::refresh(0);
    checkForTools(41,0);
#if NUM_EXTRUDER > 1
    HotendCoolers::refresh(1);
    checkForTools(0,119);
    extruder[1].tempControl.targetTemperatureC = 180;
    HotendCoolers::refresh(noTune);
    checkForTools(0,119);
    extruder[0].tempControl.currentTemperatureC = 51;
    HotendCoolers::refresh(noTune);
    checkForTools(41,119);
    HotendCoolers::restoreSpeed(1, 23);
    HotendCoolers::refresh(noTune);
    checkForTools(41,23);
    extruder[1].tempControl.targetTemperatureC = 0;
    HotendCoolers::restoreSpeed(1,119);
    extruder[0].tempControl.currentTemperatureC = 0;
#endif
    HotendCoolers::refresh(noTune);
    checkForTools(0,0);
    // PWM captures once per frame: a later request takes effect at the next frame.
    extruder[0].tempControl.targetTemperatureC = 50;
    HotendCoolers::refresh(noTune);
    HotendCoolers::beginPwmFrame();
    extruder[0].tempControl.targetTemperatureC = 0;
    HotendCoolers::refresh(noTune);
    for (unsigned phase=0; phase<256; ++phase) {
        HotendCoolers::applyOffEdges(uint8_t(phase));
        if (pin0 >= 0) assert(pins[indexOf(pin0)] == (phase < 41));
    }
    checkForTools(0,0);
    // A cold pass, an autotune update or a restored zero speed must not
    // overwrite the emergency request sampled by the next frame.
    fault = true;
    HotendCoolers::forceFull();
    checkForTools(255,255);
    HotendCoolers::refresh(noTune);
    checkForTools(255,255);
    HotendCoolers::restoreSpeed(0,0);
    HotendCoolers::refresh(0);
    checkForTools(255,255);
    // PWM no longer runs in reset. Cut over from an arbitrary LOW phase.
    pins[0] = pins[1] = false;
    HotendCoolers::holdPinsHighForReset();
    assert(pins[0] == (pin0 == 32 || pin1 == 32));
    assert(pins[1] == (pin0 == 33 || pin1 == 33));
}
"""


def main():
    firmware = Path(__file__).resolve().parents[1] / "Repetier"
    with TemporaryDirectory(prefix="rfx-hotend-coolers-") as dirname:
        directory = Path(dirname)
        for filename in ("HotendCoolers.h", "HotendCoolers.cpp"):
            shutil.copyfile(firmware / filename, directory / filename)
        (directory / "Repetier.h").write_text(PLATFORM)
        (directory / "replay.cpp").write_text(HARNESS)
        exe = directory / "replay"
        models = ((1, -1, -1), (2, -1, -1), (1, 32, -1), (2, 32, -1),
                  (2, -1, 33), (2, 32, 32), (2, 32, 33))
        for tools, p0, p1 in models:
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            "-Wall", "-Wextra", "-Werror", f"-DNUM_EXTRUDER={tools}",
                            f"-DEXT0_EXTRUDER_COOLER_PIN={p0}", f"-DEXT1_EXTRUDER_COOLER_PIN={p1}",
                            str(directory / "HotendCoolers.cpp"), str(directory / "replay.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
        print(f"Hotend cooler PWM and ownership: {len(models)} pin configurations passed")


if __name__ == "__main__":
    main()
