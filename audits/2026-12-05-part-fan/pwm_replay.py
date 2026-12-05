#!/usr/bin/env python3
"""Replay RFx000 part-fan GPIO from a pinned Git commit with a host C++17 compiler.

Usage: python3 pwm_replay.py /absolute/path/to/Repetier-Firmware
Requires git, g++ and Python 3.8+. Reads committed blobs, even in a dirty checkout.
A tick represents one serviced Timer0 compare. The GPIO latch is sampled after
each tick. No AVR interrupt latency, analog circuit, fan motor or RPM is modeled.
"""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile


COMMIT = "69cfd0908e7cef870f4c5d36960b38db72ad66d6"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True)


def lines(source, first, last):
    return "\n".join(source.splitlines()[first - 1:last]) + "\n"


def literal_defines(source, name):
    """Read integer macro values in source order (v2 before v1 in RF2000.h)."""
    return [int(value) for value in re.findall(
        rf"^#define\s+{name}\s+(\d+)\b", source, flags=re.MULTILINE)]


def make_harness(repo):
    def read(filename):
        return git(repo, "show", f"{COMMIT}:Repetier/{filename}")

    hal = read("HAL.cpp")
    interface = read("HAL.h")
    rf1000 = read("RF1000.h")
    rf2000 = read("RF2000.h")

    defines = {}
    for key in ["PART_FAN_MODE_PWM", "PART_FAN_MODE_PDM", "PART_FAN_MODE_MAX"]:
        defines[key], = literal_defines(interface, key)
    for key in ["PART_FAN_KICKSTART_TIME_BOOST", "PART_FAN_KICKSTART_THRESHOLD"]:
        defines[key], = literal_defines(rf1000, key)
        if literal_defines(rf2000, key) != [defines[key]]:
            raise RuntimeError(f"Board-specific kick configuration for {key}")
    for key, label in [
        ("PART_FAN_DEFAULT_PWM_SPEED_DIVISOR", "DIVISOR"),
        ("PART_FAN_PWM_MIN", "MIN"),
        ("PART_FAN_PWM_MAX", "MAX"),
    ]:
        defines[f"RF1000_{label}"], = literal_defines(rf1000, key)
        defines[f"V2_{label}"], defines[f"RF2000_{label}"] = literal_defines(rf2000, key)

    # Move the HAL member functions into each independent simulation instance.
    # AVR signed long is 32 bits. All scaling operands here stay below 65,025.
    setting_functions = lines(hal, 1270, 1303).replace(
        "static uint8_t scaledPartFanDuty", "uint8_t scaledPartFanDuty").replace("HAL::", "")
    # Each source-local static needs its own copy per simulated printer so that
    # a counterfactual starts from the same timer phase as its production twin.
    modulation_tick = lines(hal, 1405, 1430).replace(
        "static int counterSpeed15_3Div = 0;", "")
    countdown_tick = lines(hal, 1448, 1457).replace(
        "static char counter10Periodical = 0;", "")
    return "".join([
        "".join(f"#define {key} {value}\n" for key, value in defines.items()),
        HULL, setting_functions, lines(hal, 1306, 1312),
        "void tick() {\n", modulation_tick, countdown_tick, "\n}\n};\n", CASES,
    ])


HULL = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <map>
#include <numeric>

struct InterruptProtectedBlock {};  // Calls and IRQ ticks are serialized.
#define WRITE(pinNumber, value) pinHigh = bool(value)
#define FAN_PIN 0
#define PART_FAN_DEFAULT_PWM_SPEED_DIVISOR RF1000_DIVISOR

