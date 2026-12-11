#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <initializer_list>

#include "Constants.h"
#include "RMathBounds.h"

enum { Z_MIN_PIN, Z_MAX_PIN, Z_DIR_PIN, Z_STEP_PIN };
constexpr bool INVERT_Z_DIR = false, LOW = false, HIGH = true;
constexpr float Z_ENDSTOP_DRIVE_OVER = 0.25f;
constexpr uint16_t XYZ_STEPPER_HIGH_DELAY = 100, XYZ_STEPPER_LOW_DELAY = 100;
#define INLINE inline
#define PSTR(text) (text)
#define UI_STATUS_UPD(text) ((void)(text))

namespace {
bool interruptsEnabled = true;
bool stepHigh = false, positive = true;
int32_t motorPosition = 0, minContact = 0, maxContact = 1000;
int pulseCount = 0, waitedMs = 0;
bool tickDuringScan = false;
int cancelAtPulses = 0;
int lastServicePulse = 0;

class InterruptProtectedBlock {
    const bool previous_ = interruptsEnabled;

public:
    InterruptProtectedBlock() { interruptsEnabled = false; }
    ~InterruptProtectedBlock() { unprotect(); }
    void unprotect() { interruptsEnabled = previous_; }
};

bool READ(int pin) {
    if (pin == Z_DIR_PIN)
        return positive;
    if (pin == Z_MIN_PIN)
        return motorPosition > minContact;
    assert(pin == Z_MAX_PIN);
    return motorPosition < maxContact;
}

void WRITE(int pin, bool high) {
    if (pin == Z_DIR_PIN) {
        assert(!stepHigh);
        positive = high;
        return;
    }
    assert(pin == Z_STEP_PIN);
    if (high) {
        assert(!stepHigh);
        motorPosition += positive ? 1 : -1;
        pulseCount++;
    }
    stepHigh = high;
}
}

namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { WRITE(Number,value); }
    static void high() { write(true); }
    static void low() { write(false); }
    static bool read() { return READ(Number); }
};
}
namespace GCodeInput {
unsigned emergencyVisits = 0;
void serviceEmergencyInput() { assert(interruptsEnabled); ++emergencyVisits; }
}

namespace HAL {
void allowInterrupts() { interruptsEnabled = true; }
void forbidInterrupts() { interruptsEnabled = false; }
void delayMilliseconds(int milliseconds);
void delayMicroseconds(int microseconds);
}

#include "MotorWake.h"
MotorWake motorWake;
#include "ZMotion.h"
#include "CalibrationScan.h"
#include "BedCompensation.h"
#include "ExtrusionCompensation.h"
#include "PrintLayers.h"
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX = 11000;
#include "SenseOffsetControl.h"

namespace Printer {
SenseOffsetControl senseOffsetControl{180};
ZMotion zMotion(100.0f);
ExtrusionCompensation extrusionCompensation;
PrintLayers layers(100.0f);
struct { int32_t nominalStepsLocked(int) const { return 0; } } xyMotion;
struct { int32_t steps=0; int32_t effectiveSteps() const { return steps; } } zOffset;
struct {
    bool digitZEnabled() const { return false; }
    float filteredDigits() const { return 0; }
} digitCompensation;
float stepsPerMm(int) { return 100.0f; }
// This fixture has no E motion; the common E-owner replay covers debt.
struct { bool nominalDebtLocked() const { return false; } bool blocked() const { return false; } } extrusionOutput;
bool blockAll = false;
bool allAxesHomed = true;
bool meshAvailable = true;
bool scanRunning = false;
bool unlocked = true;
bool movementUnlocked() { return unlocked; }
bool areAxisHomed() { return allAxesHomed && zMotion.isHomed(); }
bool bedMeshAvailable() { return meshAvailable; }
bool isAnyScanRunning() { return scanRunning; }
void enableCMPnow();
struct { bool blocked=false; bool commandsBlocked() const { return blocked; } bool emergencyLocked() const { return blocked; } } printJob;
bool isAxisHomed(uint8_t axis) { assert(axis==Z_AXIS); return zMotion.isHomed(); }
bool needsCMPwait();
void disableCMPnow(bool wait);
// Observer boundary only: this replay owns physical Z accounting. The joint
// minimum-reset replay replaces this boundary with the actual lifecycle owner.
void loseSenseOffsetReferenceLocked() { assert(!interruptsEnabled); }
}

