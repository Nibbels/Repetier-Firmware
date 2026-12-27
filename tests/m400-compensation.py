"""RF2000 Solo M400 must observe an endpoint missed by the periodic mesh tick.

Run real finishMotion, output wait, mesh interpolation, coupled publication,
CMP wait predicate and Z correction steps. Queue progress, periodic scheduler,
extruder readiness, sensor callbacks and GPIO are modeled. No AVR timing.
"""
import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def replay(src):
    def section(name, begin, end):
        text = (src / name).read_text(encoding="utf-8")
        i = text.index(begin)
        return text[i:text.index(end, i + len(begin))]

    assert "case 400: return finishMotion();" in (src / "GCodeCommands.cpp").read_text()
    return "\n".join((
        MODEL,
        section("ZMotion.cpp", "void ZMotion::configureTravel(", "bool ZMotion::correctionDelaysQueue()"),
        section("ZMotion.cpp", "int32_t ZMotion::stepCorrection()", "bool ZMotion::balanceOpposingCorrection("),
        section("Printer.cpp", "bool Printer::needsCMPwait(", "void Printer::beginSenseOffsetSelection()"),
        section("BedMesh.cpp", '#include "BedMeshState.h"', "long getZMeshDepth_CurrentXY("),
        section("BedMesh.cpp", "void recalculateZCompensation(", '#include "BedMeshGrid.h"'),
        '#include "BedMeshProfileGrid.h"',
        section("PrintPause.cpp", "bool PrintPause::acceptsPauseRequest()", "void PrintPause::queueRequest("),
        section("PrintPause.cpp", "void PrintPause::cancelLocked()", "void PrintPause::serviceMotion()"),
        section("Commands.cpp", "void MachineInactivity::WaitOwner::admit()", "void Commands::printCurrentPosition()"),
        section("GCodeMotion.cpp", "void finishMotion()", "void setManualZOffset("),
        TEST,
    ))


MODEL = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
using byte = uint8_t;
#include "ScanGeometry.h"
#include "Commands.h"
#include "MachineInactivity.h"
#include "PrintJob.h"
#include "PrintPause.h"
#include "PrintLayers.h"
#include "BedMesh.h"
#include "BedCompensation.h"
#include "ExtrusionCompensation.h"
#include "ZOffset.h"

static unsigned depth, pumps, pulses, publications;
struct InterruptProtectedBlock {
    bool active = true;
    InterruptProtectedBlock() { ++depth; }
    void unprotect() { if (active) { --depth; active = false; } }
    ~InterruptProtectedBlock() { unprotect(); }
};
namespace HAL { uint32_t timeInMilliseconds() { return pumps; } }
#define INLINE inline
#define LOW 0
namespace Gpio {
static bool direction, upper;
template<int PinNo> struct Pin {
    static bool read() { return PinNo == Z_DIR_PIN ? direction : !(PinNo == Z_MAX_PIN && upper); }
    static void write(bool value) { assert(PinNo == Z_DIR_PIN); direction = value; }
    static void high() { assert(depth && PinNo == Z_STEP_PIN); ++pulses; }
    static void low() { assert(depth && PinNo == Z_STEP_PIN); }
};
}
#include "ZMotion.h"
struct PrintLine {
    static bool queued;
    static bool hasLines() { return queued; }
    static bool directMoveActive() { return false; }
};
bool PrintLine::queued;
namespace Printer {
    PrintJob printJob;
    PrintPause pause;
    MachineInactivity inactivity;
    PrintLayers layers(ZAXIS_STEPS_PER_MM);
    ZOffset zOffset;
    ZMotion zMotion(ZAXIS_STEPS_PER_MM);
    ExtrusionCompensation extrusionCompensation;
    struct { bool readyFor(int mask) { assert(mask == 4); return true; } } motorWake;
    struct {
        int32_t x;
        int32_t nominalStepsLocked(uint8_t axis) { assert(depth == 1); return axis == X_AXIS ? x : 0; }
    } xyMotion;
    struct {
        bool drain() { assert(depth && !PrintLine::queued); return true; }
        void cancelDrain() {}
    } extrusionOutput;
    struct {
        void revokeObservationLocked() { assert(depth); }
        void targetPublishedLocked(int32_t offset) { assert(depth == 1 && !offset); ++publications; }
    } senseOffsetControl;
    float stepsPerMm(uint8_t axis) {
        assert(!depth); // Never interpolate inside the output-wait mask.
        return axis == Z_AXIS ? ZAXIS_STEPS_PER_MM : XYAXIS_STEPS_PER_MM;
    }
    bool needsCMPwait();
}
bool isAnyScanRunning() { return false; }
"""


TEST = r"""
static int32_t endpoint;
static bool abortWait, pauseOnCorrection;
static void correctionStep() {
    InterruptProtectedBlock lock;
    assert(Printer::zMotion.stepCorrection());
    ZMotion::finishPulse();
}

void Commands::checkForPeriodicalActions(FirmwareState state) {
    assert(!depth && Printer::inactivity.waitActive());
    assert(state == (Printer::pause.isPaused() ? Paused : Processing));
    assert(++pumps < 20);
    if (abortWait) {
        InterruptProtectedBlock lock;
        assert(Printer::printJob.beginStop());
    } else if (PrintLine::queued) {
        Printer::xyMotion.x = endpoint;
        PrintLine::queued = false;
    } else if (pauseOnCorrection) {
        assert(Printer::needsCMPwait());
        pauseOnCorrection = false;
        Printer::pause.request(PrintPause::Destination::InPlace);
        assert(Printer::pause.isPaused());
    } else if (state == Paused) {
        // Model the return to Running; no physical parking or reheat here.
        InterruptProtectedBlock lock;
        Printer::pause.cancelLocked();
    } else {
        assert(Printer::needsCMPwait());
        correctionStep();
    }
    // No compensation tick is due before M400 would normally return.
}

