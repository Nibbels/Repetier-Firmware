#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <math.h>
#include <initializer_list>
#include "Constants.h"
#include "ExactQueuedPeriod.h"
#include <algorithm>
namespace RMath { using std::min; }
#include "RMathBounds.h"

#define INLINE inline
using fast8_t = uint8_t;
using speed_t = uint16_t;
enum { Z_MIN_PIN, Z_MAX_PIN, Z_DIR_PIN, Z_STEP_PIN };
constexpr bool INVERT_Z_DIR = false, LOW = false, HIGH = true;
constexpr float Z_ENDSTOP_DRIVE_OVER = 0.25f;
static_assert(guardedCalibrationNominalRate == 5000, "established nominal scan rate");

bool interruptsEnabled = true, high[3] = {}, positive[3] = {};
bool closed[3] = {}, forceMin[3] = {};
int32_t physical[3] = {};
unsigned pulses = 0;
unsigned completedPulseSlots=0, openPulseBoundaries=0;
unsigned advancePublications=0, checkedAdvancePublications=0;
uint16_t lastAdvanceRate=0;
bool pulseBoundaryPending=false;
bool scanRunning = false, queueOccupied = false, driverEnabled = true;
int scanCancelAt = -1, scanThermalAt = -1, scanDriverAt = -1, scanReferenceAt = -1;
unsigned scanTicks = 0, scanLookups = 0;
float scanFeedLimit = 40;
uint16_t expectedScanRate = 0;
uint32_t expectedScanPeriod = 0;
constexpr int32_t upper = 1000;
class InterruptProtectedBlock {
    const bool previous_ = interruptsEnabled;
public:
    InterruptProtectedBlock() { interruptsEnabled = false; }
    ~InterruptProtectedBlock() { unprotect(); }
    void unprotect() { interruptsEnabled = previous_; }
};