struct StepExecutor {
    static constexpr uint8_t stepsPerTimerCall = 1;
    static bool ensureMotorsReady(uint8_t mask) { assert(motorWake.readyFor(mask)); return true; }
    static void stepSlowedZCompensation();
    static bool needCmpWait();
};

constexpr int Processing = 0, Calibrating = 1;
ScanSession scanSession;
unsigned thermalVisits = 0, gaugeVisits = 0;
struct Commands {
    static bool serviceTemperatureTick() { assert(interruptsEnabled); ++thermalVisits; return false; }
    static void serviceStrainGauge() { assert(interruptsEnabled); ++gaugeVisits; }
    static void checkForPeriodicalActions(int state) {
        if (state == Calibrating) {
            assert(!stepHigh && pulseCount - lastServicePulse <= 16);
            lastServicePulse = pulseCount;
            if (cancelAtPulses && pulseCount >= cancelAtPulses)
                scanSession.requestAbort(ScanAbort::Canceled);
        }
        HAL::delayMilliseconds(1);
    }
};
struct Com { static void printFLN(const char*) {} };

enum class GuardedMoveStatus : uint8_t { Denied, Cancelled, Limit, SwitchReached, PositionReached };
struct GuardedMoveResult { GuardedMoveStatus status; int32_t positionSteps; };
struct PrintLine {
    static GuardedMoveResult runScanMove(int32_t nSteps, bool emergencyRetreat);
};
static bool moveZ(int32_t nSteps, bool emergencyRetreat = false);

bool bedMeshAvailable() { return Printer::meshAvailable; }
static bool profileReady=true;
bool bedCalibrationReady() { return profileReady; }
int32_t bedMeshHighestZSteps() { return 100; }
int16_t bedMeshLowestZSteps() { return 0; }
bool disableDuringMeshRead = false;
static int32_t getZMeshShape(int32_t, int32_t);

#include "z-motion-firmware.inc"

static int32_t getZMeshShape(int32_t, int32_t) {
    if (disableDuringMeshRead) {
        assert(interruptsEnabled);
        InterruptProtectedBlock queuedTask;
        Printer::disableCMPnow();
        assert(!interruptsEnabled);
    }
    return -100; // relative to the calibrated top at +100 steps
}

