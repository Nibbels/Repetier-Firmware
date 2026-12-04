#!/usr/bin/env python3
"""Replay cooler requests at injected PWM frame boundaries from actual source.

Run with a repository root argument. The initial conditions are two cold
hotends, configured speed 99 and a T1 request of 180 °C. WRITE is stubbed.
The host calls the production frame-sampling fragment at selected boundaries.
This tests the requests observable there, not AVR scheduling or physical output.
"""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first + len(start))]


def build_probe(firmware):
    extruder = (firmware / "Extruder.cpp").read_text()
    thermal = (firmware / "TemperatureControl.cpp").read_text()
    hal = (firmware / "HAL.cpp").read_text()
    threshold = next(line for line in (firmware / "Configuration.h").read_text().splitlines()
                     if line.startswith("#define EXTRUDER_FAN_COOL_TEMP "))
    setpoint = section(extruder, "    if (temperatureInCelsius >= EXTRUDER_FAN_COOL_TEMP)",
                       "    Com::printF(Com::tTargetExtr")
    periodic = section(thermal, "        if (controller < NUM_EXTRUDER) {",
                       "        if (!act->isSensorDefect() && !sampleValid)")
    force_full = next(line for line in thermal.splitlines() if "extruder[h].coolerPWM=255" in line)
    # Omit the separate board-fan fragment and close its outer frame block.
    sample = section(hal, "    if (pwm_count_cooler == 0) {", "#if FAN_BOARD_PIN > -1") + "}\n"
    return threshold + """
#include <cassert>
#include <cstdint>
#include <cstdio>
#define NUM_EXTRUDER 2
#define EXT0_HEATER_PIN 10
#define EXT1_HEATER_PIN 9
#define EXT0_EXTRUDER_COOLER_PIN 32
#define WRITE(pin, value) ((void)0)
struct Extruder { uint8_t coolerSpeed = 99, coolerPWM = 0; };
struct Heater { float currentTemperatureC = 20, targetTemperatureC = 0; };
Extruder extruder[2];
Heater heaters[2];
Heater* tempController[] = {heaters, heaters + 1};
int autotuneIndex = 255, pwm_count_cooler = 0;
uint8_t pwm_cooler_pos_set[2] = {};
void setTarget(int extr, float temperatureInCelsius) {
    heaters[extr].targetTemperatureC = temperatureInCelsius;
""" + setpoint + """
}
void periodic(int controller) {
    Heater* act = &heaters[controller];
""" + periodic + """
}
void sampleFrame() {
""" + sample + """
}
void faultOverride() {
""" + force_full + """
}
int main() {
    constexpr bool shared = EXT0_EXTRUDER_COOLER_PIN == EXT1_EXTRUDER_COOLER_PIN;
    setTarget(1, 180);
    sampleFrame();
    assert(pwm_cooler_pos_set[0] == 0);
    assert(pwm_cooler_pos_set[1] == (shared ? 0 : 99));
    std::printf("%s: T1 setpoint [%d,%d]", shared ? "shared" : "separate",
                pwm_cooler_pos_set[0], pwm_cooler_pos_set[1]);
    periodic(0);
    periodic(1);
    sampleFrame();
    assert(pwm_cooler_pos_set[0] == (shared ? 99 : 0));
    assert(pwm_cooler_pos_set[1] == (shared ? 0 : 99));
    std::printf("; after periodic [%d,%d]", pwm_cooler_pos_set[0], pwm_cooler_pos_set[1]);
    setTarget(1, 0);
    faultOverride();
    sampleFrame();
    const int before = pwm_cooler_pos_set[0];
    periodic(0);
    periodic(1);
    sampleFrame();
    const int between = pwm_cooler_pos_set[0];
    faultOverride();
    sampleFrame();
    const int after = pwm_cooler_pos_set[0];
    assert(before == 255 && between == 0 && after == 255);
    std::printf("; fault frame samples %d,%d,%d\\n", before, between, after);
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    source = build_probe(args.repository / "Repetier")
    with TemporaryDirectory() as directory:
        work = Path(directory)
        path, executable = work / "probe.cpp", work / "probe"
        path.write_text(source)
        for pin in (32, 33):
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            f"-DEXT1_EXTRUDER_COOLER_PIN={pin}", str(path), "-o", str(executable)],
                           check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    main()
