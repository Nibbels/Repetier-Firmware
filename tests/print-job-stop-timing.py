#!/usr/bin/env python3
"""Actual-source CU-023: stop admission, drain clock and terminal invariants."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"

def main():
    # Keep a complete tracked-source inventory in the canonical host log.
    result = subprocess.run(
        ["git", "grep", "-n", "-E", "beginStop|finishStop|phaseSince_",
         "--", "Repetier", "tests", "tools", ".github"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    for line in result.stdout.splitlines():
        if line.startswith("tests/print-job-stop-timing.py:"):
            continue
        print(line)
        if line.startswith("Repetier/") and re.search(r"\bbeginStop\s*\(", line):
            assert re.search(r"\bbeginStop\s*\(\s*\)", line), line

    job = (FW / "PrintJob.cpp").read_text()
    job = job[job.index("PrintJob Printer::printJob;"):job.index("// Shared foreground admission:")]
    printer = (FW / "Printer.cpp").read_text()
    start = printer.index("void Printer::stopPrint()")
    admission = printer[start:printer.index("\nvoid Printer::finishPrintStop()", start)]
    fixture = r'''
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "PrintJob.h"
namespace ThermalEmergency { void releaseStopReport(){} }

static bool irq, queued, direct, settled;
static uint32_t clockNow;
static unsigned reads, rx, finishes, idleCancels, pauseCancels, directStops;
static unsigned heaterRevokes, bedOff, hotendOff, scans, reports, allowances, outputs;

struct InterruptProtectedBlock {
    bool saved = irq;
    InterruptProtectedBlock() { irq = false; }
    ~InterruptProtectedBlock() { irq = saved; }
    void unprotect() { irq = saved; }
};
namespace HAL {
    uint32_t timeInMilliseconds() { assert(!irq); ++reads; return clockNow; }
    void revokeAllHeaters() { assert(irq && !bedOff && !hotendOff); ++heaterRevokes; }
}
namespace GCodeInput { void readFromSerial() { ++rx; } }
namespace PrintLine {
    bool hasLines() { return queued; }
    bool directMoveActive() { return direct; }
    void stopDirectMove() { assert(!irq && direct); ++directStops; }
}
namespace ExtrusionOutput { enum class Inhibit { PrintStop }; }
namespace Printer {
    extern PrintJob printJob;
    // Settings/minimum reset is covered jointly by task0043-job-boundary.
    void beginSenseOffsetSelection(){assert(!irq&&printJob.stopBraking());}

    struct Idle {
        void cancel() { assert(!irq); ++idleCancels; }
    } idleStatus;
    struct Pause {
        void cancel() { assert(irq); ++pauseCancels; }
    } pause;
    struct Output {
        void allow(ExtrusionOutput::Inhibit) { assert(!irq); ++allowances; }
    } extrusionOutput;
    bool isAnyTempsensorDefect() { return false; }
    void stopForThermalFault() { assert(false); }
    void stopPrint();
    // The full physical stop tail is covered by the existing firmware
    // replays. Here the settled gate is controllable and the real phase
    // transition receives the same clock snapshot as finishPrintStop().
    void finishPrintStop() {
        ++finishes;
        if (settled) {
            InterruptProtectedBlock lock;
            assert(printJob.finishStop(HAL::timeInMilliseconds()));
        }
    }
}
namespace Extruder {
    void setHeatedBedTemperature(int t) { assert(irq && t == 0 && heaterRevokes == 1); ++bedOff; }
    void setTemperatureForAllExtruders(int t) { assert(irq && t == 0 && heaterRevokes == 1); ++hotendOff; }
}
void discardScans() { ++scans; }
#define PSTR(s) (s)
namespace Com {
    void printFLN(const char* s) {
        assert(std::strcmp(s, "Stop complete") == 0);
        ++reports;
    }
}
void PrintJob::runCompletion(bool) { assert(false); }
void PrintJob::presentObject(bool errors) {
    assert(!errors && irq && presenting() && hostCommandsBlocked());
    ++outputs;
    leaveCompletion();
}
'''
    checks = r'''
static void reset() {
    Printer::printJob = PrintJob{};

    irq = true;
    queued = direct = settled = false;
    reads = rx = finishes = idleCancels = pauseCancels = directStops = 0;
    heaterRevokes = bedOff = hotendOff = scans = reports = allowances = outputs = 0;
}
static void service(uint32_t t) {
    clockNow = t;
    Printer::printJob.service(t);
    assert(irq);
}
static void start(uint32_t begin, bool directAtAdmission) {
    auto& j = Printer::printJob;
    clockNow = begin;
    Printer::stopPrint(); // idle: reject before any clock read or side effect
    assert(j.isIdle() && reads == 0 && finishes == 0 && irq);
    assert(!heaterRevokes && !bedOff && !hotendOff);
    j.admitPrintMotion();
    direct = directAtAdmission;
    Printer::stopPrint();
    assert(j.stopBraking() && j.isBusy() && j.commandsBlocked() && irq);
    assert(reads == 0 && idleCancels == 1 && pauseCancels == 1 && finishes == 1);
    assert(directStops == unsigned(directAtAdmission));
    // Revocation and target-off precede the end of physical braking,
    // independently of the wrap-safe host drain/output clocks.
    assert(heaterRevokes == 1 && bedOff == 1 && hotendOff == 1);
    // Physical deceleration is not modeled; the independent settled gate
    // stays false until endBrake explicitly admits finishPrintStop.
    direct = false;
    clockNow = begin + 1;
    Printer::stopPrint(); // reentrant/stale stop admission cannot restart it
    assert(reads == 0 && finishes == 1 && idleCancels == 1 && pauseCancels == 1);
    assert(heaterRevokes == 1 && bedOff == 1 && hotendOff == 1);
}
static void endBrake(uint32_t finish) {
    auto& j = Printer::printJob;
    for (uint32_t delta : {0u, 1u, 2000u, 2001u, 0x7fffffffu, 0x80000000u, 0xffffffffu}) {
        service(finish + delta);
        j.servicePendingOutput(finish + delta);
        assert(j.stopBraking() && !reports && !outputs && !allowances && !reads);
    }
    assert(finishes == 8 && rx == 7);
    settled = true;
    service(finish);
    settled = false;
    assert(!j.stopBraking() && j.isBusy() && j.commandsBlocked());
    assert(finishes == 9 && rx == 8 && reads == 1);
}
static void completeDrain(uint32_t finish, unsigned mode) {
    auto& j = Printer::printJob;
    for (uint32_t dt : {0u, 1999u, 2000u}) {
        service(finish + dt);
        j.servicePendingOutput(finish + dt);
        assert(j.isBusy() && !reports && !outputs);
    }
    uint32_t reportTime = finish + 2001u;
    if (mode) {
        queued = mode == 1;
        direct = mode == 2;
        service(reportTime);
        assert(!reports && j.isBusy());
        queued = direct = false;
        service(reportTime + 2000u);
        assert(!reports && j.isBusy());
        reportTime += 2001u;
    }
    service(reportTime);
    assert(!j.isBusy() && j.commandsBlocked());
    assert(heaterRevokes == 1 && bedOff == 1 && hotendOff == 1 && scans == 1 && reports == 1 && !outputs);
    // A prior foreground service may not release the output inhibit.
    service(reportTime + 1001u);
    service(reportTime + 2000u);
    assert(!outputs && !allowances);
    j.servicePendingOutput(reportTime + 999u);
    j.servicePendingOutput(reportTime + 1000u);
    assert(!outputs && !allowances);
    const PrintJob healthy=j; assert(j.beginMechanicalStop());
    j.servicePendingOutput(reportTime + 1001u);
    assert(!outputs);
    j=healthy;
    j.servicePendingOutput(reportTime + 1001u);
    assert(outputs == 1 && allowances == 1 && j.isIdle() && !j.commandsBlocked());
    j.servicePendingOutput(reportTime + 1002u);
    assert(outputs == 1 && allowances == 1 && reads == 1 && irq);
}
static void emergency(uint32_t begin, uint32_t finish, unsigned phase, unsigned kind) {
    reset();
    start(begin, false);
    auto& j = Printer::printJob;
    if (phase > 0) endBrake(finish);
    if (phase > 1) service(finish + 2001u);
    const unsigned previousReports = reports, previousRx = rx, previousReads = reads;
    if (kind == 0) {
        assert(j.beginMotionEmergency());
        assert(j.finishMotionEmergency());
        assert(!j.beginThermalEmergency() && j.thermalEmergency());
    } else if (kind == 1) {
        assert(j.beginTransportEmergency());
    } else {
        assert(j.beginThermalEmergency());
    }
    assert(j.emergencyLocked() && j.commandsBlocked());
    assert(!j.finishStop(finish + 7u));
    Printer::stopPrint();
    service(finish + 3002u);
    j.servicePendingOutput(finish + 3002u);
    assert(reports == previousReports && rx == previousRx && reads == previousReads);
    assert(!outputs && !allowances && irq);
}
int main() {
    unsigned normal = 0, terminal = 0;
    const std::array<uint32_t, 9> starts{{0,1,999,2000,0x7fffffff,0x80000000,0xfffff000,0xfffffffe,0xffffffff}};
    const std::array<uint32_t, 7> finishesAt{{0,1,2000,0x7fffffff,0x80000000,0xfffff800,0xffffffff}};
    for (uint32_t begin : starts) for (uint32_t finish : finishesAt) {
        for (unsigned mode = 0; mode < 3; ++mode) {
            reset(); start(begin, mode == 2); endBrake(finish); completeDrain(finish, mode); ++normal;
        }
        for (unsigned phase = 0; phase < 3; ++phase)
            for (unsigned kind = 0; kind < 3; ++kind) {
                emergency(begin, finish, phase, kind); ++terminal;
            }
    }
    std::printf("CU-023 actual stop admission/PrintJob PASS: %u normal/drain + %u terminal = %u\n",
                normal, terminal, normal + terminal);
}
'''
    with TemporaryDirectory(prefix="rfx-print-job-timing-") as directory:
        cpp = Path(directory) / "job.cpp"
        exe = Path(directory) / "job"
        cpp.write_text(fixture + "\n" + job + "\n" + admission + "\n" + checks)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(FW),
                        str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)

if __name__ == "__main__":
    main()