namespace {
using Printer::zMotion;
using Path = ZMotion::Path;

void tick() {
    InterruptProtectedBlock lock;
    StepExecutor::stepSlowedZCompensation();
    assert(!stepHigh && zMotion.motorSteps() == motorPosition);
}

void settleCorrection() {
    for (int i = 0; i < 600; ++i)
        tick();
}

void reset(int32_t position, bool homed = true) {
    motorWake.reset();
    motorWake.afterAsserted(4,0);
    motorWake.service(27);
    zMotion.configureTravel(100.0f, 10.0f);
    zMotion.setMotorReference(position);
    zMotion.setNominalSteps(position);
    zMotion.resetDirectPosition();
    zMotion.clearScanAndCorrection();
    zMotion.setHomed(false);
    zMotion.setHomed(homed);
    motorPosition = position;
    minContact = 0;
    maxContact = 1000;
    pulseCount = waitedMs = lastServicePulse = cancelAtPulses = 0;
    Printer::blockAll = Printer::printJob.blocked = false;
    profileReady=true;
    Printer::zOffset.steps=100;
    Printer::allAxesHomed = Printer::meshAvailable = true;
    Printer::scanRunning = false;
    Printer::unlocked = true;
    zMotion.enableCompensation();
    scanSession.reset();
    scanSession.armRetries(2);
    positive = true; // test pin state, not a second production owner
}

bool step(Path path, int8_t direction) {
    InterruptProtectedBlock lock;
    const bool continuing = zMotion.stepPath(path, direction);
    assert(!interruptsEnabled);
    ZMotion::finishPulse();
    assert(zMotion.motorSteps() == motorPosition);
    return continuing;
}

}
// Model scheduling here; actual Timer1 executor is replayed separately.
GuardedMoveResult PrintLine::runScanMove(int32_t nSteps, bool emergencyRetreat) {
    using namespace Printer;
    const auto interrupted = [emergencyRetreat] {
        return !emergencyRetreat && (scanSession.aborting() || blockAll || printJob.commandsBlocked());
    };
    if (interrupted())
        return {GuardedMoveStatus::Cancelled,zMotion.scanSteps()};
    while (needsCMPwait()) {
        Commands::checkForPeriodicalActions(Processing);
        if (interrupted()) return {GuardedMoveStatus::Cancelled,zMotion.scanSteps()};
    }
    zMotion.setScanInProgress(true);
    GuardedMoveStatus status=GuardedMoveStatus::PositionReached;
    for (int32_t i=0;i<abs(nSteps);++i) {
        if (interrupted()) {status=GuardedMoveStatus::Cancelled;break;}
        if (!step(Path::Scan,nSteps<0?-1:1)) {status=GuardedMoveStatus::Limit;break;}
        if (tickDuringScan) {
            InterruptProtectedBlock lock;
            const int before=pulseCount;
            StepExecutor::stepSlowedZCompensation();
            assert(!StepExecutor::needCmpWait() && pulseCount==before);
        }
        if ((i&15)==15) Commands::checkForPeriodicalActions(Calibrating);
    }
    zMotion.setScanInProgress(false);
    if(interrupted()) status=GuardedMoveStatus::Cancelled;
    return {status,zMotion.scanSteps()};
}
namespace {
void driveDirect(int32_t distance, Path path = Path::Direct) {
    zMotion.requestDirectMove(distance);
    const int8_t direction = distance > 0 ? 1 : -1;
    for (int32_t i = 0; i < abs(distance); ++i) {
        if (!step(path, direction))
            break;
    }
    zMotion.stopDirectMove();
}

void queuedAndDirectTravel() {
    reset(999);
    for (int i = 0; i < 4; ++i)
        assert(step(Path::Queued, 1));
    assert(motorPosition == 1000 && pulseCount == 1);
    assert(zMotion.nominalSteps() == 1003 && zMotion.hasQueuedOvertravel());

    driveDirect(-2);
    assert(motorPosition == 998 && zMotion.directPosition().steps() == -2);
    driveDirect(7);
    assert(motorPosition == 1000 && zMotion.directPosition().steps() == 0);
    assert(zMotion.directPosition().target() == 0 && zMotion.hasQueuedOvertravel());

    for (int i = 0; i < 3; ++i)
        assert(step(Path::Queued, -1));
    assert(motorPosition == 1000 && !zMotion.hasQueuedOvertravel());
    assert(zMotion.nominalSteps() == 1000 && pulseCount == 5);
    assert(step(Path::Queued, -1) && motorPosition == 999);

    reset(1000);
    assert(step(Path::Queued, 1) && zMotion.hasQueuedOvertravel());
    driveDirect(-1);
    assert(step(Path::Queued, 1) && motorPosition == 999);
    assert(!zMotion.hasQueuedOvertravel());
    assert(step(Path::Queued, 1) && motorPosition == 1000);
    assert(step(Path::Queued, 1) && zMotion.hasQueuedOvertravel());
    assert(!step(Path::QueuedUntilEndstop, 1));
    assert(!zMotion.hasQueuedOvertravel());
}

void minimumTravel() {
    reset(1, false);
    assert(step(Path::QueuedUntilEndstop, -1) && motorPosition == 0);
    assert(!step(Path::QueuedUntilEndstop, -1));
    assert(pulseCount == 1 && zMotion.nominalSteps() == -1);
    driveDirect(-1);
    assert(pulseCount == 1 && zMotion.directPosition().steps() == 0);

    reset(1, false);
    zMotion.requestCorrection(-4);
    settleCorrection();
    assert(motorPosition == 0 && pulseCount == 1);
    zMotion.setHomed(true);
    settleCorrection();
    assert(motorPosition == -3 && pulseCount == 4);

    reset(0);
    driveDirect(-4, Path::StoppableDirect);
    assert(pulseCount == 0);
    driveDirect(-24);
    assert(motorPosition == -24 && zMotion.directPosition().steps() == -24);
    assert(!zMotion.manualStepExceedsMinimum(-1) && zMotion.manualStepExceedsMinimum(-2));
    driveDirect(-8);
    assert(motorPosition == -25 && zMotion.directPosition().target() == -25);
    driveDirect(25);
    assert(motorPosition == 0 && zMotion.directPosition().steps() == 0);

    // Changing the microstep scale preserves the physical overtravel distance.
    zMotion.configureTravel(200.0f, 10.0f);
    assert(zMotion.minOvertravel() == 50 && zMotion.maxSteps() == 2000);
    driveDirect(-52);
    assert(motorPosition == -50);
}

void upperLimitsByModel() {
    reset(999);
    maxContact = 1003;
    driveDirect(6);
#if MOTHERBOARD == DEVICE_TYPE_RF1000
    assert(motorPosition == 1000);
#else
    assert(motorPosition == 1003);
#endif
    reset(999);
    maxContact = 1003;
    zMotion.requestCorrection(12);
    settleCorrection();
    assert(motorPosition == 1000 && pulseCount == 1);

    reset(995);
    maxContact = 997;
    zMotion.requestCorrection(12);
    settleCorrection();
#if MOTHERBOARD == DEVICE_TYPE_RF1000
    assert(motorPosition == 1000);
#else
    assert(motorPosition == 997);
#endif
    assert(!StepExecutor::needCmpWait());
}

void opposingCorrection() {
    reset(500);
    zMotion.requestCorrection(2);
    assert(step(Path::Queued, -1));
    driveDirect(-1);
    assert(zMotion.nominalSteps() == 499 && zMotion.directPosition().steps() == -1);
    assert(pulseCount == 0 && !zMotion.correctionCanMove());
    assert(step(Path::Queued, -1) && pulseCount == 1);

    reset(1000);
    zMotion.requestCorrection(4);
    assert(step(Path::Queued, -1) && motorPosition == 999);
    assert(step(Path::Queued, -1) && motorPosition == 999);
    assert(zMotion.nominalSteps() == 998 && pulseCount == 1);

    reset(-25);
    zMotion.requestCorrection(-5);
    driveDirect(1);
    assert(motorPosition == -24 && pulseCount == 1);
    driveDirect(1);
    assert(motorPosition == -24 && zMotion.directPosition().steps() == 2);
}

void compensationAdmission() {
    reset(500);
    Printer::disableCMPnow();
    for (unsigned flags = 0; flags < 64; ++flags) {
        Printer::disableCMPnow();
        Printer::allAxesHomed = flags & 1;
        Printer::meshAvailable = flags & 2;
        Printer::scanRunning = flags & 4;
        Printer::unlocked = !(flags & 32);
        Printer::blockAll = flags & 8;
        Printer::printJob.blocked = flags & 16;
        Printer::enableCMPnow();
        assert(bool(zMotion.compensationEnabled()) == bool((flags & 1) && !(flags & 60)));
        assert(zMotion.correctionCleared());
    }
    reset(500);
    Printer::disableCMPnow();
    profileReady=false;
    Printer::enableCMPnow();
    assert(!zMotion.compensationEnabled());
    reset(500, false);
    Printer::disableCMPnow();
    Printer::enableCMPnow();
    assert(!zMotion.compensationEnabled());
    reset(500);
    zMotion.requestCorrection(-5);
    settleCorrection();
    assert(motorPosition == 495);
    Printer::enableCMPnow(); // Already enabled: preserve the correction.
    assert(zMotion.correctionTarget() == -5);
    Printer::disableCMPnow();
    assert(interruptsEnabled && !zMotion.compensationEnabled());
    assert(zMotion.correctionTarget() == 0 && !zMotion.correctionCleared());
    assert(StepExecutor::needCmpWait());
    settleCorrection();
    assert(motorPosition == 500 && zMotion.correctionCleared());
    assert(!StepExecutor::needCmpWait());
}

void compensationPublication() {
    // At nominal Z=500, 100-step relief and a 2000-step fade,
    // the depth-zero point requires +20 Z steps and 5% extra E.
    reset(500);
    Printer::extrusionCompensation.restoreRemainderUnits(123);
    recalculateZCompensation();
    assert(zMotion.correctionTarget() == 20);
    assert(Printer::extrusionCompensation.ratio() > 0);
    {
        InterruptProtectedBlock queuedTask;
        Printer::disableCMPnow();
        assert(!interruptsEnabled && !zMotion.compensationEnabled());
        assert(zMotion.correctionTarget() == 0);
        assert(Printer::extrusionCompensation.ratio() == 0);
    }
    assert(interruptsEnabled);
    assert(Printer::extrusionCompensation.remainderUnits() == 123);

    Printer::enableCMPnow();
    recalculateZCompensation();
    assert(Printer::extrusionCompensation.ratio() > 0);
    settleCorrection();
    assert(motorPosition == 520);
    disableDuringMeshRead = true;
    recalculateZCompensation();
    disableDuringMeshRead = false;
    assert(interruptsEnabled && !zMotion.compensationEnabled());
    assert(zMotion.correctionTarget() == 0);
    assert(Printer::extrusionCompensation.ratio() == 0);
    assert(Printer::extrusionCompensation.remainderUnits() == 123);
    assert(motorPosition == 520); // Only Timer1 unwinds applied correction.
    settleCorrection();
    assert(motorPosition == 500 && zMotion.correctionCleared());
}

void correctionWaits() {
    // Timer1 queue task: cancellation must never enter a delay with I=0.
    reset(500);
    zMotion.requestCorrection(26);
    settleCorrection();
    assert(motorPosition == 526);
    {
        InterruptProtectedBlock lock;
        Printer::disableCMPnow();
        assert(!interruptsEnabled && waitedMs == 0);
        assert(!Printer::zMotion.compensationEnabled() && motorPosition == 526);
    }
    assert(interruptsEnabled);
    settleCorrection();
    assert(motorPosition == 500 && waitedMs == 0);

    reset(500);
    positive = false; // actual DIR points opposite to the pending correction
    zMotion.requestCorrection(25);
    assert(!StepExecutor::needCmpWait() && Printer::needsCMPwait());
    positive = true;
    assert(!StepExecutor::needCmpWait() && Printer::needsCMPwait());
    zMotion.requestCorrection(26);
    assert(StepExecutor::needCmpWait());
    settleCorrection();
    assert(motorPosition == 526 && !StepExecutor::needCmpWait());
    Printer::disableCMPnow();
    assert(StepExecutor::needCmpWait() && Printer::needsCMPwait());
    const auto beforeVisits = GCodeInput::emergencyVisits;
    const auto beforeThermal = thermalVisits, beforeGauge = gaugeVisits;
    const auto beforeWait = waitedMs;
    Printer::disableCMPnow(true);
    assert(GCodeInput::emergencyVisits - beforeVisits == unsigned(waitedMs - beforeWait));
    assert(thermalVisits - beforeThermal == unsigned(waitedMs - beforeWait));
    assert(gaugeVisits - beforeGauge == unsigned(waitedMs - beforeWait));
    assert(waitedMs > beforeWait && !Printer::zMotion.compensationEnabled());
    assert(motorPosition == 500);

    // A residual offset with no reference and no ready motor may not
    // block forever. It remains in the physical ledger until ref reset.
    reset(500);
    zMotion.requestCorrection(10);
    settleCorrection();
    assert(motorPosition == 510);
    zMotion.setHomed(false);
    motorWake.reset();
    Printer::disableCMPnow(true);
    assert(waitedMs == 0 && motorPosition == 510);
    assert(!StepExecutor::needCmpWait() && !Printer::needsCMPwait());

    reset(999);
    zMotion.requestCorrection(-5);
    settleCorrection();
    driveDirect(6);
    assert(motorPosition == 1000);
    Printer::disableCMPnow(true);
    assert(waitedMs == 0 && !StepExecutor::needCmpWait());
    driveDirect(-7);
    settleCorrection();
    assert(motorPosition == 998);
}

void scanTravel() {
    reset(-25);
    zMotion.requestCorrection(-4);
    positive = false;
    tickDuringScan = true;
    moveZ(4);
    assert(!scanSession.aborting() && !zMotion.scanInProgress());
    assert(motorPosition == -21 && zMotion.scanSteps() == 4 && pulseCount == 4);
    tickDuringScan = false;
    settleCorrection();
    assert(motorPosition == -25 && pulseCount == 8 && zMotion.scanSteps() == 4);

    reset(-24);
    moveZ(-2);
    assert(scanSession.aborting() && scanSession.retriesRemaining() == 0);
    assert(motorPosition == -25 && zMotion.scanSteps() == -1 && !zMotion.scanInProgress());
    moveZ(1);
    assert(pulseCount == 1 && !zMotion.scanInProgress());
    assert(scanSession.takeAbort() == ScanAbort::MaxCompensation);

    reset(100);
    cancelAtPulses = 32;
    assert(!moveZ(80));
    assert(scanSession.aborting() && pulseCount == 32 && waitedMs == 2 && zMotion.scanSteps() == 32);
    assert(!zMotion.scanInProgress());

    reset(100);
    Printer::blockAll = true;
    scanSession.requestAbort(ScanAbort::DmsOverload);
    moveZ(4);
    assert(!pulseCount);
    assert(moveZ(4, true));
    assert(pulseCount == 4 && motorPosition == 104);

    reset(999);
    assert(!moveZ(4));
    assert(motorPosition == 1000 && pulseCount == 1 && scanSession.aborting());

    reset(100, false);
    assert(!moveZ(-4) && pulseCount == 0 && scanSession.aborting());

    // The central Timer1 scan path preserves nominal and jog positions,
    // honors the same limits and does not balance a pending correction.
    reset(-24);
    zMotion.requestCorrection(4);
    assert(step(Path::Scan, -1) && motorPosition == -25);
    assert(!step(Path::Scan, -1));
    assert(zMotion.scanSteps() == -1 && zMotion.nominalSteps() == -24);
    assert(zMotion.directPosition().steps() == 0 && zMotion.correctionTarget() == 4);
    assert(step(Path::Scan, 1) && motorPosition == -24 && zMotion.scanSteps() == 0);
    reset(999);
    assert(step(Path::Scan, 1) && !step(Path::Scan, 1));
    assert(zMotion.scanSteps() == 1 && motorPosition == 1000);
    reset(100, false);
    assert(!step(Path::Scan, -1) && step(Path::Scan, 1));
    assert(zMotion.scanSteps() == 1 && motorPosition == 101);

    // M3028 no longer emits foreground pulses; its replacement is
    // covered by thermal-emergency-home.py and guarded-drive replay.
}
}

