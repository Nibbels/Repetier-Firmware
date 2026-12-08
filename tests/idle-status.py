#!/usr/bin/env python3
"""CU-016: actual-source Ready and inactivity policy, including future schedules."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"

def git_grep(pattern, *paths):
    result = subprocess.run(
        ["git", "grep", "-n", "-E", pattern, "--", *paths],
        cwd=ROOT, text=True, capture_output=True,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)
    return result.stdout.splitlines()

def main():
    # Inventory from the actual checked-out candidate, including conditional
    # production code and maintained source extractors, not default-branch search.
    hits = git_grep(r"IdleStatus|idleStatus|MINIMAL_IDLE_TIME", "Repetier", "tests", "tools", ".github")
    for hit in hits:
        if not hit.startswith("tests/idle-status.py:"):
            print(hit)
    assert not git_grep(r"\bMINIMAL_IDLE_TIME\b", "Repetier")
    consumers = git_grep(r"idleStatus[[:space:]]*\.[[:space:]]*poll[[:space:]]*\(", "Repetier")
    assert len(consumers) == 1 and consumers[0].startswith("Repetier/RF.cpp:"), consumers
    idle = (FW / "IdleStatus.cpp").read_text()
    idle = idle[idle.index("void IdleStatus::schedule("):]
    rf = (FW / "RF.cpp").read_text()
    standby = rf[rf.index("void handleStartStandby("):rf.index("\nstatic __attribute__((noinline)) void servicePrintFeatures(", rf.index("void handleStartStandby("))]
    fixture = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include "IdleStatus.h"
#include "MachineInactivity.h"
#include "PrintJob.h"

using millis_t = uint32_t;
bool interruptsEnabled = true;
struct InterruptProtectedBlock {
    bool previous = interruptsEnabled;
    InterruptProtectedBlock() { interruptsEnabled = false; }
    ~InterruptProtectedBlock() { interruptsEnabled = previous; }
};
static uint32_t clockMs;
static unsigned ready, everythingOff, motorOff, fanOff, clearOff, fanService, clockReads;
static bool queued, direct, paused, pauseBlocks, startActive, disabled;
namespace HAL { millis_t timeInMilliseconds() { ++clockReads; return clockMs; } }
namespace CaseFan { void service() { ++fanService; } }
namespace PrintLine {
    bool hasLines() { return queued; }
    bool directMoveActive() { return direct; }
}
namespace Commands {
    void setFanSpeed(uint8_t speed) { assert(speed == 0); ++fanOff; }
}
namespace Printer {
    IdleStatus idleStatus;
    MachineInactivity inactivity(600, 900);
    PrintJob printJob;
    struct Pause {
        bool isPaused() const { return paused; }
        bool blocksCalibration() const { return pauseBlocks; }
    } pause;
    struct StartLine { bool active() const { return startActive; } } startLine;
    void switchEverythingOff() { ++everythingOff; }
    void setAllSwitchedOff(bool value) { assert(!value); ++clearOff; }
    bool areAllSteppersDisabled() { return disabled; }
    void disableAllSteppersNow() { ++motorOff; disabled = true; }
}
void showIdle() { ++ready; }
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
#define MOTHERBOARD (CASE_FAN ? DEVICE_TYPE_RF2000 : 1)
#define X45_IS_CASE_FAN CASE_FAN
'''
    checks = r'''
static void reset(uint32_t activity = 0) {
    Printer::idleStatus.cancel();
    Printer::inactivity = MachineInactivity(600, 900);
    Printer::inactivity.recordActivity(activity);
    Printer::printJob = PrintJob();
    ready = everythingOff = motorOff = fanOff = clearOff = fanService = clockReads = 0;
    queued = direct = paused = pauseBlocks = startActive = disabled = false;
    interruptsEnabled = true;
}
static void tick(uint32_t now) {
    const auto previousFan = fanService;
    clockMs = now;
    handleStartStandby(now);
    assert(interruptsEnabled);
    assert(fanService == previousFan + CASE_FAN);
}
int main() {
    using T = IdleStatus::Transition;
    IdleStatus idle;
    idle.schedule(1000);
    assert(idle.poll(999) == T::Deferred);
    assert(idle.poll(1000) == T::Waiting);
    assert(idle.poll(1499) == T::Waiting);
    assert(idle.poll(1500) == T::Waiting);
    assert(idle.poll(1501) == T::Ready);
    assert(idle.poll(1502) == T::Waiting);
    idle.schedule(1000);
    idle.schedule(2000);
    assert(idle.poll(1999) == T::Deferred);
    idle.cancel();
    assert(idle.poll(3000) == T::Waiting);
    idle.schedule(UINT32_MAX - 200);
    assert(idle.poll(299) == T::Waiting);
    assert(idle.poll(300) == T::Ready);
    interruptsEnabled = false;
    idle.schedule(0);
    assert(!interruptsEnabled && idle.poll(UINT32_MAX) == T::Deferred);
    assert(!interruptsEnabled && idle.poll(501) == T::Ready);
    assert(!interruptsEnabled);

    reset();
    Printer::idleStatus.schedule(0);
    tick(499); tick(500);
    assert(ready == 0 && clockReads == 2 && clearOff == 2);
    tick(501);
    assert(ready == 1 && clockReads == 3 && motorOff == 0);
    tick(600); assert(motorOff == 0);
    tick(601); assert(motorOff == 1 && fanOff == 1);
    tick(900); assert(everythingOff == 0);
    tick(901); assert(everythingOff == 1 && motorOff == 1);

    // M190, preheat, scan/PID/pause notifications: the old early return
    // skips even expired timeouts and busy activity recording before startAt.
    for (uint32_t start : {5000u, 10000u, 30000u}) {
        reset();
        Printer::idleStatus.schedule(start);
        queued = true; tick(700);
        queued = false; tick(start - 1);
        assert(clockReads == 0 && motorOff == 0 && everythingOff == 0 && ready == 0);
        tick(start); // elapsed 0: inactivity resumes, Ready still waits
        assert(clockReads == 1 && motorOff == 1 && everythingOff == 1 && ready == 0);
        tick(start + 500); assert(ready == 0);
        tick(start + 501); assert(ready == 1);
    }

    // Cancel releases the gate; reschedule changes the future start.
    reset();
    Printer::idleStatus.schedule(10000);
    Printer::idleStatus.cancel();
    tick(901);
    assert(clockReads == 1 && everythingOff == 1 && motorOff == 1 && ready == 0);
    reset();
    Printer::idleStatus.schedule(10000);
    Printer::idleStatus.schedule(1000);
    tick(999); assert(clockReads == 0);
    tick(1000); assert(clockReads == 1 && everythingOff == 1 && ready == 0);

    // Queue/direct work records fresh activity; Ready while moving is
    // consumed without a display change, as in the pre-cleanup behavior.
    for (bool queue : {false, true}) {
        reset();
        Printer::idleStatus.schedule(0);
        queued = queue; direct = !queue;
        tick(501);
        assert(ready == 0 && motorOff == 0 && everythingOff == 0);
        queued = direct = false;
        tick(1101); assert(motorOff == 0 && ready == 0);
        tick(1102); assert(motorOff == 1 && ready == 0);
        tick(1401); assert(everythingOff == 0);
        tick(1402); assert(everythingOff == 1);
    }
    reset();
    Printer::printJob.admitPrintMotion();
    Printer::idleStatus.schedule(0);
    tick(500); assert(Printer::printJob.isPrinting() && ready == 0);
    tick(501); assert(Printer::printJob.isIdle() && ready == 1);

    // Pause/startline bypass the deferred-status gate, not inactivity.
    reset();
    paused = pauseBlocks = true;
    Printer::idleStatus.schedule(10000);
    tick(1000);
    assert(clockReads == 1 && ready == 0 && motorOff == 0);
    paused = pauseBlocks = false;
    tick(1001); assert(clockReads == 1);
    reset();
    startActive = true;
    Printer::printJob.admitPrintMotion();
    Printer::idleStatus.schedule(10000);
    tick(1000);
    assert(clockReads == 1 && ready == 0 && everythingOff == 0 && motorOff == 0);
    startActive = false;
    tick(1001); assert(clockReads == 1 && Printer::printJob.isPrinting());

    // Across clock wrap, both status and inactivity preserve strict >.
    reset(UINT32_MAX - 200);
    Printer::idleStatus.schedule(UINT32_MAX - 200);
    tick(299); assert(ready == 0);
    tick(300); assert(ready == 1);
    tick(399); assert(motorOff == 0);
    tick(400); assert(motorOff == 1);
    tick(699); assert(everythingOff == 0);
    tick(700); assert(everythingOff == 1);

    // Fresh clock reading after the preceding service, not sampled uTime.
    reset();
    clockMs = 901;
    handleStartStandby(1);
    assert(clockReads == 1 && motorOff == 1 && everythingOff == 1);
    std::puts("CU-016 actual-source Ready/inactivity policy PASS");
}
'''
    with TemporaryDirectory(prefix="rfx-idle-status-") as directory:
        source = Path(directory) / "idle.cpp"
        exe = Path(directory) / "idle"
        source.write_text("#include <initializer_list>\n" + fixture + "\n" + idle + "\n" + standby + "\n" + checks)
        for case_fan in (0, 1):
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", "-I", str(FW),
                            "-DCASE_FAN=" + str(case_fan), str(source), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
if __name__ == "__main__":
    main()