static void check(int32_t x, int motor, bool queued, unsigned steps) {
    const unsigned pausePumps = pauseOnCorrection ? 2 : 0;
    endpoint = x;
    PrintLine::queued = queued;
    if (!queued) Printer::xyMotion.x = x;
    pumps = pulses = 0;
    finishMotion();
    auto& z = Printer::zMotion;
    if (z.motorSteps() != motor)
        std::fprintf(stderr, "M400 X=%ld nominal=%ld target=%ld motor=%ld expected=%d\n",
            long(x), long(z.nominalSteps()), long(z.correctionTarget()), long(z.motorSteps()), motor);
    assert(z.nominalSteps() == 256 && z.motorSteps() == motor);
    assert(!PrintLine::queued && !Printer::needsCMPwait() && !depth);
    assert(!Printer::pause.isPaused() && !pauseOnCorrection);
    assert(!Printer::inactivity.waitActive() && pulses == steps && pumps == unsigned(queued)+steps+pausePumps);
}

int main() {
    // Measured front cell: depth 0 at X15 and 8 at X35, Y below the first row.
    const uint16_t grid[] = {15, 35, 30, 50, 0, 1, 8, 9};
    assert(workingMesh.begin({1, 2, 2, {0, 0}}));
    for (unsigned i = 0; i < 8; ++i) assert(workingMesh.word(i, grid[i]));
    assert(workingMesh.finish());
    workingMesh.publishVerifiedGeometry(1);
    assert(getZMeshDepth(5332, 0) == -7 && getZMeshDepth(5333, 0) == -8);
    auto& z = Printer::zMotion;
    z.configureTravel(ZAXIS_STEPS_PER_MM, Z_MAX_LENGTH);
    z.setHomed(true);
    z.setNominalSteps(256);
    z.setMotorReference(256);
    z.enableCompensation();
    Printer::xyMotion.x = 5332;
    recalculateZCompensation();
    assert(z.correctionTarget() == -7);
    for (int i = 0; i < 7; ++i) correctionStep();
    assert(z.motorSteps() == 249 && !Printer::needsCMPwait());

    check(5333, 248, true, 1);   // Final queued X step after the last tick.
    check(5333, 248, false, 0);  // Repeated barrier.
    check(5332, 249, false, 1);  // Queue already empty on entry.
    check(5333, 248, false, 1);
    Gpio::upper = true;
    check(5332, 248, true, 0);   // Keep the existing limit-aware wait.
    assert(z.correctionTarget() == -7);
    Gpio::upper = false;
    check(5332, 249, false, 1);
    check(2285, 256, true, 7);   // Full correction must settle.

    pauseOnCorrection = true;
    check(5333, 248, true, 8);
    check(2285, 256, false, 8);

    const auto count = publications;
    z.disableCompensationLocked();
    check(5333, 256, true, 0);
    assert(!z.correctionTarget() && publications == count);
    z.enableCompensation();
    Printer::printJob.admitPrintMotion();
    PrintLine::queued = abortWait = true;
    pumps = 0;
    finishMotion();
    assert(Printer::printJob.commandsBlocked() && PrintLine::queued && pumps == 1);
    assert(!depth && !Printer::inactivity.waitActive() && publications == count);
    // Fresh post-home state, no interpolation tick since enabling compensation.
    Printer::printJob = PrintJob{};
    PrintLine::queued = abortWait = false;
    Printer::xyMotion.x = 0;
    z.setNominalSteps(0);
    z.setMotorReference(0);
    assert(z.isHomed() && z.compensationEnabled() && z.correctionCleared());
    for (unsigned want : {13u, 0u}) {
        pumps = pulses = 0;
        finishMotion();
        assert(z.nominalSteps() == 0 && z.correctionTarget() == 13 && z.motorSteps() == 13);
        assert(pulses == want && pumps == want && !Printer::needsCMPwait());
        assert(!depth && !Printer::inactivity.waitActive());
    }

    // The initial drain succeeds. Only the newly published target needs a wait.
    Printer::xyMotion.x = 5333;
    Printer::printJob.admitPrintMotion();
    assert(!Printer::needsCMPwait());
    const auto beforeStop = publications;
    abortWait = true;
    pumps = pulses = 0;
    finishMotion();
    assert(Printer::printJob.commandsBlocked() && pumps == 1 && !pulses);
    assert(z.correctionTarget() == 5 && z.motorSteps() == 13 && publications == beforeStop+1);
    assert(!depth && !Printer::inactivity.waitActive());
    std::puts("RF2000 Solo M400 endpoint, reverse, limits, disabled CMP, pause, home and both stops PASS");
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1] / "Repetier")
    src = parser.parse_args().source
    with TemporaryDirectory(prefix="m400-") as directory:
        cpp = Path(directory) / "check.cpp"
        exe = cpp.with_suffix("")
        cpp.write_text(replay(src), encoding="utf-8")
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-D__AVR_ATmega2560__", "-DMOTHERBOARD=DEVICE_TYPE_RF2000", "-DNUM_EXTRUDER=1",
                        "-I", str(src), str(cpp), "-o", str(exe)], check=True)
        subprocess.run([exe], check=True, timeout=10)


if __name__ == "__main__":
    main()