void HAL::delayMilliseconds(int milliseconds) {
    waitedMs += milliseconds;
    assert(waitedMs < 10000);
    tick();
}

void HAL::delayMicroseconds(int microseconds) {
    assert(microseconds > 0);
    if (tickDuringScan) {
        assert(zMotion.scanInProgress());
        const int previousPulses = pulseCount;
        InterruptProtectedBlock lock;
        StepExecutor::stepSlowedZCompensation();
        assert(!StepExecutor::needCmpWait() && pulseCount == previousPulses);
    }
}

int main() {
    queuedAndDirectTravel();
    minimumTravel();
    upperLimitsByModel();
    opposingCorrection();
    compensationAdmission();
    compensationPublication();
    for (int32_t z : {-1, 0, 1, 100, 500, 3000}) {
        reset(z);
        Printer::meshAvailable = false;
        Printer::zOffset.steps=0; // verified Off slot
        Printer::extrusionCompensation.publishRatio(ExtrusionCompensation::prepareRatio(0.5f));
        recalculateZCompensation();
        assert(zMotion.correctionTarget() == 0 && Printer::extrusionCompensation.ratio() == 0);
        Printer::zOffset.steps = -7;
        recalculateZCompensation();
        assert(zMotion.correctionTarget() == -7 && Printer::extrusionCompensation.ratio() == 0);
        Printer::disableCMPnow();
        Printer::scanRunning = true;
        Printer::enableCMPnow();
        recalculateZCompensation();
        assert(!zMotion.compensationEnabled() && zMotion.correctionTarget() == 0);
    }
    correctionWaits();
    scanTravel();
}
