#!/usr/bin/env python3
"""Replay the actual RMath arithmetic with the pre-cleanup expressions as oracles."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"
SOURCE = r'''
#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>
#include <initializer_list>
#include <type_traits>
#include "RMathBounds.h"

// Independent frozen expressions: evaluate only side-effect-free operands.
#define LEGACY_ABSOLUTE(x) ((x) > 0 ? (x) : -(x))
#define LEGACY_CLAMP(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))

template<class T>
void checkAbsolute(T value) {
    static_assert(std::is_same<decltype(RMath::absolute(value)),
                  typename std::decay<decltype(LEGACY_ABSOLUTE(value))>::type>::value, "absolute result type");
    assert(RMath::absolute(value) == LEGACY_ABSOLUTE(value));
}

template<class T, class L, class H>
void checkClamp(T value, L lower, H upper) {
    static_assert(std::is_same<decltype(RMath::clamp(value, lower, upper)),
                  typename std::decay<decltype(LEGACY_CLAMP(value, lower, upper))>::type>::value, "clamp result type");
    assert(RMath::clamp(value, lower, upper) == LEGACY_CLAMP(value, lower, upper));
}

void checkFloat(float actual, float expected) {
    assert(std::isnan(expected) ? std::isnan(actual) : actual == expected);
    assert(std::signbit(actual) == std::signbit(expected));
}

int main() {
    static_assert(RMath::absolute(-7) == 7, "constexpr");
    static_assert(RMath::clamp(7, 1, 5) == 5, "constexpr");
    static_assert(std::is_same<decltype(RMath::absolute(uint8_t{})), int>::value, "narrow promotion");
    static_assert(std::is_same<decltype(RMath::clamp(uint8_t{}, uint8_t{}, uint8_t{})), uint8_t>::value, "same narrow type");
    static_assert(std::is_same<decltype(RMath::clamp(uint8_t{}, 0, 255)), int>::value, "mixed narrow promotion");

    for (int32_t i = -32768; i <= 32767; ++i) {
        // Widened pressure samples must include INT16_MIN on every target.
        checkAbsolute(i);
        if (i != -32768) checkAbsolute(static_cast<int16_t>(i));
        checkClamp(i, -10000, 10000);
        checkClamp(i, int16_t(-250), int16_t(250));
    }
    for (unsigned i = 0; i <= 255; ++i) {
        const uint8_t value = static_cast<uint8_t>(i);
        checkAbsolute(value);
        checkClamp(value, 10, 30);
        checkClamp(value, uint8_t(10), uint8_t(30));
    }
    for (int32_t value : {INT32_MIN, int32_t(-1), int32_t(0), int32_t(1), INT32_MAX}) {
        checkClamp(value, 0, 255);
        if (value != INT32_MIN) checkAbsolute(value);
    }
    for (int value = -5; value <= 5; ++value)
        checkClamp(value, 3, -3); // legacy lower-first ordering

    const float nan = std::numeric_limits<float>::quiet_NaN();
    const float inf = std::numeric_limits<float>::infinity();
    for (float value : {-inf, -3.25f, -0.0f, 0.0f, 0.25f, 3.25f, inf, nan, -nan}) {
        checkFloat(RMath::absolute(value), LEGACY_ABSOLUTE(value));
        checkFloat(RMath::clamp(value, -1.0f, 1.0f), LEGACY_CLAMP(value, -1.0f, 1.0f));
        checkFloat(RMath::clamp(value, nan, 1.0f), LEGACY_CLAMP(value, nan, 1.0f));
        checkFloat(RMath::clamp(value, -1.0f, nan), LEGACY_CLAMP(value, -1.0f, nan));
        checkFloat(RMath::clamp(value, 0, 255), LEGACY_CLAMP(value, 0, 255));
    }

    int values = 0, lowers = 0, uppers = 0;
    auto value = [&]() { ++values; return 13; };
    auto lower = [&]() { ++lowers; return 0; };
    auto upper = [&]() { ++uppers; return 10; };
    assert(RMath::absolute(value()) == 13 && values == 1);
    values = 0;
    assert(RMath::clamp(value(), lower(), upper()) == 10);
    assert(values == 1 && lowers == 1 && uppers == 1);
}
'''

# The complete host suite picks up tests/*.py automatically. The four AVR
# builds separately exercise the same functions with native int/long widths.
with TemporaryDirectory(prefix="rfx-rmath-bounds-") as directory:
    work = Path(directory)
    source = work / "bounds.cpp"
    source.write_text(SOURCE)
    exe = work / "bounds"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-I", str(FW),
                    str(source), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
    print("RMath macro-equivalence, return types, float signs and once-evaluation PASS")