bool minContact(uint8_t axis) {
    if (forceMin[axis]) return true;
    if (physical[axis] <= 0) closed[axis] = true;
    if (physical[axis] >= 24) closed[axis] = false;
    return closed[axis];
}
void pulse(uint8_t axis) {
    assert(!high[axis]);
    high[axis] = true;
    physical[axis] += positive[axis] ? 1 : -1;
    ++pulses;
}
bool READ(int pin) {
    if (pin == Z_DIR_PIN) return positive[Z_AXIS];
    if (pin == Z_MIN_PIN) return !minContact(Z_AXIS);
    assert(pin == Z_MAX_PIN);
    return physical[Z_AXIS] < upper;
}
void WRITE(int pin, bool value) {
    if (pin == Z_DIR_PIN) {
        assert(!high[Z_AXIS]);
        positive[Z_AXIS] = value;
    } else {
        assert(pin == Z_STEP_PIN);
        if (value) pulse(Z_AXIS);
        else high[Z_AXIS] = false;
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
namespace HAL {
void allowInterrupts() {
    if(pulseBoundaryPending) {
        assert(!high[0]&&!high[1]&&!high[2]);
        pulseBoundaryPending=false;
        ++openPulseBoundaries;
    }
    interruptsEnabled = true;
}
void forbidInterrupts() { assert(!pulseBoundaryPending); interruptsEnabled = false; }
void delayMicroseconds(int) { assert(false); }
bool heaterLeaseFault() { return false; }
uint32_t timeInMilliseconds() { return 0; }
uint32_t CPUDivU2(uint16_t v) {
    assert(v && interruptsEnabled);
    ++scanLookups;
    if (expectedScanRate) assert(v == expectedScanRate);
    if(v<512) return 16000000UL/v;
    const uint32_t width=v<8192?32:4096, base=v/width*width;
    const uint32_t a=16000000UL/base, b=16000000UL/(base+width);
    return a-(a-b)*(v-base)/width;
}
uint16_t ComputeV(uint32_t, uint32_t) { return 0; }
uint16_t integerSqrt(int32_t x) {
    assert(interruptsEnabled && x>0);
    return uint16_t(sqrt(double(x)));
}
}

#include "XYMotion.h"
#include "ZMotion.h"
#include "CalibrationScan.h"
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
}
namespace Calibration { ScanSession scanSession; }
#define private public
#include "Motion.h"
#include "StepExecutor.h"
#include "MotionNumericDomain.h"
#undef private
#include "SenseOffsetMinimum.h"
namespace Printer { FirstModelLayer senseOffsetMinimum; }
class MoveQueue {
public:
    unsigned count() const { return queueOccupied; }
    PrintLine* following() { return nullptr; }
    PrintLine* activateFront() { assert(false); return nullptr; }
    void retireFront() { assert(false); }
};
MoveQueue PrintLine::queue;
PrintLine PrintLine::direct;
uint8_t PrintLine::queuedMoveCount() { return queue.count(); }
StepExecutor::StepClock StepExecutor::stepClocks[2];
StepExecutor::StepErrors StepExecutor::stepErrors[2];
StepExecutor::DirectionOwner StepExecutor::directionOwner = DirectionOwner::None;
volatile uint32_t StepExecutor::stepIntervalTicks = 10000;
uint32_t StepExecutor::guardedIntervalTicks = 10000;
uint16_t StepExecutor::queuedRate = 0;
uint32_t StepExecutor::queuedExitEnergy = 0;
uint16_t StepExecutor::queuedCadencePeriod=0;
uint16_t StepExecutor::queuedCadenceScale=0;
volatile int32_t StepExecutor::queuedPrimarySteps;
int32_t StepExecutor::directPrimarySteps;
volatile float StepExecutor::nominalFeedrate_ = 0;

namespace Printer {
void latchMotionFault(){assert(false);}
XYMotion xyMotion;
ZMotion zMotion(100);
bool injectedFault = false, homed = true;
struct {
    bool blocked = false, thermal = false;
    bool running=false, used=false;
    bool retreatReady()const{return injectedFault&&!thermal&&!used&&!running;}
    bool beginRetreat(){if(!retreatReady())return false;running=true;return true;}
    bool retreatActive()const{return running&&!thermal;}
    void endRetreat(){running=false;used=true;}
    bool commandsBlocked() const { return blocked || thermal; } bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked() const { return thermal; } bool stopBraking() const { return false; } } printJob;
struct { void schedule(uint32_t) {} } idleStatus;
struct {
    bool blocked() const { return false; }
    bool advanceEnabled() const { return false; }
    bool nominalDebtLocked() const { return false; }
    bool canAcceptBaseSteps(bool, uint8_t = 2) const { assert(false); return false; }
    void addSteps(int) { assert(false); }
} extrusionOutput;
struct {
    bool addBaseStep(bool) { assert(false); return false; }
    void consumeExtraStep(bool) { assert(false); }
} extrusionCompensation;
struct { void recordDirectExtrusion(int8_t) { assert(false); } bool blocksCalibration() const { return false; } bool allowsQueueAdvance() const { return true; } } pause;
struct {
    uint16_t scale=0;
    unsigned reads=0;
    uint16_t intervalScale() { ++reads; return scale; }
} digitCompensation;
bool isAxisHomed(uint8_t) { return homed; }
bool zStepperEnabled() { return driverEnabled; }
bool needsCMPwait() { return false; }
float stepsPerMm(uint8_t axis) { assert(axis==Z_AXIS); return 100; }
float axisMaxFeedrate(uint8_t axis) { assert(axis==Z_AXIS); return scanFeedLimit; }
bool isMinEndstopHit(uint8_t axis) { return minContact(axis); }
bool isXYMaxEndstopHitLocked(uint8_t axis) { return physical[axis] >= upper; }
bool getXDirectionIsPos() { return positive[X_AXIS]; }
bool getYDirectionIsPos() { return positive[Y_AXIS]; }
void startXStep(int8_t d) { pulse(X_AXIS); xyMotion.recordMotorStep(X_AXIS,d); }
void startYStep(int8_t d) { pulse(Y_AXIS); xyMotion.recordMotorStep(Y_AXIS,d); }
void endXYZSteps() {
    assert(!pulseBoundaryPending);
    for (auto& h : high) h = false;
    assert(!interruptsEnabled);
    pulseBoundaryPending=true;
    ++completedPulseSlots;
}
void stopDirectAxis(uint8_t axis) {
    if (axis < Z_AXIS) xyMotion.stopDirect(axis);
    else if (axis == Z_AXIS) zMotion.stopDirectMove();
}
}
struct Extruder {
    int stepperDirection = 0;
    static Extruder* current;
    static void step() { assert(false); }
    static void unstep() {}
};
Extruder extruder;
Extruder* Extruder::current = &extruder;
bool isAnyScanRunning() { return scanRunning; }
bool hasQueuedOvertravel() { return Printer::xyMotion.hasQueuedOvertravel() || Printer::zMotion.hasQueuedOvertravel(); }
// Match the production injectedFault early return: the isolated executor
// replay deliberately exercises its defensive cancellation even when
// Timer1's outer mechanical fence would suppress the dispatch entirely.
bool StepExecutor::enableSteppers(PrintLine&) {
    // This pulse/ledger fixture supplies an already-settled normal motor.
    // The independent wake fixture covers GPIO and readiness timing.
    assert(!scanRunning);
    return !Printer::injectedFault && !Printer::printJob.thermal;
}
void StepExecutor::adjustDirections(PrintLine& m) {
    if (Printer::injectedFault) return;
    for (uint8_t axis = X_AXIS; axis <= Z_AXIS; ++axis)
        if (m.isMoveOfAxis(axis)) positive[axis] = m.isPositiveMoveOfAxis(axis);
}
void StepExecutor::updateAdvanceSteps(const PrintLine&, uint16_t rate) {
    ++advancePublications;
    lastAdvanceRate=rate;
}
void StepExecutor::stepSlowedZCompensation() { assert(!Printer::zMotion.correctionCanMove()); }

enum { Processing, Calibrating };
struct Commands { static void checkForPeriodicalActions(int state); };
#include "guarded-firmware.inc"
void Commands::checkForPeriodicalActions(int state) {
    assert(state==Calibrating && Printer::zMotion.scanInProgress());
    assert(++scanTicks<2000);
    if (scanCancelAt>=0 && pulses==static_cast<unsigned>(scanCancelAt))
        Calibration::scanSession.requestAbort(ScanAbort::Canceled);
    if (scanThermalAt>=0 && pulses==static_cast<unsigned>(scanThermalAt)) {
        Printer::printJob.thermal=true;
        PrintLine::abortDirectMoveForEmergency();
        return;
    }
    if (scanDriverAt>=0 && pulses==static_cast<unsigned>(scanDriverAt))
        driverEnabled=false;
    if (scanReferenceAt>=0 && pulses==static_cast<unsigned>(scanReferenceAt))
        Printer::zMotion.setHomed(false);
    const unsigned before=pulses;
    {
        InterruptProtectedBlock lock;
        if (!Printer::injectedFault || PrintLine::mechanicalRetreatActive()) {
            const unsigned publications = advancePublications;
            const long delay = StepExecutor::performDirectMove();
            if (expectedScanRate) {
                // Initial half-period, two full pulse intervals, then
                // the settled check retires without publishing a third pulse.
                assert(StepExecutor::guardedIntervalTicks == expectedScanPeriod);
                if (scanTicks <= 3) {
                    assert(delay == long(scanTicks == 1 ? expectedScanPeriod / 2 : expectedScanPeriod));
                    assert(advancePublications == publications+1 && lastAdvanceRate == expectedScanRate);
                    assert(pulses == scanTicks-1);
                } else {
                    assert(scanTicks == 4 && pulses == 2 && advancePublications == publications);
                    assert(!PrintLine::directMoveActive());
                }
            }
        } else
            assert(false);
    }
    assert(pulses-before<=1 && !high[Z_AXIS] && !high[X_AXIS] && !high[Y_AXIS]);
    assert(Printer::zMotion.motorSteps()==physical[Z_AXIS]);
}

int32_t motor(uint8_t a) {
    return a == Z_AXIS ? Printer::zMotion.motorSteps() : Printer::xyMotion.motorSteps(a);
}
int32_t nominal(uint8_t a) {
    return a == Z_AXIS ? Printer::zMotion.nominalSteps() : Printer::xyMotion.nominalSteps(a);
}
const DirectPosition& ledger(uint8_t a) {
    return a == Z_AXIS ? Printer::zMotion.directPosition() : Printer::xyMotion.directPosition(a);
}
void reset(uint8_t a, int32_t origin) {
    for (uint8_t i=0; i<3; ++i) {
        physical[i] = i == a ? origin : 100;
        closed[i] = physical[i] <= 0;
        forceMin[i] = false;
        high[i] = false;
    }
    for (uint8_t i=0; i<2; ++i) {
        Printer::xyMotion.setMotorSteps(i, physical[i]);
        Printer::xyMotion.setNominalSteps(i, physical[i]);
        Printer::xyMotion.resetDirect(i);
        Printer::xyMotion.clearQueuedOvertravel(i);
    }
    auto& z = Printer::zMotion;
    z.configureTravel(100, 10);
    z.setHomed(false);
    z.setHomed(true);
    z.setMotorReference(physical[Z_AXIS]);
    z.setNominalSteps(physical[Z_AXIS]);
    z.resetDirectPosition();
    z.clearScanAndCorrection();
    Printer::injectedFault = Printer::printJob.blocked = false;
    Printer::homed = true;
    Printer::printJob.thermal=false;
    Printer::printJob.used=Printer::printJob.running=false;
    scanRunning=queueOccupied=false;driverEnabled=true;
    scanCancelAt=scanThermalAt=scanDriverAt=scanReferenceAt=-1;scanTicks=0;
    Calibration::scanSession.reset();
    z.setScanInProgress(false);
    pulses = completedPulseSlots = openPulseBoundaries = 0;
    pulseBoundaryPending=false;
}
static unsigned energyWitnesses=0;
unsigned run(uint8_t axis, int32_t distance, GuardedStop guard, int cancelAt=-1, int reason=0,
             uint16_t endpoint=32,uint16_t maximum=5000,uint32_t acceleration=128000) {
    auto& m = PrintLine::direct;
    m.flags = FLAG_ABORT_AT_ENDSTOPS | static_cast<uint8_t>(guard);
    m.dir = 0;
    m.setMoveOfAxis(axis);
    if (distance > 0) m.setPositiveDirectionForAxis(axis);
    for (auto& d : m.delta) d = 0;
    m.delta[axis] = m.stepsRemaining = std::abs(distance);
    m.primaryAxis = axis;
    m.stepProfile = {};
    m.stepProfile.vStart = m.stepProfile.vEnd = endpoint;
    m.stepProfile.vMax = maximum;
    m.directProfile = PreparedDirectProfile::prepare(maximum,endpoint,acceleration);
    assert(m.directProfile.valid);
    m.task = DIRECT_PREPARED;
    if (axis == Z_AXIS) Printer::zMotion.requestDirectMove(distance);
    else Printer::xyMotion.requestDirect(axis,distance);

    const unsigned before = pulses;
    const bool guarded=guard!=GuardedStop::Normal;
    const int32_t origin = motor(axis), oldLedger = ledger(axis).steps(), oldNominal = nominal(axis);
    // Seed actual suspended queue state, not the retired group variable.
    auto& suspended=StepExecutor::stepClocks[FOR_QUEUE];
    suspended.ticks=123456; suspended.steps=789; suspended.peak=351; suspended.epochs=2;
    StepExecutor::queuedCadencePeriod=77; StepExecutor::queuedCadenceScale=2048;
    StepExecutor::queuedRate=2345; StepExecutor::queuedExitEnergy=54321;
    StepExecutor::queuedPrimarySteps=654321;
    for (uint8_t a=0; a<4; ++a) StepExecutor::stepErrors[FOR_QUEUE].value[a]=12345+a;
    for (unsigned tick=0; PrintLine::directMoveActive(); ++tick) {
        assert(tick < 2000);
        if (cancelAt >= 0 && pulses-before == static_cast<unsigned>(cancelAt)) {
            if (reason == 0) Printer::injectedFault = true;
            if (reason == 1) Printer::printJob.blocked = true;
            if (reason == 2) Printer::homed = false;
        }
        const unsigned previous = pulses;
        const auto& clock=StepExecutor::stepClocks[FOR_DIRECT];
        const uint32_t from=tick?clock.ticks:uint32_t(endpoint)*endpoint;
        const uint16_t fromRoot=uint16_t(sqrt(double(from)));
        const unsigned beforeSlots=completedPulseSlots, beforeAdvance=advancePublications;
        const unsigned beforeScaleReads=Printer::digitCompensation.reads;
        // A guarded or ordinary direct slot must not consume the queue's
        // DigitFlow scale, including changes while a queue clock is suspended.
        Printer::digitCompensation.scale=tick%3==0?0:tick%3==1?1024:20480;
        long delay;
        { InterruptProtectedBlock lock; delay=StepExecutor::performDirectMove(); }
        assert(Printer::digitCompensation.reads==beforeScaleReads);
        const unsigned completed=completedPulseSlots-beforeSlots;
        // No lead publication at cancellable startup or a rejected slot.
        // A completed slot publishes its attained root, not the next arm.
        assert(completed<=1 && advancePublications==beforeAdvance+completed);
        if (completed) {
            assert(lastAdvanceRate==fromRoot);
            ++checkedAdvancePublications;
        }
        if(PrintLine::directMoveActive() && m.stepsRemaining>0) {
            // Independent energy/period oracle for each newly armed slot;
            // includes acceleration, triangular braking, plateaus, and rest.
            const uint32_t ceiling=uint32_t(maximum)*maximum;
            const uint64_t exit=uint32_t(endpoint)*endpoint;
            const uint64_t drop=uint64_t(acceleration)*2;
            const uint64_t bound=std::min<uint64_t>(ceiling,exit+drop*(m.stepsRemaining-1));
            const uint32_t expected=uint32_t(std::min<uint64_t>(bound,uint64_t(from)+drop));
            assert(from<=expected+drop && expected<=from+drop);
            const uint16_t root=uint16_t(sqrt(double(expected)));
            uint32_t denominator=uint32_t(fromRoot)+root;
            if(!denominator)denominator=uint16_t(sqrt(double(std::min<uint64_t>(ceiling,acceleration))));
            assert(denominator);
            const uint32_t period=std::max<uint32_t>(512,(32000000UL+denominator-1)/denominator);
            assert(clock.ticks==expected && clock.peak==root && delay==long(period));
            if (guarded) assert(StepExecutor::guardedIntervalTicks==period);
            ++energyWitnesses;
        }
        // Prove the single-slot contract from observed physical pulses,
        // independent of the retired constant display/debug getter.
        assert(pulses-previous <= 1);
        assert(!pulseBoundaryPending && completedPulseSlots==openPulseBoundaries);
        assert(!high[0] && !high[1] && !high[2]);
        assert(motor(axis) == physical[axis]);
        assert(nominal(axis) == oldNominal);
        assert(ledger(axis).steps() - oldLedger == motor(axis) - origin);
        assert(suspended.ticks==123456 && suspended.steps==789 &&
               suspended.peak==351 && suspended.epochs==2);
        assert(StepExecutor::queuedCadencePeriod==77 && StepExecutor::queuedCadenceScale==2048);
        assert(StepExecutor::queuedRate==2345 && StepExecutor::queuedExitEnergy==54321);
        assert(StepExecutor::queuedPrimarySteps==654321);
        for (uint8_t a=0; a<4; ++a) assert(StepExecutor::stepErrors[FOR_QUEUE].value[a]==12345+a);
        assert(StepExecutor::stepIntervalTicks==10000);
    }
    assert(ledger(axis).steps() == ledger(axis).target());
    return pulses-before;
}
bool matched() {
    return (PrintLine::direct.flags & FLAG_GUARDED_STOP_MASK) == static_cast<uint8_t>(GuardedStop::Distance);
}
void scanReady(int32_t origin) {
    reset(Z_AXIS,origin);
    scanRunning=true;
    Calibration::scanSession.beginDispatch();
}
void scanReplay() {
    using S=GuardedMoveStatus;
    auto& z=Printer::zMotion;
    scanReady(100);
    z.requestCorrection(4);
    auto result=PrintLine::runScanMove(-110);
    assert(result.status==S::PositionReached && result.positionSteps==-110 && motor(Z_AXIS)==-10);
    assert(z.nominalSteps()==100 && z.directPosition().steps()==0 && z.correctionTarget()==4);
    result=PrintLine::runScanMove(110);
    assert(result.status==S::PositionReached && result.positionSteps==0 && motor(Z_AXIS)==100);
    assert(!z.scanInProgress() && !PrintLine::directMoveActive());
    scanReady(-24);
    result=PrintLine::runScanMove(-2);
    assert(result.status==S::Limit && result.positionSteps==-1 && motor(Z_AXIS)==-25);
    scanReady(999);
    result=PrintLine::runScanMove(5);
    assert(result.status==S::Limit && result.positionSteps==1 && motor(Z_AXIS)==1000);
    scanReady(100);z.setHomed(false);
    assert(PrintLine::runScanMove(-5).status==S::Denied && !pulses);
    scanReady(100);queueOccupied=true;
    assert(PrintLine::runScanMove(5).status==S::Denied && !pulses);
    assert(PrintLine::runScanMove(0).status==S::Denied && !pulses);
    scanReady(100);driverEnabled=false;
    assert(PrintLine::runScanMove(5).status==S::Denied && !pulses);
    assert(PrintLine::runScanMove(0).status==S::Denied && !pulses);
    scanReady(100);
    assert(PrintLine::runScanMove(0).status==S::PositionReached && !pulses);
    // Losing the enabled driver or known reference cannot qualify even
    // when the final requested physical pulse has already been emitted.
    for (int cut=0;cut<=80;++cut) {
        scanReady(100);scanDriverAt=cut;
        result=PrintLine::runScanMove(-80);
        assert(result.status==S::Limit && pulses==unsigned(cut));
        assert(!z.scanInProgress() && !PrintLine::directMoveActive());
        scanReady(100);scanReferenceAt=cut;
        result=PrintLine::runScanMove(-80);
        assert(result.status==S::Limit && pulses==unsigned(cut));
        assert(!z.scanInProgress() && !PrintLine::directMoveActive());
        scanReady(100);scanReferenceAt=cut;
        result=PrintLine::runScanMove(80);
        assert(result.status==S::Limit && pulses==unsigned(cut));
        assert(!z.scanInProgress() && !PrintLine::directMoveActive());
    }
    for (int cut=0;cut<80;++cut) {
        scanReady(100);scanCancelAt=cut;
        result=PrintLine::runScanMove(-80);
        assert(result.status==S::Cancelled && result.positionSteps==-cut && pulses==unsigned(cut));
        assert(!z.scanInProgress() && !PrintLine::directMoveActive());
        scanReady(100);scanThermalAt=cut;
        result=PrintLine::runScanMove(-80);
        assert(result.status==S::Cancelled && result.positionSteps==-cut && pulses==unsigned(cut));
        assert(!z.scanInProgress() && !PrintLine::directMoveActive());
    }
    // Mechanical retreat may operate only with injectedFault, a positive
    // bounded request, an already enabled Z driver and no old slot.
    reset(Z_AXIS,100);Printer::injectedFault=true;Printer::printJob.blocked=true;
    assert(PrintLine::runScanMove(-1,true).status==S::Denied && !pulses);
    assert(PrintLine::runScanMove(1,true).status==S::Cancelled && !pulses);
    reset(Z_AXIS,100);Printer::injectedFault=true;Printer::printJob.blocked=true;
    assert(PrintLine::runScanMove(501,true).status==S::Denied && !pulses);
    assert(PrintLine::runScanMove(1,true).status==S::Cancelled && !pulses);
    reset(Z_AXIS,100);Printer::injectedFault=true;Printer::printJob.blocked=true;
    result=PrintLine::runScanMove(500,true);
    assert(result.status==S::PositionReached && result.positionSteps==500 && motor(Z_AXIS)==600);
    assert(PrintLine::runScanMove(1,true).status==S::Cancelled && pulses==500);
    assert(!PrintLine::mechanicalRetreatActive() && !z.scanInProgress());
    reset(Z_AXIS,999);Printer::injectedFault=true;
    result=PrintLine::runScanMove(500,true);
    assert(result.status==S::Limit && result.positionSteps==1 && pulses==1);
    assert(PrintLine::runScanMove(1,true).status==S::Cancelled && pulses==1);
    reset(Z_AXIS,100);Printer::injectedFault=true;driverEnabled=false;
    assert(PrintLine::runScanMove(500,true).status==S::Denied && !pulses);
    reset(Z_AXIS,100);Printer::injectedFault=true;scanThermalAt=9;
    result=PrintLine::runScanMove(500,true);
    assert(result.status==S::Cancelled && result.positionSteps==9 && pulses==9);
}
void scanPeriods() {
    static_assert(guardedCalibrationNominalRate == 5000, "review the scan rate domain");
    // HAL arithmetic itself is checked exhaustively in task0025-period-table.py.
    // Fractional limits avoid rounding ambiguity at the integer rate boundary.
    for (unsigned rate = 0; rate <= guardedCalibrationNominalRate+1U; ++rate) {
        scanReady(100);
        scanFeedLimit = (rate + 0.25f) / Printer::stepsPerMm(Z_AXIS);
        expectedScanRate = std::min<unsigned>(rate, guardedCalibrationNominalRate);
        if (rate) expectedScanPeriod = HAL::CPUDivU2(expectedScanRate);
        const unsigned lookups = scanLookups, reads = Printer::digitCompensation.reads;
        const auto result = PrintLine::runScanMove(2);
        assert(Printer::digitCompensation.reads == reads);
        if (!rate) {
            assert(result.status == GuardedMoveStatus::Denied && !scanTicks && !pulses && scanLookups == lookups);
            continue;
        }
        assert(result.status == GuardedMoveStatus::PositionReached && result.positionSteps == 2);
        assert(scanTicks == 4 && pulses == 2 && scanLookups == lookups+1);
    }
    expectedScanRate = 0;
    scanFeedLimit = 40;
    std::puts("5000 scan rates plus floor rejection and cap, preparation and period publication PASS");
}
int main() {
    scanPeriods();
    scanReplay();
    // Ordinary direct energy profile emits one slot per compare; each
    // completed pulse slot opens the non-Timer1 IRQ boundary.
    reset(Z_AXIS,100);
    assert(run(Z_AXIS,20,GuardedStop::Normal)==20);
    assert(completedPulseSlots==20&&openPulseBoundaries==20);
    for (uint8_t axis=0; axis<=Z_AXIS; ++axis) {
        reset(axis,80);
        assert(run(axis,-80,GuardedStop::Closed)==80 && matched() && motor(axis)==0);
        assert(run(axis,24,GuardedStop::Open)==24 && matched() && motor(axis)==24);
        assert(run(axis,-80,GuardedStop::Closed)==24 && matched() && motor(axis)==0);
        assert(run(axis,80,GuardedStop::Distance)==80 && motor(axis)==80 && ledger(axis).steps()==0);
        reset(axis,80);
        assert(run(axis,-79,GuardedStop::Closed)==79 && !matched());
        reset(axis,0);
        assert(run(axis,23,GuardedStop::Open)==23 && !matched());
        reset(axis,0);
        assert(run(axis,-10,GuardedStop::Closed)==0 && matched());
        reset(axis,80);
        assert(run(axis,10,GuardedStop::Open)==0 && matched());
        reset(axis,999);
        assert(run(axis,10,GuardedStop::Distance)==1 && motor(axis)==1000);
        // Conflicting maximum and minimum: neither direction may pulse.
        reset(axis,1000);forceMin[axis]=true;
        assert(run(axis,-10,GuardedStop::Distance)==0 && motor(axis)==1000);
        assert(run(axis,10,GuardedStop::Distance)==0 && motor(axis)==1000);
        // Integer endpoint zero is valid, including the lowest admitted
        // physical rate. A one-step rest-to-rest interval can take 32M clocks.
        for(uint16_t maximum : {1,250,5000})
            for(uint16_t endpoint : {0,1,32,192,252}) {
                if(endpoint>maximum)continue;
                for(uint32_t acceleration : {62UL,128000UL})
                    for(int32_t distance : {1,2,17,80}) {
                        reset(axis,80);
                        assert(run(axis,distance,GuardedStop::Distance,-1,0,
                                   endpoint,maximum,acceleration)==unsigned(distance));
                    }
            }
        for (int reason=0; reason<3; ++reason)
            for (int cut=0; cut<=80; ++cut) {
                reset(axis,80);
                assert(run(axis,-80,GuardedStop::Closed,cut,reason)==static_cast<unsigned>(cut));
                assert(!matched());
            }
    }
    assert(energyWitnesses>10000 && checkedAdvancePublications>10000);
    std::printf("%u actual armed energy/period boundaries, all guard and scan assertions PASS\n",energyWitnesses);
    std::printf("%u completed direct slot Advance publications; DigitFlow and suspended queue isolation PASS\n",checkedAdvancePublications);
}
