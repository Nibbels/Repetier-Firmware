#!/usr/bin/env python3
"""Replay actual G4 dispatch/handler using signed decoded fields and a wrapping clock."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

fw = Path(__file__).resolve().parents[1] / "Repetier"
motion = (fw / "GCodeMotion.cpp").read_text()
handler = motion[motion.index("void dwellMilliseconds("):motion.index("void homeAxes(")]
commands = (fw / "Commands.cpp").read_text()
wait_owner = commands[commands.index("void MachineInactivity::WaitOwner::admit()"):commands.index("bool Commands::waitForMotion(")]
dispatch = (fw / "GCodeCommands.cpp").read_text()
case = next(line for line in dispatch.splitlines() if "case 4: dwell(com);" in line)

fixture = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include "GCode.h"
#include "MachineInactivity.h"
#define PSTR(x) x

class GCodeInput {
public:
    static void setFields(GCode& command, bool p, bool s) {
        command.params = GCodeFields::GField |
            (p ? GCodeFields::PField : 0) | (s ? GCodeFields::SField : 0);
    }
};
static_assert(sizeof(((GCode*)nullptr)->P) == 4 && sizeof(((GCode*)nullptr)->S) == 4,
              "G4 inputs must retain their decoded width");

static uint32_t now, tick, firstCheckDelay, seededActivity;
static unsigned drains, reads, visits, errors, injectAt, cases, firstCheckRead;
static bool settled, locked, expectWaitOwner;
namespace Com {
void printErrorFLN(const char* msg) {
    assert(!std::strcmp(msg, "G4: invalid dwell duration"));
    ++errors;
}
}
namespace HAL {
uint32_t timeInMilliseconds() {
    if (++reads == firstCheckRead) now += firstCheckDelay;
    return now;
}
}
namespace Printer {
struct Job { bool emergencyLocked() const { return locked; } } printJob;
MachineInactivity inactivity;
}
#include "wait-owner.inc"
namespace Commands {
enum class MotionWait { QueueAndZ, AllOutputs };
enum class PauseWait { Resume, Cancel };
bool waitForMotion(MotionWait m, PauseWait p) {
    assert(m == MotionWait::QueueAndZ && p == PauseWait::Resume);
    ++drains;
    now += 37; // Dwell begins AFTER drain, never at G4 admission.
    return settled;
}
void checkForPeriodicalActions(FirmwareState state) {
    assert(state == Processing && !locked && visits < 16);
    assert(Printer::inactivity.waitActive() == expectWaitOwner);
    ++visits;
    now += tick;
    if (visits == injectAt) locked = true;
}
}
namespace GCodeCommands {
#include "handler.inc"
void dispatch(GCode* com) {
    switch (com->G) {
#include "dispatch.inc"
    default: assert(false);
    }
}
}
static void reset(uint32_t clock, uint32_t step, uint32_t delay = 0,
                  bool drain = true, unsigned injection = 0, bool active = false) {
    now = clock; tick = step; firstCheckDelay = delay;
    drains = reads = visits = errors = 0;
    settled = drain; locked = false; injectAt = injection;
    expectWaitOwner = active;
    // The real owner adds one admission and one release clock sample.
    firstCheckRead = active ? 3 : 2;
    Printer::inactivity = MachineInactivity{};
    assert(Printer::inactivity.setStepperTimeoutSeconds(1));
    seededActivity = clock - 5000U;
    Printer::inactivity.recordActivity(seededActivity);
}
static void checkOwner(bool refreshed) {
    assert(!Printer::inactivity.waitActive());
    const uint32_t expectedStamp = refreshed ? now : seededActivity;
    assert(!Printer::inactivity.stepperTimeoutExpired(expectedStamp + 1000U));
    assert(Printer::inactivity.stepperTimeoutExpired(expectedStamp + 1001U));
}
static GCode command(bool hasP, int32_t p, bool hasS, int32_t s) {
    GCode c{};
    c.G = 4;
    c.P = p; c.S = s;
    GCodeInput::setFields(c, hasP, hasS);
    return c;
}
static void check(bool hasP, int32_t p, bool hasS, int32_t s, uint32_t clock) {
    // Independent 64-bit oracle: the old valid time interval, without
    // narrowing or overflow. S has precedence even when P is invalid.
    const int64_t duration = hasS ? int64_t(s) * 1000 : (hasP ? int64_t(p) : 0);
    const bool valid = duration >= 0 && duration < 2000000000LL;
    const uint32_t step = valid ? uint32_t(duration / 3 + 1) : 1000000000U;
    for (uint32_t delay : {0U, 1U}) {
        const bool active = valid && duration > 0;
        reset(clock, step, delay, true, 0, active);
        GCode c = command(hasP, p, hasS, s);
        GCodeCommands::dispatch(&c);
        if (!valid) {
            assert(errors == 1 && !drains && !reads && !visits && now == clock);
        } else {
            const unsigned expected = duration < delay ? 0 :
                unsigned((duration - delay) / step + 1);
            assert(!errors && drains == 1 && visits == expected);
            assert(reads == expected + 2 + (active ? 2 : 0) && !locked);
            assert(now == uint32_t(uint64_t(clock) + 37 + delay + uint64_t(expected) * step));
        }
        checkOwner(active);
        ++cases;
    }
}
int main() {
    constexpr int32_t values[] = {
        INT32_MIN, -4294968, -2147484, -1, 0, 1, 2, 10, 100, 999, 1000,
        1999998, 1999999, 2000000, 2000001, 2147483, 2147484, 4294967,
        4294968, 4294969, 1999999998, 1999999999, 2000000000, 2000000001, INT32_MAX
    };
    for (uint32_t clock : {0U, 0x7ffffff0U, 0xfffffff0U, 0xffffffffU}) {
        for (bool hasP : {false, true}) for (bool hasS : {false, true})
            for (int32_t p : values) for (int32_t s : values)
                check(hasP, p, hasS, s, clock);

        // Independent, precise boundary/overshoot and 100-ms output script.
        for (uint32_t d : {0U, 1U, 2U, 100U, 1999999999U}) {
            for (uint32_t step : {d ? d : 1U, d + 1U}) {
                reset(clock, step, 0, true, 0, d != 0);
                GCodeCommands::dwellMilliseconds(d);
                assert(!errors && drains == 1 && visits == d / step + 1);
                checkOwner(d != 0);
                ++cases;
            }
        }
        reset(clock, 1, 0, false);
        GCode c = command(true, 100, false, 0);
        GCodeCommands::dispatch(&c);
        assert(drains == 1 && !reads && !visits && !errors);
        checkOwner(false);
        ++cases;

        // Model the terminal latch after the periodic pump (thermal, transport,
        // motion); real asynchronous M112/thermal/transport paths remain in
        // the independent serial and thermal-emergency-unwind replays.
        for (unsigned n = 1; n <= 11; ++n) {
            reset(clock, 10, 0, true, n, true);
            GCodeCommands::dispatch(&c);
            assert(locked && visits == n && drains == 1 && !errors);
            checkOwner(true);
            ++cases;
        }
    }
    std::printf("G4 actual handler: %u admission, clock and unwind cases passed\n", cases);
}
'''
with TemporaryDirectory(prefix="rfx-gcode-dwell-") as directory:
    build = Path(directory)
    (build / "handler.inc").write_text(handler)
    (build / "wait-owner.inc").write_text(wait_owner)
    (build / "dispatch.inc").write_text(case)
    (build / "replay.cpp").write_text(fixture)
    executable = build / "replay"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-I", str(fw),
                    str(build / "replay.cpp"), "-o", str(executable)], check=True)
    subprocess.run([str(executable)], check=True, timeout=15)