struct Fan {
    static constexpr int partFanChannel = 0;
    static constexpr uint8_t partFanPwmStep = 1, partFanPwmMask = 255;
    uint8_t fanMode = PART_FAN_MODE_PWM, fanDivisor = RF1000_DIVISOR;
    uint8_t fanMinDuty = RF1000_MIN, fanMaxDuty = RF1000_MAX;
    uint8_t requestedFanSpeed = 0, fanKickstart = 0, requestedDuty[1] = {};
    uint8_t pwm_count_part_fan = 0, pwm_pos_set[1] = {};
    int counterSpeed15_3Div = 0;
    char counter10Periodical = 0;
    bool pinHigh = false, scanTick = false;
"""

CASES = r"""
constexpr double tickMs = 0.256; // 16 MHz, Timer0 clk/64, compare increment 64.

void checkRf2000v2Start() {
    Fan idle;
    idle.setPartFanDivisor(V2_DIVISOR);
    idle.setPartFanDutyRange(V2_MIN, V2_MAX);

    // From OFF, two eligible S values with the same scaled duty take the same
    // branch in setPartFanSpeed. Keep one representative for each class.
    std::map<int, int> speeds;
    for (int s = 1; s < PART_FAN_KICKSTART_THRESHOLD; ++s) {
        speeds.emplace(idle.scaledPartFanDuty(s), s);
    }

    // One whole joint cycle enumerates every relative phase that can occur
    // while OFF. An intervening command has no effect until the next tick.
    const int phases = std::lcm(256 * V2_DIVISOR, 39);
    uint64_t cases = 0, ticks = 0, differingCases = 0;
    for (int phase = 0; phase < phases; ++phase) {
        for (auto [duty, speed] : speeds) {
            Fan withKick = idle;
            withKick.setPartFanSpeed(speed);
            assert(withKick.requestedDuty[0] == duty && withKick.fanKickstart > 0);
            Fan withoutKick = withKick;
            withoutKick.fanKickstart = 0;

            bool different = false;
            while (withKick.fanKickstart > 0) {
                withKick.tick();
                withoutKick.tick();
                different |= withKick.pinHigh != withoutKick.pinHigh;
                ++ticks;
            }
            // Only GPIO can depend on the override; the two counters, phase
            // and frame latch use the same increments and requested duty.
            differingCases += different;
            ++cases;
        }
        idle.tick();
    }
    assert(speeds.size() == 52 && phases == 49920 && cases == 2595840);
    assert(ticks == 963056640 && differingCases == 0);
    std::printf("RF2000v2: %zu duties x %d phases, %llu starts, %llu paired ticks,"
                " %llu differing starts\n", speeds.size(), phases,
                (unsigned long long)cases, (unsigned long long)ticks,
                (unsigned long long)differingCases);
}

void checkFirstPulse() {
    struct Expected { int divisor, rise, fall; };
    const Expected examples[] = {{1, 1, 514}, {3, 3, 774}, {7, 7, 1806}};

    for (auto expected : examples) {
        Fan fan;
        fan.setPartFanDivisor(expected.divisor);
        fan.setPartFanSpeed(1);
        assert(fan.requestedDuty[0] == 1);
        int rise = 0, fall = 0, kickEnd = 0;
        for (int tick = 1; tick <= 3600; ++tick) {
            const bool previousPin = fan.pinHigh;
            const bool hadKick = fan.fanKickstart > 0;
            fan.tick();
            if (!previousPin && fan.pinHigh && !rise) rise = tick;
            if (previousPin && !fan.pinHigh && !fall) fall = tick;
            if (hadKick && !fan.fanKickstart) kickEnd = tick;
        }
        assert(rise == expected.rise && fall == expected.fall && kickEnd == 390);
        std::printf("PWM d=%d S=1: HIGH at tick %d, LOW at %d, first HIGH %.3f ms,"
                    " kick ends tick %d\n", expected.divisor, rise, fall,
                    (fall - rise) * tickMs, kickEnd);
    }
}

void checkFullPdm() {
    Fan fan;
    fan.setPartFanMode(PART_FAN_MODE_PDM);
    fan.setPartFanSpeed(255);
    for (int frame = 0; frame < 2; ++frame) {
        int high = 0;
        for (int tick = 0; tick < 256; ++tick) {
            fan.tick();
            high += fan.pinHigh;
        }
        assert(high == 255);
    }
    std::puts("PDM S=255: 255 HIGH and 1 LOW per 256 ticks in both windows");
}

int remainingHighTicks(Fan fan) {
    for (int count = 0; count <= 512; ++count) {
        fan.tick();
        if (!fan.pinHigh) return count;
    }
    return -1;
}

void checkModeTransition() {
    Fan fan;
    fan.setPartFanSpeed(129); // RF1000 range gives duty 128; no kick.
    fan.tick();
    assert(fan.requestedDuty[0] == 128 && fan.pinHigh && fan.pwm_count_part_fan == 1);
    const int steady = remainingHighTicks(fan);

    fan.setPartFanMode(PART_FAN_MODE_PDM);
    fan.tick();
    assert(fan.pinHigh && fan.pwm_pos_set[0] == 0);
    fan.setPartFanMode(PART_FAN_MODE_PWM);
    const int resumed = remainingHighTicks(fan);
    assert(steady == 127 && resumed == 383);
    std::printf("d=1 duty=128: %d upcoming PWM HIGH ticks, %d upon returning"
                " after one PDM tick\n", steady, resumed);
}

int main() {
    checkRf2000v2Start();
    checkFirstPulse();
    checkFullPdm();
    checkModeTransition();
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Local Repetier-Firmware checkout")
    args = parser.parse_args()
    commit = git(args.repo, "rev-parse", "--verify", f"{COMMIT}^{{commit}}").strip()
    if commit != COMMIT:
        raise RuntimeError(f"Pinned commit unavailable: {COMMIT}")
    print(f"Reading committed blobs at {commit}", flush=True)
    with tempfile.TemporaryDirectory(prefix="rfx000-fan-") as directory:
        work = Path(directory)
        source = work / "pwm_replay.cpp"
        binary = work / "pwm_replay"
        source.write_text(make_harness(args.repo), encoding="utf-8")
        subprocess.run(["g++", "-std=c++17", "-O3", str(source), "-o", str(binary)], check=True)
        subprocess.run([str(binary)], check=True)


if __name__ == "__main__":
    main()
