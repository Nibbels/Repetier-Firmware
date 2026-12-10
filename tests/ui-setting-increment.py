#!/usr/bin/env python3
"""Exercise the actual panel arithmetic against an independent wide oracle."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"
SOURCE = r'''
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <limits>
#include "UiSettingIncrement.h"
#include "MachineInactivity.h"

static unsigned long cases = 0;

static int64_t expected(int64_t value, int increment, unsigned step,
                        int64_t minimum, int64_t maximum) {
    const int64_t sum = value + int64_t(increment) * step;
    if (sum < minimum) return minimum;
    if (sum > maximum) return maximum;
    return sum;
}

static void checkInteger(int32_t value, int increment, uint16_t step,
                         int32_t minimum, int32_t maximum) {
    assert(UiSettingIncrement::integer(value, int8_t(increment), step, minimum, maximum)
           == expected(value, increment, step, minimum, maximum));
    ++cases;
}

static void checkTimeoutQuanta(uint8_t value, int increment) {
    // Owner policy: Off, then 5-minute increments through 360 minutes.
    // The independently fixed range is 0..72, not a production constant.
    assert(MachineInactivity::nextQuanta(value, int8_t(increment))
           == expected(value, increment, 1, 0, 72));
    ++cases;
}

template<class Step>
static void checkReal(float value, int increment, Step step, float lo, float hi) {
    const float sum = value + increment * step; // Original panel expression.
    const float reference = sum < lo ? lo : sum > hi ? hi : sum;
    const float actual = UiSettingIncrement::real(value, int8_t(increment), float(step), lo, hi);
    assert(std::isnan(reference) ? std::isnan(actual) : reference == actual);
    if (!std::isnan(reference)) assert(std::signbit(reference) == std::signbit(actual));
    ++cases;
}

int main() {
    // On AVR int is 16-bit. These formerly overflowed BEFORE the clamp.
    assert(UiSettingIncrement::integer(11000, 127, 200, 0, 11000) == 11000);
    assert(UiSettingIncrement::integer(-12500, -128, 200, -12500, 12500) == -12500);
    for (int increment = -128; increment <= 127; ++increment) {
        for (int32_t value = INT16_MIN; value <= INT16_MAX; ++value)
            checkInteger(value, increment, 200, -12500, 12500);
        for (int value = -128; value <= 255; ++value) {
            checkInteger(value, increment, 1, -70, 0);
            checkInteger(value, increment, 1, 0, 255);
        }
        for (int32_t value : {INT32_MIN, INT32_MIN + 1, int32_t(-10000), int32_t(0),
                              int32_t(10000), INT32_MAX - 1, INT32_MAX})
            for (uint16_t step : {1, 5, 10, 25, 100, 200, 65535}) {
                checkInteger(value, increment, step, -10000, 10000);
                checkInteger(value, increment, step, INT32_MIN, INT32_MAX);
                checkInteger(value, increment, step, 3, -3); // Lower-first ordering.
            }
        // Exhaust the new persisted menu domain and every signed panel increment.
        for (unsigned value = 0; value <= 72; ++value)
            checkTimeoutQuanta(uint8_t(value), increment);
        for (float value : {-1.0f, -0.0f, 0.0f, 0.3f, 1.0f, 2.0f, 6.0f,
                            33.3f, 50.0f, 250.0f, 10000.0f,
                            std::numeric_limits<float>::infinity(),
                            std::numeric_limits<float>::quiet_NaN()}) {
            checkReal(value, increment, 0.05f, 0.05f, 2.0f);
            checkReal(value, increment, 0.1f, 0.3f, 6.0f);
            checkReal(value, increment, 0.1f, 1.0f, 33.3f);
            checkReal(value, increment, 1, 0.0f, 250.0f);
            checkReal(value, increment, 100, 100.0f, 6000.0f);
            checkReal(value, increment, 200, 200.0f, 10000.0f);
        }
    }
    assert(MachineInactivity::nextQuanta(72, 127) == 72);
    assert(MachineInactivity::nextQuanta(1, -1) == 0);
    assert(MachineInactivity::nextQuanta(0, 1) == 1);
    printf("%lu wide integer/timeout-quanta and legacy float menu cases PASS\n", cases);
}
'''

with TemporaryDirectory(prefix="rfx-menu-increment-") as directory:
    work = Path(directory)
    source = work / "increment.cpp"
    source.write_text(SOURCE, encoding="utf-8")
    exe = work / "increment"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra",
                    "-Werror", "-ffp-contract=off", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-I", str(FW), str(source), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
