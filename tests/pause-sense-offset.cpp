#include "ScanSettings.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <limits>
using std::isfinite;

constexpr uint8_t EXTRUDER_OCIE = 1;
constexpr uint8_t otherTimer0Interrupts = 0x05; // Compare B and overflow.
uint8_t EXTRUDER_TIMSK = otherTimer0Interrupts;
#define _BV(bit) (1U << (bit))
#define INLINE inline

#include "Constants.h"
#include "QueueTask.h"
#include "MotionSafety.h"
#define MOTHERBOARD DEVICE_TYPE_RF2000
#ifndef NUM_EXTRUDER
#define NUM_EXTRUDER 1
#endif
#include "Configuration.h"
#include "RF2000.h"
#include "HotendTemperatureLimit.h"
#include "ZOffset.h"
#include "ExtrusionCompensation.h"
#include "ExtrusionOutput.h"
#include "PhysicalEClock.h"
#include "MachineInactivity.h"
#include "GCodeFields.h"
#include "IdleStatus.h"
#include "PrintLayers.h"
#include "BedCompensation.h"
#define private public // Fixture-only observation of the private restore ledger.
#include "PrintPause.h"
#undef private
#include "PrintJob.h"
#include "MotionPlanner.h"
#include "PreparedStepCadence.h"

// The replay compiles the live firmware routines. These shims supply DMS bytes,
// a bed profile, a clock and the motor displacements completed during each wait.
using millis_t = uint32_t;
using speed_t = uint16_t;
using ticks_t = uint32_t;
using fast8_t = int8_t;
constexpr uint32_t F_CPU = 16000000UL;
constexpr float zStepsPerMm = 1280.0f;
constexpr int16_t initialClearance = 20;
constexpr int16_t printingForce = 6000;
constexpr int16_t senseThreshold = 3000;
// Independent expectations, not aliases of the production timing policy.
constexpr int expectedPauseIntervalMs = 100;
constexpr int expectedPauseSamples = 10;
constexpr int expectedStopIntervalMs = 10;
constexpr int expectedStopSamples = 3;
constexpr int expectedDigitIntervalMs = 50;
constexpr long parkY = 200 * 160L, parkZ = 30 * static_cast<long>(zStepsPerMm), parkE = 280;

millis_t clockMs = 0;
char g_nHeatBedScanStatus = 0, g_nZOSScanStatus = 0;
int32_t g_offsetZCompensationSteps = 250;
short g_ZCompensationMax = 200;
bool meshAvailable = true;
bool profileReady = true;
bool bedCalibrationReady() { return profileReady; }
bool bedMeshAvailable() { return meshAvailable; }
long bedMeshHighestZSteps() { return g_offsetZCompensationSteps; }
short bedMeshLowestZSteps() { return g_ZCompensationMax; }
short forceDigits = 0;
ScanSettings scanSettings(1.0f);
bool pollDuringMoves = true;
bool clipReturn[4] = {};
int incompleteReturns = 0;
int incomingReads = 0, objectOutputs = 0;
unsigned meshDepthReads = 0;
unsigned strainGaugeReads = 0;
unsigned acceptedSenseConversions = 0, completedSenseDecisions = 0;
void (*duringSenseCommit)() = nullptr;
bool learningMotionOwned = false;
void stopLearningMotion();
void (*duringMove)(long, long, long, long) = nullptr;
void (*duringHeatWait)() = nullptr;
std::function<void()> thermalWaitTick;
std::function<void()> duringPeriodicActions;
std::function<void()> duringQueueAdmission;
unsigned outputAxes = 0, outputDenials = 0, outputRetracts = 0;
unsigned motorShutdowns = 0;
unsigned primePolls = 0, primeMoves = 0, skipPrimeAt = 0, abortPrimeAt = 0;
unsigned primeSpacingMoves = 0;
struct PrimeMove {
    float x, y, z, e, speed;
    uint8_t axes;
};
PrimeMove primeApproach{}, firstPrimeSegment{};
bool observedPrimeBrake = false;

void poll();

namespace HAL {
millis_t timeInMilliseconds() { return clockMs; }
uint16_t integerSqrt(int32_t energy) {
    assert(energy>=0);
    uint16_t root=uint16_t(std::sqrt(double(energy)));
    assert(uint32_t(root)*root<=uint32_t(energy) && uint32_t(root+1)*(root+1)>uint32_t(energy));
    return root;
}
uint32_t U16SquaredToU32(uint16_t value) { return uint32_t(value) * value; }
void delayMilliseconds(unsigned delay) { clockMs += delay; }
}

// This fixture models logical zoned fields, not the AVR EEPROM HAL.
// Preserve the read observer and committed-field assertions independently.
namespace FixtureEeprom {
int16_t words[4096] = {};
int32_t dwords[4096] = {};
unsigned reads = 0;
int16_t readWord(unsigned address) { ++reads; return words[address]; }
int32_t readDword(unsigned address) { ++reads; return dwords[address]; }
void seedWord(unsigned address, int16_t value) { words[address] = value; }
}

#include "EepromZonePatch.h"
constexpr uint16_t EPR_RF_MOD_SENSEOFFSET_OFFSET_MAX = EepromZones::address(EepromZones::Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);
constexpr uint16_t EPR_RF_MOD_SENSEOFFSET_DIGITS = EepromZones::address(EepromZones::Field::F_RF_MOD_SENSEOFFSET_DIGITS);
constexpr uint16_t EPR_RF_EMERGENCYPAUSEDIGITSMIN = EepromZones::address(EepromZones::Field::F_RF_EMERGENCYPAUSEDIGITSMIN);
constexpr uint16_t EPR_RF_EMERGENCYPAUSEDIGITSMAX = EepromZones::address(EepromZones::Field::F_RF_EMERGENCYPAUSEDIGITSMAX);
constexpr uint16_t EPR_RF_EMERGENCYZSTOPDIGITSMIN = EepromZones::address(EepromZones::Field::F_RF_EMERGENCYZSTOPDIGITSMIN);
constexpr uint16_t EPR_RF_EMERGENCYZSTOPDIGITSMAX = EepromZones::address(EepromZones::Field::F_RF_EMERGENCYZSTOPDIGITSMAX);

namespace EEPROM {
bool settingsReady() { return true; }
unsigned persistenceCommits = 0;
void publishSenseOffsetSettings();
void storeSenseOffsetSettings(int16_t, int16_t, bool, bool);
bool storePressureLimits(bool,int32_t,int32_t,bool,bool);
}

bool interruptsEnabled = true;
unsigned interruptBeforeLock = 0;
void (*onInterrupt)() = nullptr;
unsigned locksUntilCompensationPublish = 0;
float extrusionBeforePublish = 0.0f;

namespace HAL {
void allowInterrupts() { interruptsEnabled = true; }
void forbidInterrupts() { interruptsEnabled = false; }
}

class FirstModelLayer;
namespace Printer {
extern ExtrusionCompensation extrusionCompensation;
}

class InterruptProtectedBlock {
    const bool previousState = interruptsEnabled;

public:
    InterruptProtectedBlock() {
        if (interruptsEnabled && interruptBeforeLock && --interruptBeforeLock == 0)
            onInterrupt();
        if (interruptsEnabled && locksUntilCompensationPublish && --locksUntilCompensationPublish == 0)
            extrusionBeforePublish = Printer::extrusionCompensation.ratio();
        interruptsEnabled = false;
    }
    ~InterruptProtectedBlock() { unprotect(); }
    void unprotect() { interruptsEnabled = previousState; }
};

enum { Z_MIN_PIN, Z_MAX_PIN, Z_DIR_PIN, Z_STEP_PIN };
constexpr bool LOW = false, HIGH = true;
bool READ(int pin);
void WRITE(int pin, bool high);
namespace Gpio {
template<int Number> struct Pin {
    static bool read() { return READ(Number); }
    static void write(bool value) { WRITE(Number,value); }
    static void high() { write(true); }
    static void low() { write(false); }
};
}
#include "ZMotion.h"
#include "DigitCompensation.h"
#include "SenseOffsetControl.h"
#include "PressureProtection.h"
#include "CalibrationScan.h"
#include "ManualMotion.h"
#include "GCodeModes.h"
#include "PressureMeasurement.h"
#include "StrainGauge.h"
#include "PressureFeatures.h"
#include "ScanProbe.h"
#include "StartLine.h"
#include "ExtrusionPlanner.h"
#include "MoveTarget.h"
#include "WobbleCorrection.h"
#include "CartesianPlanner.h"
#include "XYMotion.h"
#include "RampArithmetic.h"

#define PSTR(text) (text)
// Observe the actual pause's Ready publication without modeling LCD rendering.
const char* lastUiStatus = nullptr;
unsigned cu057ReadyPublications = 0;
#define UI_STATUS_UPD(text) do { lastUiStatus = #text; if (!std::strcmp(lastUiStatus, "UI_TEXT_CONTINUING_READY")) ++cu057ReadyPublications; } while (0)
#define UI_TEXT_MANUAL ""
#define UI_TEXT_LCD_CIRCUIT ""
#define UI_TEXT_RESET ""
const char ui_text_set_origin[] = "", ui_text_pause[] = "", ui_text_operation_denied[] = "", ui_text_home_unknown[] = "";
const char ui_text_emergency_pause[] = "";
const char ui_text_output_object[] = "";

struct Com {
    static constexpr const char* tZOffsetRejected = "Z-offset edit rejected";
    static constexpr const char* tSenseOffsetDisabled = "SenseOffset disabled";
    static constexpr const char* tLinearLColon = "Linear L:";
    static const char* lastLine;
    static void printFLN(const char* line) { lastLine = line; }
    static void printErrorFLN(const char* line) { lastLine = line; }
    template<class... Args> static void printF(Args...) {}
    template<class... Args> static void printFLN(Args...) {}
    static void println() {}
};

const char* Com::lastLine = nullptr;

template<class... Args> void showWarning(Args...) { ++incompleteReturns; }
unsigned toolReferenceErrors = 0;
void showError(const char* operation, const char* cause) {
    if (operation == ui_text_output_object) {
        assert(cause == ui_text_operation_denied);
        ++outputDenials;
        return;
    }
    assert(operation == ui_text_set_origin && cause == ui_text_home_unknown);
    ++toolReferenceErrors;
}
template<class... Args> void showError(Args...) { assert(false); }
template<class... Args> void showInformation(Args...) { assert(false); }
unsigned pressureStops = 0;
bool expectPressureStop = false;
void doEmergencyStop() {
    assert(expectPressureStop);
    ++pressureStops;
    expectPressureStop = false;
}
bool isAnyScanRunning();
bool heatBedScanRunning() { return g_nHeatBedScanStatus != 0; }
bool zOffsetScanRunning() { return g_nZOSScanStatus != 0; }
void discardScans() { g_nHeatBedScanStatus = g_nZOSScanStatus = 0; }
namespace Drv8711 { void setExtruderStandby(bool) {} }

struct DmsInput {
    bool disconnected = false;
    bool wrongConfiguration = false;
    bool timed = false;
    uint32_t startedAt = 0;
    StrainGauge::Sample published{};
    // Supplied ADC boundary events for the shared lifecycle replay. The real
    // driver/TWI acknowledgment is independently covered by fresh-runtime.
    bool fresh = false;
    uint8_t events = StrainGauge::None;
    uint32_t freshStartedAt = 0;
    StrainGauge::Sample freshPublished{};

    void tick() {
        if (++clockMs - startedAt < 125)
            return;
        published = {startedAt, clockMs, static_cast<uint16_t>(published.sequence + 1), forceDigits};
        startedAt = clockMs;
    }
} dmsInput;

bool StrainGauge::history(uint8_t age, Sample& sample) const {
    if (dmsInput.fresh) {
        if (age || !dmsInput.freshPublished.sequence) return false;
        sample = dmsInput.freshPublished;
        return true;
    }
    if (age || (dmsInput.timed && !dmsInput.published.sequence))
        return false;
    sample = dmsInput.timed ? dmsInput.published : Sample{clockMs, clockMs, 1, forceDigits};
    return true;
}

StrainGauge::Availability StrainGauge::latest(uint32_t now, Sample& sample) const {
    ++strainGaugeReads;
    if (dmsInput.disconnected || dmsInput.wrongConfiguration)
        return Availability::Fault;
    if (!history(0, sample)) return Availability::Waiting;
    // The fresh lifecycle fixture uses the same production age predicate as
    // final metadata validation. Untimed legacy scan input remains explicit.
    return !dmsInput.fresh || sampleFreshFor(now, sample) ? Availability::Ready : Availability::Fault;
}

StrainGauge::Availability StrainGauge::latestForScan(uint32_t now, Sample& sample) const {
    return latest(now, sample);
}

uint8_t StrainGauge::service(uint32_t now, TriggerMode) {
    assert(interruptsEnabled);
    const uint8_t events = dmsInput.events;
    dmsInput.events = None;
    if (events & Started) dmsInput.freshStartedAt = now;
    if (events & Published) {
        assert(dmsInput.fresh && now - dmsInput.freshStartedAt >= 125);
        dmsInput.freshPublished = {dmsInput.freshStartedAt, now,
            uint16_t(dmsInput.freshPublished.sequence + 1), forceDigits};
        // Supplied hardware frame, one retained slot. Let the actual
        // currentFreshFor implementation inspect the real owner's cache;
        // do not replace its identity/age decision with a fixture boolean.
        history_[0] = dmsInput.freshPublished;
        historyNext_ = historySize_ = 1;
        availability_ = Availability::Ready;
    }
    if (events & Failed) availability_ = Availability::Fault;
    return events;
}

namespace Calibration { ScanPressure scanPressure; }

namespace Printer {
extern PrintPause pause;
extern PrintJob printJob;
extern StartLine startLine;
ZOffset zOffset;
SenseOffsetControl senseOffsetControl{SENSIBLE_PRESSURE_MAX_OFFSET};
extern FirstModelLayer senseOffsetMinimum;
PressureProtection pressureProtection;
StrainGauge strainGauge;
ExtrusionPlanner extrusionPlanner;
DirectPosition extruderDirect;
ZMotion zMotion(zStepsPerMm);
PrintLayers layers{zStepsPerMm};
DigitCompensation digitCompensation{
    short(std::abs(EMERGENCY_PAUSE_DIGITS_MAX) * 0.7), short(std::abs(EMERGENCY_PAUSE_DIGITS_MAX))
};
XYMotion xyMotion;
bool xyMinHit[2] = {}, xyMaxHit[2] = {};
int8_t stoppedDirectAxis = -1;
WobbleCorrection wobbleCorrection;
long directCurrentSteps[4] = { 0, 16, 8, 0 };
struct DirectDisplacement {
    long displacement;
    long steps() const { return displacement; }
};
DirectDisplacement directPosition(uint8_t axis) { return {directCurrentSteps[axis]}; }
CartesianPlanner cartesianPlanner;
float axisStepsPerMM_[4] = { 160.0f, 160.0f, zStepsPerMm, 280.0f };
float axisMMPerSteps_[4] = { 1.0f / 160, 1.0f / 160, 1.0f / zStepsPerMm, 1.0f / 280 };
float maxFeedrate[4] = { 200, 200, 9, 25 };
uint32_t maxPrintAccelerationStepsPerSquareSecond[4] = { 100000, 100000, 100000, 100000 };
uint32_t maxTravelAccelerationStepsPerSquareSecond[4] = { 100000, 100000, 100000, 100000 };
float homingFeedrate_[3] = { 60.0f, 60.0f, 5.0f };
float axisLengthMM[3] = { 170.0f, 245.0f, 200.0f };
long maxSoftEndstopSteps_[2] = { 170 * 160L, 245 * 160L };
MoveTarget moveTarget;
float feedrate = 10.0f;
GCodeModes gcodeModes;
float menuExtrusionFactor = 1.0f;
ExtrusionCompensation extrusionCompensation;

ExtrusionOutput extrusionOutput;
MachineInactivity inactivity;
IdleStatus idleStatus;
bool jogOwnsDirect = false, jogReleased = false;
bool panelJogActive() { return jogOwnsDirect; }
bool canStartPanelJog();
void releasePanelJog();
constexpr float maxXYJerk = 8.0f, maxZJerk = 0.5f;
float stepsPerMm(uint8_t axis) { return axisStepsPerMM_[axis]; }
void setStepsPerMm(uint8_t axis, float value) { axisStepsPerMM_[axis] = value; }
float mmPerStep(uint8_t axis) { return axisMMPerSteps_[axis]; }
float axisMaxFeedrate(uint8_t axis) { return maxFeedrate[axis]; }
float axisHomingFeedrate(uint8_t axis) { return homingFeedrate_[axis]; }
float axisLengthMm(uint8_t axis) { return axisLengthMM[axis]; }
long xyMaxSteps(uint8_t axis) { return maxSoftEndstopSteps_[axis]; }
float xyJerkLimit() { return maxXYJerk; }
float zJerkLimit() { return maxZJerk; }
const uint32_t* accelerationSteps(bool printing) { return printing ? maxPrintAccelerationStepsPerSquareSecond : maxTravelAccelerationStepsPerSquareSecond; }
bool axesHomed = true;
int feedrateMultiply = 100;
float requestedFeedrate() { return feedrate; }
int feedrateMultiplier() { return feedrateMultiply; }
float flowMultiplier() { return menuExtrusionFactor; }
int32_t manualExtrusionSteps() { return int32_t(std::lround(0.25f * stepsPerMm(E_AXIS))); }

bool debugErrors() { return false; }
bool infoLogging = false;
bool debugInfo() { return infoLogging; }
bool outputSafetyLatched = false;
bool heatingInhibited() { return outputSafetyLatched; }
bool areAxisHomed() { return axesHomed; }
bool xyHomed[] = {true, true};
uint8_t toolRehomeAxes = 0;
bool toolHomingRequired() { return toolRehomeAxes != 0; }
bool movementUnlocked() { return !printJob.machineFaulted() && !toolHomingRequired(); }
void requireToolHoming(uint8_t axes) {
    toolRehomeAxes |= axes;
    if(axes&1) xyHomed[X_AXIS]=false;
    if(axes&2) xyHomed[Y_AXIS]=false;
}
bool isAxisHomed(int axis) { return axis < Z_AXIS ? xyHomed[axis] : true; }
int32_t directSteps(uint8_t axis) { return directCurrentSteps[axis]; }
bool isMinEndstopHit(uint8_t axis) { return xyMinHit[axis]; }
bool isXYMaxEndstopHitLocked(uint8_t axis) { return xyMaxHit[axis]; }
void stopDirectAxis(uint8_t axis) { stoppedDirectAxis = axis; }
bool isZMaxEndstopHit() { return zMotion.maxEndstopHit(); }
bool isZMinEndstopHit() { return ZMotion::minSwitchHit(); }
bool zStepperEnabled() { return true; }
bool needsCMPwait() { return false; }
void disableAllSteppersNow() {
    assert(extrusionOutput.pendingSteps() == 0);
    ++motorShutdowns;
}
void stopPrint();
void finishPrintStop();
bool isAnyTempsensorDefect(){return false;} // terminal transition tested with actual source separately
void stopForThermalFault(){assert(false);}
void latchMotionFault(){assert(false && "valid fixture parking must be representable");}
void applyAdvanceSettings();
void homeZAxis();
void homeDigits();
void beginSenseOffsetSelection();
void loseSenseOffsetReferenceLocked();
void admitPrintMotion();
char anyHomeDir(uint8_t axis) {
    assert(axis == Z_AXIS);
    return -1;
}
inline void disableCMPnow();
void setHomed(int8_t x, int8_t y, int8_t z) {
    if (x != -1) xyHomed[X_AXIS] = x;
    if (y != -1) xyHomed[Y_AXIS] = y;
    if (z != -1) zMotion.setHomed(z);
    if (!z)
        disableCMPnow();
}
// Model the endstop contact and backoff used by homeZAxis().
bool queueRelativeMMCoordinates(float x, float y, float z, float e, float, bool wait, QueueMoveMode mode) {
    assert(!x && !y && z && !e && wait);
    assert(mode == (z < 0 ? QueueMoveMode::HomingToEndstop : QueueMoveMode::Homing));
    const bool checkEndstop = mode == QueueMoveMode::HomingToEndstop;
    const int32_t steps = zMotion.motorSteps() + int32_t(z * axisStepsPerMM_[Z_AXIS]);
    zMotion.setMotorReference(checkEndstop ? std::max(int32_t(0), steps) : steps);
    return true;
}
void setXAxisSteps(int32_t steps, float mm);
void setYAxisSteps(int32_t steps, float mm);
void setZAxisSteps(int32_t steps, float mm);
void setEPositionMM(float value, float remainder = 0.0f);
void setOrigin(float,float,float);
void setFeedrate(float value);
bool queueGCodeCoordinates(GCode*);
bool queueRelativeMMCoordinatesActual(float, float, float, float, float, bool, QueueMoveMode, uint16_t);
void offsetRelativeStepsCoordinatesActual(int32_t, int32_t, int32_t, int32_t, DirectMoveMode);
void unmarkAllSteppersDisabled() {}
void updateWobbleFixOffsets();
void updateWobbleFixOffsets(WobbleCorrection& correction);
int32_t prepareDestinationSteps(uint8_t axis);
bool prepareDestinationSteps(uint8_t axis, MoveTarget& target, WobbleCorrection& correction, int32_t& result);
float getDirectMM(uint8_t axis) { return directCurrentSteps[axis] * axisMMPerSteps_[axis]; }
int32_t softwareEndstopSteps(uint8_t axis) {
    return axis == Z_AXIS ? zMotion.maxSteps() : maxSoftEndstopSteps_[axis];
}
void offsetRelativeStepsCoordinates(long x, long y, long z, long e, DirectMoveMode task = DirectMoveMode::Configured);
}

void requestInterruptPause() {
    Printer::pause.request(PrintPause::Destination::Park);
}

bool fixtureZDirection = false, fixtureZStep = false;
bool READ(int pin) {
    const int32_t motor = Printer::zMotion.motorSteps();
    if (pin == Z_MIN_PIN)
        return motor > 0;
    if (pin == Z_DIR_PIN) return fixtureZDirection;
    assert(pin == Z_MAX_PIN);
    return motor < 200000;
}
void WRITE(int pin, bool high) {
    assert(!interruptsEnabled && (pin == Z_DIR_PIN || pin == Z_STEP_PIN));
    if (pin == Z_DIR_PIN) fixtureZDirection = high;
    else fixtureZStep = high;
}

#include "RMathBounds.h"

namespace RMath {
float sqr(float value) { return value * value; }
float min(float a, float b) { return std::min(a, b); }
int32_t min(int32_t a, int32_t b) { return std::min(a, b); }
float max(float a, float b) { return std::max(a, b); }
int32_t max(int32_t a, int32_t b) { return std::max(a, b); }
}

#include "tool-offsets.inc"
struct TemperatureController {
    static bool autotuneActive() { return false; }
    bool calibrationValid = true;
    bool pidCalibrationValid() const { return calibrationValid; }
    float targetTemperatureC = 200.0f;
    float currentTemperatureC = 200.0f;
    uint8_t sensorType = 1;
    bool fresh = true; // Independently controlled sample age at the actual wait boundary.
    bool readingFresh(uint32_t = 0) const { return fresh; }
    bool displayReadingFresh(uint32_t = 0) const { return fresh; }
    // Supplied thermal state declares a just-published display reading at
    // query time. Actual converted timestamps/age endpoints have their own
    // thermal-cadence replay; this fixture retains a finite 151 ms budget.
    uint16_t displayReadingValidFor(uint32_t) const { return fresh ? 151 : 0; }
    bool isSensorDefect() const { return false; }
    bool isSensorDecoupled() const { return false; }
    uint16_t heaterCutoffC = 275;
    uint16_t effectiveCutoffC() const { return heaterCutoffC; }
    uint16_t maximumTargetC() const { return HotendTemperatureLimit::maximumTargetC(heaterCutoffC); }
    uint8_t pwmIndex = 0; // Every heater in this pause fixture is a hotend.
    #include "thermal-wait-contract.inc"
};

struct Extruder {
    static bool allHeatersCalibrated() { return current->tempControl.pidCalibrationValid(); }
    TemperatureController tempControl;
    int8_t stepperDirection = 0;
    uint8_t id = 0;
    bool enabled = false;
    int deliveredSteps = 0;
    ToolOffsets offsetMM{0,0};
    float maxEJerk = 6.0f;
    float advanceL = 0.0f;

    static Extruder* current;
    static float motionJerk() { return current->maxEJerk; }
    static unsigned stepPulses, trailingEdges;
    static void setDirection(bool forward) { current->stepperDirection = forward ? 1 : -1; }
    static void step() { assert(!interruptsEnabled); ++stepPulses; }
    static void unstep() { assert(!interruptsEnabled); ++trailingEdges; }
    static void timedStep(volatile int16_t& pending, int16_t remaining) {
        step();
        pending = remaining;
        unstep();
        current->deliveredSteps += current->stepperDirection;
    }
    static bool selectExtruderById(uint8_t id, bool waitThroughPause = false);
    static void applyCurrentSettings() {}
    static bool setTemperatureForExtruder(float temperature, int tool,
        TemperatureController::TargetRequest request = TemperatureController::TargetRequest::Ordinary);
    static void setHeatedBedTemperature(float temperature) { bedTemperature = temperature; }
    static void setTemperatureForAllExtruders(float temperature) {
        for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool)
            setTemperatureForExtruder(temperature, tool);
    }
    static float& bedTemperature;
};

Extruder extruder[NUM_EXTRUDER];
Extruder* Extruder::current = extruder;
unsigned Extruder::stepPulses = 0, Extruder::trailingEdges = 0;
// Keep the pre-existing lifecycle bed-temperature assertions on the same
// modeled actuator that the actual new standby owner observes.
static TemperatureController fixtureBedController = [] {
    TemperatureController controller;
    controller.targetTemperatureC = 60.0f;
    controller.currentTemperatureC = 60.0f;
    controller.pwmIndex = NUM_EXTRUDER;
    return controller;
}();
float& Extruder::bedTemperature = fixtureBedController.targetTemperatureC;
constexpr uint8_t NUM_TEMPERATURE_LOOPS = NUM_EXTRUDER + 1;
static TemperatureController* const tempController[NUM_TEMPERATURE_LOOPS] = {
    &extruder[0].tempControl,
#if NUM_EXTRUDER > 1
    &extruder[1].tempControl,
#endif
    &fixtureBedController
};

bool Extruder::setTemperatureForExtruder(float temperature, int tool,
                                         TemperatureController::TargetRequest request) {
    // This motion fixture models the setter boundary, not PID/admission.
    // The real controller and wrapper contract is separately replayed.
    using Request = TemperatureController::TargetRequest;
    using Change = PrintPause::HotendTargetChange;
    if (tool < 0 || tool >= NUM_EXTRUDER)
        return false;
    auto& heater = extruder[tool].tempControl;
    if (temperature > heater.maximumTargetC() || temperature < 0) {
        temperature = std::max(0.0f, std::min(temperature, float(heater.maximumTargetC())));
        if (request != Request::ForcedOff) request = Request::Adjusted;
    }
    heater.targetTemperatureC = request == Request::ForcedOff ? 0.0f : temperature;
    const bool accepted = request == Request::Ordinary || request == Request::Pause;
    if (request != Request::Pause || !accepted)
        Printer::pause.hotendTargetChanged(uint8_t(tool), !accepted ? Change::Invalidated
            : heater.heatingRequested() ? Change::AcceptedActive : Change::AcceptedPassive);
    return accepted;
}

constexpr uint8_t fixtureQueueCapacity = 40;
constexpr uint32_t fixtureWireBaudrate = 250000UL;
class MoveQueue;
#include "direct-phase-firmware.inc"
#include "PreparedDirectProfile.h"
#include "ExactQueuedPeriod.h"
struct PrintLine {
#include "direct-control-firmware.inc"

    bool moveZ = false;
    bool positiveE = false;
    bool moveXY = false;
    bool moveE = false;
    bool abortAtEndstops = false;
    bool isAbortAtEndstops() const { return abortAtEndstops; }
    bool isPositiveMoveOfAxis(uint8_t axis) const {
        uint8_t mask = 17 << axis;
        return (dir & mask) == mask;
    }
    bool isNegativeMoveOfAxis(uint8_t axis) const {
        return (dir & (17 << axis)) == (16 << axis);
    }
    void setMoveOfAxisFinished(uint8_t axis) { dir &= ~(16 << axis); }
    void setMoveOfAxis(uint8_t axis) { dir |= 16 << axis; }
    void setPositiveDirectionForAxis(uint8_t axis) { dir |= 1 << axis; }
    int32_t delta[4] = {};
    int32_t stepsRemaining = 0;
#include "step-profile-firmware.inc"
    union {
        LookaheadData lookahead{};
        PreparedDirectProfile::Limits directProfile;
    };
    StepProfile stepProfile{};
    float fullSpeed = 0;
    double timeInTicks = 0; // Test-only observed planner duration; not a firmware slot field.
    uint8_t primaryAxis = 0;
    volatile char task = DIRECT_IDLE;
    uint8_t flags = 0, joinFlags = 0, dir = 0;
#include "lookahead-flags-firmware.inc"
    uint8_t warmupDepth = 0;
    void setWaitForXLinesFilled(uint8_t depth) { warmupDepth = depth; }
    void setAxisSteps(uint8_t axis, int32_t steps);
    void setSegmentGeometry(const float axisDistanceMM[], bool conservativeUpper = false);
    bool isMoveOfAxis(uint8_t axis) const { return dir & (16 << axis); }
    bool isNoMove() const { return (dir & 240) == 0; }
    bool isXMove() const { return isMoveOfAxis(X_AXIS); }
    bool isYMove() const { return isMoveOfAxis(Y_AXIS); }
    bool isXNegativeMove() const { return isNegativeMoveOfAxis(X_AXIS); }
    bool isYNegativeMove() const { return isNegativeMoveOfAxis(Y_AXIS); }
    bool isZNegativeMove() const { return isNegativeMoveOfAxis(Z_AXIS); }
    bool isENegativeMove() const { return isNegativeMoveOfAxis(E_AXIS); }
    bool isEMove() const { return moveE || (dir & 128); }
    bool isEOnlyMove() const { return (dir & 240) == 128; }
    bool isZMove() const { return moveZ || isMoveOfAxis(Z_AXIS); }
    bool isXYZMove() const { return dir & 112; }
    bool isEPositiveMove() const { return positiveE || isPositiveMoveOfAxis(E_AXIS); }
    bool isXOrYMove() const { return moveXY || (dir & 48); }

    static PrintLine direct;
    static MoveQueue queue;
    static void publishWarmup();
    static int linesCount;
    static QueueTask queuedTask;
    static int stopRequests;
    static bool hasLines() { return linesCount; }
    static bool directMoveActive() { return direct.task != DIRECT_IDLE; }
#include "active-move-firmware.inc"
    static int queuedMoveCount() { return linesCount; }
    static bool hasStoppableDirectMove();
    static unsigned plannedMoves;
    static float plannedFeedrate;
    static uint16_t plannedXYAcceleration;
    static uint8_t plannedClearAxes;
    static bool updatesWobble, ordinaryHostMove;
    static bool publishesMove;
    static bool waitForFreeLine() {
        if (duringQueueAdmission) duringQueueAdmission();
        return !Printer::printJob.commandsBlocked();
    }
    static QueueMoveResult prepareQueueMoveActual(MoveTarget& draft, QueueMoveMode mode,
                                                  uint8_t pathOptimize, float feedrate,
                                                  bool updateWobble=false, uint8_t clearWobbleAxes=0, bool ordinaryHost=false,
                                                  uint16_t xyAccelerationLimit=0);
    static bool replayQueuePublication;
    static QueueMoveResult prepareQueueMove(MoveTarget& draft, QueueMoveMode mode, bool optimize, float feedrate, bool wobble, uint8_t clearAxes=0, bool ordinaryHost=false, uint16_t xyAccelerationLimit=0) {
        if (replayQueuePublication)
            return prepareQueueMoveActual(draft,mode,optimize,feedrate,wobble,clearAxes,ordinaryHost,xyAccelerationLimit);
        plannedXYAcceleration = xyAccelerationLimit;
        plannedClearAxes = clearAxes;
        ++plannedMoves;
        plannedFeedrate = feedrate;
        updatesWobble = wobble;
        ordinaryHostMove = ordinaryHost;
        Printer::moveTarget=draft;
        return publishesMove ? QueueMoveResult::Published : QueueMoveResult::NoMotion;
    }
    static void abortDirectMoveForEmergency() { direct.stepsRemaining=0; direct.task=DIRECT_IDLE; }
    static void applyDirectStop();
    static void stopDirectMove() { ++stopRequests; applyDirectStop(); }
    static void discardQueuedMoves() { linesCount = 0; queuedTask = QueueTask::None; }
    static void queueTask(QueueTask task) {
        assert(!interruptsEnabled && linesCount < fixtureQueueCapacity);
        queuedTask = task;
        ++linesCount;
    }
};

#include "SenseOffsetMinimum.h"
namespace Printer {FirstModelLayer senseOffsetMinimum;}
PrintLine PrintLine::direct;
bool PrintLine::publishesMove = true;

// Hardware seam for the already separately replayed guarded XYZ executor.
// Actual PrintJob, waitForMotion and physical E COMPA remain in this TU.
GuardedMoveResult PrintLine::runGuardedMoveTo(uint8_t axis,int32_t target,uint16_t rate,
                                              GuardedStop stop,GuardedMoveOwner owner) {
    assert(interruptsEnabled && Printer::printJob.presenting());
    assert(!hasLines() && !directMoveActive() && !Printer::extrusionOutput.pendingSteps());
    assert(rate && stop==GuardedStop::Distance && owner==GuardedMoveOwner::Presentation);
    assert(!Printer::zMotion.compensationEnabled() && Printer::zMotion.correctionCleared());
    assert(Extruder::bedTemperature==0);
    for(const auto& tool:extruder)assert(tool.tempControl.targetTemperatureC==0);
    if(axis==Z_AXIS) {
        assert(!(outputAxes%2) && target==Printer::softwareEndstopSteps(Z_AXIS));
        ++objectOutputs;
        Printer::zMotion.setMotorReference(target);
    } else {
        assert(axis==Y_AXIS && outputAxes%2);
        assert(Printer::zMotion.motorSteps()==Printer::softwareEndstopSteps(Z_AXIS));
        assert(target==Printer::softwareEndstopSteps(Y_AXIS)-int32_t(std::ceil(20.0*Printer::stepsPerMm(Y_AXIS))));
        Printer::xyMotion.setMotorSteps(Y_AXIS,target);
    }
    ++outputAxes;
    return {GuardedMoveStatus::PositionReached,target};
}

// Lifecycle-only fixture. The separate motion replay calls the real local helper.
void recordPrimeCoordinates(uint8_t axes, float x, float y, float z, float e, float speed) {
    using namespace Printer;
    assert(startLine.active() && !printJob.commandsBlocked());
    assert(axes == 7 || axes == 11 || axes == 2);
    ++primeMoves;
    ++PrintLine::linesCount;
    if (primeMoves == 1)
        primeApproach = {x, y, z, e, speed, axes};
    if (primeMoves == 2)
        firstPrimeSegment = {x, y, z, e, speed, axes};
    if (axes == 2)
        ++primeSpacingMoves;
    if (axes & (1u << Z_AXIS))
        zMotion.setNominalSteps(std::lround(z * axisStepsPerMM_[Z_AXIS]));
    if (axes & (1u << E_AXIS)) {
        setEPositionMM(e);
        extrusionPlanner.restoreStepRemainder(0.375f);
        extrusionCompensation.restoreRemainderUnits(ExtrusionCompensation::prepareRatio(0.25f));
    }
}
int PrintLine::linesCount = 3;
QueueTask PrintLine::queuedTask = QueueTask::None;
int PrintLine::stopRequests = 0;
bool PrintLine::replayQueuePublication=false;
unsigned PrintLine::plannedMoves = 0;
float PrintLine::plannedFeedrate = 0;
uint16_t PrintLine::plannedXYAcceleration = 0;
uint8_t PrintLine::plannedClearAxes = 0;
bool PrintLine::updatesWobble = false;
bool PrintLine::ordinaryHostMove = false;
const int32_t queuedPrimarySteps = 1, directPrimarySteps = 1;
bool hasQueuedOvertravel() { return false; }

struct StepExecutor {
    // The lifecycle fixture has no running Timer1 trajectory. An explicit
    // injected brake-in-progress keeps foreground pause work out.
    static bool queueMoving;
    static bool queuedMotionMoving() { return queueMoving; }
#include "step-clock-firmware.inc"
    static StepErrors stepErrors[2];
    static StepClock stepClocks[2];
    static uint32_t armDirectStep(PrintLine& move);
    static void updateAdvanceSteps(const PrintLine& move, uint16_t speed);
};
StepExecutor::StepErrors StepExecutor::stepErrors[2] = {};
StepExecutor::StepClock StepExecutor::stepClocks[2] = {};
bool StepExecutor::queueMoving=false;

struct UIDisplay {
    int menuLevel = 1, menuPos[1] = {};
    int flags = 0;
    // Panel owner model; production's scope is also exercised by UI tests.
    struct ScopedActionExclusion {
        explicit ScopedActionExclusion(UIDisplay&) {}
        void markHoming() {}
    };
    void exitmenu() {}
    void initializeLCD() {}
    void setStatusP(const char*) {}
    void refreshPage() {}
    void pressPlay();
    void senseOffsetUpAction();
    void senseOffsetDownAction();
} uid;

enum FirmwareState { Paused, Processing, WaitHeater };
namespace Commands {
bool panelJogEntryAllowed();
void serviceStrainGauge();
void checkForPeriodicalActions(FirmwareState);
enum class MotionWait { QueueAndZ, AllOutputs };
enum class PauseWait { Resume, Cancel };
bool waitForMotion(MotionWait motion, PauseWait pause);
int panelFeedrateRequest = 0;
void changeFeedrateMultiply(int percent) { panelFeedrateRequest = percent; }
void printCurrentPosition() {}
void setFanSpeed(uint8_t) {}
}

void showInvalidSyntax(int){assert(false);}
struct GCode {
    int M=3006;
    long S = 0, P = 0;
    float E = 0, F = 0, I = 1, X = 0, Y = 0, Z = 0;
    bool explicitP = false, explicitS = false, explicitX = false, explicitY = false;
    bool hasS() const { return explicitS || S != 0; }
    bool hasP() const { return explicitP || P != 0; }
    bool hasE() const { return E != 0; }
    bool hasF() const { return F != 0; }
    bool hasI() const { return I != 0; }
    float getI() const { return I; }
    bool hasX() const { return explicitX || X != 0; }
    bool hasY() const { return explicitY || Y != 0; }
    bool hasZ() const { return Z != 0; }
    bool hasNoXYZ() const { return !hasX() && !hasY() && !hasZ(); }
    // This lifecycle fixture derives presence from its synthetic fields.
    // The full decoded GCode masks are independently replayed by stepper-timeout.py.
    bool hasOnlyMFields(uint16_t allowed) const {
        using namespace GCodeFields;
        const uint16_t params = MField | (hasS() ? SField : 0) | (hasP() ? PField : 0)
            | (hasX() ? XField : 0) | (hasY() ? YField : 0) | (hasZ() ? ZField : 0)
            | (hasE() ? EField : 0) | (hasF() ? FField : 0);
        const uint16_t params2 = hasI() ? IField : 0;
        return !(params & ~(mMetadataFields | allowed)) && !params2;
    }
};

GCode* hostFrame = nullptr;
struct GCodeInput {
    static GCode* peekCurrentCommand() { return hostFrame; }
    static void readFromSerial() {
        assert(Printer::printJob.hostCommandsBlocked());
        ++incomingReads;
    }
    static bool dispatchDeferred() { return false; }
};

void showIdle() {}
#define X45_IS_CASE_FAN 0
constexpr uint32_t expectedIdleStatusDelayMs = 500;
namespace Printer {
bool areAllSteppersDisabled() { return false; }
}

long getZMeshDepth(long x, long y) {
    ++meshDepthReads;
    return 37 + x / 32 - y / 64;
}

long getZMeshShape(long x, long y) {
    return getZMeshDepth(x,y) - g_offsetZCompensationSteps;
}
void fixtureReference(int32_t steps) {
    auto offset=Printer::zOffset.persistentOffset();
    assert(BedMeshProfile::stepsToFine(steps,Printer::stepsPerMm(Z_AXIS),offset.referenceFine));
    assert(Printer::zOffset.setPersistentOffset(offset,Printer::stepsPerMm(Z_AXIS)));
}
namespace BedMesh {
bool setManualOffset(int32_t micrometers) {
    if (!profileReady) return false;
    if (!Printer::zOffset.setManualMicrometers(micrometers,Printer::stepsPerMm(Z_AXIS))) return false;
    ++EEPROM::persistenceCommits;return true;
}
}

constexpr uint8_t OCF0A = 1;
uint8_t EXTRUDER_OCR = 0, TCNT0 = 0;
struct Timer0Flags {
    uint8_t pending = 0;
    void operator=(uint8_t clear) { pending &= ~clear; }
} TIFR0;
#define ISR(vector, ...) void vector()
#define EXTRUDER_TIMER_VECTOR advanceCompareInterrupt

// Model only the durable transport boundary. Production settings publication,
// band validation and typed patch construction are replayed below.
namespace EEPROM {
using namespace EepromZones;
bool loaded = true;
bool allowCommit = true;
enum class Result { Ok, Failed };
bool accept(Result result) { return result == Result::Ok; }
bool persist(const Patch* edits, uint8_t count) {
    assert(interruptsEnabled);
    assert(patchMask(edits, count));
    if (!allowCommit) return false;
    bool changed = false;
    for (uint8_t i = 0; i < count; ++i) {
        const auto& p = edits[i];
        if (p.width == 2) {
            changed |= FixtureEeprom::words[p.pos] != int16_t(p.bits);
            FixtureEeprom::words[p.pos] = int16_t(p.bits);
        } else {
            assert(p.width == 4);
            changed |= FixtureEeprom::dwords[p.pos] != int32_t(p.bits);
            FixtureEeprom::dwords[p.pos] = int32_t(p.bits);
        }
    }
    if (changed) ++persistenceCommits;
    return true;
}
struct Session {
    Result read(uint8_t id, uint8_t* data, uint8_t n, uint32_t& alerts) {
        assert(interruptsEnabled && id == Pressure);
        BlockEncoder enc(id, data, n);
        enc.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMIN, FixtureEeprom::readDword(EPR_RF_EMERGENCYPAUSEDIGITSMIN));
        enc.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMAX, FixtureEeprom::readDword(EPR_RF_EMERGENCYPAUSEDIGITSMAX));
        enc.u16(Field::F_RF_EMERGENCYZSTOPDIGITSMIN, FixtureEeprom::readWord(EPR_RF_EMERGENCYZSTOPDIGITSMIN));
        enc.u16(Field::F_RF_EMERGENCYZSTOPDIGITSMAX, FixtureEeprom::readWord(EPR_RF_EMERGENCYZSTOPDIGITSMAX));
        assert(enc.complete());
        alerts = 0;
        return Result::Ok;
    }
    Result patch(const Patch* edits, uint8_t count) {
        return persist(edits, count) ? Result::Ok : Result::Failed;
    }
};
Session session() { return {}; }
void publishSenseOffsetSettings() {
    // Fixture for reload; actual LiveSettings decoder covered by EEPROM replay.
    Printer::senseOffsetControl.publishStoredLimits(
        FixtureEeprom::readWord(EPR_RF_MOD_SENSEOFFSET_DIGITS),
        FixtureEeprom::readWord(EPR_RF_MOD_SENSEOFFSET_OFFSET_MAX));
}
}

namespace ThermalEmergency {
bool reportPrintStop(){return true;}
void releaseStopReport(){}
struct Ledger {bool active() const {return false;}};
const Ledger& faultLedger(){static Ledger l;return l;}
}
// Heater GPIO and Timer3 register model for the actual Advance expiry
// check. No heater time advances during the ordinary motion replays.
// The host fixture deliberately does not include the AVR pin-register
// header. Distinct test pins retain the same three heater owners.
#define X4_PIN 100
#define X8_PIN 101
#define X10_PIN 102
constexpr uint8_t OCIE3A=1, OCIE3B=2, OCIE3C=3;
static uint8_t TIFR3=0, TIMSK3=0;
static bool heaterLeaseFailed=false;
namespace HAL { bool heaterLeaseFault() { return heaterLeaseFailed; } }
static uint8_t heaterGrantProgress=0;
static volatile uint8_t requestedDuty[NUM_EXTRUDER+1]={};
namespace HAL { uint8_t outputDuty(uint8_t heater) { assert(heater < NUM_TEMPERATURE_LOOPS); return requestedDuty[heater]; } }
static bool leaseReplayPins[NUM_EXTRUDER+1]={};
static void leaseReplayWrite(int pin, bool level) {
    assert(!interruptsEnabled && !level);
    if(pin==X4_PIN) leaseReplayPins[0]=level;
#if NUM_EXTRUDER > 1
    else if(pin==X8_PIN) leaseReplayPins[1]=level;
#endif
    else {
        assert(pin==X10_PIN);
        leaseReplayPins[NUM_EXTRUDER]=level;
    }
}
#include "MotorWake.h"
MotorWake motorWake;
// Preserve the separate heater-GPIO binding of the former local WRITE macro.
namespace LeaseReplayGpio {
template<int Number> struct Pin {
    static void write(bool value) { leaseReplayWrite(Number,value); }
    static void high() { write(true); }
    static void low() { write(false); }
};
}
// Independent actuator seam: actual all-channel grant invalidation is
// exercised by heater-lease-integrated.py. This fixture observes the
// Stop admission ordering while preserving the admitted physical E tail.
namespace HAL {
void revokeAllHeaters() {
    assert(interruptsEnabled && (Printer::printJob.commandsBlocked() || Printer::printJob.presenting()));
    InterruptProtectedBlock lock;
    for (uint8_t h = 0; h <= NUM_EXTRUDER; ++h) {
        requestedDuty[h] = 0;
        leaseReplayPins[h] = false;
    }
    TIMSK3 = 0;
    heaterGrantProgress = 0;
}
}
#include "pause-sense-offset-firmware.inc"
static_assert(MoveQueue::capacity == fixtureQueueCapacity, "production queue capacity");

bool advanceTimerArmed() {
    assert((EXTRUDER_TIMSK & ~_BV(EXTRUDER_OCIE)) == otherTimer0Interrupts);
    return EXTRUDER_TIMSK & _BV(EXTRUDER_OCIE);
}

bool fireAdvanceCompare(uint8_t latency = 0) {
    if (!advanceTimerArmed())
        return false;
    InterruptProtectedBlock lock;
    TCNT0 = EXTRUDER_OCR + latency;
    TIFR0.pending &= ~_BV(OCF0A); // The AVR clears this flag on vector entry.
    advanceCompareInterrupt();
    return true;
}

// The fixture begins at TCNT0 == OCR0A with a full calibrated cooldown.
// Its first, natural match only starts that wait.
void checkInitialAdvanceCompare(uint8_t interval) {
    const uint8_t oldTarget = TCNT0;
    const auto pending = Printer::extrusionOutput.pendingSteps();
    const auto pulses = Extruder::stepPulses;
    assert(advanceTimerArmed() && EXTRUDER_OCR == oldTarget);
    assert(fireAdvanceCompare() && EXTRUDER_OCR == uint8_t(oldTarget + interval + 1));
    assert(Printer::extrusionOutput.pendingSteps() == pending && Extruder::stepPulses == pulses);
}

// The lifecycle fixture injects a settled motor slot, not a Timer1 GPIO edge.
void settleECompare() {
    unsigned n=0;
    while (advanceTimerArmed()) {
        assert(fireAdvanceCompare());
        assert(++n<100000);
    }
}
void executeSettledNominalSlot(PrintLine* move, bool queued) {
    auto& output=Printer::extrusionOutput;
    assert(!output.advanceEnabled() && !output.pendingSteps());
    executeExtrusionStep(move,queued);
    settleECompare();
    assert(!output.pendingSteps());
}

void withStartLine(const std::function<void()>& action) {
    assert(!duringPeriodicActions);
    if (learningMotionOwned) stopLearningMotion();
    PrintLine::linesCount = 0;
    skipPrimeAt = primePolls + 1;
    duringPeriodicActions = [&] {
        if (++primePolls == skipPrimeAt) {
            action();
            uid.pressPlay();
        }
    };
    GCode command;
    Printer::startLine.run(command);
    duringPeriodicActions = nullptr;
    skipPrimeAt = 0;
}

void poll() {
    clockMs += expectedPauseIntervalMs + 1;
    Commands::serviceStrainGauge();
    handleStrainGaugeFeatures(clockMs);
    recalculateZCompensation();
}

void sample(short force, int count = 1) {
    forceDigits = force;
    for (int i = 0; i < count; ++i)
        poll();
}

void startLearningMotion(int32_t z) {
    // Explicit executor input for this lifecycle fixture: an ordinary flat
    // positive XY/E move has entered its first actual step at height z.
    auto& queue = PrintLine::queue;
    queue.clear();
    auto& move = queue.writeSlot();
    move = PrintLine{};
    move.setAxisSteps(X_AXIS, 100000);
    move.setAxisSteps(E_AXIS, 100000);
    move.primaryAxis = X_AXIS;
    move.stepsRemaining = 99999;
    move.joinFlags |= FLAG_JOIN_EXTRUDING;
    Printer::zMotion.setNominalSteps(z);
    {
        InterruptProtectedBlock lock;
        Printer::senseOffsetMinimum.publish(move, z, true, false, true,
                                             int32_t(Printer::stepsPerMm(Z_AXIS)));
    }
    queue.publish(true);
    queue.activateFront();
    activateLearningMinimum(move);
    StepExecutor::queueMoving = true;
    learningMotionOwned = true;
}

void stopLearningMotion() {
    InterruptProtectedBlock lock;
    Printer::senseOffsetControl.revokeObservationLocked();
    StepExecutor::queueMoving = false;
    PrintLine::queue.clear();
    learningMotionOwned = false;
}

void supplySenseEvent(uint8_t events) {
    assert(dmsInput.events == StrainGauge::None);
    dmsInput.events = events;
    Commands::serviceStrainGauge();
    assert(dmsInput.events == StrainGauge::None);
}

void settleLearningCorrection() {
    // Run the real coupled CMP publication and physical correction owner.
    // Ordinary moving-mesh tracking stays live after the one-shot barrier.
    recalculateZCompensation();
    InterruptProtectedBlock lock;
    unsigned pulses = 0;
    while (!Printer::zMotion.correctionSettledLocked()) {
        assert(Printer::zMotion.stepCorrection());
        ZMotion::finishPulse();
        assert(++pulses < 10000);
    }
}

void freshSamples(short force, unsigned count = 1) {
    forceDigits = force;
    dmsInput.fresh = true;
    for (unsigned i = 0; i < count; ++i) {
        // Consume any dirty numeric window before the new conversion, and
        // require an actual published/applied correction before its start.
        supplySenseEvent(StrainGauge::None);
        settleLearningCorrection();
        supplySenseEvent(StrainGauge::None);
        ++clockMs;
        supplySenseEvent(StrainGauge::Started);
        ++clockMs;
        supplySenseEvent(StrainGauge::Confirmed);
        if (StepExecutor::queuedMotionMoving() && Printer::pause.allowsQueueAdvance()
            && !Printer::extrusionOutput.blocked()) {
            PrintLine pulse;
            pulse.moveE = pulse.positiveE = true;
            pulse.delta[E_AXIS] = 1;
            InterruptProtectedBlock lock;
            // Actual admitted queued base E and actual physical COMPA drain;
            // these occur after the Confirmed service call has returned.
            executeSettledNominalSlot(&pulse, true);
        }
        clockMs += 124;
        supplySenseEvent(StrainGauge::Published);
        handleStrainGaugeFeatures(clockMs);
    }
    dmsInput.fresh = false;
}

void digitZero() {
    const auto readCurrentDigits = [] {
        int16_t digits = 0;
        assert(Printer::strainGauge.readDigits(clockMs, digits));
        return digits;
    };
    duringPeriodicActions = [] { dmsInput.tick(); };
    auto& gauge = Printer::strainGauge;
    const auto homeWithConversions = [] {
        dmsInput.timed = true;
        Printer::homeDigits();
        dmsInput.timed = false;
    };
    assert(gauge.effectiveZeroOffset() == 0);
    forceDigits = 1000;
    homeWithConversions();
    assert(gauge.effectiveZeroOffset() == 1000);
    // The first conversion started before the requested measurement window.
    // The stock policy consumes the next three, the separate stress build four.
    constexpr bool stock = ScanSettings::pressureReadCount == 3 &&
                           ScanSettings::pressureReadDelayMs == 15 &&
                           ScanSettings::pressureTolerance == 15;
    static_assert(stock || (ScanSettings::pressureReadCount == 4 &&
                            ScanSettings::pressureReadDelayMs == 3 &&
                            ScanSettings::pressureTolerance == 10),
                  "digit-zero replay policy");
    assert(dmsInput.published.sequence == (stock ? 4 : 5) &&
           clockMs == (stock ? 500 : 625));
    assert(readCurrentDigits() == 0);

    forceDigits = -1200;
    homeWithConversions();
    assert(gauge.effectiveZeroOffset() == -1200); // Fresh reference, even with a prior zero.
    assert(readCurrentDigits() == 0);
    forceDigits = -27767;
    assert(readCurrentDigits() == -26567);
    forceDigits = -27768;
    assert(readCurrentDigits() == -27768);
    forceDigits = 27766;
    assert(readCurrentDigits() == 28966);
    forceDigits = 27767;
    assert(readCurrentDigits() == 27767);

    forceDigits = 2400;
    const unsigned readsBeforeZero = strainGaugeReads;
    homeWithConversions();
    // Every complete homing refreshes the zero; no persistent/menu Off
    // state may bypass acquisition or the established plausibility guards.
    assert(strainGaugeReads > readsBeforeZero);
    assert(gauge.effectiveZeroOffset() == 2400);
    assert(readCurrentDigits() == 0);

    forceDigits = 5000;
    homeWithConversions();
    assert(!gauge.effectiveZeroOffset() && readCurrentDigits() == 5000);

    dmsInput.disconnected = true;
    int16_t digits = 5;
    assert(!gauge.readDigits(clockMs, digits) && digits == 5);
    short average = 5;
    assert(readAveragePressure(&average) && average == 0);
    dmsInput.disconnected = false;
    dmsInput.wrongConfiguration = true;
    assert(!gauge.readDigits(clockMs, digits) && digits == 5);
    duringPeriodicActions = nullptr;
}


void pressureMeasurement() {
    using Result = PressureMeasurement::Result;
    PressureMeasurement measurement;
    measurement.begin({3, 15, 15}, UINT32_MAX - 10, 5);
    assert(!measurement.record(8, 133, -300));
    assert(measurement.record(9, 134, -101));
    assert(!measurement.record(9, 135, -300) && !measurement.acceptsSample(23));
    measurement.record(135, 260, -98);
    measurement.record(261, 386, -100);
    assert(measurement.result() == Result::Stable && measurement.average() == -99);

    measurement.begin({2, 10, 15}, 0);
    uint32_t time = 10;
    for (unsigned attempt = 0; attempt < 5; ++attempt) {
        measurement.record(time, time + 125, INT16_MIN);
        measurement.record(time + 126, time + 251, INT16_MAX);
        if (attempt < 4) {
            assert(measurement.result() == Result::Pending && !measurement.acceptsSample(time + 360));
            time += 361;
            assert(measurement.acceptsSample(time));
        }
    }
    assert(measurement.result() == Result::Unstable && !measurement.acceptsSample(time + 1000));
    measurement.begin({2, 15, 15}, 0);
    measurement.readFailed();
    assert(measurement.result() == Result::ReadError && !measurement.acceptsSample(15));
}

void pressurePause() {
    // Exact boundaries and rollover on the actual independent controllers.
    {
        PressureProtection protection;
        const uint32_t t = UINT32_MAX - 5;
        int16_t average = 0;
        assert(!protection.checkPause(t, 0, true, average));
        assert(protection.sampleStop(t, 0) == PressureProtection::StopDecision::Sampling);
        assert(!protection.pauseSampleDue(t + expectedPauseIntervalMs));
        assert(protection.pauseSampleDue(t + expectedPauseIntervalMs + 1));
        assert(!protection.stopSampleDue(t + expectedStopIntervalMs));
        assert(protection.stopSampleDue(t + expectedStopIntervalMs + 1));
    }
    GCode command;
    command.S = -99999;
    command.P = 99999;
    FixtureEeprom::dwords[EPR_RF_EMERGENCYPAUSEDIGITSMIN] = -6000;
    FixtureEeprom::dwords[EPR_RF_EMERGENCYPAUSEDIGITSMAX] = 6000;
    const unsigned saves=EEPROM::persistenceCommits;
    configurePressure(3075, &command);
    assert(Printer::pressureProtection.pauseLimits().minimum==EMERGENCY_PAUSE_DIGITS_MIN);
    assert(Printer::pressureProtection.pauseLimits().maximum==EMERGENCY_PAUSE_DIGITS_MAX);
    assert(FixtureEeprom::dwords[EPR_RF_EMERGENCYPAUSEDIGITSMIN] == -6000);
    assert(FixtureEeprom::dwords[EPR_RF_EMERGENCYPAUSEDIGITSMAX] == 6000);
    assert(EEPROM::persistenceCommits==saves);
    configurePressure(3075,&command);
    assert(EEPROM::persistenceCommits==saves);
    sample(EMERGENCY_PAUSE_DIGITS_MAX, expectedPauseSamples);
    assert(!Printer::pause.isPaused());

    command.explicitS = command.explicitP = true;
    command.S = command.P = 0;
    configurePressure(3075, &command);
    assert(FixtureEeprom::dwords[EPR_RF_EMERGENCYPAUSEDIGITSMIN]==-6000 && FixtureEeprom::dwords[EPR_RF_EMERGENCYPAUSEDIGITSMAX]==6000);
    assert(EEPROM::persistenceCommits==saves);
    sample(EMERGENCY_PAUSE_DIGITS_MAX + 1, expectedPauseSamples);
    assert(!Printer::pause.isPaused());

    command.S = -7000;
    command.P = 7000;
    configurePressure(3075, &command);
    sample(-7500, expectedPauseSamples - 1);
    assert(!Printer::pause.isPaused());
    Printer::axesHomed = false;
    sample(-7500);
    Printer::axesHomed = true;
    sample(-7500, expectedPauseSamples - 1);
    assert(!Printer::pause.isPaused());
    sample(-7500);
    assert(Printer::pause.isPaused() && !Printer::pause.isSettled());
}

void pressureStop() {
    // M3076 is gone. Exercise the same pressure owner and persistent
    // menu settings, not a removed serial interface.
    Printer::pressureProtection.setStopLimits({-12000,11500});
    EEPROM::storePressureLimits(true,-12000,11500,true,true);
    assert(FixtureEeprom::readWord(EPR_RF_EMERGENCYZSTOPDIGITSMIN) == -12000);
    assert(FixtureEeprom::readWord(EPR_RF_EMERGENCYZSTOPDIGITSMAX) == 11500);
    const unsigned saves=EEPROM::persistenceCommits;
    EEPROM::storePressureLimits(true,-12000,11500,true,true);
    assert(EEPROM::persistenceCommits==saves);
    // A one-sided menu save does not capture an unrelated temporary limit.
    EEPROM::storePressureLimits(true,-11900,0,true,false);
    assert(FixtureEeprom::readWord(EPR_RF_EMERGENCYZSTOPDIGITSMAX)==11500 && EEPROM::persistenceCommits==saves+1);
    EEPROM::storePressureLimits(true,-12000,0,true,false);

    PrintLine::direct.task = DIRECT_RUNNING;
    PrintLine::direct.stepsRemaining = 1;
    PrintLine::direct.setAxisSteps(Z_AXIS, 1);
    PrintLine::direct.setAxisSteps(E_AXIS, 1);
    auto& output = Printer::extrusionOutput;
    output.setAdvanceEnabled(true);
    output.setLeadSteps(2);
    output.addSteps(3);
    forceDigits = 11501;
    auto advance = [](millis_t elapsed) {
        clockMs += elapsed;
        handleStrainGaugeFeatures(clockMs);
    };
    advance(expectedStopIntervalMs);
    assert(strainGaugeReads == 0);
    advance(1);
    advance(expectedStopIntervalMs);
    assert(strainGaugeReads == 1);
    advance(1);
    assert(!output.blocked() && output.pendingSteps() == 5);
    advance(expectedStopIntervalMs + 1);
    assert(output.blocked() && !output.pendingSteps() && !pressureStops);

    PrintLine extrusion;
    extrusion.moveE = true;
    extrusion.positiveE = true;
    extrusion.delta[E_AXIS] = 1;
    extrusion.stepProfile.advanceL = 16384;
    executeExtrusionStep(&extrusion, true);
    executeExtrusionStep(&extrusion, false);
    StepExecutor::updateAdvanceSteps(extrusion, 16);
    GCode testStep;
    testStep.S = 5;
    injectAdvanceTestSteps(&testStep);
    assert(output.pendingSteps() == 0 && Extruder::stepPulses == 0);

    sample(11500, expectedStopSamples);
    assert(!output.blocked() && !output.pendingSteps());
    {
        InterruptProtectedBlock lock;
        output.onIdleTick();
        assert(!fireAdvanceCompare());
    }
    assert(output.pendingSteps() == 0 && Extruder::stepPulses == 0);
    PrintLine::direct.setMoveOfAxisFinished(E_AXIS);
    Extruder::current->stepperDirection = 1; // A cached direction cannot hide a Z move.
    sample(-12001, expectedStopSamples - 1);
    assert(!Printer::extrusionOutput.blocked());
    expectPressureStop = true;
    sample(-12001);
    assert(Printer::extrusionOutput.blocked() && pressureStops == 1);

    PrintLine::direct.task = DIRECT_IDLE;
    PrintLine::direct.stepsRemaining = 0;
    Printer::pressureProtection.setStopLimits({0,0});
    assert(FixtureEeprom::readWord(EPR_RF_EMERGENCYZSTOPDIGITSMIN) == -12000);
    assert(FixtureEeprom::readWord(EPR_RF_EMERGENCYZSTOPDIGITSMAX) == 11500);
    sample(0, expectedStopSamples);
    assert(!Printer::extrusionOutput.blocked());
    // The temporary zero band still rejects any nonzero average.
    sample(1, expectedStopSamples);
    assert(Printer::extrusionOutput.blocked());
}

void outputSafetyLock() {
    auto& output = Printer::extrusionOutput;
    Printer::gcodeModes.setRelativeEOverride(true);
    GCode command;
    command.E = 1;
    assert(Printer::queueGCodeCoordinates(&command));
    const float saved = Printer::moveTarget.machineMM(E_AXIS);
    output.setAdvanceEnabled(true);
    output.setLeadSteps(2);
    output.addSteps(3);
    assert(advanceTimerArmed() && output.pendingSteps() == 5);
    {
        InterruptProtectedBlock lock;
        Printer::outputSafetyLatched = true;
        output.inhibit(ExtrusionOutput::Inhibit::SafetyLock);
    }
    assert(output.blocked() && output.pendingSteps() == 0 && !advanceTimerArmed());
    assert(!Printer::queueGCodeCoordinates(&command));
    assert(Printer::moveTarget.machineMM(E_AXIS) == saved);
    command.X = 1;
    assert(Printer::queueGCodeCoordinates(&command));
    assert(Printer::moveTarget.machineMM(E_AXIS) == saved);
    const unsigned oldPulses = Extruder::stepPulses;
    for (bool advance : {true, false}) {
        output.setAdvanceEnabled(advance);
        // Clearing transient reasons must never clear the sticky safety reason.
        output.allow(ExtrusionOutput::Inhibit::PrintStop);
        output.allow(ExtrusionOutput::Inhibit::MotorsDisabled);
        output.allow(ExtrusionOutput::Inhibit::Pressure);
        assert(output.blocked());
        PrintLine extrusion;
        extrusion.moveE = true;
        extrusion.positiveE = true;
        extrusion.delta[E_AXIS] = 1;
        extrusion.stepProfile.advanceL = 16384;
        executeExtrusionStep(&extrusion, true);
        executeExtrusionStep(&extrusion, false);
        StepExecutor::updateAdvanceSteps(extrusion, 16);
        GCode testStep;
        testStep.S = 5;
        injectAdvanceTestSteps(&testStep);
        assert(output.pendingSteps() == 0 && !fireAdvanceCompare());
        assert(Extruder::stepPulses == oldPulses);
    }
}

void pressureWithFrozenZ() {
    pollDuringMoves = false;
    auto& queue = PrintLine::queue;
    queue.writeSlot().setAxisSteps(Z_AXIS, 80);
    queue.publish(true);
    queue.activateFront()->stepsRemaining = 80;
    assert(PrintLine::activeMove().source == PrintLine::ActiveMove::Source::Queued);
    Printer::pause.request(PrintPause::Destination::InPlace);
    Printer::pause.serviceMotion();
    assert(Printer::pause.isSettled());
    assert(PrintLine::activeMove().source == PrintLine::ActiveMove::Source::None);

    PrintLine::direct.task = DIRECT_RUNNING;
    PrintLine::direct.setAxisSteps(E_AXIS, 10);
    PrintLine::direct.stepsRemaining = 10;
    const auto move = PrintLine::activeMove();
    assert(move.source == PrintLine::ActiveMove::Source::Direct);
    assert(move.usesAxis(E_AXIS) && !move.usesAxis(Z_AXIS));
    sample(EMERGENCY_STOP_DIGITS_MAX + 1, expectedStopSamples);
    assert(!pressureStops && Printer::extrusionOutput.blocked());
}

bool pauseDuringQueueWait = false;
void Commands::checkForPeriodicalActions(FirmwareState state) {
    if (state == WaitHeater) {
        if (duringHeatWait)
            duringHeatWait();
        if (thermalWaitTick)
            thermalWaitTick();
        else
            for (auto& tool : extruder)
                tool.tempControl.currentTemperatureC = tool.tempControl.targetTemperatureC;
        poll();
        return;
    }
    if (duringPeriodicActions)
        duringPeriodicActions();
    if (state == Processing && Printer::pause.allowsQueueAdvance() && PrintLine::hasLines()) {
        if (pauseDuringQueueWait) {
            pauseDuringQueueWait = false;
            Printer::pause.request(PrintPause::Destination::InPlace);
        } else if (--PrintLine::linesCount == 0 && PrintLine::queuedTask != QueueTask::None) {
            const auto destination = PrintLine::queuedTask == QueueTask::PauseAndPark
                ? PrintPause::Destination::Park : PrintPause::Destination::InPlace;
            PrintLine::queuedTask = QueueTask::None;
            Printer::pause.request(destination);
        }
    }
    if (PrintLine::direct.task && PrintLine::stopRequests) {
        const long stopTail = -32;
        Printer::directCurrentSteps[Z_AXIS] += stopTail;
        Printer::zMotion.setMotorReference(Printer::zMotion.motorSteps() + stopTail);
        PrintLine::direct.task = DIRECT_IDLE;
    }
    Printer::pause.serviceMotion();
}

void Printer::offsetRelativeStepsCoordinates(long x, long y, long z, long e, DirectMoveMode) {
    if (x || y || z || e) {
        if (pollDuringMoves)
            poll();
        if (clipReturn[X_AXIS] && x < 0) x = 0;
        if (clipReturn[Y_AXIS] && y < 0) y = 0;
        if (clipReturn[Z_AXIS] && z < 0) z = 0;
        if ((clipReturn[E_AXIS] && e > 0) || Printer::extrusionOutput.blocked()) e = 0;
        directCurrentSteps[X_AXIS] += x;
        directCurrentSteps[Y_AXIS] += y;
        directCurrentSteps[Z_AXIS] += z;
        directCurrentSteps[E_AXIS] += e;
        zMotion.setMotorReference(zMotion.motorSteps() + z);
        {
            // The foreground jog fixture calls the Timer1 slot body directly.
            // Emulate ISR entry/RETI around those pulses before resuming the foreground.
            InterruptProtectedBlock simulatedISR;
            if (extrusionOutput.advanceEnabled()) {
                PrintLine move;
                move.moveE = true;
                move.positiveE = e > 0;
                move.delta[E_AXIS] = 1;
                for (long pulse = 0; pulse < std::labs(e); ++pulse)
                    executeExtrusionStep(&move, false);
            } else {
                PrintLine move;
                move.moveE = true;
                move.positiveE = e > 0;
                move.delta[E_AXIS] = 1;
                for (long pulse = 0; pulse < std::labs(e); ++pulse)
                    executeSettledNominalSlot(&move, false);
            }
        }
        if (duringMove)
            duringMove(x, y, z, e);
    }
}

void parkAndResume() {
    // Parked extrusion changes force without a force-following Z term.
    startLearningMotion(256);
    freshSamples(printingForce, 9);
    assert(Printer::zOffset.senseMicrometers() == initialClearance && Printer::senseOffsetControl.inLearningRange());
    const long firstTarget = Printer::zMotion.correctionTarget();
    const long originalY = Printer::directCurrentSteps[Y_AXIS];
    const long originalZ = Printer::directCurrentSteps[Z_AXIS];

    Printer::pause.request(PrintPause::Destination::Park);
    assert(Printer::pause.isPaused() && !Printer::pause.isSettled());
    assert(!Printer::senseOffsetControl.inLearningRange());
    stopLearningMotion(); // Supplied completion of the queued brake.
    assert(!Printer::pause.menuPauseActive()); // Request is not a menu pause yet.
    sample(0);
    assert(Printer::zOffset.senseMicrometers() == initialClearance && !Printer::senseOffsetControl.inLearningRange());
    Printer::pause.serviceMotion();
    assert(Printer::pause.isSettled() && Printer::pause.menuPauseActive());
    assert(Printer::directCurrentSteps[Y_AXIS] == originalY + parkY);
    assert(Printer::directCurrentSteps[Z_AXIS] == originalZ + parkZ);

    sample(0, 40);
    const long zeroForceTarget = Printer::zMotion.correctionTarget();
    const long printMesh = getZMeshDepth(Printer::xyMotion.nominalSteps(X_AXIS), Printer::xyMotion.nominalSteps(Y_AXIS));
    assert(zeroForceTarget == printMesh - g_offsetZCompensationSteps + Printer::zOffset.effectiveSteps());

    sample(printingForce, 40);
    assert(Printer::zMotion.correctionTarget() == zeroForceTarget);
    assert(Printer::zOffset.senseMicrometers() == initialClearance);
    const long parkedZ = Printer::directCurrentSteps[Z_AXIS];
    Printer::offsetRelativeStepsCoordinates(0,0,Printer::pause.limitZJog(-int32_t(zStepsPerMm)),0);
    assert(Printer::directCurrentSteps[Z_AXIS] == parkedZ - static_cast<long>(zStepsPerMm));

    sample(EMERGENCY_STOP_DIGITS_MAX + 1, 2 * expectedStopSamples);
    assert(Printer::extrusionOutput.blocked());
    sample(printingForce, 50);
    assert(!Printer::extrusionOutput.blocked() && Printer::pause.isWarmPause());
    extrudeFromPanel();
    const long manualExtruderPosition = -parkE + Printer::manualExtrusionSteps();
    assert(Printer::directCurrentSteps[E_AXIS] == manualExtruderPosition);
    Printer::pause.serviceMotion();
    assert(Printer::pause.isSettled());

    const auto& offset = Printer::zOffset;
    const long firstManual = offset.manualMicrometers();
    Printer::zOffset.adjustWithBedButton(Z_OFFSET_BUTTON_STEPS, 10000, zStepsPerMm);
    Printer::zOffset.adjustWithBedButton(-Z_OFFSET_BUTTON_STEPS, 10000, zStepsPerMm);
    assert(offset.manualMicrometers() == firstManual + Z_OFFSET_BUTTON_STEPS);
    assert(offset.senseMicrometers() == initialClearance - Z_OFFSET_BUTTON_STEPS);
    {
        InterruptProtectedBlock lock;
        Printer::senseOffsetControl.expectOffsetLocked(offset.effectiveSteps());
    }

    clockMs += EXTRUDER_CURRENT_PAUSE_DELAY + 1;
    Printer::pause.serviceStandby(clockMs);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
    uid.pressPlay();
    assert(Printer::pause.isWarmPause());
    uid.pressPlay();
    assert(Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[Y_AXIS] == originalY && Printer::directCurrentSteps[Z_AXIS] == originalZ);
    assert(Printer::directCurrentSteps[E_AXIS] == manualExtruderPosition);
    assert(Printer::zMotion.correctionTarget() == firstTarget);

    startLearningMotion(256);
    freshSamples(printingForce, 9);
    assert(offset.senseMicrometers() == initialClearance - Z_OFFSET_BUTTON_STEPS);
    freshSamples(printingForce);
    assert(offset.senseMicrometers() > initialClearance - Z_OFFSET_BUTTON_STEPS);
}

void pauseBetweenPolls() {
    startLearningMotion(256);
    freshSamples(printingForce, 9);
    pollDuringMoves = false;
    Printer::pause.request(PrintPause::Destination::InPlace);
    assert(!Printer::senseOffsetControl.inLearningRange());
    stopLearningMotion();
    Printer::pause.serviceMotion();
    assert(Printer::pause.resume() && Printer::pause.allowsQueueAdvance());

    startLearningMotion(256);
    freshSamples(printingForce, 9);
    assert(Printer::zOffset.senseMicrometers() == initialClearance);
    freshSamples(printingForce);
    assert(Printer::zOffset.senseMicrometers() > initialClearance);
}

void interruptDuringLearning() {
    startLearningMotion(256);
    freshSamples(printingForce, 9);
    // Inject the actual queued pause at the unmasked numeric/commit boundary,
    // after preparation. No lock-count guess can move this assertion earlier.
    duringSenseCommit = [] { duringSenseCommit = nullptr; requestInterruptPause(); };
    freshSamples(printingForce);
    assert(!duringSenseCommit && Printer::pause.isPaused() && !Printer::pause.isSettled());
    assert(!Printer::senseOffsetControl.inLearningRange());
    assert(Printer::zOffset.senseMicrometers() == initialClearance);
}

void senseOffsetWindow() {
    const auto& offset = Printer::zOffset;
    const auto& controller = Printer::senseOffsetControl;
    forceDigits = printingForce;
    clockMs += expectedDigitIntervalMs;
    handleStrainGaugeFeatures(clockMs);
    assert(!controller.inLearningRange());
    sample(printingForce, 40);
    assert(offset.senseMicrometers() == initialClearance && !acceptedSenseConversions);

    startLearningMotion(256);
    freshSamples(printingForce, 9);
    assert(offset.senseMicrometers() == 20 && controller.inLearningRange());
    const unsigned accepted = acceptedSenseConversions;
    for (unsigned i = 0; i < 40; ++i) handleStrainGaugeFeatures(clockMs);
    assert(acceptedSenseConversions == accepted && offset.senseMicrometers() == 20);
    freshSamples(printingForce);
    assert(offset.senseMicrometers() == 33);
    // Every actual S change retires the half-window. The next decision needs
    // ten new conversions after its real Z publication and settlement.
    freshSamples(printingForce, 9);
    assert(offset.senseMicrometers() == 33);
    freshSamples(printingForce);
    assert(offset.senseMicrometers() == 46);
    freshSamples(printingForce, 10);
    assert(offset.senseMicrometers() == 56); // Taper once above a quarter of the cap.
    freshSamples(3300, 10);
    assert(offset.senseMicrometers() == 57);

    Printer::zMotion.setNominalSteps(257);
    freshSamples(printingForce);
    assert(offset.senseMicrometers() == 57 && !controller.inLearningRange());
    Printer::zMotion.setNominalSteps(256);
    freshSamples(printingForce, 9);
    assert(offset.senseMicrometers() == 57);
    freshSamples(printingForce);
    assert(offset.senseMicrometers() == 67);

    withStartLine([&] {
        Printer::zMotion.setNominalSteps(256);
        freshSamples(printingForce, 12);
        assert(offset.senseMicrometers() == 67 && !controller.inLearningRange());
    });
    startLearningMotion(256);
    freshSamples(-3150, 10);
    assert(offset.senseMicrometers() == 67 && controller.inLearningRange());
    const unsigned beforeFive = completedSenseDecisions;
    freshSamples(-9000, 4);
    assert(completedSenseDecisions == beforeFive && offset.senseMicrometers() == 67);
    freshSamples(-9000);
    assert(offset.senseMicrometers() == 76);

    // M3912 clears display/fade layers. Learning still belongs to the actual
    // executed minimum, and the 1 mm boundary itself is ineligible.
    assert(!Printer::layers.currentLayerSteps() && Printer::layers.fadeStartSteps()==1280);
    Printer::zMotion.setNominalSteps(Printer::layers.fadeStartSteps()+1);
    freshSamples(-9000);
    assert(offset.senseMicrometers() == 76 && !controller.inLearningRange());
    Printer::zMotion.setNominalSteps(Printer::layers.fadeStartSteps());
    freshSamples(-9000, 10);
    assert(offset.senseMicrometers() == 76 && !controller.inLearningRange());
    Printer::zMotion.setNominalSteps(256);
    freshSamples(-9000, 9);
    assert(offset.senseMicrometers() == 76);
    freshSamples(-9000);
    assert(offset.senseMicrometers() == 91);

    // Preserve the old numerical falling-average oracle on the actual owner;
    // runtime changes in S now reset that trend before further observations.
    SenseOffsetControl numeric(180);
    const SenseOffsetControl::Limits limits{3000, 180};
    SenseOffsetControl::Decision decision{};
    for (unsigned i = 0; i < 10; ++i) decision = numeric.observe(6000, 20, limits);
    assert(decision.completed && decision.increment == 13);
    for (unsigned i = 0; i < 5; ++i) decision = numeric.observe(3300, 33, limits);
    assert(decision.completed && decision.increment == 1);
}

void senseOffsetSettings() {
    const auto& controller = Printer::senseOffsetControl;
    // A failed durable transaction must not publish the proposed pair.
    const auto old = controller.storedLimits();
    EEPROM::allowCommit = false;
    EEPROM::storeSenseOffsetSettings(3200, 55, true, true);
    assert(controller.storedLimits().thresholdDigits == old.thresholdDigits);
    assert(controller.storedLimits().maxMicrometers == old.maxMicrometers);
    EEPROM::allowCommit = true;
    const unsigned beforeCommit = EEPROM::persistenceCommits;
    EEPROM::storeSenseOffsetSettings(3200, 55, true, true);
    assert(EEPROM::persistenceCommits == beforeCommit + 1);
    assert(controller.limits().thresholdDigits == senseThreshold);
    assert(controller.limits().maxMicrometers == 55);
    assert(FixtureEeprom::readWord(EPR_RF_MOD_SENSEOFFSET_DIGITS) == 3200);
    assert(FixtureEeprom::readWord(EPR_RF_MOD_SENSEOFFSET_OFFSET_MAX) == 55);
    const unsigned beforeQueue = FixtureEeprom::reads;
    Printer::beginSenseOffsetSelection();
    assert(FixtureEeprom::reads == beforeQueue);
    assert(controller.limits().thresholdDigits == 3200);

    // Both positive endpoints are valid saved settings, with one shared cap.
    FixtureEeprom::seedWord(EPR_RF_MOD_SENSEOFFSET_DIGITS, EMERGENCY_PAUSE_DIGITS_MAX);
    FixtureEeprom::seedWord(EPR_RF_MOD_SENSEOFFSET_OFFSET_MAX, 300);
    EEPROM::publishSenseOffsetSettings();
    const auto limits = controller.limits();
    assert(limits.thresholdDigits == EMERGENCY_PAUSE_DIGITS_MAX && limits.maxMicrometers == 300);
    assert(Printer::senseOffsetControl.setThresholdDigits(1600));
    FixtureEeprom::seedWord(EPR_RF_MOD_SENSEOFFSET_DIGITS, 3200);
    FixtureEeprom::seedWord(EPR_RF_MOD_SENSEOFFSET_OFFSET_MAX, 55);
    EEPROM::publishSenseOffsetSettings();

    assert(!Printer::senseOffsetControl.setThresholdDigits(0));
    assert(controller.limits().thresholdDigits == 1600 && controller.limits().maxMicrometers == 55);
    assert(FixtureEeprom::readWord(EPR_RF_MOD_SENSEOFFSET_DIGITS) == 3200);

    Printer::disableCMPnow();
    sample(printingForce);
    assert(!Printer::zOffset.senseMicrometers() && Printer::zOffset.manualMicrometers() == 50);

    // Live keys saturate at the positive endpoints without EEPROM publication.
    assert(controller.limits().thresholdDigits == 1600);
    assert(Printer::senseOffsetControl.setThresholdDigits(500));
    uid.senseOffsetDownAction();
    assert(controller.limits().thresholdDigits == 500);
    uid.senseOffsetUpAction();
    assert(controller.limits().thresholdDigits == 600);
    assert(FixtureEeprom::readWord(EPR_RF_MOD_SENSEOFFSET_DIGITS) == 3200);
    assert(Printer::senseOffsetControl.setThresholdDigits(EMERGENCY_PAUSE_DIGITS_MAX));
    uid.senseOffsetUpAction();
    assert(controller.limits().thresholdDigits == EMERGENCY_PAUSE_DIGITS_MAX);
    uid.senseOffsetDownAction();
    assert(controller.limits().thresholdDigits == EMERGENCY_PAUSE_DIGITS_MAX - 250);
    assert(FixtureEeprom::readWord(EPR_RF_MOD_SENSEOFFSET_DIGITS) == 3200);
}

void senseOffsetLimitInterrupt() {
    startLearningMotion(256);
    freshSamples(printingForce, 9);
    // Supply a settings publication just before the increment write.
    FixtureEeprom::seedWord(EPR_RF_MOD_SENSEOFFSET_DIGITS, 4500);
    FixtureEeprom::seedWord(EPR_RF_MOD_SENSEOFFSET_OFFSET_MAX, 21);
    const unsigned beforeInterrupt = FixtureEeprom::reads;
    duringSenseCommit = [] {
        duringSenseCommit = nullptr;
        assert(Printer::senseOffsetControl.publishStoredLimits(4500,21));
    };
    freshSamples(printingForce);
    assert(!duringSenseCommit && Printer::senseOffsetControl.limits().maxMicrometers == 21);
    assert(FixtureEeprom::reads == beforeInterrupt);
    assert(Printer::zOffset.senseMicrometers() == initialClearance);
    freshSamples(printingForce, 9);
    assert(Printer::zOffset.senseMicrometers() == initialClearance);
    freshSamples(printingForce);
    assert(Printer::zOffset.senseMicrometers() == 21);
}

void panelSequence() {
    const long y = Printer::directCurrentSteps[Y_AXIS], z = Printer::directCurrentSteps[Z_AXIS];
    duringMove = [](long, long, long, long) {
        assert(Printer::pause.isPaused() && !Printer::pause.isSettled());
        assert(Printer::pause.menuPauseActive());
        assert(!Printer::pause.resume());
        Printer::pause.pressPause();
        Printer::pause.serviceMotion();
    };

    Printer::pause.pressPause();
    assert(Printer::pause.isWarmPause() && Printer::pause.menuPauseActive());
    assert(Printer::directCurrentSteps[Y_AXIS] == y && Printer::directCurrentSteps[Z_AXIS] == z);
    assert(Printer::directCurrentSteps[E_AXIS] == -parkE);
    Printer::pause.pressPause();
    duringMove = nullptr;
    assert(Printer::pause.isWarmPause() && Printer::directCurrentSteps[E_AXIS] == -parkE);
    assert(Printer::directCurrentSteps[Y_AXIS] == y + parkY && Printer::directCurrentSteps[Z_AXIS] == z + parkZ);

    // Force standby even if uptime is shorter than the automatic wait.
    assert(clockMs < EXTRUDER_CURRENT_PAUSE_DELAY);
    Printer::pause.pressPause();
    Printer::pause.serviceStandby(++clockMs);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
    assert(Extruder::current->tempControl.targetTemperatureC == 100.0f);
    uid.pressPlay();
    assert(Printer::pause.isWarmPause() && Extruder::current->tempControl.targetTemperatureC == 200.0f);
    assert(Printer::directCurrentSteps[Y_AXIS] == y + parkY);
    Printer::pause.serviceStandby(clockMs + EXTRUDER_CURRENT_PAUSE_DELAY + 1);
    assert(Printer::pause.isWarmPause());
    uid.pressPlay();
    assert(Printer::pause.allowsQueueAdvance() && !Printer::pause.menuPauseActive());
    assert(Printer::directCurrentSteps[Y_AXIS] == y && Printer::directCurrentSteps[Z_AXIS] == z);
    assert(Printer::directCurrentSteps[E_AXIS] == 0);

    pollDuringMoves = false;
    clockMs = UINT32_MAX - 500;
    Printer::pause.pressPause();
    Printer::pause.serviceStandby(clockMs + EXTRUDER_CURRENT_PAUSE_DELAY);
    assert(Printer::pause.isWarmPause());
    Printer::pause.serviceStandby(clockMs + EXTRUDER_CURRENT_PAUSE_DELAY + 1);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
}

#if NUM_EXTRUDER > 1
void dualPauseThermal(bool secondHeater, bool abortDuringHeat) {
    const auto y = Printer::directCurrentSteps[Y_AXIS];
    const auto z = Printer::directCurrentSteps[Z_AXIS];
    auto& t0 = extruder[0].tempControl;
    auto& t1 = extruder[1].tempControl;
    Extruder::setTemperatureForExtruder(200.0f, 0);
    Extruder::setTemperatureForExtruder(secondHeater ? 210.0f : 0.0f, 1);
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    assert(Printer::pause.isWarmPause() && Printer::pause.menuPauseActive());
    const auto parkedY = Printer::directCurrentSteps[Y_AXIS];
    const auto parkedZ = Printer::directCurrentSteps[Z_AXIS];
    const auto parkedE = Printer::directCurrentSteps[E_AXIS];
    clockMs += EXTRUDER_CURRENT_PAUSE_DELAY + 1;
    Printer::pause.serviceStandby(clockMs);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
    assert(t0.targetTemperatureC == 100.0f && Printer::pause.temperatureRestore_[0] == 100);
    assert(t1.targetTemperatureC == (secondHeater ? 110.0f : 0.0f));
    assert(Printer::pause.temperatureRestore_[1] == (secondHeater ? 100 : 0));
    t0.currentTemperatureC = 100.0f;
    t1.currentTemperatureC = secondHeater ? 110.0f : 85.0f;
    unsigned ticks = 0;
    thermalWaitTick = [&] {
        assert(Printer::pause.isReheating() && !Printer::pause.allowsQueueAdvance());
        assert(Printer::pause.menuPauseActive());
        assert(Printer::directCurrentSteps[Y_AXIS] == parkedY);
        assert(Printer::directCurrentSteps[Z_AXIS] == parkedZ);
        assert(Printer::directCurrentSteps[E_AXIS] == parkedE);
        // The accepted drops have been consumed; active participants retain
        // a verification obligation until actual pause termination.
        assert(t0.targetTemperatureC == 200.0f && Printer::pause.temperatureRestore_[0] == 101);
        assert(t1.targetTemperatureC == (secondHeater ? 210.0f : 0.0f));
        assert(Printer::pause.temperatureRestore_[1] == (secondHeater ? 101 : 0));
        ++ticks;
        if (abortDuringHeat && ticks == 2) {
            Printer::stopPrint();
            return;
        }
        t0.currentTemperatureC = ticks >= 3 ? 200.0f : (ticks == 2 ? 150.0f : 100.0f);
        if (secondHeater && ticks >= 6)
            t1.currentTemperatureC = 210.0f;
        // Bound the old erroneous cooling wait: after the correct first Play
        // has already returned, this fallback must never be reached.
        if (!secondHeater && ticks >= 8)
            t1.currentTemperatureC = 32.0f;
        assert(ticks <= 8);
    };
    uid.pressPlay();
    thermalWaitTick = nullptr;
    std::fprintf(stderr, "dual pause: T1 enabled=%d abort=%d ticks=%u T0=%.0f T1=%.0f warm=%d queue=%d\n",
                 secondHeater, abortDuringHeat, ticks, t0.currentTemperatureC, t1.currentTemperatureC,
                 Printer::pause.isWarmPause(), Printer::pause.allowsQueueAdvance());
    if (abortDuringHeat) {
        assert(ticks == 2 && Printer::printJob.commandsBlocked());
        assert(Printer::pause.temperatureRestore_[0] == 0 && Printer::pause.temperatureRestore_[1] == 0);
        assert(Printer::pause.allowsQueueAdvance() && !PrintLine::hasLines());
        assert(!Printer::pause.menuPauseActive());
        assert(Printer::directCurrentSteps[Y_AXIS] == parkedY);
        assert(Printer::directCurrentSteps[Z_AXIS] == parkedZ);
        assert(Printer::directCurrentSteps[E_AXIS] == parkedE);
        return;
    }
    assert(ticks == (secondHeater ? 6u : 3u));
    assert(t0.currentTemperatureC == 200.0f);
    assert(t1.currentTemperatureC == (secondHeater ? 210.0f : 85.0f));
    // Preserve the explicit two-Play standby contract: first Play finishes
    // heating; only the second requests physical return to the print.
    assert(Printer::pause.isWarmPause() && Printer::pause.menuPauseActive());
    assert(Printer::directCurrentSteps[Y_AXIS] == parkedY);
    assert(Printer::directCurrentSteps[Z_AXIS] == parkedZ);
    assert(Printer::directCurrentSteps[E_AXIS] == parkedE);
    uid.pressPlay();
    assert(Printer::pause.allowsQueueAdvance() && !Printer::pause.menuPauseActive());
    assert(Printer::pause.temperatureRestore_[0] == 0 && Printer::pause.temperatureRestore_[1] == 0);
    assert(Printer::directCurrentSteps[Y_AXIS] == y);
    assert(Printer::directCurrentSteps[Z_AXIS] == z);
    assert(Printer::directCurrentSteps[E_AXIS] == 0);
}
#endif

// Actual pause ledger/restore/wait bodies with the admission boundary modeled
// above. The full thermal replay independently executes the real wrapper,
// setter, fresh ADC conversion and output lease at these same boundaries.
void cu056PauseLimit(bool adjusted, bool mixed) {
    const auto y = Printer::directCurrentSteps[Y_AXIS];
    const auto z = Printer::directCurrentSteps[Z_AXIS];
    for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool) {
        auto& heater = extruder[tool].tempControl;
        heater.heaterCutoffC = mixed && tool == 0 ? 245 : 275;
        const float maximum = mixed && tool == 0 ? 240 : 270;
        assert(heater.maximumTargetC() == maximum);
        assert(Extruder::setTemperatureForExtruder(maximum, tool));
        heater.currentTemperatureC = maximum;
    }
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    const auto parkedY = Printer::directCurrentSteps[Y_AXIS];
    const auto parkedZ = Printer::directCurrentSteps[Z_AXIS];
    const auto parkedE = Printer::directCurrentSteps[E_AXIS];
    clockMs += EXTRUDER_CURRENT_PAUSE_DELAY + 1;
    Printer::pause.serviceStandby(clockMs);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
    for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool) {
        auto& heater = extruder[tool].tempControl;
        const float maximum = mixed && tool == 0 ? 240 : 270;
        assert(heater.targetTemperatureC == maximum - 100);
        assert(Printer::pause.temperatureRestore_[tool] == 100);
        heater.currentTemperatureC = maximum - 100;
    }
    // Test-only corrupt restore input: the real wrapper clips the request but
    // reports it as unaccepted. That must never grant Ready or motion return.
    if (adjusted) extruder[NUM_EXTRUDER-1].tempControl.targetTemperatureC += 1;
    unsigned ticks = 0;
    thermalWaitTick = [&] {
        ++ticks;
        assert(Printer::pause.isReheating() && !Printer::pause.allowsQueueAdvance());
        for (auto& tool : extruder) tool.tempControl.currentTemperatureC = tool.tempControl.targetTemperatureC;
    };
    uid.pressPlay();
    assert(!Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[Y_AXIS] == parkedY && Printer::directCurrentSteps[Z_AXIS] == parkedZ);
    assert(Printer::directCurrentSteps[E_AXIS] == parkedE);
    for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool)
        assert(extruder[tool].tempControl.targetTemperatureC == (mixed && tool == 0 ? 240 : 270));
    if (adjusted) {
        assert(ticks == 0 && cu057ReadyPublications == 0 && Printer::pause.hasRestoreFailure());
        uid.pressPlay();
        assert(ticks == 0 && cu057ReadyPublications == 0 && !Printer::pause.allowsQueueAdvance());
        assert(Printer::directCurrentSteps[Y_AXIS] == parkedY && Printer::directCurrentSteps[Z_AXIS] == parkedZ);
        const uint8_t tool = NUM_EXTRUDER - 1;
        assert(Extruder::setTemperatureForExtruder(mixed && tool == 0 ? 240 : 270, tool));
    } else {
        assert(ticks > 0 && cu057ReadyPublications == 1 && !Printer::pause.hasRestoreFailure());
    }
    uid.pressPlay();
    thermalWaitTick = nullptr;
    assert(Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[Y_AXIS] == y && Printer::directCurrentSteps[Z_AXIS] == z);
    for (uint8_t state : Printer::pause.temperatureRestore_) assert(state == 0);
}

// Actual PrintPause and typed Wait bodies; simulated ADC/PID and admission.
// Predecessor ea1486ee reproduces the lost-target false-ready/return bug.
void cu057PauseTargetLost(bool afterReady) {
    auto& t0 = extruder[0].tempControl;
    Extruder::setTemperatureForExtruder(200.0f, 0);
#if NUM_EXTRUDER > 1
    Extruder::setTemperatureForExtruder(0.0f, 1);
#endif
    const auto y = Printer::directCurrentSteps[Y_AXIS];
    const auto z = Printer::directCurrentSteps[Z_AXIS];
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    assert(Printer::pause.isWarmPause());
    const auto parkedY = Printer::directCurrentSteps[Y_AXIS];
    const auto parkedZ = Printer::directCurrentSteps[Z_AXIS];
    const auto parkedE = Printer::directCurrentSteps[E_AXIS];
    clockMs += EXTRUDER_CURRENT_PAUSE_DELAY + 1;
    Printer::pause.serviceStandby(clockMs);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
    assert(t0.targetTemperatureC == 100.0f && Printer::pause.temperatureRestore_[0] == 100);
    t0.currentTemperatureC = 100.0f;
    unsigned ticks = 0;
    thermalWaitTick = [&] {
        assert(++ticks == 1);
        assert(Printer::pause.isReheating() && !Printer::pause.allowsQueueAdvance());
        assert(t0.targetTemperatureC == 200.0f && Printer::pause.temperatureRestore_[0] == 101);
        if (afterReady)
            t0.currentTemperatureC = 200.0f;
        else
            Extruder::setTemperatureForExtruder(0.0f, 0);
    };
    uid.pressPlay();
    thermalWaitTick = nullptr;
    assert(ticks == 1);
    assert(cu057ReadyPublications == (afterReady ? 1u : 0u));
    if (afterReady)
        Extruder::setTemperatureForExtruder(0.0f, 0);
    assert(t0.targetTemperatureC == 0 && !Printer::printJob.commandsBlocked());
    for (unsigned attempt = 0; attempt < 2; ++attempt) {
        assert(Printer::pause.isWarmPause() && !Printer::pause.allowsQueueAdvance());
        assert(Printer::pause.temperatureRestore_[0] == 102);
        assert(Printer::directCurrentSteps[Y_AXIS] == parkedY);
        assert(Printer::directCurrentSteps[Z_AXIS] == parkedZ);
        assert(Printer::directCurrentSteps[E_AXIS] == parkedE);
        uid.pressPlay();
        assert(cu057ReadyPublications == (afterReady ? 1u : 0u));
    }
    assert(!Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[Y_AXIS] == parkedY && Printer::directCurrentSteps[Z_AXIS] == parkedZ);
    // A deliberately accepted active replacement resolves the lost target
    // but does not permit motion until the new target has a fresh observation.
    Extruder::setTemperatureForExtruder(180.0f, 0);
    t0.currentTemperatureC = 180.0f;
    t0.fresh = false;
    ticks = 0;
    thermalWaitTick = [&] {
        assert(++ticks == 1 && Printer::pause.isReheating());
        assert(Printer::directCurrentSteps[Y_AXIS] == parkedY);
        assert(Printer::directCurrentSteps[Z_AXIS] == parkedZ);
        t0.fresh = true;
    };
    uid.pressPlay();
    thermalWaitTick = nullptr;
    assert(ticks == 1 && Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[Y_AXIS] == y && Printer::directCurrentSteps[Z_AXIS] == z);
    assert(Printer::pause.temperatureRestore_[0] == 0);
}

#if NUM_EXTRUDER > 1
void cu057PauseSimultaneous() {
    auto& a = extruder[0].tempControl;
    auto& b = extruder[1].tempControl;
    Extruder::setTemperatureForExtruder(200.0f, 0);
    Extruder::setTemperatureForExtruder(210.0f, 1);
    const auto y = Printer::directCurrentSteps[Y_AXIS], z = Printer::directCurrentSteps[Z_AXIS];
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    const auto parkedY = Printer::directCurrentSteps[Y_AXIS], parkedZ = Printer::directCurrentSteps[Z_AXIS];
    clockMs += EXTRUDER_CURRENT_PAUSE_DELAY + 1;
    Printer::pause.serviceStandby(clockMs);
    a.currentTemperatureC = 100;
    b.currentTemperatureC = 110;
    unsigned ticks = 0;
    thermalWaitTick = [&] {
        assert(Printer::pause.isReheating() && !Printer::pause.allowsQueueAdvance());
        assert(cu057ReadyPublications == 0 && Printer::directCurrentSteps[Y_AXIS] == parkedY);
        ++ticks;
        if (ticks == 1) a.currentTemperatureC = 200; // T0 ready alone.
        else if (ticks == 2) { a.currentTemperatureC = 190; b.currentTemperatureC = 210; }
        else if (ticks == 3) a.currentTemperatureC = 196; // both ready, inclusive +/-4 C.
        else assert(false);
    };
    uid.pressPlay();
    thermalWaitTick = nullptr;
    assert(ticks == 3 && cu057ReadyPublications == 1 && Printer::pause.isWarmPause());
    assert(Printer::directCurrentSteps[Y_AXIS] == parkedY && Printer::directCurrentSteps[Z_AXIS] == parkedZ);
    // At the second Play a fresh reading of one heater is not enough.
    b.fresh = false;
    ticks = 0;
    thermalWaitTick = [&] {
        assert(++ticks == 1 && Printer::pause.isReheating());
        assert(Printer::directCurrentSteps[Y_AXIS] == parkedY && cu057ReadyPublications == 1);
        b.fresh = true;
    };
    uid.pressPlay();
    thermalWaitTick = nullptr;
    assert(ticks == 1 && Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[Y_AXIS] == y && Printer::directCurrentSteps[Z_AXIS] == z);
}
#endif

void clippedReturn() {
    const long y = Printer::directCurrentSteps[Y_AXIS], z = Printer::directCurrentSteps[Z_AXIS];
    pollDuringMoves = false;
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    assert(Printer::pause.limitZJog(-2 * parkZ) == -parkZ);

    clipReturn[Y_AXIS] = true;
    assert(Printer::pause.resume());
    assert(Printer::pause.isSettled() && incompleteReturns == 1);
    assert(Printer::directCurrentSteps[Y_AXIS] == y + parkY);
    assert(Printer::directCurrentSteps[Z_AXIS] == z + parkZ && Printer::directCurrentSteps[E_AXIS] == -parkE);

    clipReturn[Y_AXIS] = false;
    clipReturn[Z_AXIS] = true;
    assert(Printer::pause.resume());
    assert(Printer::pause.isSettled() && incompleteReturns == 2);
    assert(Printer::directCurrentSteps[Y_AXIS] == y);
    assert(Printer::directCurrentSteps[Z_AXIS] == z + parkZ && Printer::directCurrentSteps[E_AXIS] == -parkE);

    clipReturn[Z_AXIS] = false;
    clipReturn[E_AXIS] = true;
    assert(Printer::pause.resume());
    assert(Printer::pause.isSettled() && incompleteReturns == 3);
    assert(Printer::directCurrentSteps[Z_AXIS] == z && Printer::directCurrentSteps[E_AXIS] == -parkE);
    assert(Printer::pause.limitZJog(-32) == 0);
    clipReturn[E_AXIS] = false;
    assert(Printer::pause.resume() && Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[E_AXIS] == 0);

    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    duringMove = [](long, long yMove, long, long) {
        if (yMove < 0)
            Printer::stopPrint();
    };
    assert(Printer::pause.resume() && Printer::printJob.commandsBlocked());
    duringMove = nullptr;
    assert(Printer::directCurrentSteps[Y_AXIS] == y);
    assert(Printer::directCurrentSteps[Z_AXIS] == z + parkZ && Printer::directCurrentSteps[E_AXIS] == -parkE);
    assert(incompleteReturns == 3);
}

void Printer::releasePanelJog() {
    jogReleased = true;
    PrintLine::stopDirectMove();
}
#include "pause-jog-handoff.inc"

void cancelAndCleanup() {
    const long y = Printer::directCurrentSteps[Y_AXIS];
    pollDuringMoves = false;
    clockMs = UINT32_MAX - 500;
    duringMove = [](long, long, long z, long) {
        if (z > 0) {
            PrintLine::direct.task = DIRECT_RUNNING;
            Printer::stopPrint();
        }
    };
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    duringMove = nullptr;
    assert(Printer::directCurrentSteps[Y_AXIS] == y);
    assert(PrintLine::stopRequests == 1 && PrintLine::hasLines());
    assert(Printer::printJob.stopBraking() && !Printer::pause.menuPauseActive());
    assert(Printer::pause.allowsQueueAdvance());
    Printer::pause.queueRequest(PrintPause::Destination::InPlace);
    Printer::pause.request(PrintPause::Destination::Park);
    assert(Printer::pause.allowsQueueAdvance() && PrintLine::hasLines());

    clockMs += 2001;
    Printer::printJob.service(clockMs);
    assert(Printer::printJob.stopBraking() && incomingReads == 1 && !objectOutputs);
    PrintLine::direct.task = DIRECT_IDLE;
    Printer::printJob.service(clockMs);
    assert(!Printer::printJob.stopBraking() && !PrintLine::hasLines());
    g_nHeatBedScanStatus = g_nZOSScanStatus = 1;
    Printer::printJob.service(clockMs + 2000);
    assert(Printer::printJob.isBusy() && !objectOutputs);
    Printer::printJob.service(clockMs + 2001);
    assert(!Printer::printJob.isBusy() && !g_nHeatBedScanStatus && !g_nZOSScanStatus);
    assert(Extruder::bedTemperature == 0.0f && Extruder::current->tempControl.targetTemperatureC == 0.0f);
    assert(Printer::printJob.commandsBlocked());
    Printer::printJob.service(clockMs + 3001);
    assert(!objectOutputs);
    Printer::printJob.service(clockMs + 3002);
    Printer::printJob.service(clockMs + 3999);
    assert(!objectOutputs && Printer::printJob.commandsBlocked());
    Printer::printJob.servicePendingOutput(clockMs + 3001);
    assert(!objectOutputs && Printer::printJob.commandsBlocked());
    Printer::zMotion.configureTravel(zStepsPerMm,200);
    Printer::printJob.servicePendingOutput(clockMs + 3002);
    Printer::printJob.servicePendingOutput(clockMs + 3999);
    assert(objectOutputs == 1 && outputAxes==2 && !Printer::printJob.commandsBlocked());

    // A USB stop during a heater wait must also discard the pending return.
    clockMs = 0;
    Printer::printJob.admitPrintMotion();
    Extruder::setTemperatureForExtruder(200.0f, 0);
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    clockMs += EXTRUDER_CURRENT_PAUSE_DELAY + 1;
    Printer::pause.serviceStandby(clockMs);
    duringHeatWait = Printer::stopPrint;
    assert(Printer::pause.resume() && Printer::printJob.commandsBlocked());
    assert(Printer::pause.allowsQueueAdvance() && Printer::directCurrentSteps[Y_AXIS] == y + parkY);
}

void queuedPause() {
    const auto initialLines = PrintLine::linesCount;
    for (char* scan : {&g_nHeatBedScanStatus, &g_nZOSScanStatus}) {
        *scan = 1;
        Printer::pause.request(PrintPause::Destination::InPlace);
        Printer::pause.queueRequest(PrintPause::Destination::Park);
        Printer::pause.pressPause();
        assert(!Printer::pause.isPaused() && PrintLine::linesCount == initialLines);
        assert(PrintLine::queuedTask == QueueTask::None);
        *scan = 0;
    }
    Printer::pause.queueRequest(PrintPause::Destination::Park);
    assert(Printer::pause.isSettled() && !PrintLine::hasLines());
    Printer::pause.queueRequest(PrintPause::Destination::InPlace);
    assert(!PrintLine::hasLines() && Printer::pause.resume());
    assert(Printer::pause.allowsQueueAdvance());

    PrintLine::linesCount = MoveQueue::capacity;
    pauseDuringQueueWait = true;
    Printer::pause.queueRequest(PrintPause::Destination::Park);
    assert(Printer::pause.isSettled() && PrintLine::linesCount == MoveQueue::capacity);
    assert(PrintLine::queuedTask == QueueTask::None);
}

void planMove(long z, bool hasZMove, bool extrudes = true, bool hasXYMove = true) {
    PrintLine move;
    move.moveZ = hasZMove;
    move.positiveE = extrudes;
    move.moveXY = hasXYMove;
    Printer::cartesianPlanner.setAxisSteps(Z_AXIS, z);
    trackPlannedLayer(&move);
}

void homeBetweenPrints() {
    auto& layers = Printer::layers;
    const long oldLayer = 512; // 0.40 mm
    const long newLayer = 256; // 0.20 mm
    const long primeZ = 448; // 0.35 mm
    const long defaultMin = int32_t(Printer::stepsPerMm(Z_AXIS));
    const long fadeSpan = (g_offsetZCompensationSteps - g_ZCompensationMax) * 20;
    PrintLine::linesCount = 0;
    layers.resetTracking(int32_t(Printer::stepsPerMm(Z_AXIS)));
    planMove(oldLayer, true);
    assert(layers.fadeStartSteps() == oldLayer && bedMeshFadeEndSteps() == oldLayer + fadeSpan);
    startLearningMotion(oldLayer);
    freshSamples(printingForce, 9);
    assert(Printer::zOffset.senseMicrometers() == initialClearance);

    const long manualZ = Printer::zOffset.manualMicrometers();
    planMove(oldLayer + 64, true);
    planMove(oldLayer + 128, true, false, false);
    Printer::extrusionCompensation.publishRatio(ExtrusionCompensation::prepareRatio(0.5f));
    Printer::extrusionCompensation.restoreRemainderUnits(ExtrusionCompensation::prepareRatio(0.75f));

    stopLearningMotion();
    // The accepted prior-job boundary opens a new selected minimum. Homing
    // itself preserves P and owns only the physical/numeric reference reset.
    Printer::beginSenseOffsetSelection();
    Printer::homeZAxis();
    assert(!Printer::zMotion.compensationEnabled() && Printer::zMotion.isHomed());
    assert(!Printer::zMotion.nominalSteps() && !Printer::zMotion.motorSteps());
    assert(Printer::zOffset.manualMicrometers() == manualZ && Printer::zOffset.senseMicrometers() == 0);
    assert(Printer::zMotion.correctionTarget() == 0);
    assert(Printer::extrusionCompensation.ratio() == 0.0f && Printer::extrusionCompensation.remainderUnits() == ExtrusionCompensation::prepareRatio(0.0f));
    assert(Printer::senseOffsetControl.limits().thresholdDigits == senseThreshold && !Printer::senseOffsetControl.inLearningRange());
    assert(layers.fadeStartSteps() == defaultMin && bedMeshFadeEndSteps() == defaultMin + fadeSpan);
    planMove(0, false, true, false); // An E-only move must not confirm the pre-home candidate.
    assert(!layers.currentLayerSteps() && !layers.previousLayerSteps());

    Printer::zMotion.enableCompensation();
    withStartLine([&] {
        planMove(primeZ, true);
        assert(layers.fadeStartSteps() == defaultMin && !layers.currentLayerSteps());
    });
    planMove(newLayer, true);
    assert(layers.fadeStartSteps() == newLayer && bedMeshFadeEndSteps() == newLayer + fadeSpan);
    assert(layers.currentLayerSteps() == newLayer && !layers.previousLayerSteps());

    // Homing retains the selected P before the first DMS poll of the new job.
    Printer::zMotion.setNominalSteps(newLayer);
    Printer::senseOffsetControl.setThresholdDigits(senseThreshold);
    startLearningMotion(newLayer);
    freshSamples(printingForce, 9);
    assert(!Printer::zOffset.senseMicrometers());
    freshSamples(printingForce);
    assert(Printer::zOffset.senseMicrometers() > 0);

    // A print without M3912 can learn the model layer even with no separate Z move.
    stopLearningMotion();
    Printer::homeZAxis();
    assert(layers.fadeStartSteps() == defaultMin);
    const long layerWithoutPrime = 451; // 0.352 mm rounded to steps
    planMove(layerWithoutPrime, false);
    assert(layers.fadeStartSteps() == layerWithoutPrime);
    assert(layers.currentLayerSteps() == layerWithoutPrime && !layers.previousLayerSteps());
}

void expectCompensation(long nominalZ, long correctionTarget, float extraExtrusion, unsigned expectedReads) {
    Printer::zMotion.setNominalSteps(nominalZ);
    const unsigned readsBefore = meshDepthReads;
    recalculateZCompensation();
    assert(Printer::zMotion.correctionTarget() == correctionTarget);
    assert(std::abs(Printer::extrusionCompensation.ratio() - extraExtrusion) < 0.000001f);
    assert(meshDepthReads - readsBefore == expectedReads);
}

void layerFadeAndZHop() {
    auto& layers = Printer::layers;
    const long primeZ = 448; // 0.35 mm
    const long fadeEnd = primeZ + 1000; // 50 steps of mesh relief.
    layers.resetTracking(int32_t(Printer::stepsPerMm(Z_AXIS)));
    Printer::xyMotion.setNominalSteps(X_AXIS, 5280); // Interpolated bed depth of 202 steps.
    Printer::xyMotion.setNominalSteps(Y_AXIS, 0);
    const long offset = Printer::zOffset.effectiveSteps() - g_offsetZCompensationSteps;

    withStartLine([&] {
        planMove(primeZ, true);
        assert(!layers.currentLayerSteps());
    });

    planMove(primeZ, false, true, false); // E-only unretract.
    assert(!layers.currentLayerSteps());
    planMove(primeZ, false);
    assert(layers.currentLayerSteps() == primeZ && !layers.previousLayerSteps());
    assert(layers.fadeStartSteps() == primeZ && bedMeshFadeEndSteps() == fadeEnd);
    expectCompensation(primeZ, 202 + offset, 0.0f, 1);

    // Travel and return to the same layer before XY extrusion resumes.
    planMove(primeZ + 128, true, false, false);
    planMove(primeZ, true, false, false);
    planMove(primeZ, false);
    assert(layers.currentLayerSteps() == primeZ && !layers.previousLayerSteps());
    assert(layers.fadeStartSteps() == primeZ && bedMeshFadeEndSteps() == fadeEnd);

    // Pressure recovery at the top of a hop must not turn the
    // return to layer two into the start of another object.
    const long second = primeZ + 256;
    const long hop = second + 256;
    planMove(second, true);
    for (bool combined : {false, true}) {
        planMove(second, false, false, false); // retract
        if (!combined) planMove(hop, true, false, false);
        planMove(hop, combined, true, false); // E or Z+E without XY
        assert(layers.currentLayerSteps() == second && layers.previousLayerSteps() == primeZ);
        planMove(second, true, false, false);
        planMove(second, false);
        assert(layers.fadeStartSteps() == primeZ && bedMeshFadeEndSteps() == fadeEnd);
        assert(layers.currentLayerSteps() == second && layers.previousLayerSteps() == primeZ);
        expectCompensation(second, 215 + offset, 0.048f, 1);
    }

    planMove(fadeEnd - 50, true);
    // The executor is still within the fade even though the planner is farther ahead.
    expectCompensation(primeZ + 500, 226 + offset, 0.048f, 1);
    planMove(fadeEnd + 50, true);
    expectCompensation(fadeEnd, 250 + offset, 0.024f, 1);
    planMove(fadeEnd + 100, true);
    // The following layer is planned but the previous XY path is still
    // executing. Its upper half lies beyond the end of the fade.
    expectCompensation(fadeEnd, 250 + offset, 0.024f, 1);
    expectCompensation(fadeEnd + 50, 250 + offset, 0.024f, 1);
    expectCompensation(fadeEnd + 100, 250 + offset, 0.0f, 0);
    for (int n=2; n<=MoveQueue::capacity; ++n)
        planMove(fadeEnd + n * 100, true);
    expectCompensation(fadeEnd + 50, 250 + offset, 0.024f, 1);
    // A real descending deposition invalidates the remembered interval.
    planMove(fadeEnd + 25, true);
    expectCompensation(fadeEnd + 25, 250 + offset, 0.0f, 0);

    // A new object, an exact crossing and a hop with pressure recovery.
    planMove(primeZ, true);
    assert(!layers.previousLayerSteps() && layers.fadeStartSteps() == primeZ);
    planMove(fadeEnd - 50, true);
    planMove(fadeEnd, true);
    planMove(fadeEnd + 128, true, true, false);
    expectCompensation(fadeEnd + 128, 250 + offset, 0.0f, 0);
    planMove(fadeEnd, true, false, false);
    planMove(fadeEnd, false);
    Printer::xyMotion.setNominalSteps(X_AXIS, 5216); // Bottom of the valley.
    auto& ecmp = Printer::extrusionCompensation;
    ecmp.reset();
    expectCompensation(fadeEnd, 250 + offset, 0.05f, 1);
    assert(!ecmp.addDepositionStep());
    planMove(fadeEnd + 100, true, false, false);
    planMove(fadeEnd + 100, false);
    expectCompensation(fadeEnd, 250 + offset, 0.05f, 1);
    unsigned extra = 0;
    for (int i=1; i<280; ++i) extra += ecmp.addDepositionStep();
    assert(extra == 13 && ecmp.remainderUnits() == 8388496);
    expectCompensation(fadeEnd + 100, 250 + offset, 0.0f, 0);

    // This new profile would put its end inside the old interval.
    layers.resetTracking(int32_t(Printer::stepsPerMm(Z_AXIS)));
    g_ZCompensationMax = 242;
    assert(bedMeshFadeEndSteps() == 1440);
    expectCompensation(fadeEnd, 250 + offset, 0.0f, 0);
}

void compensationBoundaries() {
    auto& layers = Printer::layers;
    Printer::xyMotion.setNominalSteps(X_AXIS, 5280); // Interpolated bed depth of 202 steps.
    Printer::xyMotion.setNominalSteps(Y_AXIS, 0);
    const long offset = Printer::zOffset.effectiveSteps() - g_offsetZCompensationSteps;
    const long fadeStart = layers.fadeStartSteps();
    const long fadeEnd = bedMeshFadeEndSteps();

    Printer::extrusionCompensation.publishRatio(ExtrusionCompensation::prepareRatio(0.048f));
    const float previousRatio = Printer::extrusionCompensation.ratio();
    locksUntilCompensationPublish = 2; // One read of nominal Z, then publication.
    expectCompensation(-1, 263 + offset, 0.0f, 0);
    assert(!locksUntilCompensationPublish && extrusionBeforePublish == previousRatio);
    expectCompensation(0, 215 + offset, 0.0f, 1);
    expectCompensation(fadeStart, 202 + offset, 0.0f, 1);
    expectCompensation(fadeStart + 1, 203 + offset, 0.048f, 1);
    expectCompensation(fadeEnd - 1, 250 + offset, 0.048f, 1);
    expectCompensation(fadeEnd, 250 + offset, 0.0f, 0);

    // Preserve the first-boundary partial-layer arithmetic assertion
    // independently of the retired fixed-height defaults.
    const BedCompensation::Geometry crossing{448,422,1422,256,512,250};
    const auto partial = BedCompensation::calculate(crossing, [] { return int32_t(202); });
    assert(partial.zCorrectionSteps == 204);
    assert(std::abs(partial.extraExtrusionPerStep - 4320.0f/(1000.0f*256.0f)) < 0.000001f);
    // Reload discards old layer coordinates, not the live clearance offset.
    planMove(512, true);
    layers.resetTracking(int32_t(zStepsPerMm));
    assert(!layers.currentLayerSteps() && !layers.previousLayerSteps());
    assert(layers.fadeStartSteps() == 1280 && bedMeshFadeEndSteps() == 2280);
    expectCompensation(448, 202 + offset, 0.0f, 1);

    auto settleForce = [](short digits) {
        for (int i = 0; i < 40; ++i)
            updateDigitCompensation(digits);
    };
    settleForce(-5500);
    expectCompensation(256, 202 + offset, 0.0f, 1);
    settleForce(5500);
    expectCompensation(256, 202 + offset, 0.0f, 1);

    // Preserve both filter approaches to the old 5,530-digit transition.
    // Force magnitude and polarity no longer change the geometric target.
    for (short sign : {1, -1}) {
        for (short startingMagnitude : {5000, 6000}) {
            settleForce(sign * startingMagnitude);
            settleForce(sign * 5530);
            assert(Printer::digitCompensation.filteredDigits() == sign * 5530);
            expectCompensation(256, 202 + offset, 0.0f, 1);
        }
    }

    // Every signed force endpoint is also inert above the geometric fade.
    // Shared filtering still converges and remains available to Digit Flow.
    for(short digits : {short(-32768),short(-5500),short(0),short(5500),short(32767)}) {
        settleForce(digits);
        assert(Printer::digitCompensation.filteredDigits()==digits);
        expectCompensation(256,202+offset,0.0f,1);
        expectCompensation(2400,250+offset,0.0f,0);
    }
    Printer::setStepsPerMm(Z_AXIS, 2560.0f);
    layers.resetTracking(int32_t(Printer::stepsPerMm(Z_AXIS)));
    Printer::zOffset.refreshSteps(Printer::stepsPerMm(Z_AXIS));
    // New measured profile at the new scale, still 250 steps at its top.
    fixtureReference(g_offsetZCompensationSteps);
    const long scaledOffset = Printer::zOffset.effectiveSteps() - g_offsetZCompensationSteps;
    settleForce(32767);
    expectCompensation(0, 215 + scaledOffset, 0.0f, 1);

    Printer::disableCMPnow();
    expectCompensation(0, 0, 0.0f, 0);

    // A flat mesh gives a zero-width fade at the first layer.
    Printer::zMotion.enableCompensation();
    g_ZCompensationMax = g_offsetZCompensationSteps;
    Printer::xyMotion.setNominalSteps(X_AXIS, 6816); // Interpolated bed depth of 250 steps.
    layers.resetTracking(int32_t(Printer::stepsPerMm(Z_AXIS)));
    planMove(256, true);
    assert(layers.fadeStartSteps() == 256 && bedMeshFadeEndSteps() == 256);
    expectCompensation(256, 250 + scaledOffset, 0.0f, 1);
    // No interpolation from an invalidated mesh or stale extrema.
    meshAvailable = false;
    fixtureReference(0); // explicitly commissioned flat profile
    g_ZCompensationMax = 200;
    assert(bedMeshFadeEndSteps() == layers.fadeStartSteps());
    expectCompensation(256, scaledOffset, 0.0f, 0);
    meshAvailable = true;
    fixtureReference(g_offsetZCompensationSteps);
    assert(bedMeshFadeEndSteps() == 1256);
    expectCompensation(256, 250 + scaledOffset, 0.0f, 1);
}

void layerScaleTransitions() {
    auto& layers = Printer::layers;
    planMove(253, true); // A near-bed descent starts a new model layer sequence.
    assert(layers.currentLayerSteps() == 253 && !layers.previousLayerSteps());
    assert(layers.fadeStartSteps() == 253 && bedMeshFadeEndSteps() == 1253);
    planMove(511, true);
    planMove(601, true, false, false);

    // Motor disable clears confirmed layers and retains the pending candidate.
    layers.clearConfirmedLayers(int32_t(Printer::stepsPerMm(Z_AXIS)));
    assert(!layers.currentLayerSteps() && !layers.previousLayerSteps());
    assert(layers.fadeStartSteps() == 1280);
    planMove(601, false, true, false);
    assert(!layers.currentLayerSteps() && layers.fadeStartSteps() == 1280);
    planMove(601, false); // only XY deposition confirms the pending height
    assert(layers.currentLayerSteps() == 601 && !layers.previousLayerSteps());
    assert(layers.fadeStartSteps() == 601);
    // A calibration change invalidates both the old coordinate candidate
    // and the mesh; no rescaled stale fade endpoints survive.
    planMove(603, true, false, false);
    Printer::setStepsPerMm(Z_AXIS, 640.0f);
    layers.resetTracking(int32_t(Printer::stepsPerMm(Z_AXIS)));
    meshAvailable = false;
    assert(layers.fadeStartSteps() == 640 && bedMeshFadeEndSteps() == 640);
    planMove(0, false, true, false);
    assert(!layers.currentLayerSteps() && !layers.previousLayerSteps());
    meshAvailable = true;
    g_offsetZCompensationSteps = 125; g_ZCompensationMax = 100;
    assert(bedMeshFadeEndSteps() == 1140);
    planMove(253, true);
    assert(layers.currentLayerSteps() == 253 && bedMeshFadeEndSteps() == 753);
}

void preLayerFade() {
    auto& layers = Printer::layers;
    Printer::homeZAxis();
    Printer::zMotion.enableCompensation();
    Printer::digitCompensation.setFlowProfile({1000, 2000, -50, -50});
    Printer::senseOffsetControl.setThresholdDigits(senseThreshold);
    Printer::zMotion.setNominalSteps(640); // 0.5mm: formerly above 0.33mm.
    startLearningMotion(640);
    freshSamples(printingForce, 20);
    assert(!layers.currentLayerSteps() && layers.fadeStartSteps() == 1280);
    assert(Printer::digitCompensation.feedrateFactor() == 1.0f);
    assert(Printer::digitCompensation.extrusionFactor() == 1.0f);
    assert(Printer::zOffset.senseMicrometers() > 0);
    Printer::zMotion.setNominalSteps(1280);
    sample(printingForce, 4);
    assert(Printer::digitCompensation.feedrateFactor() == 1.0f);
    const auto clearance = Printer::zOffset.senseMicrometers();
    Printer::zMotion.setNominalSteps(1281);
    sample(printingForce, 20);
    assert(Printer::digitCompensation.feedrateFactor() < 1.0f);
    assert(Printer::digitCompensation.extrusionFactor() < 1.0f);
    assert(Printer::zOffset.senseMicrometers() == clearance);
    assert(!Printer::senseOffsetControl.inLearningRange());
    // M3912 independently permits Digit Flow and blocks SenseOffset.
    withStartLine([&] {
        assert(!layers.currentLayerSteps() && layers.fadeStartSteps() == 1280);
        assert(Printer::startLine.active());
    });
    assert(!layers.currentLayerSteps() && layers.fadeStartSteps() == 1280);
    planMove(448, false);
    assert(layers.currentLayerSteps() == 448 && layers.fadeStartSteps() == 448);
}

void digitFlowSamples() {
    // Separate regulator instance: drive the real incremental controller
    // through saturation, interpolation and reversal. Do not disturb
    // the historical shared DMS/offset trace below.
    {
        DigitCompensation regulator(1500,4500);
        volatile char enabled=1;
        regulator.setFlowProfile({1500,4500,-99,-128});
        assert(regulator.flowProfile().extrusionPercent==-70);
        assert(regulator.flowProfile().speedPercent==-83);
        const auto checkBound=[&]() {
            assert(regulator.extrusionFactor()>=0.30f && regulator.extrusionFactor()<=1.0f);
            assert(regulator.feedrateFactor()>=0.05f && regulator.feedrateFactor()<=1.0f);
            assert(regulator.intervalScale()<=20480);
            assert(!regulator.intervalScale() || regulator.intervalScale()>=1024);
        };
        for(unsigned n=0;n<400;++n) {
            regulator.observe(4500,enabled,[]{return true;});
            checkBound();
        }
        assert(regulator.extrusionFactor()<0.300001f);
        assert(regulator.feedrateFactor()>=0.17f && regulator.feedrateFactor()<0.170001f);
        assert(regulator.intervalScale()>=6023 && regulator.intervalScale()<=6024);
        regulator.setFlowProfile({1500,4500,0,-95});
        for(unsigned n=0;n<400;++n) {
            regulator.observe(4500,enabled,[]{return true;});
            checkBound();
        }
        assert(regulator.extrusionFactor()==1.0f && regulator.feedrateFactor()==0.05f);
        assert(regulator.intervalScale()==20480);
        for(unsigned n=0;n<400;++n) {
            regulator.observe(n%2?4499:2000,enabled,[]{return true;});
            checkBound();
        }
        regulator.setFlowProfile({1500,4500,127,127});
        assert(regulator.flowProfile().extrusionPercent==0);
        assert(regulator.flowProfile().speedPercent==0);
        for(unsigned n=0;n<400;++n) {
            regulator.observe(4500,enabled,[]{return true;});
            checkBound();
        }
        enabled=0;
        regulator.observe(4500,enabled,[]{return true;});
        assert(regulator.intervalScale()==0);
        regulator.resetFlow();
        assert(regulator.extrusionFactor()==1 && regulator.feedrateFactor()==1);
    }
    auto& compensation = Printer::digitCompensation;
    // Preserve the exact Digit Flow/filter trace; Z now follows geometry
    // and the retained offset independently of these force changes.
    compensation.setFlowProfile({1500, 4500, -70, -83});
    planMove(256, true);
    Printer::zMotion.setNominalSteps(256);

    auto readAt = [](millis_t time, short digits, unsigned expectedReads) {
        clockMs = time;
        forceDigits = digits;
        const unsigned before = strainGaugeReads;
        handleStrainGaugeFeatures(clockMs);
        if (strainGaugeReads - before != expectedReads)
            std::fprintf(stderr, "Unexpected DMS sample count at %lu ms\n", static_cast<unsigned long>(time));
        assert(strainGaugeReads - before == expectedReads);
        recalculateZCompensation();
    };
    auto check = [&](short filtered, float extrusion, float speed, unsigned interval, long target) {
        assert(compensation.filteredDigits() == filtered);
        assert(std::abs(compensation.extrusionFactor() - extrusion) < 0.000001f);
        assert(std::abs(compensation.feedrateFactor() - speed) < 0.000001f);
        assert(compensation.intervalScale() == interval);
        assert(Printer::zMotion.correctionTarget() == target);
    };
    readAt(10, 4500, 0);
    check(0, 1, 1, 0, 37);
    for (millis_t time : {11U, 22U, 33U, 44U}) {
        readAt(time, 4500, 1);
        check(4500, 1, 1, 0, 37);
    }
    readAt(50, 5500, 0);

    // Digit compensation retains its independent 50 ms cached-read deadline.
    Printer::zMotion.setNominalSteps(257);
    readAt(51, 4500, 1);
    check(4500, 0.30f, 0.99f, 1034, 38);
    readAt(54, 7000, 0);
    check(4500, 0.30f, 0.99f, 1034, 38);
    readAt(62, 1500, 1);
    check(3750, 0.475f, 0.98f, 1044, 38);

    readAt(73, -3000, 1);
    check(2062, 0.8688667f, 0.97f, 1055, 38);

    Printer::zMotion.setNominalSteps(256);
    Printer::disableCMPnow();
    readAt(84, 5000, 1);
    check(2062, 0.8688667f, 0.97f, 0, 0);

    Printer::zMotion.enableCompensation();
    readAt(95, 4500, 1);
    check(2672, 1, 0.98f, 1044, 37);
    readAt(101, 4500, 1);
    check(3129, 1, 0.99f, 1034, 37);

    assert(Printer::strainGauge.setZeroFromAverage(1000));
    readAt(112, 5500, 1);
    int16_t liveDigits;
    assert(Printer::strainGauge.readDigits(clockMs, liveDigits) && liveDigits == 4500);
    check(3471, 1, 1, 0, 37);

    // Disabling correction during a foreground calculation must discard its result.
    compensation.observe(4500, Printer::zMotion.compensationEnabled(), [] {
        Printer::disableCMPnow();
        return true;
    });
    assert(compensation.feedrateFactor() < 1.0f && compensation.intervalScale() == 0);
}

void primeFlowCleanup(unsigned skipAt, unsigned abortAt) {
    auto& compensation = Printer::digitCompensation;
    compensation.setFlowProfile({2000, 6100, 21, -30});
    // The prime lies below this learned boundary and still enables Digit Flow.
    Printer::layers.resetTracking(int32_t(Printer::stepsPerMm(Z_AXIS)));
    planMove(512, true);
    Printer::setEPositionMM(10.0f, 0.00001f);
    Printer::extrusionPlanner.restoreStepRemainder(0.125f);
    Printer::extrusionCompensation.restoreRemainderUnits(ExtrusionCompensation::prepareRatio(0.75f));
    Printer::gcodeModes.setRelativeEOverride(true);
    Printer::feedrateMultiply = 85;
    Printer::menuExtrusionFactor = 0.93f;
    PrintLine::linesCount = 0;
    skipPrimeAt = skipAt;
    abortPrimeAt = abortAt;
    duringPeriodicActions = [] {
        assert(Printer::startLine.active());
        ++primePolls;
        if (primePolls == abortPrimeAt) {
            Printer::stopPrint();
            return;
        }
        sample(printingForce);
        const auto& compensation = Printer::digitCompensation;
        const auto profile = compensation.flowProfile();
        assert(profile.minDigits == 1500 && profile.maxDigits == 4500);
        observedPrimeBrake |= compensation.extrusionFactor() < 0.5f
            && compensation.feedrateFactor() < 1.0f && compensation.intervalScale() > 1024;
        if (primePolls == skipPrimeAt) uid.pressPlay();
    };
    GCode command;
    Printer::startLine.run(command);
    duringPeriodicActions = nullptr;

    assert(observedPrimeBrake && !PrintLine::hasLines());
    assert((skipAt || abortAt) ? primeMoves == (skipAt ? skipAt : abortAt) : primeMoves > 300);
    const auto profile = compensation.flowProfile();
    assert(profile.minDigits == 2000 && profile.maxDigits == 6100);
    assert(profile.extrusionPercent == 0 && profile.speedPercent == -30);
    assert(compensation.extrusionFactor() == 1 && compensation.feedrateFactor() == 1 && !compensation.intervalScale());
    assert(!Printer::startLine.active() && Printer::gcodeModes.relativeEOverride());
    assert(Printer::feedrateMultiply == 85 && Printer::menuExtrusionFactor == 0.93f);
    if (abortAt) {
        assert(Printer::printJob.commandsBlocked() && Printer::moveTarget.machineMM(E_AXIS) == 0.0f);
    } else {
        assert(Printer::moveTarget.machineMM(E_AXIS) == 10.0f && Printer::moveTarget.remainderMM(E_AXIS) == 0.00001f);
        assert(Printer::extrusionPlanner.stepRemainder() == 0.125f && Printer::extrusionCompensation.remainderUnits() == ExtrusionCompensation::prepareRatio(0.75f));
    }
}

void primeParameters() {
    PrintLine::linesCount = 0;
    GCode command;
    command.S = 6000;
    command.P = 2000;
    command.E = 1;
    command.F = 100;
    command.I = 9;
    command.Y = 500;

    // Neither scan mode may enter the priming state/snapshot frame.
    for (char* scan : {&g_nHeatBedScanStatus, &g_nZOSScanStatus}) {
        *scan = 1;
        Printer::startLine.run(command);
        assert(!primeMoves && !Printer::startLine.active());
        *scan = 0;
    }
    // A scan can start while an idle job is waiting for internal motion.
    Printer::printJob.finishPrintMotion();
    PrintLine::linesCount = 1;
    duringPeriodicActions = [] { g_nZOSScanStatus = 1; };
    Printer::startLine.run(command);
    duringPeriodicActions = nullptr;
    assert(!primeMoves && !Printer::startLine.active() && Printer::printJob.isIdle());
    assert(!PrintLine::hasLines());
    g_nZOSScanStatus = 0;

    Printer::printJob.admitPrintMotion();

    Printer::axesHomed = false;
    Printer::startLine.run(command);
    assert(!primeMoves);
    Printer::axesHomed = true;
    Printer::disableCMPnow();
    Printer::startLine.run(command);
    assert(!primeMoves);
    Printer::zMotion.enableCompensation();

    duringPeriodicActions = [] {
        const auto profile = Printer::digitCompensation.flowProfile();
        assert(profile.minDigits == 2000 && profile.maxDigits == 6000);
    };
    Printer::startLine.run(command);
    duringPeriodicActions = nullptr;
    assert(!PrintLine::hasLines() && primeSpacingMoves == 5);
    assert(primeApproach.x == 15.0f && primeApproach.y == 122.5f && primeApproach.z == 0.35f);
    assert(primeApproach.axes == 7 && primeApproach.speed == 60.0f);
    assert(firstPrimeSegment.axes == 11 && firstPrimeSegment.speed == 50.0f && firstPrimeSegment.y == 122.5f);
    assert(std::abs(firstPrimeSegment.x - 15.35f) < 0.00001f);
    assert(std::abs(firstPrimeSegment.e - 0.0175f) < 0.00001f);
}

// Exercise the actual production staging helper, not the lifecycle stub.
void primeCoordinateStaging() {
    using namespace Printer;
    const float request[4] = {-0.0f, 99999.0f, 0.35f, 5.25f};
    const auto bits = [](float v) { return MotionNumericDomain::bits(v); };
    for (uint8_t axes=0; axes<16; ++axes) {
        for (bool noMotion : {false,true}) {
            MoveTarget retained;
            for (uint8_t axis=0; axis<4; ++axis) {
                retained.setMachineMM(axis,10.0f+axis,0.00001f*(axis+1));
                retained.addJogMM(axis,0.0f);
                if (axis<3) retained.setWorkOffsetMM(axis,42.0f+axis);
            }
            moveTarget=retained;
            // A service inside the admission wait changes the complete draft.
            retained.addJogMM(Z_AXIS,0.125f);
            retained.setRelativeMM(E_AXIS,{4.25f,0.00002f});
            retained.setWorkOffsetMM(Y_AXIS,43.5f);
            unsigned waits=0;
            duringQueueAdmission=[&] { ++waits; moveTarget=retained; };
            PrintLine::publishesMove=!noMotion;
            const auto planned=PrintLine::plannedMoves;
            queuePrimeCoordinates(axes,request[0],request[1],request[2],request[3],20.0f);
            duringQueueAdmission=nullptr;
            assert(waits==1 && PrintLine::plannedMoves==planned+1);
            assert(PrintLine::plannedClearAxes==(axes&3) && !PrintLine::updatesWobble &&
                   !PrintLine::ordinaryHostMove && PrintLine::plannedFeedrate==20.0f);
            for (uint8_t axis=0; axis<4; ++axis) {
                const bool supplied=axes&(1u<<axis);
                assert(bits(moveTarget.machineMM(axis))==bits(supplied?request[axis]:retained.machineMM(axis)));
                assert(bits(moveTarget.remainderMM(axis))==bits(supplied?0.0f:retained.remainderMM(axis)));
                assert(moveTarget.hasJogReference(axis)==(!supplied && retained.hasJogReference(axis)));
                if (axis<3) assert(bits(moveTarget.workOffsetMM(axis))==bits(retained.workOffsetMM(axis)));
            }
        }
    }
    PrintLine::publishesMove=true;
    std::puts("Prime staging: 32 mask/result cases, post-wait target, explicit -0 and Y99999, omitted state and XY correction mask PASS");
}

void extrusionPlanning() {
    Printer::setStepsPerMm(E_AXIS, 1.0f);
    Printer::setEPositionMM(0);
    Printer::moveTarget.addMM(E_AXIS, 0.5f);
    assert(planExtrusionMove() == 1 && Printer::extrusionPlanner.stepRemainder() == -0.5f);

    // G92 rebases the logical position while retaining the motor-step carry.
    Printer::setEPositionMM(10.0f, 0.00001f);
    assert(planExtrusionMove() == 0 && Printer::extrusionPlanner.stepRemainder() == -0.5f);
    Printer::moveTarget.addMM(E_AXIS, 0.5f);
    assert(planExtrusionMove() == 0 && Printer::extrusionPlanner.stepRemainder() == 0.0f);

    Printer::menuExtrusionFactor = 0.5f;
    Printer::moveTarget.addMM(E_AXIS, 1.0f);
    assert(planExtrusionMove() == 1);
    Printer::moveTarget.addMM(E_AXIS, -1.0f);
    assert(planExtrusionMove() == -1 && Printer::extrusionPlanner.stepRemainder() == 0.0f);

    Printer::setEPositionMM(0);
    Printer::menuExtrusionFactor = 1.0f;
    Printer::setStepsPerMm(E_AXIS, 280.0f);
    int32_t steps = 0;
    for (int i = 0; i < 100000; ++i) {
        Printer::moveTarget.addMM(E_AXIS, 0.008f);
        steps += planExtrusionMove();
    }
    assert(steps == 224000);
}

void printJob() {
    auto& job = Printer::printJob;
    assert(!job.isBusy() && !job.commandsBlocked());
    assert(PrintLine::hasLines()); // Artificial queue entries alone do not start a print.

    Extruder::current->tempControl.calibrationValid = false;
    GCode untuned;
    untuned.X = 10;
    untuned.E = 1;
    const float beforeX = Printer::moveTarget.machineMM(X_AXIS);
    const float beforeE = Printer::moveTarget.machineMM(E_AXIS);
    assert(!Printer::queueGCodeCoordinates(&untuned) && !job.isPrinting());
    assert(Printer::moveTarget.machineMM(X_AXIS) == beforeX && Printer::moveTarget.machineMM(E_AXIS) == beforeE);
    Extruder::current->tempControl.calibrationValid = true;

    // A real firmware-relative move does not start a host print job.
    const float priorFeedrate = Printer::feedrate;
    assert(Printer::queueRelativeMMCoordinatesActual(10-beforeX,0,0,0,20,false,QueueMoveMode::Ordinary,0));
    assert(Printer::moveTarget.machineMM(X_AXIS)==10 && !job.isPrinting());
    assert(!PrintLine::ordinaryHostMove && Printer::feedrate==priorFeedrate);

    GCode command;
    command.X = 10;
    PrintLine::publishesMove = false;
    assert(!Printer::queueGCodeCoordinates(&command) && !job.isPrinting());

    PrintLine::publishesMove = true;
    PrintLine::linesCount = 1;
    assert(Printer::queueGCodeCoordinates(&command) && job.isPrinting());
    Printer::pause.restoreDefaultParking();
    float noRetract[4] = {};
    assert(Printer::pause.configureParking(noRetract, 1U << E_AXIS));
    Printer::pause.request(PrintPause::Destination::InPlace);
    Printer::pause.serviceMotion();
    PrintLine::linesCount = 0;
    Printer::idleStatus.schedule(clockMs);
    clockMs += expectedIdleStatusDelayMs + 1;
    handleStartStandby(clockMs);
    assert(job.isPrinting() && Printer::pause.isPaused());

    assert(Printer::pause.resume());
    clockMs += expectedIdleStatusDelayMs + 1;
    handleStartStandby(clockMs);
    assert(!job.isBusy() && !Printer::pause.isPaused());

    job.admitPrintMotion();
    assert(job.isBusy() && job.isPrinting());
    Printer::stopPrint();
    assert(job.commandsBlocked() && !job.isPrinting());
    job.finishPrintMotion();
    assert(job.commandsBlocked());
}

void gcodeTarget() {
    Printer::moveTarget.setWorkOffsetMM(X_AXIS, 11);
    Printer::moveTarget.setWorkOffsetMM(Y_AXIS, -3);
    GCode command;
    command.X = 21;
    command.Y = 37;
    command.E = 2;
    command.F = 1200;
    assert(Printer::queueGCodeCoordinates(&command));
    assert(Printer::moveTarget.machineMM(X_AXIS) == 10 && Printer::moveTarget.machineMM(Y_AXIS) == 40);
    assert(Printer::moveTarget.machineMM(E_AXIS) == 2 && PrintLine::updatesWobble);
    assert(std::abs(Printer::feedrate - 20) < 0.00001f);

    Printer::gcodeModes.setRelativeXYZ(true);
    command.X = 0;
    command.Y = 0.25f;
    command.E = 1;
    assert(Printer::queueGCodeCoordinates(&command));
    assert(Printer::moveTarget.machineMM(X_AXIS) == 10 && Printer::moveTarget.machineMM(Y_AXIS) == 40.25f);
    assert(Printer::moveTarget.machineMM(E_AXIS) == 3);

    Printer::gcodeModes.setRelativeXYZ(false);
    Printer::gcodeModes.setRelativeEOverride(true);
    command.X = 12.7f;
    command.Y = command.E = command.F = 0;
    assert(Printer::queueGCodeCoordinates(&command));
    assert(std::abs(Printer::moveTarget.machineMM(X_AXIS) - 1.7f) < 0.00001f);
    assert(Printer::moveTarget.machineMM(Y_AXIS) == 40.25f);

    command.X = 0;
    command.E = -0.5f;
    assert(Printer::queueGCodeCoordinates(&command));
    assert(!PrintLine::updatesWobble && Printer::moveTarget.machineMM(E_AXIS) == 2.5f);
    command.E = 0;
    assert(!Printer::queueGCodeCoordinates(&command));
    assert(PrintLine::plannedMoves == 4);

    Printer::printJob.finishPrintMotion();
    const float priorFeedrate = Printer::feedrate;
    // Internal relative moves use explicit machine deltas/rates, not the
    // host's absolute work offset, modal F, wobble update or job admission.
    assert(Printer::queueRelativeMMCoordinatesActual(0,0,0,-0.5f,priorFeedrate,false,QueueMoveMode::Ordinary,0));
    assert(Printer::moveTarget.machineMM(E_AXIS) == 2.0f && !PrintLine::updatesWobble);
    assert(!PrintLine::ordinaryHostMove && Printer::feedrate == priorFeedrate && !Printer::printJob.isPrinting());
    assert(Printer::queueRelativeMMCoordinatesActual(0,0.75f,0,0,80,false,QueueMoveMode::Ordinary,0));
    assert(Printer::moveTarget.machineMM(Y_AXIS)==41 && !PrintLine::updatesWobble);
    assert(!PrintLine::ordinaryHostMove && PrintLine::plannedFeedrate==80);
    assert(Printer::feedrate==priorFeedrate && !Printer::printJob.isPrinting());

    // Retain the old modal Y/F golden as a reachable host command.
    GCode nextHost;
    nextHost.Y=37;nextHost.F=4800;
    assert(Printer::queueGCodeCoordinates(&nextHost));
    assert(Printer::moveTarget.machineMM(Y_AXIS) == 40 && PrintLine::updatesWobble);
    assert(PrintLine::ordinaryHostMove && std::abs(Printer::feedrate - 80) < 0.0001f && Printer::printJob.isPrinting());
    Printer::printJob.finishPrintMotion();
    Extruder::current->tempControl.calibrationValid = false;
    const unsigned beforeUntuned=PrintLine::plannedMoves;
    assert(!Printer::queueRelativeMMCoordinatesActual(0,0,0,1,100,false,QueueMoveMode::Ordinary,0));
    assert(Printer::moveTarget.machineMM(E_AXIS) == 2.0f && PrintLine::plannedMoves==beforeUntuned);
    assert(std::abs(Printer::feedrate - 80) < 0.0001f && !Printer::printJob.isPrinting());
    Extruder::current->tempControl.calibrationValid = true;
    const unsigned planned = PrintLine::plannedMoves;
    const float priorX = Printer::moveTarget.machineMM(X_AXIS);
    const float priorY = Printer::moveTarget.machineMM(Y_AXIS);
    const float priorE = Printer::moveTarget.machineMM(E_AXIS);
    const float priorF = Printer::feedrate;
    const float inf = std::numeric_limits<float>::infinity();
    const float nan = std::numeric_limits<float>::quiet_NaN();
    GCode bad;
    bad.X = 42; bad.Y = nan; bad.E = 1; bad.F = 600;
    assert(!Printer::queueGCodeCoordinates(&bad));
    bad.Y = 5; bad.E = inf;
    assert(!Printer::queueGCodeCoordinates(&bad));
    bad.E = 1; bad.F = inf;
    assert(!Printer::queueGCodeCoordinates(&bad));
    bad.F = std::numeric_limits<float>::max();
    assert(!Printer::queueGCodeCoordinates(&bad));
    assert(Printer::moveTarget.machineMM(X_AXIS)==priorX &&
           Printer::moveTarget.machineMM(Y_AXIS)==priorY &&
           Printer::moveTarget.machineMM(E_AXIS)==priorE &&
           Printer::feedrate==priorF && PrintLine::plannedMoves==planned);
    // Finite operands can still overflow the absolute transformation.
    const float huge = std::numeric_limits<float>::max();
    Printer::moveTarget.setWorkOffsetMM(Y_AXIS, -huge);
    bad.F=600; bad.Y=huge;
    assert(!Printer::queueGCodeCoordinates(&bad));
    assert(Printer::moveTarget.machineMM(X_AXIS)==priorX &&
           Printer::moveTarget.machineMM(Y_AXIS)==priorY &&
           Printer::moveTarget.machineMM(E_AXIS)==priorE &&
           Printer::feedrate==priorF && PrintLine::plannedMoves==planned);
    Printer::moveTarget.setWorkOffsetMM(Y_AXIS, -3);
    Printer::gcodeModes.setRelativeXYZ(true);
    Printer::moveTarget.setMachineMM(Y_AXIS, huge);
    assert(!Printer::queueGCodeCoordinates(&bad));
    assert(Printer::moveTarget.machineMM(X_AXIS)==priorX &&
           Printer::moveTarget.machineMM(Y_AXIS)==huge &&
           Printer::moveTarget.machineMM(E_AXIS)==priorE &&
           Printer::feedrate==priorF && PrintLine::plannedMoves==planned);
    // The isolated relative-axis overflow remains a host ingress check.
    GCode overflowY;
    overflowY.Y=huge;overflowY.F=600;
    assert(!Printer::queueGCodeCoordinates(&overflowY));
    assert(Printer::moveTarget.machineMM(Y_AXIS)==huge && Printer::feedrate==priorF);
    assert(PrintLine::plannedMoves==planned && !Printer::printJob.isPrinting());
    Printer::moveTarget.setMachineMM(Y_AXIS, priorY);

    // Check the actual host admission wrapper: preserve the modal feed
    // and pass eligibility to the geometry-aware planner, never to an
    // internal calibrated/guarded movement.
    const auto savedTarget=Printer::moveTarget;
    const float savedFeed=Printer::feedrate;
    const int savedMultiplier=Printer::feedrateMultiply;
    Printer::feedrateMultiply=25;
    GCode slow;
    slow.X=1;
    slow.F=60; // effective 0.25 mm/s
    assert(Printer::queueGCodeCoordinates(&slow));
    assert(PrintLine::ordinaryHostMove && std::abs(PrintLine::plannedFeedrate-0.25f)<0.000001f);
    assert(std::abs(Printer::feedrate-0.25f)<0.000001f);
    slow.F=0; // omitted/nonpositive F retains the modal request
    assert(Printer::queueGCodeCoordinates(&slow));
    assert(PrintLine::ordinaryHostMove && std::abs(PrintLine::plannedFeedrate-0.25f)<0.000001f);
    slow.F=240; // effective 1 mm/s, unchanged
    assert(Printer::queueGCodeCoordinates(&slow));
    assert(PrintLine::ordinaryHostMove && std::abs(PrintLine::plannedFeedrate-1.0f)<0.000001f);
    // Explicit internal rates already use mm/s, unaffected by host M220.
    assert(Printer::queueRelativeMMCoordinatesActual(1,0,0,0,0.25f,false,QueueMoveMode::Ordinary,0));
    assert(!PrintLine::ordinaryHostMove && std::abs(PrintLine::plannedFeedrate-0.25f)<0.000001f);
    assert(std::abs(Printer::feedrate-1.0f)<0.000001f);
    assert(Printer::queueRelativeMMCoordinatesActual(0,1,0,0,0.25f,false,QueueMoveMode::Ordinary,0));
    assert(!PrintLine::ordinaryHostMove && std::abs(PrintLine::plannedFeedrate-0.25f)<0.000001f);
    assert(std::abs(Printer::feedrate-1.0f)<0.000001f);
    slow.X=0;slow.F=1;
    const unsigned beforeNoMotion=PrintLine::plannedMoves;
    assert(!Printer::queueGCodeCoordinates(&slow));
    assert(PrintLine::plannedMoves==beforeNoMotion);
    assert(PrintLine::plannedXYAcceleration == 0);
    Printer::printJob.finishPrintMotion();
    Printer::moveTarget=savedTarget;
    Printer::feedrate=savedFeed;
    Printer::feedrateMultiply=savedMultiplier;
}

void automaticCompensation() {
    auto& job = Printer::printJob;
    auto& sense = Printer::senseOffsetControl;
    job.finishPrintMotion();
    meshAvailable=false;
    fixtureReference(0);
    sense.publishStoredLimits(1250,70);
    Printer::beginSenseOffsetSelection();
    GCode offset;
    offset.S=47;
    setManualZOffset(&offset);
    const auto commits=EEPROM::persistenceCommits;

    // Both acquisition owners reject even a valid persistent manual change.
    for (char* scan : {&g_nHeatBedScanStatus,&g_nZOSScanStatus}) {
        *scan=1;
        offset.S=91;
        setManualZOffset(&offset);
        assert(Printer::zOffset.manualMicrometers()==47 && EEPROM::persistenceCommits==commits);
        *scan=0;
    }
    GCode origin;
    origin.X=3; origin.Z=4; origin.E=5;
    GCode shutdown;
    shutdown.M = 84;
    shutdown.I = 0; // No extension arguments on this synthetic bare M84.
    assert(shutdown.hasOnlyMFields(GCodeFields::SField));
    GCode invalidShutdown = shutdown;
    invalidShutdown.X = 1;
    assert(!invalidShutdown.hasOnlyMFields(GCodeFields::SField));
    invalidShutdown = shutdown;
    invalidShutdown.I = 1;
    assert(!invalidShutdown.hasOnlyMFields(GCodeFields::SField));
    for (char* scan : {&g_nHeatBedScanStatus, &g_nZOSScanStatus}) {
        const float oldX=Printer::moveTarget.workOffsetMM(X_AXIS);
        const float oldZ=Printer::moveTarget.workOffsetMM(Z_AXIS);
        const float oldE=Printer::moveTarget.machineMM(E_AXIS);
        const unsigned before=motorShutdowns;
        *scan=1;
        setLogicalPosition(&origin);
        configureStepperShutdown(&shutdown);
        assert(Printer::moveTarget.workOffsetMM(X_AXIS)==oldX && Printer::moveTarget.workOffsetMM(Z_AXIS)==oldZ &&
               Printer::moveTarget.machineMM(E_AXIS)==oldE && motorShutdowns==before);
        *scan=0;
        PrintLine::direct.task=DIRECT_RUNNING;
        duringPeriodicActions=[&] { *scan=1; PrintLine::direct.task=DIRECT_IDLE; };
        configureStepperShutdown(&shutdown);
        assert(*scan && motorShutdowns==before);
        duringPeriodicActions=nullptr;
        *scan=0;
    }
    setLogicalPosition(&origin);
    assert(Printer::moveTarget.machineMM(E_AXIS)==5 && Printer::moveTarget.workOffsetMM(Z_AXIS)==4-Printer::moveTarget.machineMM(Z_AXIS));
    const unsigned before=motorShutdowns;
    configureStepperShutdown(&shutdown);
    assert(motorShutdowns==before+1);
    GCode move;
    move.X=13;
    profileReady=false;
    const auto oldX=Printer::moveTarget.machineMM(X_AXIS);
    const auto oldMoves=PrintLine::plannedMoves;
    assert(!Printer::queueGCodeCoordinates(&move) && !job.isPrinting());
    assert(Printer::moveTarget.machineMM(X_AXIS)==oldX && PrintLine::plannedMoves==oldMoves);
    profileReady=true;
    assert(Printer::queueGCodeCoordinates(&move) && job.isPrinting());
    assert(sense.limits().thresholdDigits==1250 && sense.limits().maxMicrometers==70);
    sense.setThresholdDigits(640);
    move.X=15;
    assert(Printer::queueGCodeCoordinates(&move) && sense.limits().thresholdDigits==640);

    // An ordinary command can begin a job on an already unlocked, unhomed
    // printer; that never enables a correction or starts force learning.
    job.finishPrintMotion();
    Printer::disableCMPnow();
    move.X=18;
    assert(Printer::queueGCodeCoordinates(&move) && job.isPrinting());
    assert(!Printer::zMotion.compensationEnabled() && sense.limits().thresholdDigits==640);
}

void scanExtrusionAdmission() {
    unsigned refused = 0;
    for (char* scan : {&g_nHeatBedScanStatus, &g_nZOSScanStatus}) {
        for (const int extrusion : {-28, 28}) {
            for (const bool duringWait : {false, true}) {
                *scan = !duringWait;
                const auto before = PrintLine::plannedMoves;
                const auto e = Printer::moveTarget.machineMM(E_AXIS);
                unsigned waits = 0;
                duringQueueAdmission = [&] { ++waits; *scan = 1; };
                assert(!Printer::queueRelativeMMCoordinatesActual(0, 0, 0, extrusion, 20, false, QueueMoveMode::Ordinary, 0));
                duringQueueAdmission = nullptr;
                assert(waits == unsigned(duringWait));
                assert(PrintLine::plannedMoves == before && Printer::moveTarget.machineMM(E_AXIS) == e);
                ++refused;

                *scan = !duringWait;
                Printer::extruderDirect.reset();
                PrintLine::direct.task = duringWait ? DIRECT_RUNNING : DIRECT_IDLE;
                waits = 0;
                duringPeriodicActions = [&] { ++waits; *scan = 1; PrintLine::direct.task = DIRECT_IDLE; };
                Printer::offsetRelativeStepsCoordinatesActual(0, 0, 0, extrusion, DirectMoveMode::Configured);
                duringPeriodicActions = nullptr;
                assert(waits == unsigned(duringWait));
                assert(Printer::extruderDirect.target() == 0 && Printer::extruderDirect.steps() == 0);
                assert(PrintLine::direct.task == DIRECT_IDLE);
                ++refused;
                *scan = 0;
            }
        }
    }
    for (char* scan : {&g_nHeatBedScanStatus, &g_nZOSScanStatus}) {
        for (auto mode : {DirectMoveMode::Homing, DirectMoveMode::DeferredExtrusion, DirectMoveMode::Configured}) {
            for (const bool afterWait : {false, true}) {
                *scan = !afterWait;
                PrintLine::direct.task = afterWait ? DIRECT_RUNNING : DIRECT_IDLE;
                const auto oldTarget = Printer::zMotion.directPosition().target();
                duringPeriodicActions = [&] { *scan = 1; PrintLine::direct.task = DIRECT_IDLE; };
                const bool extruding = mode == DirectMoveMode::DeferredExtrusion;
                Printer::offsetRelativeStepsCoordinatesActual(0, 0, extruding ? 0 : 9, extruding ? 9 : 0, mode);
                duringPeriodicActions = nullptr;
                assert(Printer::zMotion.directPosition().target() == oldTarget);
                assert(PrintLine::direct.task == DIRECT_IDLE);
                *scan = 0;
                ++refused;
            }
        }
    }
    assert(refused == 28);
    // Normal extrusion still reaches the queue with its default policy.
    const auto normal = PrintLine::plannedMoves;
    assert(Printer::queueRelativeMMCoordinatesActual(0, 0, 0, 1, 20, false, QueueMoveMode::Ordinary, 0));
    assert(PrintLine::plannedMoves == normal + 1 && PrintLine::plannedXYAcceleration == 0);
    // Only the requested XY move carries the cap through the real Printer API.
    g_nHeatBedScanStatus = 1;
    assert(Printer::queueRelativeMMCoordinatesActual(1, 2, 0, 0, 40, false, QueueMoveMode::StopAtEndstop, 500));
    assert(PrintLine::plannedXYAcceleration == 500);
    const auto capped = PrintLine::plannedMoves;
    assert(!Printer::queueRelativeMMCoordinatesActual(0, 0, 1, 0, 20, false, QueueMoveMode::Ordinary, 500));
    assert(!Printer::queueRelativeMMCoordinatesActual(0, 0, 0, 1, 20, false, QueueMoveMode::Ordinary, 500));
    assert(PrintLine::plannedMoves == capped);
    g_nHeatBedScanStatus = 0;
    std::puts("Scan extrusion admission: 28 queued/direct refusals before/after wait, normal E and isolated XY cap passed");
}

void queuedTransaction() {
    auto& q=PrintLine::queue;
    q.clear();
    auto& target=Printer::moveTarget;
    for(uint8_t axis=0;axis<4;++axis) {
        target.setMachineMM(axis,0);
        if(axis<3) Printer::cartesianPlanner.setAxisSteps(axis,0);
    }
    Printer::extrusionPlanner.setLogicalPosition({0,0});
    Printer::extrusionPlanner.restoreStepRemainder(0);
    Printer::wobbleCorrection.setProfile({});
    Printer::wobbleCorrection.clear();
    const auto write=q.writeIndex();
    const auto untouched=[&]{
        assert(q.count()==0 && q.writeIndex()==write);
        for(uint8_t axis=0;axis<4;++axis) {
            assert(target.machineMM(axis)==0 && target.remainderMM(axis)==0);
            if(axis<3) assert(Printer::cartesianPlanner.lastQueuedSteps(axis)==0);
        }
        assert(Printer::extrusionPlanner.stepRemainder()==0);
        assert(Printer::wobbleCorrection.offsetMM(X_AXIS)==0 &&
               Printer::wobbleCorrection.offsetMM(Y_AXIS)==0);
    };
    MoveTarget draft=target;
#if NUM_EXTRUDER > 1
    // A panel edit can fail while these callers pump a full queue. Their
    // eventual publication must observe the new reference requirement.
    PrintLine::replayQueuePublication=true;
    GCode hostMove;
    hostMove.X=1;
    unsigned waits=0;
    for (bool duringWait : {false,true}) {
        for (unsigned source=0;source<4;++source) {
            Printer::toolRehomeAxes=duringWait?0:1;
            const auto before=waits;
            duringQueueAdmission=[&] { ++waits; Printer::toolRehomeAxes=1; };
            bool published;
            if(source<2) {
                // Both actual host paths: retained modal F or explicit F.
                hostMove.F=source==1?1200:0;
                published=Printer::queueGCodeCoordinates(&hostMove);
            }
            else published=Printer::queueRelativeMMCoordinatesActual(1,0,0,0,20,false,
                source==2?QueueMoveMode::Ordinary:QueueMoveMode::StopAtEndstop,0);
            assert(!published && waits==before+1);
            untouched();
        }
        duringQueueAdmission=nullptr;
        for(auto mode : {DirectMoveMode::DeferredExtrusion,DirectMoveMode::Configured}) {
            Printer::toolRehomeAxes=duringWait?0:1;
            PrintLine::direct.task=duringWait?DIRECT_RUNNING:DIRECT_IDLE;
            const auto previous=Printer::xyMotion.directPosition(X_AXIS).target();
            const auto before=waits;
            duringPeriodicActions=[&] {
                ++waits;
                Printer::toolRehomeAxes=1;
                PrintLine::direct.task=DIRECT_IDLE;
            };
            const bool extruding = mode == DirectMoveMode::DeferredExtrusion;
            Printer::offsetRelativeStepsCoordinatesActual(extruding ? 0 : 1,0,0,extruding ? 1 : 0,mode);
            duringPeriodicActions=nullptr;
            assert(waits==before+unsigned(duringWait) && !PrintLine::directMoveActive());
            assert(Printer::xyMotion.directPosition(X_AXIS).target()==previous);
        }
    }
    for(auto mode : {QueueMoveMode::Homing,QueueMoveMode::HomingToEndstop}) {
        assert(PrintLine::prepareQueueMoveActual(draft,mode,false,20)==QueueMoveResult::NoMotion);
        untouched();
    }
    const auto previous=Printer::xyMotion.directPosition(X_AXIS).target();
    const auto before=waits;
    duringPeriodicActions=[&] {
        assert(PrintLine::directMoveActive());
        ++waits;
        PrintLine::direct.task=DIRECT_IDLE;
    };
    Printer::offsetRelativeStepsCoordinatesActual(1,0,0,0,DirectMoveMode::Homing);
    duringPeriodicActions=nullptr;
    assert(waits==before+1 && Printer::xyMotion.directPosition(X_AXIS).target()==previous+1);
    Printer::xyMotion.stopDirect(X_AXIS);
    Printer::toolRehomeAxes=0;
    PrintLine::replayQueuePublication=false;
#endif
    // A zero-step request must still reject invalid inverse calibration.
    // These states are injected independently of the valid steps/mm used by
    // the target quantizers; a shortcut must not skip the scale guard.
    const uint32_t finiteZeroScales[] = {
        0x00000001U, 0x007fffffU, 0x00800000U, 0x3f7fffffU,
        0x3f800000U, 0x3f800001U, 0x7f7fffffU
    };
    const uint32_t invalidZeroScales[] = {
        0x00000000U, 0x80000000U, 0x80000001U, 0xbf800000U,
        0xff7fffffU, 0x7f800000U, 0xff800000U, 0x7fc00000U,
        0x7fa00001U, 0xffc00000U
    };
    for (uint8_t axis=0; axis<4; ++axis) {
        const float savedScale=Printer::axisMMPerSteps_[axis];
        for (bool admitted : {true,false}) {
            const uint32_t* patterns=admitted?finiteZeroScales:invalidZeroScales;
            const size_t count=admitted?sizeof(finiteZeroScales)/sizeof(uint32_t)
                                       :sizeof(invalidZeroScales)/sizeof(uint32_t);
            for (size_t index=0; index<count; ++index) {
                std::memcpy(&Printer::axisMMPerSteps_[axis],&patterns[index],sizeof(float));
                draft=target;
                const auto result=PrintLine::prepareQueueMoveActual(
                    draft,QueueMoveMode::Ordinary,true,20);
                // XYZ also requires a finite physical endstop. FLT_MAX
                // times each positive multi-step endstop necessarily
                // overflows, even though the local distance scale is finite.
                const bool accepted=admitted && !(axis<E_AXIS && patterns[index]==0x7f7fffffU);
                if(result!=(accepted?QueueMoveResult::NoMotion:QueueMoveResult::Rejected))
                    std::fprintf(stderr,"zero-scale axis=%u raw=%08x got=%d accepted=%d\n",unsigned(axis),unsigned(patterns[index]),int(result),int(accepted));
                assert(result==(accepted?QueueMoveResult::NoMotion:QueueMoveResult::Rejected));
                untouched();
            }
        }
        Printer::axisMMPerSteps_[axis]=savedScale;
    }
    std::puts("Zero-step inverse calibration: 25 finite admissions, three XYZ endstop overflows and 40 invalid states preserved");
    draft.setMachineMM(X_AXIS,1);
    draft.setMachineMM(Y_AXIS,-std::numeric_limits<float>::max());
    assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::Ordinary,true,20,true)==QueueMoveResult::Rejected);
    untouched();
    // Independently exercise rejection through the real typed wrapper too,
    // with the actual planner (not the admission spy). Positive huge Y
    // is clipped at the upper software endstop; negative huge Y reaches
    // the existing checked step conversion and must reject atomically.
    const float priorInternalFeed=Printer::feedrate;
    const bool priorPrinting=Printer::printJob.isPrinting();
    PrintLine::replayQueuePublication=true;
    assert(!Printer::queueRelativeMMCoordinatesActual(0,-std::numeric_limits<float>::max(),0,0,20,false,QueueMoveMode::Ordinary,0));
    PrintLine::replayQueuePublication=false;
    untouched();
    assert(Printer::feedrate==priorInternalFeed && Printer::printJob.isPrinting()==priorPrinting);
    draft=target;
    draft.setMachineMM(X_AXIS,1);
    draft.setMachineMM(E_AXIS,std::numeric_limits<float>::max());
    assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::Ordinary,true,20,true)==QueueMoveResult::Rejected);
    untouched();
    draft=target;
    draft.setMachineMM(X_AXIS,1);
    assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::Ordinary,true,std::numeric_limits<float>::denorm_min(),true)
           ==QueueMoveResult::Rejected);
    untouched();
    draft=target;
    draft.setMachineMM(E_AXIS,0.00001f);
    assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::Ordinary,true,20)==QueueMoveResult::NoMotion);
    assert(q.count()==0 && q.writeIndex()==write && target.machineMM(E_AXIS)==0.00001f);
    assert(Printer::extrusionPlanner.stepRemainder()>0 && Printer::extrusionPlanner.stepRemainder()<.5f);
    draft=target;
    draft.setMachineMM(X_AXIS,1);
    assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::Ordinary,true,20,true)==QueueMoveResult::Published);
    assert(target.machineMM(X_AXIS)==1 && Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==
           int32_t(Printer::stepsPerMm(X_AXIS)));
    assert(q.count()==5); // four valid warmups, then the preflighted motion
    uint8_t tail=q.writeIndex();MoveQueue::previousIndex(tail);
    assert(q.slot(tail).isStepProfileReady() && !q.slot(tail).isBlocked() && q.slot(tail).isXMove());
    assert(interruptsEnabled);

    // The real queue entry must forward the optional cap into the real shared
    // planner projection. Unequal calibration makes X the constraining
    // secondary axis: floor((500*80 - 1) * 960 / 800) == 47998.
    q.clear();
    const float savedXScale=Printer::stepsPerMm(X_AXIS), savedYScale=Printer::stepsPerMm(Y_AXIS);
    const uint32_t savedXAccel=Printer::maxTravelAccelerationStepsPerSquareSecond[X_AXIS];
    const uint32_t savedYAccel=Printer::maxTravelAccelerationStepsPerSquareSecond[Y_AXIS];
    Printer::setStepsPerMm(X_AXIS,80);
    Printer::setStepsPerMm(Y_AXIS,320);
    Printer::maxTravelAccelerationStepsPerSquareSecond[X_AXIS]=240000;
    Printer::maxTravelAccelerationStepsPerSquareSecond[Y_AXIS]=640000;
    for(uint8_t axis=0;axis<4;++axis) {
        target.setMachineMM(axis,0);
        if(axis<3) Printer::cartesianPlanner.setAxisSteps(axis,0);
    }
    Printer::extrusionPlanner.setLogicalPosition({0,0});
    Printer::extrusionPlanner.restoreStepRemainder(0);
    draft=target;
    draft.setMachineMM(X_AXIS,10);
    draft.setMachineMM(Y_AXIS,3);
    assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::StopAtEndstop,false,40,false,0,false,500)==QueueMoveResult::Published);
    assert(q.count()==1);
    tail=q.writeIndex();MoveQueue::previousIndex(tail);
    const auto& capped=q.slot(tail);
    assert(capped.primaryAxis==Y_AXIS && capped.delta[X_AXIS]==800 && capped.delta[Y_AXIS]==960);
    assert(capped.lookahead.accelerationPrim==47998);
    assert(MotionNumericDomain::primaryAccelerationFits(capped.lookahead.accelerationPrim));
    assert(capped.isStepProfileReady());

    const auto capWrite=q.writeIndex();
    for(uint8_t misuse=0;misuse<3;++misuse) {
        draft=target;
        draft.addMM(misuse==0?Z_AXIS:misuse==1?E_AXIS:X_AXIS,1);
        assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::StopAtEndstop,false,40,false,0,misuse==2,500)==QueueMoveResult::Rejected);
        assert(q.count()==1 && q.writeIndex()==capWrite);
        assert(target.machineMM(X_AXIS)==10 && target.machineMM(Y_AXIS)==3 &&
               target.machineMM(Z_AXIS)==0 && target.machineMM(E_AXIS)==0);
        assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==800 &&
               Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS)==960);
    }
    draft=target;
    draft.addMM(X_AXIS,10);
    draft.addMM(Y_AXIS,3);
    assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::Ordinary,false,40)==QueueMoveResult::Published);
    assert(q.count()==2);
    tail=q.writeIndex();MoveQueue::previousIndex(tail);
    assert(q.slot(tail).lookahead.accelerationPrim==288000);
    assert(Printer::maxTravelAccelerationStepsPerSquareSecond[X_AXIS]==240000 &&
           Printer::maxTravelAccelerationStepsPerSquareSecond[Y_AXIS]==640000);
    Printer::setStepsPerMm(X_AXIS,savedXScale);
    Printer::setStepsPerMm(Y_AXIS,savedYScale);
    Printer::maxTravelAccelerationStepsPerSquareSecond[X_AXIS]=savedXAccel;
    Printer::maxTravelAccelerationStepsPerSquareSecond[Y_AXIS]=savedYAccel;
    std::puts("Actual queue cap: unequal XY calibration, three unpublished refusals and following default-zero move passed");
}

// The physical jog is covered in panel-jog.cpp. Start here at its two
// foreground ledger writes and inspect the real G-code publication that follows.
void queuedMoveAfterPanelJog() {
    auto& target = Printer::moveTarget;
    auto& planner = Printer::cartesianPlanner;
    auto& correction = Printer::wobbleCorrection;
    auto& queue = PrintLine::queue;
    PrintLine::replayQueuePublication = true;
    const auto publish = [&](GCode command) -> const PrintLine& {
        queue.clear();
        assert(Printer::queueGCodeCoordinates(&command));
        uint8_t last = queue.writeIndex();
        MoveQueue::previousIndex(last);
        return queue.slot(last);
    };
    const auto transfer = [&](uint8_t axis, int32_t steps) {
        target.addJogMM(axis, steps * Printer::mmPerStep(axis));
        planner.transferJog(axis, steps);
    };

    for (const uint8_t axis : {X_AXIS, Z_AXIS}) {
        for (const int displacement : {-9, 7}) {
            const float scale = Printer::stepsPerMm(axis);
            const int start = displacement < 0 ? 54 : 53;
            const float halfStep = (start + 0.5f) / scale;
            GCode first;
            if (axis == X_AXIS) first.X = halfStep;
            else first.Z = halfStep;
            publish(first);
            const int physical = start + 1 + displacement;
            assert(planner.lastQueuedSteps(axis) == start + 1);
            transfer(axis, displacement);
            assert(planner.lastQueuedSteps(axis) == physical);
            // The retained binary32 position rounds one step below the
            // actual endpoint for BOTH signs at these ordinary calibrations.
            assert(std::lround(target.machineMM(axis) * scale) == physical - 1);
            const float fraction = target.remainderMM(axis);

            GCode e;
            e.E = target.machineMM(E_AXIS) + 1;
            assert(publish(e).isEOnlyMove());
            assert(planner.lastQueuedSteps(axis) == physical);
            assert(target.remainderMM(axis) == fraction);
            GCode y;
            y.Y = target.machineMM(Y_AXIS) + 1;
            const auto& line = publish(y);
            assert(line.isYMove() && !line.isXMove() && !line.isZMove());
            assert(planner.lastQueuedSteps(axis) == physical);
        }
    }

    // G92 changes only the work origin. A tiny relative command carries
    // through the existing half step, then the next crosses one full step.
    GCode origin;
    origin.X = 7;
    setLogicalPosition(&origin);
    const float workOffset = target.workOffsetMM(X_AXIS);
    const double exactBefore = double(target.machineMM(X_AXIS)) + target.remainderMM(X_AXIS);
    const int32_t xBefore = planner.lastQueuedSteps(X_AXIS);
    Printer::gcodeModes.setRelativeXYZ(true);
    GCode zero;
    zero.explicitX = true;
    queue.clear();
    assert(!Printer::queueGCodeCoordinates(&zero) && !queue.count());
    assert(planner.lastQueuedSteps(X_AXIS) == xBefore);
    GCode tiny;
    tiny.X = 1.0f / (1UL << 30);
    assert(!Printer::queueGCodeCoordinates(&tiny) && !queue.count());
    assert(planner.lastQueuedSteps(X_AXIS) == xBefore);
    GCode step;
    step.X = 1.0f / 256;
    const auto& relative = publish(step);
    assert(relative.delta[X_AXIS] == 1 && !relative.isXNegativeMove());
    assert(planner.lastQueuedSteps(X_AXIS) == xBefore + 1);
    assert(std::fabs(double(target.machineMM(X_AXIS)) + target.remainderMM(X_AXIS) -
                     (exactBefore + tiny.X + step.X)) < 1e-12);
    Printer::gcodeModes.setRelativeXYZ(false);
    GCode absolute;
    absolute.X = workOffset + 1;
    publish(absolute);
    assert(planner.lastQueuedSteps(X_AXIS) == 160 && target.workOffsetMM(X_AXIS) == workOffset);

    // G1 Y recalculates XY wobble. An unchanged correction must keep the
    // transported X endpoint; changing the correction must still move X.
    target.setWorkOffsetMM(X_AXIS, 0);
    Printer::zMotion.setMotorReference(0);
    correction.setProfile({0, 125, 0, 0});
    GCode withWobble;
    withWobble.X = 53.5f / 160;
    publish(withWobble);
    transfer(X_AXIS, 7);
    assert(planner.lastQueuedSteps(X_AXIS) == 81 && correction.offsetMM(X_AXIS) == 0.125f);
    GCode y;
    y.Y = target.machineMM(Y_AXIS) + 1;
    assert(!publish(y).isXMove() && planner.lastQueuedSteps(X_AXIS) == 81);
    correction.setXAmplitude(250);
    y.Y += 1;
    const auto& corrected = publish(y);
    assert(corrected.isYMove() && corrected.delta[X_AXIS] == 20 && !corrected.isXNegativeMove());
    assert(planner.lastQueuedSteps(X_AXIS) == 101 && correction.offsetMM(X_AXIS) == 0.25f);
    // An explicitly commanded absolute X now selects the usual absolute
    // projection, even though its retained nominal mm value is identical.
    GCode same;
    same.X = target.machineMM(X_AXIS);
    const auto& absoluteAgain = publish(same);
    assert(absoluteAgain.delta[X_AXIS] == 1 && absoluteAgain.isXNegativeMove());
    assert(planner.lastQueuedSteps(X_AXIS) == 100);

    // A changed tool offset can move the same retained nominal position
    // beyond the physical limit. Exercise both a wobble-only clamp and a
    // nominal clamp; the physical upper endpoint is the same in both cases.
    correction.setXAmplitude(125);
    GCode nearMax;
    nearMax.X = 169.5f;
    for (const int offsetSteps : {80, 96}) {
        Printer::directCurrentSteps[X_AXIS] = 0;
        publish(nearMax);
        transfer(X_AXIS, 7);
        const int32_t before = planner.lastQueuedSteps(X_AXIS);
        Printer::directCurrentSteps[X_AXIS] = offsetSteps;
        GCode prime;
        prime.E = target.machineMM(E_AXIS) + 1;
        const auto& clipped = publish(prime);
        const int32_t limited = 27216 - offsetSteps; // 170.1 mm including direct
        assert(clipped.isEMove() && clipped.isXNegativeMove());
        assert(clipped.delta[X_AXIS] == before - limited);
        assert(planner.lastQueuedSteps(X_AXIS) == limited);
        assert(!target.hasJogReference(X_AXIS));
        if (offsetSteps == 80)
            assert(target.machineMM(X_AXIS) == 169.5f + 7 * Printer::mmPerStep(X_AXIS));
        else
            assert(target.machineMM(X_AXIS) == 169.5f);
        prime.E += 1;
        assert(publish(prime).isEOnlyMove());
    }
    Printer::directCurrentSteps[X_AXIS] = 0;

    // This admitted Y coordinate cannot represent its next single step in a
    // binary32 absolute mm field. The independent physical ledger still can.
    Printer::setStepsPerMm(Y_AXIS, 1);
    Printer::axisMMPerSteps_[Y_AXIS] = 1;
    Printer::maxSoftEndstopSteps_[Y_AXIS] = 20000000;
    target.setMachineMM(Y_AXIS, 16777216.0f);
    planner.setAxisSteps(Y_AXIS, 16777216);
    transfer(Y_AXIS, 1);
    assert(target.machineMM(Y_AXIS) == 16777216.0f && target.remainderMM(Y_AXIS) == 1);
    GCode e;
    e.E = target.machineMM(E_AXIS) + 1;
    assert(publish(e).isEOnlyMove() && planner.lastQueuedSteps(Y_AXIS) == 16777217);
}

void wobbleTarget() {
    auto& target = Printer::moveTarget;
    Printer::zMotion.setMotorReference(0);
    Printer::wobbleCorrection.setProfile({0, 100, 0, 0});
    target.setMachineMM(X_AXIS, 10.0f);
    for (unsigned i = 0; i < 50; ++i) {
        target.setMachineMM(Y_AXIS, float(i));
        Printer::updateWobbleFixOffsets();
        assert(Printer::prepareDestinationSteps(X_AXIS) == 1616);
        assert(target.machineMM(X_AXIS) == 10.0f);
    }

    Printer::wobbleCorrection.setProfile({0, 100, 100, 300});
    Printer::xyMotion.setMotorSteps(X_AXIS, Printer::xyMaxSteps(X_AXIS) / 2);
    Printer::zMotion.setMotorReference(1600); // A quarter turn of the 5 mm lead screw.
    Printer::updateWobbleFixOffsets();
    assert(std::abs(Printer::wobbleCorrection.offsetMM(Y_AXIS) - 0.2f) < 0.00001f);

    Printer::zMotion.setMotorReference(0);
    Printer::wobbleCorrection.setProfile({0, 200, 100, 300});
    Printer::updateWobbleFixOffsets();
    target.setMachineMM(X_AXIS, 169.98f);
    assert(Printer::prepareDestinationSteps(X_AXIS) == 27216);
    assert(target.machineMM(X_AXIS) == 169.98f);
    assert(std::abs(Printer::wobbleCorrection.offsetMM(X_AXIS) - 0.12f) < 0.00002f);
    assert(Printer::prepareDestinationSteps(X_AXIS) == 27216);

    target.setMachineMM(X_AXIS, 175.0f, 0.00001f);
    assert(Printer::prepareDestinationSteps(X_AXIS) == 27216);
    assert(target.machineMM(X_AXIS) == 170.1f && target.remainderMM(X_AXIS) == 0.0f);

    // Staged destination matches the existing clamp and leaves the live
    // target and correction untouched until the caller chooses to commit.
    MoveTarget draft = target;
    WobbleCorrection correction = Printer::wobbleCorrection;
    draft.setMachineMM(X_AXIS, 175.0f, 0.00001f);
    int32_t checked = 0;
    assert(Printer::prepareDestinationSteps(X_AXIS, draft, correction, checked));
    assert(checked == 27216 && draft.machineMM(X_AXIS) == 170.1f &&
           draft.remainderMM(X_AXIS) == 0.0f);
    assert(target.machineMM(X_AXIS)==170.1f);
    draft.setMachineMM(X_AXIS, -std::numeric_limits<float>::max());
    checked=42;
    assert(!Printer::prepareDestinationSteps(X_AXIS, draft, correction, checked) && checked==42);
    assert(target.machineMM(X_AXIS)==170.1f);
    Printer::wobbleCorrection.setProfile({});
    Printer::updateWobbleFixOffsets();
    assert(!Printer::wobbleCorrection.offsetMM(X_AXIS) && !Printer::wobbleCorrection.offsetMM(Y_AXIS));

    // A settled pause may change the next planning profile. Replay the real
    // pause owner and queue preparation, using the existing completed-direct-
    // displacement seam; no queued trajectory is executed by this fixture.
    auto& queue = PrintLine::queue;
    auto& planner = Printer::cartesianPlanner;
    auto& liveCorrection = Printer::wobbleCorrection;
    queue.clear();
    target = MoveTarget{};
    for (auto& direct : Printer::directCurrentSteps) direct = 0;
    {
        InterruptProtectedBlock lock;
        Printer::setXAxisSteps(1600, 10.0f);
        Printer::setYAxisSteps(3200, 20.0f);
        Printer::setZAxisSteps(0, 0.0f);
        Printer::setEPositionMM(0);
    }
    Printer::xyMotion.setMotorSteps(X_AXIS, 1600);
    Printer::xyMotion.setMotorSteps(Y_AXIS, 3200);
    Printer::zMotion.setMotorReference(0);
    liveCorrection.setProfile({0, 100, 0, 0});
    PrintLine::replayQueuePublication = true;
    pollDuringMoves = false;
    const uint8_t first = queue.writeIndex();
    for (uint8_t i = 0; i < MoveQueue::capacity; ++i) {
        MoveTarget next = target;
        next.addMM(Y_AXIS, 1);
        assert(PrintLine::prepareQueueMoveActual(next, QueueMoveMode::Ordinary,
                   false, 10, true, 0, true) == QueueMoveResult::Published);
    }
    assert(queue.count() == MoveQueue::capacity);
    assert(planner.lastQueuedSteps(X_AXIS) == 1616);
    PrintLine retained[MoveQueue::capacity];
    uint8_t index = first;
    for (auto& move : retained) {
        move = queue.slot(index);
        MoveQueue::nextIndex(index);
    }
    const auto unchanged = [&](uint8_t retired) {
        uint8_t slot = first;
        for (uint8_t i = 0; i < MoveQueue::capacity; ++i, MoveQueue::nextIndex(slot)) {
            if (i < retired) continue;
            const auto& move = queue.slot(slot);
            assert(move.dir == retained[i].dir && move.stepsRemaining == retained[i].stepsRemaining);
            for (uint8_t axis = 0; axis < 4; ++axis)
                assert(move.delta[axis] == retained[i].delta[axis]);
        }
    };

    // A quarter spindle turn makes park-Z differ from print-Z. The profile
    // setter must neither move the return endpoint nor recalculate its offset.
    float parking[4] = {0, 10, 1.25f, 1};
    assert(Printer::pause.configureParking(parking, 15));
    PrintLine::linesCount = queue.count();
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    assert(Printer::pause.isSettled() && Printer::zMotion.motorSteps() == 1600);
    liveCorrection.setXAmplitude(300);
    assert(liveCorrection.profile().xMicrometers == 300 && liveCorrection.offsetMM(X_AXIS) == 0.1f);
    unchanged(0);
    assert(Printer::pause.resume() && Printer::pause.allowsQueueAdvance());
    for (const auto direct : Printer::directCurrentSteps) assert(direct == 0);
    assert(Printer::zMotion.motorSteps() == 0 && queue.count() == MoveQueue::capacity);
    assert(planner.lastQueuedSteps(X_AXIS) == 1616 && liveCorrection.offsetMM(X_AXIS) == 0.1f);
    unchanged(0);

    // Release existing slots through the queue's real owner interface. Old
    // geometry stays fixed even when lookahead considers a new successor.
    const auto retire = [&] {
        InterruptProtectedBlock lock;
        queue.activateFront();
        queue.retireFront();
        PrintLine::linesCount = queue.count();
    };
    const auto tail = [&]() -> const PrintLine& {
        uint8_t slot = queue.writeIndex();
        MoveQueue::previousIndex(slot);
        return queue.slot(slot);
    };
    retire();
    GCode eOnly;
    eOnly.E = 1;
    assert(Printer::queueGCodeCoordinates(&eOnly) && tail().isEOnlyMove());
    assert(planner.lastQueuedSteps(X_AXIS) == 1616 && liveCorrection.offsetMM(X_AXIS) == 0.1f);
    unchanged(1);

    retire();
    GCode zOnly;
    zOnly.Z = 0.25f;
    assert(Printer::queueGCodeCoordinates(&zOnly));
    const auto& nextXYZ = tail();
    assert(nextXYZ.isStepProfileReady() && nextXYZ.isXMove() && nextXYZ.isZMove() && !nextXYZ.isYMove());
    assert(nextXYZ.delta[X_AXIS] == 32 && !nextXYZ.isXNegativeMove());
    assert(nextXYZ.delta[Z_AXIS] == 320 && !nextXYZ.isZNegativeMove());
    assert(planner.lastQueuedSteps(X_AXIS) == 1648 && liveCorrection.offsetMM(X_AXIS) == 0.3f);
    assert(target.machineMM(X_AXIS) == 10.0f && queue.count() == MoveQueue::capacity);
    unchanged(2);
    std::puts("Wobble pause: retained queue and return unchanged; E-only retains offset; next XYZ applies checked 32-step correction");
}

void cartesianPlanning() {
    int32_t steps = 0;
    for (int i = 0; i < 100000; ++i) {
        Printer::moveTarget.addMM(X_AXIS, 0.0005f);
        steps += planCartesianAxis(X_AXIS);
    }
    assert(steps == 8000);

    Printer::setStepsPerMm(X_AXIS, 320.0f);
    rescalePlannedAxis(X_AXIS);
    assert(planCartesianAxis(X_AXIS) == 0);
    Printer::moveTarget.setMachineMM(X_AXIS, 0.0f);
    assert(planCartesianAxis(X_AXIS) == -16000);
}

void ecmpStepping() {
    PrintLine move;
    move.moveXY = move.moveE = move.positiveE = true;
    move.delta[E_AXIS] = 1;
    Printer::extrusionCompensation.publishRatio(ExtrusionCompensation::prepareRatio(0.25f));

    for (unsigned i = 0; i < 3; ++i)
        executeSettledNominalSlot(&move, true);
    assert(Extruder::stepPulses == 3 && Printer::extrusionCompensation.remainderUnits() == ExtrusionCompensation::prepareRatio(0.75f));
    executeSettledNominalSlot(&move, false);
    assert(Extruder::stepPulses == 4 && Printer::extrusionCompensation.remainderUnits() == ExtrusionCompensation::prepareRatio(0.75f));
    executeSettledNominalSlot(&move, true);
    assert(Extruder::stepPulses == 6 && Extruder::trailingEdges == 6);
    assert(Printer::extrusionCompensation.remainderUnits() == ExtrusionCompensation::prepareRatio(0.0f));

    move.moveXY = false;
    auto replayReversal = [&](bool advance, float ratio, float remainder, unsigned count) {
        Printer::extrusionOutput.setAdvanceEnabled(advance);
        Printer::extrusionOutput.clearSteps();
        Printer::extrusionCompensation.publishRatio(ExtrusionCompensation::prepareRatio(ratio));
        Printer::extrusionCompensation.restoreRemainderUnits(ExtrusionCompensation::prepareRatio(remainder));
        const unsigned before = Extruder::stepPulses;

        move.positiveE = false;
        for (unsigned i = 0; i < count; ++i) {
            if (advance) executeExtrusionStep(&move, true);
            else executeSettledNominalSlot(&move, true);
        }
        const unsigned afterRetract = Extruder::stepPulses;
        const int retracted = advance ? -Printer::extrusionOutput.pendingSteps() : int(afterRetract - before);

        assert(Printer::extrusionCompensation.remainderUnits() == ExtrusionCompensation::prepareRatio(remainder));
        Printer::extrusionCompensation.publishRatio(ExtrusionCompensation::prepareRatio(0.05f));
        move.positiveE = true;
        for (unsigned i = 0; i < count; ++i) {
            if (advance) executeExtrusionStep(&move, true);
            else executeSettledNominalSlot(&move, true);
        }
        const int returned = advance ? Printer::extrusionOutput.pendingSteps() + retracted
                                      : int(Extruder::stepPulses - afterRetract);
        assert(retracted == int(count) && returned == retracted);
        assert(Printer::extrusionCompensation.remainderUnits() == ExtrusionCompensation::prepareRatio(remainder));
        assert(Printer::extrusionOutput.pendingSteps() == 0);
        if (advance)
            assert(Extruder::stepPulses == before);
    };

    for (bool advance : {false, true}) {
        replayReversal(advance, 0.25f, 0.75f, 1);
        replayReversal(advance, 0.25f, 0.125f, 1);
        replayReversal(advance, 0.048f, 0.0f, 100);
        replayReversal(advance, 0.0f, 0.0f, 280);
    }
}

void advanceHeaterExpiry() {
    auto& advance=Printer::extrusionOutput;
    InterruptProtectedBlock lock;
    advance.setStepInterval(12);
    advance.setAdvanceEnabled(true);
    advance.addSteps(2);
    for(uint8_t c=0;c<=NUM_EXTRUDER;++c) {
        requestedDuty[c]=255;
        leaseReplayPins[c]=true;
    }
    heaterGrantProgress=0xff;
    TIFR3=_BV(OCIE3A);
    TIMSK3=0; // stale flag on an inactive channel must not latch
    assert(fireAdvanceCompare());
    assert(!heaterLeaseFailed && heaterGrantProgress==0xff);
    for(uint8_t c=0;c<=NUM_EXTRUDER;++c)
        assert(requestedDuty[c]==255 && leaseReplayPins[c]);
    TIMSK3=_BV(OCIE3A);
    assert(fireAdvanceCompare());
    assert(heaterLeaseFailed && TIMSK3==0 && heaterGrantProgress==0);
    assert(TIFR3==_BV(OCIE3A) && !interruptsEnabled);
    for(uint8_t c=0;c<=NUM_EXTRUDER;++c)
        assert(!requestedDuty[c] && !leaseReplayPins[c]);
}

void advanceTimer() {
    auto& advance = Printer::extrusionOutput;
    const unsigned basePulses = Extruder::stepPulses;
    const unsigned baseTrailingEdges = Extruder::trailingEdges;
    InterruptProtectedBlock lock;
    advance.setStepInterval(12);
    advance.setAdvanceEnabled(true);
    assert(!advanceTimerArmed());
    advance.addSteps(1);
    assert(!fireAdvanceCompare() && advance.pendingSteps() == 1);
    TCNT0 = 250;
    TIFR0.pending = 0x07;
    advance.addSteps(1);
    assert(advanceTimerArmed() && EXTRUDER_OCR == 7 && TIFR0.pending == 0x05);
    assert(fireAdvanceCompare() && EXTRUDER_OCR == 48 && Extruder::current->stepperDirection == 1);
    assert(fireAdvanceCompare() && EXTRUDER_OCR == 61 && advance.pendingSteps() == 1);
    assert(fireAdvanceCompare() && EXTRUDER_OCR == 74 && advance.pendingSteps() == 0 && advanceTimerArmed());
    assert(fireAdvanceCompare() && !advanceTimerArmed());
    assert(Extruder::stepPulses == basePulses + 2);

    advance.setLeadSteps(3);
    advance.setLeadSteps(5);
    settleECompare();
    assert(advance.pendingSteps() == 0 && Extruder::stepPulses == basePulses+7);
    advance.postponeRelaxation();
    for (int tick = 0; tick < 70; ++tick) {
        assert(!advance.relaxDelayElapsed());
        advance.onIdleTick();
        assert(!advanceTimerArmed());
    }
    assert(advance.relaxDelayElapsed());
    TCNT0 = 228;
    advance.onIdleTick();
    assert(advance.pendingSteps() == -5 && advanceTimerArmed() && EXTRUDER_OCR == 230);
    assert(fireAdvanceCompare() && EXTRUDER_OCR == 15 && Extruder::current->stepperDirection == -1);
    settleECompare();
    assert(advance.pendingSteps() == 0 && Extruder::stepPulses == basePulses+12);

    advance.addSteps(1);
    assert(!advanceTimerArmed() && !advance.drain() && advanceTimerArmed());
    advance.cancelDrain();
    assert(fireAdvanceCompare() && !advanceTimerArmed() && advance.pendingSteps() == 1);
    assert(!advance.drain());
    assert(fireAdvanceCompare() && Extruder::current->stepperDirection == 1);
    assert(fireAdvanceCompare() && advance.drain() && advanceTimerArmed());
    assert(fireAdvanceCompare() && !advanceTimerArmed());

    TCNT0 = 229;
    advance.addSteps(2);
    assert(EXTRUDER_OCR == 231);
    assert(fireAdvanceCompare(17) && EXTRUDER_OCR == 5); // fresh sample, no repayment
    assert(fireAdvanceCompare() && EXTRUDER_OCR == 18 && advanceTimerArmed());
    assert(fireAdvanceCompare() && !advanceTimerArmed());
    assert(Extruder::stepPulses == basePulses + 15 && Extruder::trailingEdges == baseTrailingEdges + 15);

    advance.addSteps(2);
    assert(advanceTimerArmed());
    const auto reason = ExtrusionOutput::Inhibit::Pressure;
    assert(advance.inhibit(reason) == 2 && !advanceTimerArmed());
    advance.allow(reason);
    assert(!fireAdvanceCompare() && !advance.pendingSteps());
    advance.addSteps(1);
    assert(advanceTimerArmed());
    // Changing lead policy no longer changes physical writer.
    advance.setAdvanceEnabled(false);
    settleECompare();
    assert(Extruder::stepPulses == basePulses + 16);
    advance.clearSteps();

    advance.setStepInterval(1);
    advance.resetDirection();
    advance.setAdvanceEnabled(true);
    TCNT0 = 255;
    advance.addSteps(2);
    assert(EXTRUDER_OCR == 1);
    assert(fireAdvanceCompare() && EXTRUDER_OCR == 42);
    assert(fireAdvanceCompare() && EXTRUDER_OCR == 44 && TIFR0.pending == otherTimer0Interrupts);
    assert(fireAdvanceCompare() && advance.pendingSteps() == 0 && advanceTimerArmed());
    assert(fireAdvanceCompare() && !advanceTimerArmed());
    assert(Extruder::stepPulses == basePulses + 18 && Extruder::stepPulses == Extruder::trailingEdges);
}

#if NUM_EXTRUDER > 1
void advanceToolChange() {
    auto& advance = Printer::extrusionOutput;
    advance.setAdvanceEnabled(true);
    advance.setStepInterval(12);
    extruder[0].advanceL = 20;
    extruder[1].id = 1;
    extruder[1].offsetMM.restoreAxis(X_AXIS,2.0f);
    motorWake.reset();
    motorWake.afterAsserted(8,0);
    motorWake.service(27);

    const auto tick = [] { fireAdvanceCompare(); };
    advance.addSteps(2);
    checkInitialAdvanceCompare(12);
    tick();
    tick();
    tick();
    advance.setLeadSteps(1);
    tick();
    assert(extruder[0].deliveredSteps == 3 && advance.pendingSteps() == 0);

    PrintLine::linesCount = 2;
    unsigned waits = 0;
    duringPeriodicActions = [&] {
        assert(Extruder::current == &extruder[0]);
        if (PrintLine::hasLines())
            assert(advance.pendingSteps() == 0);
        // A nested panel selection cannot take over the motor during the drain.
        assert(!Extruder::selectExtruderById(1));
        ++waits;
        tick();
    };
    duringMove = [](long x, long y, long z, long e) {
        assert(Extruder::current == &extruder[1]);
        assert(x == -320 && !y && !z && !e);
    };
    assert(Extruder::selectExtruderById(1) && waits >= 4);
    duringMove = nullptr;
    duringPeriodicActions = nullptr;
    assert(motorWake.readyFor(8) && !motorWake.readyFor(16) && extruder[0].deliveredSteps == 2);
    assert(Extruder::current == &extruder[1] && extruder[1].deliveredSteps == 0);

    assert(advance.blocked() && !advance.advanceEnabled());
    motorWake.afterAsserted(16,27);
    motorWake.service(54);
    assert(motorWake.readyFor(16));
    advance.allow(ExtrusionOutput::Inhibit::MotorsDisabled);
    advance.addSteps(-2);
    tick();
    tick();
    tick();
    assert(extruder[1].deliveredSteps == -2);
    advance.addSteps(1);
    tick();
    assert(advance.pendingSteps() == 1);
    duringPeriodicActions = tick;
    assert(Extruder::selectExtruderById(0));
    duringPeriodicActions = nullptr;
    assert(advance.pendingSteps() == 0 && advance.advanceEnabled());
    assert(extruder[0].deliveredSteps == 2 && extruder[1].deliveredSteps == -1);

    Printer::pause.request(PrintPause::Destination::InPlace);
    assert(!Extruder::selectExtruderById(1));
    assert(Extruder::current == &extruder[0]);

    pollDuringMoves = false;
    duringPeriodicActions = [&] {
        assert(Extruder::current == &extruder[0]);
        Printer::pause.cancel();
    };
    assert(Extruder::selectExtruderById(1, true));
    duringPeriodicActions = nullptr;
    assert(Extruder::current == &extruder[1]);

    // T0 -> T1: Y settles, X stops completely or part-way at a limit.
    // The active tool's X reference must be invalidated in either case.
    for (bool partial : {false, true}) {
        assert(Extruder::selectExtruderById(0));
        extruder[1].offsetMM.restoreAxis(Y_AXIS,0.1f);
        const auto origin = Printer::directCurrentSteps[X_AXIS];
        const auto errors = toolReferenceErrors;
        clipReturn[X_AXIS] = !partial;
        duringMove = [](long x, long y, long, long) {
            assert(y == -16 && x == (clipReturn[X_AXIS] ? 0 : -320));
            Printer::directCurrentSteps[X_AXIS] -= x / 2;
        };
        assert(!Extruder::selectExtruderById(1));
        assert(Extruder::current == extruder + 1 && Printer::toolHomingRequired());
        assert(!Printer::isAxisHomed(X_AXIS) && Printer::isAxisHomed(Y_AXIS));
        assert(Printer::directCurrentSteps[X_AXIS] == origin - (partial ? 160 : 0));
        assert(toolReferenceErrors == errors + 1);
        duringMove = nullptr;
        clipReturn[X_AXIS] = false;
        Printer::xyHomed[X_AXIS] = true;
        Printer::toolRehomeAxes = 0;
    }
}
#endif

void advanceModeChange() {
    auto& advance = Printer::extrusionOutput;
    advance.setStepInterval(15);

    GCode testStep;
    testStep.S = 20;
    injectAdvanceTestSteps(&testStep);
    assert(advance.pendingSteps() == 0);

    PrintLine::linesCount = 2;
    GCode setting;
    setting.Y = 20;
    unsigned calls = 0;
    duringPeriodicActions = [&] {
        ++calls;
        assert(!advance.advanceEnabled() && Extruder::current->advanceL == 0);
    };
    runAdvanceCommand(233, &setting);
    duringPeriodicActions = nullptr;
    assert(calls == 2 && advance.advanceEnabled() && Extruder::current->advanceL == 20);
    assert(advance.pendingSteps() == 0);

    testStep.S = 2;
    injectAdvanceTestSteps(&testStep);
    advance.setLeadSteps(1);
    checkInitialAdvanceCompare(15);
    assert(Extruder::current->deliveredSteps == 0 && advance.pendingSteps() == 3);
    const auto tick = [] { fireAdvanceCompare(); };
    for (int i = 0; i < 4; ++i)
        tick();
    assert(Extruder::current->deliveredSteps == 3 && advance.pendingSteps() == 0);

    setting.explicitY = true;
    setting.Y = 0;
    duringPeriodicActions = [&] {
        assert(advance.advanceEnabled() && Extruder::current->advanceL == 20);
        tick();
    };
    runAdvanceCommand(233, &setting);
    duringPeriodicActions = nullptr;
    assert(!advance.advanceEnabled() && Extruder::current->advanceL == 0);
    assert(Extruder::current->deliveredSteps == 2 && advance.pendingSteps() == 0);

    injectAdvanceTestSteps(&testStep);
    setting.Y = 30;
    runAdvanceCommand(233, &setting);
    assert(advance.advanceEnabled() && advance.pendingSteps() == 0);
    for (float valid : {10.0f, 20.0f, 250.0f}) {
        setting.Y = valid;
        runAdvanceCommand(233, &setting);
        assert(Extruder::current->advanceL == valid);
        assert(advance.advanceEnabled() && advance.pendingSteps() == 0);
    }

    // Reject invalid commands before waiting for or mutating motion.
    PrintLine::linesCount = 1;
    duringPeriodicActions = [] { assert(false); };
    for (float invalid : {-1.0f, 250.5f, 40000.0f, float(NAN), float(INFINITY), -float(INFINITY)}) {
        setting.Y = invalid;
        runAdvanceCommand(233, &setting);
        assert(Extruder::current->advanceL == 250.0f);
        assert(advance.advanceEnabled() && advance.pendingSteps() == 0);
        assert(PrintLine::linesCount == 1);
    }
    duringPeriodicActions = nullptr;
    PrintLine::linesCount = 0;
}

void motionWait() {
    using namespace Commands;
    PrintLine::direct.task = DIRECT_RUNNING;
    PrintLine::linesCount = 2;
    unsigned polls = 0;
    duringPeriodicActions = [&] {
        ++polls;
        assert(PrintLine::directMoveActive());
    };
    assert(waitForMotion(MotionWait::QueueAndZ, PauseWait::Resume));
    assert(polls == 2 && PrintLine::directMoveActive());

    Printer::pause.request(PrintPause::Destination::InPlace);
    PrintLine::linesCount = 1;
    assert(!waitForMotion(MotionWait::QueueAndZ, PauseWait::Cancel));
    assert(!waitForMotion(MotionWait::AllOutputs, PauseWait::Cancel));
    assert(polls == 2 && PrintLine::linesCount == 1 && PrintLine::directMoveActive());

    duringPeriodicActions = [&] {
        ++polls;
        Printer::pause.cancel();
        PrintLine::direct.task = DIRECT_IDLE;
    };
    assert(waitForMotion(MotionWait::AllOutputs, PauseWait::Resume));
    assert(polls == 4 && !PrintLine::hasLines());

    PrintLine::linesCount = 1;
    duringPeriodicActions = [] { Printer::stopPrint(); };
    assert(!waitForMotion(MotionWait::QueueAndZ, PauseWait::Resume));
    assert(Printer::printJob.commandsBlocked());
    duringPeriodicActions = nullptr;
}

// Stop admission closes immediately, but the live queue and its
// nominal extrusion debt survive until the completed boundary is zero.
void controlledPrintStop() {
    auto& output=Printer::extrusionOutput;
    output.setAdvanceEnabled(true);
    output.setStepInterval(15);
    output.setLeadSteps(3);
    output.addSteps(2);
    Printer::printJob.admitPrintMotion();
    PrintLine::linesCount=3;
    StepExecutor::queueMoving=true;
    Printer::xyMotion.setNominalSteps(X_AXIS,100);
    Printer::cartesianPlanner.setAxisSteps(X_AXIS,999);
    Extruder::bedTemperature = 60;
    Extruder::setTemperatureForAllExtruders(200);
    for (uint8_t h = 0; h <= NUM_EXTRUDER; ++h) {
        requestedDuty[h] = 180;
        leaseReplayPins[h] = true;
    }
    Printer::stopPrint();
    assert(Printer::printJob.stopBraking() && Printer::printJob.commandsBlocked());
    assert(Extruder::bedTemperature == 0);
    for (uint8_t h = 0; h < NUM_EXTRUDER; ++h)
        assert(extruder[h].tempControl.targetTemperatureC == 0);
    for (uint8_t h = 0; h <= NUM_EXTRUDER; ++h)
        assert(!requestedDuty[h] && !leaseReplayPins[h]);
    assert(PrintLine::linesCount==3 && !output.blocked() && output.pendingSteps()==5);
    assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==999);
    Printer::printJob.service(clockMs+100);
    assert(Printer::printJob.stopBraking() && PrintLine::linesCount==3);
    // Timer1 completed the admitted braking prefix.
    Printer::xyMotion.setNominalSteps(X_AXIS,117);
    StepExecutor::queueMoving=false;
    clockMs+=200;
    Printer::printJob.service(clockMs);
    assert(Printer::printJob.stopBraking() && !output.blocked() && output.pendingSteps()==2);
    for (unsigned i=0; output.pendingSteps() && i<8; ++i)
        assert(fireAdvanceCompare());
    assert(!output.pendingSteps() && Extruder::current->deliveredSteps==2);
    Printer::printJob.service(clockMs);
    assert(!Printer::printJob.stopBraking() && Printer::printJob.commandsBlocked());
    assert(!PrintLine::hasLines() && output.blocked() && !output.pendingSteps());
    assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==117);
    assert(Printer::moveTarget.machineMM(X_AXIS)==117*Printer::mmPerStep(X_AXIS));
}
// Actual Advance compare and PrintStop code; only the Timer1 owner
// completion boundary is injected, as in controlledPrintStop.
void directStopTail(bool forward, bool terminal) {
    auto& output=Printer::extrusionOutput;
    output.setAdvanceEnabled(true);
    output.setStepInterval(15);
    clockMs=UINT32_MAX-1;
    TCNT0=250;
    PrintLine::direct.task=DIRECT_RUNNING;
    output.setLeadSteps(1);
    output.addSteps(forward ? 2 : -3);
    while (advanceTimerArmed())
        assert(fireAdvanceCompare());
    assert(!output.pendingSteps());
    assert(Extruder::current->deliveredSteps==(forward ? 3 : -2));
    Printer::stopPrint();
    assert(Printer::printJob.stopBraking() && PrintLine::directMoveActive());
    assert(!output.blocked() && PrintLine::hasLines());
    // Simulate one more admitted E step during the deceleration tail.
    output.addSteps(forward ? 1 : -1);
    clockMs+=3; // millis wrap; Stop cannot retire the still-active owner.
    Printer::printJob.service(clockMs);
    assert(Printer::printJob.stopBraking() && output.pendingSteps()==(forward ? 1 : -1));
    assert(fireAdvanceCompare());
    assert(!output.pendingSteps());
    PrintLine::direct.task=DIRECT_IDLE;
    Printer::printJob.service(clockMs);
    assert(Printer::printJob.stopBraking() && !output.blocked() && output.pendingSteps()==-1);
    const int delivered=Extruder::current->deliveredSteps;
    if (terminal) {
        InterruptProtectedBlock lock;
        assert(Printer::printJob.beginThermalEmergency());
        output.inhibit(ExtrusionOutput::Inhibit::Emergency);
        PrintLine::discardQueuedMoves();
    }
    if (!terminal) {
        if (forward) {
            assert(fireAdvanceCompare()); // direction-only service
            assert(Extruder::current->deliveredSteps==delivered && output.pendingSteps()==-1);
        }
        assert(fireAdvanceCompare());
    }
    Printer::printJob.service(clockMs);
    assert(!Printer::printJob.stopBraking() && Printer::printJob.commandsBlocked());
    assert(!output.pendingSteps() && output.blocked() && !advanceTimerArmed());
    assert(Extruder::current->deliveredSteps==(terminal ? delivered : (forward ? 3 : -4)));
    const unsigned pulses=Extruder::stepPulses;
    Printer::printJob.service(clockMs+2001);
    Printer::printJob.servicePendingOutput(clockMs+3002);
    assert(!fireAdvanceCompare() && Extruder::stepPulses==pulses);
    if (terminal)
        assert(Printer::printJob.emergencyLocked() && output.blocked() && !objectOutputs);
}

// The old foreground wait relinquishes its drain to PrintStop, not
// to an unarmed one-step reversal. Both paths use actual source.
void stopDrainWaitHandoff(bool pauseWait) {
    auto& output=Printer::extrusionOutput;
    output.setAdvanceEnabled(true);
    output.setStepInterval(15);
    PrintLine::linesCount=0;
    output.setLeadSteps(1);
    output.addSteps(2);
    for (unsigned i=0; advanceTimerArmed() && i<8; ++i)
        assert(fireAdvanceCompare());
    assert(!output.pendingSteps() && Extruder::current->deliveredSteps==3);
    unsigned calls=0;
    duringPeriodicActions=[&] {
        assert(++calls==1);
        assert(output.pendingSteps()==-1 && advanceTimerArmed());
        Printer::stopPrint();
        assert(Printer::printJob.stopBraking());
    };
    if (pauseWait) {
        Printer::pause.request(PrintPause::Destination::InPlace);
        Printer::pause.serviceMotion();
        assert(!Printer::pause.isPaused());
    } else {
        assert(!Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume));
    }
    duringPeriodicActions=nullptr;
    assert(calls==1 && Printer::printJob.stopBraking() && !output.blocked());
    assert(fireAdvanceCompare() && output.pendingSteps()==-1); // reversal
    assert(fireAdvanceCompare() && !output.pendingSteps());
    assert(Extruder::current->deliveredSteps==2 && advanceTimerArmed());
    assert(fireAdvanceCompare() && !advanceTimerArmed());
    Printer::printJob.service(clockMs);
    assert(output.blocked() && !Printer::printJob.stopBraking());
    assert(!fireAdvanceCompare());
}

void advanceCancel() {
    auto& output = Printer::extrusionOutput;
    output.setAdvanceEnabled(true);
    output.setStepInterval(15);
    output.setLeadSteps(3);
    output.addSteps(2);
    // Stopping discards the queued target, not the executed nominal XYZ.
    // The logical planner and retained millimetres must restart at that point.
    Printer::xyMotion.setNominalSteps(X_AXIS, -123);
    Printer::xyMotion.setNominalSteps(Y_AXIS, 456);
    Printer::zMotion.setNominalSteps(789);
    Printer::cartesianPlanner.setAxisSteps(X_AXIS, 1000);
    Printer::cartesianPlanner.setAxisSteps(Y_AXIS, 2000);
    Printer::cartesianPlanner.setAxisSteps(Z_AXIS, 3000);
    Printer::moveTarget.setMachineMM(X_AXIS, 10.0f, 0.001f);
    Printer::moveTarget.setMachineMM(Y_AXIS, 20.0f, 0.001f);
    Printer::moveTarget.setMachineMM(Z_AXIS, 30.0f, 0.001f);
    Printer::setEPositionMM(17.0f, 0.001f);
    Printer::stopPrint();
    assert(interruptsEnabled && Printer::printJob.stopBraking());
    assert(!output.blocked() && output.pendingSteps()==2);
    for (unsigned i=0; output.pendingSteps() && i<8; ++i)
        assert(fireAdvanceCompare());
    assert(!output.pendingSteps() && Extruder::current->deliveredSteps==2);
    Printer::printJob.service(clockMs);
    const unsigned stoppedPulses=Extruder::stepPulses;
    assert(Printer::xyMotion.nominalSteps(X_AXIS) == -123);
    assert(Printer::xyMotion.nominalSteps(Y_AXIS) == 456);
    assert(Printer::zMotion.nominalSteps() == 789);
    const int32_t stopped[3] = {-123, 456, 789};
    for (uint8_t axis = X_AXIS; axis <= Z_AXIS; ++axis) {
        assert(Printer::cartesianPlanner.lastQueuedSteps(axis) == stopped[axis]);
        assert(Printer::moveTarget.machineMM(axis) == stopped[axis] * Printer::mmPerStep(axis));
        assert(Printer::moveTarget.remainderMM(axis) == 0.0f);
    }
    assert(Printer::moveTarget.machineMM(E_AXIS) == 0.0f);
    assert(Printer::moveTarget.remainderMM(E_AXIS) == 0.0f);
    assert(output.blocked() && output.pendingSteps() == 0);
    assert(Printer::printJob.commandsBlocked() && !PrintLine::hasLines());
    assert(!Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume));

    PrintLine move;
    move.moveE = true;
    move.positiveE = true;
    move.delta[E_AXIS] = 1;
    move.stepProfile.advanceL = 16384;

    // A paused jog can still have an XYZ tail. This extracted E slot
    // deliberately ends with IRQs closed; the blocked lead path returns
    // without reopening them. Model Timer1 entry/RETI before foreground.
    assert(interruptsEnabled);
    {
        InterruptProtectedBlock simulatedISR;
        executeExtrusionStep(&move, false);
        StepExecutor::updateAdvanceSteps(move, 16);
        assert(!interruptsEnabled);
    }
    assert(interruptsEnabled);
    GCode testStep;
    testStep.S = 5;
    injectAdvanceTestSteps(&testStep);
    {
        InterruptProtectedBlock lock;
        output.onIdleTick();
        assert(!fireAdvanceCompare());
    }
    assert(!output.pendingSteps() && Extruder::stepPulses==stoppedPulses);

    // Cleanup releases its own inhibit, preserving any motor shutdown.
    output.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled);
    Printer::printJob.service(clockMs + 2001);
    Printer::printJob.service(clockMs + 3002);
    assert(!objectOutputs && Printer::printJob.commandsBlocked() && output.blocked());
    Printer::zMotion.configureTravel(zStepsPerMm,200);
    Printer::printJob.servicePendingOutput(clockMs + 3002);
    assert(objectOutputs == 1 && outputAxes==2 && !Printer::printJob.commandsBlocked() && output.blocked());
    output.allow(ExtrusionOutput::Inhibit::MotorsDisabled);
    assert(!output.blocked());
    {
        InterruptProtectedBlock lock;
        output.onIdleTick();
        assert(!fireAdvanceCompare());
    }
    assert(!output.pendingSteps() && Extruder::stepPulses==stoppedPulses);
}

void tickAdvanceInterrupt() {
    fireAdvanceCompare();
}

void manualExtrusionDuringPause(bool advance) {
    auto& output = Printer::extrusionOutput;
    output.setAdvanceEnabled(advance);
    output.setStepInterval(15);
    if (advance)
        duringPeriodicActions = tickAdvanceInterrupt;

    Printer::setEPositionMM(42.5f, 0.000125f);
    Printer::extrusionPlanner.restoreStepRemainder(0.25f);
    Printer::extrusionCompensation.restoreRemainderUnits(ExtrusionCompensation::prepareRatio(0.375f));
    const auto motor = [&] {
        return advance ? long(Extruder::current->deliveredSteps) : Printer::directCurrentSteps[E_AXIS];
    };

    Printer::pause.request(PrintPause::Destination::InPlace);
    assert(!Printer::pause.menuPauseActive());
    Printer::pause.serviceMotion();
    assert(Printer::pause.isSettled() && motor() == -parkE);
    assert(Printer::pause.menuPauseActive());

    extrudeFromPanel();
    assert(Printer::pause.manualExtrusionActive() && !Printer::canStartPanelJog());
    assert(Printer::pause.menuPauseActive());
    while (Printer::pause.manualExtrusionActive())
        Commands::checkForPeriodicalActions(Paused);
    extrudeFromPanel(UI_ACTION_RF_EXTRUDER_RETRACT);
    // Play can arrive after Timer1 releases the slot, with the E timer
    // still emitting the last manual retract. Account those before return.
    assert(Printer::pause.manualExtrusionActive());
    assert(Printer::pause.menuPauseActive());
    assert(Printer::pause.resume() && Printer::pause.allowsQueueAdvance());
    assert(!Printer::pause.menuPauseActive());
    assert(motor() == -parkE && output.pendingSteps() == 0);
    const long preparedFilament = motor();
    assert(Printer::moveTarget.machineMM(E_AXIS) == 42.5f);
    assert(Printer::moveTarget.remainderMM(E_AXIS) == 0.000125f);
    assert(Printer::extrusionPlanner.stepRemainder() == 0.25f);
    assert(Printer::extrusionCompensation.remainderUnits() == ExtrusionCompensation::prepareRatio(0.375f));

    // A completely blocked attempt leaves the automatic retract to recover.
    Printer::pause.request(PrintPause::Destination::InPlace);
    Printer::pause.serviceMotion();
    assert(motor() == preparedFilament - parkE);
    if (advance) {
        duringMove = [](long, long, long, long e) {
            if (e == Printer::manualExtrusionSteps()) {
                // Timer1 admitted the jog. DMS trips before COMPA emits it.
                sample(EMERGENCY_STOP_DIGITS_MAX + 1, 2 * expectedStopSamples);
            }
        };
    } else {
        sample(EMERGENCY_STOP_DIGITS_MAX + 1, 2 * expectedStopSamples);
    }
    extrudeFromPanel();
    duringMove = nullptr;
    assert(output.blocked() && !output.pendingSteps() && motor() == preparedFilament - parkE);
    sample(0, 2 * expectedStopSamples);
    assert(Printer::pause.resume() && Printer::pause.allowsQueueAdvance());
    assert(motor() == preparedFilament);

    stopManualExtrusionAtPlay(advance);
    GCode next;
    next.E = 43.0f;
    assert(Printer::queueGCodeCoordinates(&next));
    // Independent golden from the retired planSteps at 18f85307925c:
    // E 42.5 + 0.000125 mm, carry 0.25 steps, target E 43, flow 1, 280 steps/mm.
    assert(Printer::menuExtrusionFactor == 1.0f);
    assert(Printer::digitCompensation.extrusionFactor() == 1.0f);
    assert(Printer::stepsPerMm(E_AXIS) == 280.0f);
    assert(planExtrusionMove() == 140);
    assert(Printer::extrusionPlanner.stepRemainder() == 0.214996337890625f);
}

void finishAdvanceBeforeAndAfterOutput() {
    PrintLine::linesCount=0;
    for (char* scan : {&g_nHeatBedScanStatus, &g_nZOSScanStatus}) {
        *scan=1;
        Printer::printJob.finishAndPresent();
        assert(!objectOutputs && !motorShutdowns);
        *scan=0;
    }
    assert(outputDenials==2);
    Printer::printJob.admitPrintMotion();
    Printer::zMotion.configureTravel(zStepsPerMm,200);
    Printer::setEPositionMM(42.5f,0.000125f);
    Printer::moveTarget.setWorkOffsetMM(Y_AXIS,17);
    Printer::gcodeModes.setRelativeXYZ(true);
    Printer::gcodeModes.setRelativeEOverride(false);
    Printer::feedrate=11.5f;
    Printer::menuExtrusionFactor=.5f;
    const auto savedTarget=Printer::moveTarget;
    const auto savedFeed=Printer::feedrate;

    auto& output = Printer::extrusionOutput;
    output.setAdvanceEnabled(true);
    output.setStepInterval(15);
    output.addSteps(2);
    output.setLeadSteps(1);
    checkInitialAdvanceCompare(15);
    for (int i = 0; i < 4; ++i)
        tickAdvanceInterrupt();
    assert(Extruder::current->deliveredSteps == 3);

    // Normal completion owns the admitted queue and its final reversed
    // Advance step, then the optional retract through the same COMPA owner.
    PrintLine::linesCount = 2;
    pollDuringMoves=false;
    forceDigits=0;
    duringPeriodicActions = settleECompare;
    duringMove = [](long x,long y,long z,long e) {
        assert(!x&&!y&&!z&&e==-parkE && Printer::printJob.presenting());
        ++outputRetracts;
        assert(!PrintLine::hasLines() && Extruder::current->deliveredSteps==2);
        assert(Printer::extrusionOutput.pendingSteps()==-parkE && !motorShutdowns);
        assert(Extruder::current->tempControl.targetTemperatureC==200);
    };
    Printer::printJob.finishAndPresent();
    duringMove=nullptr;
    duringPeriodicActions=nullptr;
    // The real direct E displacement, exact Timer0 pulse balance and
    // independent park boundary prove one retract, not the old script trace.
    assert(outputRetracts==1 && Printer::directCurrentSteps[E_AXIS]==-parkE);
    assert(objectOutputs==1 && outputAxes==2 && motorShutdowns==1);
    assert(Extruder::current->deliveredSteps==2-parkE && !output.pendingSteps());
    assert(Printer::printJob.isIdle() && !PrintLine::hasLines());
    assert(Extruder::current->tempControl.targetTemperatureC==0 && Extruder::bedTemperature==0);
    for(uint8_t axis=0;axis<4;++axis) {
        assert(Printer::moveTarget.machineMM(axis)==savedTarget.machineMM(axis));
        assert(Printer::moveTarget.remainderMM(axis)==savedTarget.remainderMM(axis));
    }
    assert(Printer::moveTarget.workOffsetMM(Y_AXIS)==17 && Printer::feedrate==savedFeed);
    assert(Printer::gcodeModes.relativeXYZ() && Printer::gcodeModes.relativeE());
    assert(!Printer::gcodeModes.relativeEOverride());
    assert(Printer::menuExtrusionFactor==.5f);
}

void advancePauseWithPressureLimit() {
    auto& output = Printer::extrusionOutput;
    output.setAdvanceEnabled(true);
    output.setStepInterval(15);
    output.addSteps(2);
    output.setLeadSteps(1);
    checkInitialAdvanceCompare(15);
    for (int i = 0; i < 4; ++i)
        tickAdvanceInterrupt();
    assert(Extruder::current->deliveredSteps == 3);

    pollDuringMoves = false;
    duringPeriodicActions = tickAdvanceInterrupt;
    duringMove = [](long, long, long, long e) {
        assert(e == -parkE && Extruder::current->deliveredSteps == 2);
        for (int pulse = 0; pulse < 3; ++pulse)
            tickAdvanceInterrupt();
        assert(Extruder::current->deliveredSteps == -1);
        sample(EMERGENCY_STOP_DIGITS_MAX + 1, expectedStopSamples);
        assert(Printer::extrusionOutput.blocked() && !Printer::extrusionOutput.pendingSteps());
    };
    Printer::pause.request(PrintPause::Destination::InPlace);
    Printer::pause.serviceMotion();
    assert(Printer::pause.isSettled() && Extruder::current->deliveredSteps == -1);

    sample(0, expectedStopSamples);
    assert(!output.blocked());
    duringMove = [](long, long, long, long e) {
        assert(e == 3); // Only three physical retract steps remain to return.
        tickAdvanceInterrupt(); // DIR changes first.
        tickAdvanceInterrupt();
        assert(Extruder::current->deliveredSteps == 0);
        sample(EMERGENCY_STOP_DIGITS_MAX + 1, expectedStopSamples);
    };
    assert(Printer::pause.resume() && Printer::pause.isSettled() && incompleteReturns == 1);

    sample(0, expectedStopSamples);
    duringMove = [](long, long, long, long e) { assert(e == 2); };
    assert(Printer::pause.resume() && Printer::pause.allowsQueueAdvance());
    duringMove = nullptr;
    duringPeriodicActions = nullptr;
    assert(Extruder::current->deliveredSteps == 2 && !output.pendingSteps());
}

void stepClock() {
    // All normalized phases and ratios for primary lengths 1..96,
    // plus signed-32 boundary lengths. Compare the original two-write
    // transaction with the one-publication queued phase.
    StepExecutor::StepErrors oldPhase, newPhase;
    for (int32_t primary = 1; primary <= 96; ++primary)
        for (int32_t delta = 0; delta <= primary; ++delta)
            for (int32_t phase = 0; phase < primary; ++phase) {
                oldPhase.value[X_AXIS] = newPhase.value[X_AXIS] = phase;
                const bool expected = oldPhase.advance(X_AXIS, delta);
                if (expected) oldPhase.account(X_AXIS, primary);
                assert(newPhase.advanceQueued(X_AXIS, delta, primary) == expected);
                assert(newPhase.value[X_AXIS] == oldPhase.value[X_AXIS]);
            }
    for (int32_t delta : {INT32_C(0), INT32_C(1), INT32_MAX-1, INT32_MAX})
        for (int32_t phase : {INT32_C(0), INT32_C(1), INT32_MAX-1}) {
            oldPhase.value[E_AXIS] = newPhase.value[E_AXIS] = phase;
            const bool expected = oldPhase.advance(E_AXIS, delta);
            if (expected) oldPhase.account(E_AXIS, INT32_MAX);
            assert(newPhase.advanceQueued(E_AXIS, delta, INT32_MAX) == expected);
            assert(newPhase.value[E_AXIS] == oldPhase.value[E_AXIS]);
        }
    // The historical elapsed-time clock no longer exists in production.
    // Exercise its actual replacement with an independent scalar energy
    // oracle, including both ends at rest and isolation of a suspended
    // queued trajectory. A published arm is not a completed physical slot.
    auto& queued=StepExecutor::stepClocks[FOR_QUEUE];
    auto& direct=StepExecutor::stepClocks[FOR_DIRECT];
    queued.start(100);
    queued.steps=7; queued.ticks=10000; queued.epochs=2;
    for (bool panel : {false,true}) {
        PrintLine move;
        move.task=DIRECT_RUNNING_STOPPABLE;
        move.stepProfile.vStart=move.stepProfile.vEnd=0;
        move.stepProfile.vMax=1000;
        move.stepsRemaining=32;
        move.directProfile=PreparedDirectProfile::prepare(1000,0,1000,panel);
        const uint32_t rise=panel?1333:2000;
        direct.start(0);
        uint32_t energy=0;
        uint16_t previous=0;
        for (unsigned n=0;n<32;++n) {
            uint32_t expected=std::min<uint32_t>(energy+rise,2000*(31-n));
            uint16_t root=uint16_t(std::sqrt(double(expected)));
            uint16_t d=previous+root;
            assert(d>0);
            const uint32_t period=(32000000UL+d-1)/d;
            assert(StepExecutor::armDirectStep(move)==period);
            assert(direct.ticks==expected && direct.peak==root && direct.steps==n);
            assert(queued.steps==7 && queued.ticks==10000 && queued.peak==100 && queued.epochs==2);
            ++direct.steps; --move.stepsRemaining;
            previous=root; energy=expected;
        }
        assert(direct.steps==32 && direct.ticks==0 && direct.peak==0);
        assert(!StepExecutor::armDirectStep(move));
        move.stepsRemaining=32;
        move.task=DIRECT_RUNNING_STOPPABLE_STOPPING;
        direct.start(0);
        assert(!StepExecutor::armDirectStep(move));
        direct.start(100); direct.ticks=10000; direct.steps=1;
        for (uint32_t expected=8000;;expected-=2000) {
            const uint16_t root=uint16_t(std::sqrt(double(expected)));
            const uint16_t d=direct.peak+root;
            assert(StepExecutor::armDirectStep(move)==(32000000UL+d-1)/d);
            assert(direct.ticks==expected && direct.peak==root);
            ++direct.steps;
            if(!expected)break;
        }
        assert(!StepExecutor::armDirectStep(move));
        assert(queued.steps==7 && queued.ticks==10000 && queued.peak==100 && queued.epochs==2);
    }
    direct.start(80);
    assert(direct.steps==0 && direct.ticks==0 && direct.peak==80);
}

void segmentGeometry() {
    PrintLine move;
    move.setAxisSteps(X_AXIS, -10);
    move.setAxisSteps(Y_AXIS, 10);
    const float distances[] = {3, 4, 12, 2};
    move.setSegmentGeometry(distances);
    assert(move.isNegativeMoveOfAxis(X_AXIS) && move.isPositiveMoveOfAxis(Y_AXIS));
    assert(move.primaryAxis == X_AXIS && move.stepsRemaining == 10 && move.lookahead.distance == 5);

    move.setAxisSteps(Z_AXIS, 10);
    move.setSegmentGeometry(distances);
    assert(move.primaryAxis == Z_AXIS && move.stepsRemaining == 10 && move.lookahead.distance == 13);

    move.setAxisSteps(E_AXIS, -10);
    move.setSegmentGeometry(distances);
    assert(move.primaryAxis == E_AXIS && move.stepsRemaining == 10 && move.lookahead.distance == 13);

    PrintLine retract;
    retract.setAxisSteps(E_AXIS, -1);
    retract.setSegmentGeometry(distances);
    assert(retract.isNegativeMoveOfAxis(E_AXIS));
    assert(retract.primaryAxis == E_AXIS && retract.stepsRemaining == 1 && retract.lookahead.distance == 2);
}

void moveQueue() {
    auto& queue = PrintLine::queue;
    Printer::idleStatus.schedule(500);
    for (int count = 1; count < MoveQueue::capacity; ++count) {
        queue.writeSlot().setQueueTaskId(QueueTask::PauseAndPark);
        queue.publish(false);
        assert(queue.count() == count && queue.active() == nullptr);
    }
    assert(Printer::idleStatus.poll(0) == IdleStatus::Transition::Deferred);
    auto* move = queue.activateFront();
    assert(PrintLine::activeMove().source == PrintLine::ActiveMove::Source::None);
    move->setQueueTaskId(QueueTask::None);
    move->setAxisSteps(Z_AXIS, 1);
    move->stepsRemaining = 1;
    assert(PrintLine::activeMove().usesAxis(Z_AXIS) && interruptsEnabled);
    PrintLine::reserveDirectMove(false);
    assert(PrintLine::activeMove().source == PrintLine::ActiveMove::Source::None);
    PrintLine::direct.task = DIRECT_IDLE;
    queue.clear();
    assert(PrintLine::activeMove().source == PrintLine::ActiveMove::Source::None && interruptsEnabled);
    assert(queue.count() == 0 && queue.active() == nullptr);
    assert(queue.readIndex() == MoveQueue::capacity - 1 && queue.writeIndex() == queue.readIndex());

    PrintLine::publishWarmup();
    assert(queue.count() == 4 && Printer::idleStatus.poll(0) == IdleStatus::Transition::Waiting);
    for (int depth = 3; depth >= 0; --depth) {
        auto* move = queue.activateFront();
        assert(move->queueTaskId() == QueueTask::None && move->flags == FLAG_WARMUP);
        assert(move->warmupDepth == depth && MoveQueue::warmupDelayTicks == 100000);
        queue.releaseFront();
        assert(queue.count() == depth + 1 && queue.active() == nullptr);
        assert(queue.activateFront() == move);
        queue.retireFront();
        assert(!interruptsEnabled && queue.count() == depth);
        HAL::allowInterrupts();
    }
    assert(queue.count() == 0 && queue.active() == nullptr);
    assert(queue.readIndex() == 3 && queue.writeIndex() == 3);
}

// Analytic reference for the host replay. Sum all queued motion, even
// across task slots. A refill decision would need the continuous prefix.
namespace QueueReference {
struct RemainingMotion {
    float xyzMm;
    float filamentMm;
    float seconds;
};

static float estimateSeconds(const PrintLine& move, uint32_t total, uint32_t left) {
    const auto& ramp = move.stepProfile;
    // The queue executor uses endpoint energy. Reconstruct the ETA ramps
    // from the complete segment; an active front has already consumed some of it.
    uint32_t acceleration, deceleration;
    MotionPlanner::unfittedRampSteps(move, acceleration, deceleration);
    MotionNumericDomain::fitRamps(acceleration, deceleration, total);

    const uint32_t completed = total - left;
    const uint32_t accelerating = completed < acceleration ? acceleration - completed : 0;
    const uint32_t braking = left < deceleration ? left : deceleration;
    const uint32_t cruising = left - accelerating - braking;

    const float twiceAcceleration = 2.0f * move.lookahead.accelerationPrim;
    const float startSquared = RMath::sqr(float(ramp.vStart));
    float peak = RMath::min(float(ramp.vMax), float(F_CPU / StepExecutor::minimumStepIntervalTicks));
    if (acceleration)
        peak = RMath::min(peak, sqrtf(startSquared + twiceAcceleration * acceleration));
    peak = RMath::max(1.0f, peak);

    // Each ramp uses its average step rate under constant acceleration.
    float seconds = cruising / peak;
    if (accelerating) {
        const float from = RMath::min(peak, sqrtf(startSquared + twiceAcceleration * completed));
        seconds += 2.0f * accelerating / (from + peak);
    }
    if (braking) {
        const float end = RMath::min(float(ramp.vEnd), peak);
        const float endSquared = RMath::sqr(end);
        const float from = braking == deceleration ? peak :
            sqrtf(endSquared + (RMath::sqr(peak) - endSquared) * (float(braking) / deceleration));
        seconds += 2.0f * braking / (from + end);
    }
    return seconds;
}

static RemainingMotion remainingMotion(MoveQueue& queue) {
    uint8_t index, entries;
    int32_t frontSteps;
    bool second;
    {
        InterruptProtectedBlock lock;
        index = queue.readIndex();
        entries = queue.count();
        const auto* active = queue.active();
        frontSteps = active ? active->stepsRemaining : -1;
        second = active && (active->flags & FLAG_REPEAT_DONE);
    }

    RemainingMotion result{};
    for (uint8_t offset = 0; offset < entries; ++offset, MoveQueue::nextIndex(index)) {
        const PrintLine& move = queue.slot(index);
        if (move.flags & (FLAG_WARMUP | FLAG_QUEUE_TASK))
            continue;
        const int32_t total = move.delta[move.primaryAxis];
        const int32_t left = offset == 0 && frontSteps >= 0 ? frontSteps : total;
        const bool repeat = (move.flags & FLAG_REPEAT) && (offset || !second);
        if ((left <= 0 && !repeat) || total <= 0)
            continue;

        const auto& lookahead = move.lookahead;
        const float fraction = float(left) / total + (repeat ? 1.f : 0.f);
        // In a closed grid slot distance has been retired. The time
        // coordinate is still total primary steps divided by their rate.
        const float scale = (move.joinFlags & FLAG_JOIN_GRID
            ? float(total) / move.stepProfile.vMax : lookahead.distance / move.fullSpeed) * fraction;
        result.xyzMm += sqrtf(RMath::sqr(lookahead.speedX) + RMath::sqr(lookahead.speedY)
                              + RMath::sqr(lookahead.speedZ)) * scale;
        result.filamentMm += fabsf(lookahead.speedE) * scale;
        if (left>0) result.seconds += estimateSeconds(move, total, left);
        if (repeat) result.seconds += estimateSeconds(move, total, total);
    }
    return result;
}
} // namespace QueueReference

void moveReserve() {
    MoveQueue queue;
    const auto check = [&](float xyz, float filament, float seconds) {
        const auto reserve = QueueReference::remainingMotion(queue);
        assert(std::abs(reserve.xyzMm - xyz) < 0.001f);
        assert(std::abs(reserve.filamentMm - filament) < 0.001f);
        assert(std::abs(reserve.seconds - seconds) < 0.0001f);
        assert(interruptsEnabled);
    };
    check(0, 0, 0);
    for (int i = 0; i < MoveQueue::capacity - 1; ++i) {
        queue.publishTask(QueueTask::Pause);
        queue.activateFront();
        queue.retireFront();
        HAL::allowInterrupts();
    }

    PrintLine& travel = queue.writeSlot();
    travel = PrintLine{};
    travel.setAxisSteps(X_AXIS, 16000);
    const float travelDistances[] = {100, 0, 0, 0};
    travel.setSegmentGeometry(travelDistances);
    travel.lookahead.speedX = 100;
    travel.fullSpeed = 100.0f;
    travel.lookahead.accelerationPrim = 100000;
    travel.stepProfile.vStart = 4000;
    travel.stepProfile.vEnd = 8000;
    travel.stepProfile.vMax = 16000;
    queue.publish(true);
    assert(queue.writeIndex() == 0);

    // Reused task and warmup slots can contain geometry from an earlier move.
    queue.writeSlot() = travel;
    queue.publishTask(QueueTask::Pause);
    queue.writeSlot() = travel;
    queue.writeSlot().flags = FLAG_WARMUP;
    queue.publish(true);

    PrintLine& retract = queue.writeSlot();
    retract = PrintLine{};
    retract.setAxisSteps(E_AXIS, -2800);
    const float retractDistances[] = {0, 0, 0, 10};
    retract.setSegmentGeometry(retractDistances);
    retract.lookahead.speedE = -25;
    retract.fullSpeed = 25.0f;
    retract.stepProfile.vStart = retract.stepProfile.vEnd = retract.stepProfile.vMax = 7000;
    queue.publish(true);

    check(100, 10, 1.465f);
    assert(queue.activateFront() == &travel);
    travel.stepsRemaining = 8000;
    check(50, 10, 0.920f);
    queue.retireFront();
    HAL::allowInterrupts();
    check(0, 10, 0.4f);
    queue.clear();
    check(0, 0, 0);

    PrintLine& mixed = queue.writeSlot();
    mixed = PrintLine{};
    mixed.setAxisSteps(X_AXIS, 480);
    mixed.setAxisSteps(Y_AXIS, 640);
    mixed.setAxisSteps(E_AXIS, 2800);
    const float mixedDistances[] = {3, 4, 0, 10};
    mixed.setSegmentGeometry(mixedDistances);
    assert(MotionPlanner::prepareMove(mixed, mixedDistances, 100, queue));
    MotionPlanner::updateLookahead(queue);
    queue.publish(true);
    const auto reserve = QueueReference::remainingMotion(queue);
    assert(std::abs(reserve.xyzMm - 5) < 0.001f);
    assert(std::abs(reserve.filamentMm - 10) < 0.001f);
    assert(reserve.seconds >= 0.399f);

    // Ten steps from rest to rest at 1000 steps/s² give two five-step
    // ramps and a 100 steps/s peak. Mid-segment, all five braking steps
    // remain; refitting a fresh triangle to those five would change the ETA.
    queue.clear();
    PrintLine& triangle=queue.writeSlot();
    triangle=PrintLine{};
    triangle.setAxisSteps(X_AXIS,10);
    triangle.fullSpeed=triangle.lookahead.speedX=10.0f;
    triangle.lookahead.distance=1.0f;
    triangle.lookahead.accelerationPrim=1000;
    triangle.stepProfile.vMax=1000;
    triangle.stepProfile.vStart=triangle.stepProfile.vEnd=0;
    queue.publish(true);
    check(1.0f,0.0f,0.2f);
    assert(queue.activateFront()==&triangle);
    triangle.stepsRemaining=5;
    check(0.5f,0.0f,0.1f);
    // A repeat shares the slot. Only its first pass owes a second full move.
    triangle.flags |= FLAG_REPEAT;
    check(1.5f,0.0f,0.3f);
    triangle.flags |= FLAG_REPEAT_DONE;
    check(0.5f,0.0f,0.1f);
    triangle.stepsRemaining=1;
    check(0.1f,0.0f,2.0f/std::sqrt(2000.0f));
}

void idleStatusTransitions() {
    IdleStatus status;
    using Transition = IdleStatus::Transition;
    status.schedule(1000);
    assert(status.poll(999) == Transition::Deferred);
    assert(status.poll(1500) == Transition::Waiting);
    assert(status.poll(1501) == Transition::Ready);
    assert(status.poll(1502) == Transition::Waiting);

    status.schedule(UINT32_MAX - 200);
    assert(status.poll(300) == Transition::Ready);
    status.schedule(0);
    assert(status.poll(UINT32_MAX) == Transition::Deferred);
    assert(status.poll(501) == Transition::Ready);

    status.schedule(1000);
    status.cancel();
    assert(status.poll(2000) == Transition::Waiting && interruptsEnabled);
}

void substepExtrusionJunctions() {
    auto& queue = PrintLine::queue;
    queue.clear();
    for (uint8_t axis = X_AXIS; axis <= E_AXIS; ++axis) {
        Printer::moveTarget.setMachineMM(axis, 0);
        if (axis < E_AXIS) Printer::cartesianPlanner.setAxisSteps(axis, 0);
    }
    Printer::extrusionPlanner.setLogicalPosition({0, 0});
    Printer::extrusionPlanner.restoreStepRemainder(0);
    Printer::setStepsPerMm(X_AXIS, 128.0f);
    Printer::axisMMPerSteps_[X_AXIS] = 1.0f / 128;
    Printer::setStepsPerMm(E_AXIS, 256.0f);
    Printer::axisMMPerSteps_[E_AXIS] = 1.0f / 256;
    // 0.5 raw E step per XY segment at 50% flow means 0.25 material steps.
    // Four segments must deliver one base step and the same gain on all four.
    Printer::menuExtrusionFactor = 0.5f;
    Extruder::current->advanceL = 35;
    Printer::extrusionOutput.setAdvanceEnabled(true);
    const auto publish = [&](int xSteps, float rawESteps) -> const PrintLine& {
        MoveTarget draft = Printer::moveTarget;
        draft.setMachineMM(X_AXIS, draft.machineMM(X_AXIS) + xSteps / 128.0f);
        draft.setMachineMM(E_AXIS, draft.machineMM(E_AXIS) + rawESteps / 256.0f);
        assert(PrintLine::prepareQueueMoveActual(draft, QueueMoveMode::Ordinary, true, 20, false, 0, true)
               == QueueMoveResult::Published);
        uint8_t index = queue.writeIndex();
        MoveQueue::previousIndex(index);
        return queue.slot(index);
    };
    const auto joined = [](const PrintLine& from, const PrintLine& to) {
        assert(from.stepProfile.vEnd && to.stepProfile.vStart);
    };
    const auto stopped = [](const PrintLine& from, const PrintLine& to) {
        assert(from.stepProfile.vEnd == 0 && to.stepProfile.vStart == 0);
    };
    const PrintLine* previous = nullptr;
    int baseSteps = 0;
    for (int index = 0; index < 4; ++index) {
        const auto& segment = publish(4, 0.5f);
        baseSteps += segment.delta[E_AXIS];
        assert(segment.stepProfile.advanceL == 143);  // floor(0.25 / 4 * 0.035 * 65536)
        if (previous) joined(*previous, segment);
        previous = &segment;
    }
    assert(baseSteps == 1 && Printer::extrusionPlanner.stepRemainder() == 0);
    const auto& coast = publish(4, 0);
    stopped(*previous, coast);
    assert(!coast.stepProfile.advanceL);
    const auto& moreTravel = publish(4, 0);
    joined(coast, moreTravel);
    const auto& print = publish(4, 0.5f);
    stopped(moreTravel, print);
    const auto& retract = publish(4, -0.5f);
    stopped(print, retract);
    assert(!retract.delta[E_AXIS] && !retract.stepProfile.advanceL);
    const auto& resume = publish(4, 0.5f);
    stopped(retract, resume);
    const auto& primeOnly = publish(0, 4);
    stopped(resume, primeOnly);
    assert(primeOnly.isEOnlyMove() && !primeOnly.stepProfile.advanceL);

    // After a drain, the ordinary queue can ask for more material than
    // its rounded primary step count. Exercise reachable carry at 250 ms.
    queue.clear();
    Printer::extrusionPlanner.restoreStepRemainder(0);
    Extruder::current->advanceL = 250;
    publish(1, 1.25f);
    assert(Printer::extrusionPlanner.stepRemainder() == -0.375f);
    const auto& dense = publish(1, 3.5f);
    assert(dense.stepsRemaining == 1 && dense.delta[E_AXIS] == 1);
    assert(dense.stepProfile.advanceL == 28672);  // 1.75 * 0.250 * 65536
    assert(Printer::extrusionPlanner.stepRemainder() == 0.375f);
}

void advanceProfileReport() {
    PrintLine move;
    move.setAxisSteps(X_AXIS, 16000);
    move.setAxisSteps(E_AXIS, 5600);
    const float axisDistances[] = {100, 0, 0, 20};
    move.setSegmentGeometry(axisDistances);
    Extruder::current->advanceL = 100.0f;
    assert(MotionPlanner::prepareMove(move, axisDistances, 25, PrintLine::queue));

    // Verify the actual planned pressure advance, not removed telemetry.
    assert(move.stepProfile.vMax > 0);
    // 5600/16000 * 100 ms * 65536/1000, independent of rounded vMax.
    assert(move.stepProfile.advanceL == 2293);
    for (float time : {0.0f, 10.0f, 20.0f, 250.0f}) {
        for (float rate : {0.25f, 1.0f, 25.0f, 100.0f}) {
            PrintLine equal;
            equal.setAxisSteps(X_AXIS, 16000);
            equal.setAxisSteps(E_AXIS, 16000);
            const float equalDistances[] = {100, 0, 0, 16000.0f / Printer::stepsPerMm(E_AXIS)};
            equal.setSegmentGeometry(equalDistances);
            Extruder::current->advanceL = time;
            const bool admitted = MotionPlanner::prepareMove(equal, equalDistances, rate, PrintLine::queue);
            if (rate == 0.25f) { // 100 mm / 0.25 mm/s > INT32_MAX timer ticks
                assert(!admitted);
                continue;
            }
            assert(admitted);
            assert(equal.stepProfile.advanceL == uint32_t(time * 65.536f));
            assert(equal.stepProfile.advanceL <= 16384);
        }
    }
}

void lookaheadMoves() {
    MoveQueue& queue = PrintLine::queue;
    for (int index = 0; index < MoveQueue::capacity - 2; ++index) {
        queue.publish(false);
        queue.activateFront();
        queue.retireFront();
        HAL::allowInterrupts();
    }

    constexpr uint8_t printX = 16 | 128, printY = 32 | 128, travelX = 16, retract = 128;
    const auto prepare = [&](uint8_t axes) -> PrintLine& {
        PrintLine& move = queue.writeSlot();
        move = PrintLine{};
        move.dir = axes;
        if (axes & 128) move.joinFlags |= axes == retract ? FLAG_JOIN_RETRACTING : FLAG_JOIN_EXTRUDING;
        move.lookahead.speedX = (axes & 16) ? 32.0f : 0.0f;
        move.lookahead.speedY = (axes & 32) ? 32.0f : 0.0f;
        move.lookahead.speedE = axes == retract ? -32.0f : (axes & 128) ? 2.0f : 0.0f;
        move.lookahead.distance = 0.3f;
        move.timeInTicks = 50000;
        move.fullSpeed = 32.0f;
        move.lookahead.invFullSpeed = 1.0f / move.fullSpeed;
        move.stepsRemaining = 48;
        move.lookahead.accelerationPrim = 40000;
        move.stepProfile.vMax = 4000;
        return move;
    };
    uint32_t historicalTrace = 0;
    unsigned changedProfiles = 0;
    const auto run = [&](uint8_t axes, bool advance, float junctionSpeed) {
        Printer::extrusionOutput.setAdvanceEnabled(advance);
        queue.clear();
        PrintLine& front = prepare(printX);
        MotionPlanner::updateLookahead(queue);
        queue.publish(true);
        PrintLine& reserved = prepare(printX);
        MotionPlanner::updateLookahead(queue);
        queue.publish(true);
        assert(queue.activateFront() == &front);
        const uint8_t frontFlags = front.joinFlags, reservedFlags = reserved.joinFlags;
        PrintLine& previous = prepare(printX);
        MotionPlanner::updateLookahead(queue);
        queue.publish(true);
        PrintLine& newest = prepare(axes);
        MotionPlanner::updateLookahead(queue);

        assert(interruptsEnabled && queue.count() == 3);
        assert(queue.active() == &front && front.joinFlags == frontFlags && reserved.joinFlags == reservedFlags);
        // The historical synthetic distance-squared field (128) is not
        // consistent with the physical 48 steps, 40000 steps/s^2 and
        // 4000 step/s at 32 mm/s. Keep its old trace below, but test
        // the new planner against the independent physical oracle.
        assert(previous.stepProfile.vStart==0 && newest.stepProfile.vEnd==0);
        const uint16_t left=previous.stepProfile.vEnd, right=newest.stepProfile.vStart;
        assert(left==right); // equal primary-rate coordinate in this synthetic fixture
        const uint64_t stopEnergy=2ULL*40000*48;
        assert(uint64_t(left)*left<=stopEnergy);
        if(axes==retract || (advance && axes==travelX)) {
            assert(!left); // intentional stationary barrier
        } else if(axes==printY) {
            // Orthogonal equal-length paths: L1 vector jump is twice path speed.
            const double budget=Printer::xyJerkLimit()-3.0*(Printer::mmPerStep(X_AXIS)+Printer::mmPerStep(Y_AXIS));
            const uint16_t cap=uint16_t(budget*4000/(2*32));
            assert(left==cap);
            assert(2.0*32*left/4000<=budget);
        } else {
            // Both straight cases have no binding E-jerk constraint.
            assert(left && uint64_t(left+1)*(left+1)>stopEnergy);
        }
        for (auto* move : {&front, &reserved, &previous, &newest}) {
            assert(move->isStepProfileReady() && !move->isBlocked());
        }
        queue.publish(true);

        for (auto* profile : {&previous, &newest}) {
            PrintLine move = *profile;
            auto p = move.stepProfile;
            struct { uint32_t accelSteps, decelSteps; } lengths;
            MotionPlanner::unfittedRampSteps(move,lengths.accelSteps,lengths.decelSteps);
            MotionNumericDomain::fitRamps(lengths.accelSteps,lengths.decelSteps,uint32_t(move.stepsRemaining));
            const uint32_t a2 = 2 * move.lookahead.accelerationPrim;
            const uint32_t vmax2 = uint32_t(p.vMax)*p.vMax;
            const uint32_t a = p.vStart==p.vMax ? 0 : (vmax2-uint32_t(p.vStart)*p.vStart)/a2+1;
            const uint32_t d = p.vEnd==p.vMax ? 0 : (vmax2-uint32_t(p.vEnd)*p.vEnd)/a2+1;
            assert(p.vStart<=p.vMax && p.vEnd<=p.vMax);
            const uint64_t n=move.stepsRemaining;
            const uint64_t excess=uint64_t(a)+d>n?uint64_t(a)+d-n:0;
            const uint64_t ra=std::max(excess>d?excess-d:0,std::min<uint64_t>(a,(excess+1)/2));
            assert(lengths.accelSteps==a-ra && lengths.decelSteps==d-(excess-ra));
            assert(uint64_t(lengths.accelSteps)+lengths.decelSteps<=n);
            // Preserve the original continuous-lookahead trace using
            // its original endpoints and independent old floor-half
            // refit. Never derive the historical oracle from new rates.
            {
                PrintLine actual=move;
                auto p=actual.stepProfile;
                // The original trace explicitly seeded this legacy Q18 value.
                // It is a historical oracle input, no longer stored in PrintLine.
                constexpr uint32_t historicalQ18 = 655;
                struct { uint32_t accelSteps, decelSteps; } lengths;
                {
                    const uint16_t join=uint16_t(4000*(junctionSpeed*(1.0f/32.0f)));
                    p.vStart=profile==&previous?500:join;
                    p.vEnd=profile==&previous?join:500;
                    const uint32_t ha=(vmax2-uint32_t(p.vStart)*p.vStart)/a2+1;
                    const uint32_t hd=(vmax2-uint32_t(p.vEnd)*p.vEnd)/a2+1;
                    const uint64_t excess=uint64_t(ha)+hd>n?uint64_t(ha)+hd-n:0;
                    const uint32_t oldReduction=excess/2;
                    lengths.accelSteps=ha-std::min(ha,oldReduction);
                    lengths.decelSteps=hd-std::min(hd,oldReduction);
                    uint32_t aa=ha,dd=hd;
                    MotionNumericDomain::fitRamps(aa,dd,uint32_t(n));
                    const uint64_t ra=std::max(excess>hd?excess-hd:0,std::min<uint64_t>(ha,(excess+1)/2));
                    assert(aa==ha-ra && dd==hd-(excess-ra));
                    changedProfiles += aa!=lengths.accelSteps || dd!=lengths.decelSteps;
                }
                StepExecutor::StepClock clock;
                clock.start(p.vStart);
                uint32_t interval=16000000UL/p.vStart;
                uint64_t ticks=0;
                uint32_t done=0;
                uint16_t peak=p.vStart;
                bool braking=false;
                const uint32_t accel=lengths.accelSteps, decel=lengths.decelSteps;
                while (actual.stepsRemaining>0) {
                    --actual.stepsRemaining; ++done; ticks+=interval;
                    uint16_t expected;
                    if(done<=accel) {
                        peak=std::min<uint64_t>(p.vMax,uint64_t(p.vStart)+((ticks>>8)*historicalQ18>>10));
                        expected=peak;
                    } else if(uint32_t(actual.stepsRemaining)>decel) {
                        expected=accel?peak:p.vMax;
                    } else {
                        if(!braking){ticks=0;braking=true;}
                        const uint64_t loss=(ticks>>8)*historicalQ18>>10;
                        expected=loss>=peak?p.vEnd:std::max<uint16_t>(p.vEnd,peak-loss);
                    }
                    assert(expected>0 && expected<=p.vMax);
                    interval=16000000UL/expected;
                    historicalTrace=historicalTrace*31+interval;
                }
            }
        }
    };
    run(printX, true, 12.0f);
    run(printY, true, 4.0f);
    run(travelX, false, 12.0f);
    run(travelX, true, 4.0f);
    run(retract, false, 4.0f);
    run(retract, true, 4.0f);
    assert(historicalTrace == 0x670f3ba6U); // Retain original captured trace.
    assert(changedProfiles>0); // This fixture must exercise the intentional policy change.
    // Compare retirement before the scan against retirement immediately
    // before publication. Exercise every ring origin and queue occupancy.
    const auto retireAndActivate = [] {
        auto& q = PrintLine::queue;
        assert(interruptsEnabled && q.count() > 0 && q.active());
        q.retireFront();
        if (q.count())
            q.activateFront()->fixStartAndEndSpeed();
        HAL::allowInterrupts();
    };
    for (unsigned origin = 0; origin < MoveQueue::capacity; ++origin) {
        for (unsigned depth = 1; depth < MoveQueue::capacity; ++depth) {
            PrintLine expected[MoveQueue::capacity];
            for (bool race : {false, true}) {
                queue.clear();
                while (queue.readIndex() != origin) {
                    queue.publish(false);
                    queue.activateFront();
                    queue.retireFront();
                    HAL::allowInterrupts();
                }
                for (unsigned n = 0; n < depth; ++n) {
                    prepare(n % 3 ? printX : printY);
                    MotionPlanner::updateLookahead(queue);
                    queue.publish(true);
                }
                queue.activateFront()->fixStartAndEndSpeed();
                prepare(printX);
                if (race) {
                    interruptBeforeLock = 1;
                    onInterrupt = retireAndActivate;
                } else {
                    retireAndActivate();
                }
                MotionPlanner::updateLookahead(queue);
                assert(!interruptBeforeLock && interruptsEnabled);
                assert(queue.count() == depth - 1);
                unsigned index = queue.readIndex();
                for (unsigned n = 0; n < depth; ++n) {
                    auto& move = queue.slot(index);
                    assert(move.isStepProfileReady() && !move.isBlocked());
                    if (!race) {
                        expected[n] = move;
                    } else {
                        const auto& e = expected[n];
                        assert(move.flags == e.flags && move.joinFlags == e.joinFlags);
                        assert(move.stepProfile.vStart == e.stepProfile.vStart);
                        assert(move.stepProfile.vEnd == e.stepProfile.vEnd);
                        assert(move.stepProfile.vMax == e.stepProfile.vMax);
                        assert(move.lookahead.accelerationPrim == e.lookahead.accelerationPrim);
                        assert(move.stepProfile.advanceL == e.stepProfile.advanceL);
                    }
                    uint8_t next = index;
                    MoveQueue::nextIndex(next);
                    index = next;
                }
            }
        }
    }
    onInterrupt = nullptr;

    // Former one-step quantization counterexample. Exercise the same
    // geometry with independently stoppable endpoints and immutable entry.
    queue.clear();
    Printer::extrusionOutput.setAdvanceEnabled(false);
    const auto preparePhysicalX = [&](int32_t steps, float feedrate) -> PrintLine& {
        PrintLine& move = queue.writeSlot();
        move = PrintLine{};
        move.setAxisSteps(X_AXIS, steps);
        const float distances[] = {steps * Printer::mmPerStep(X_AXIS), 0, 0, 0};
        move.setSegmentGeometry(distances);
        assert(MotionPlanner::prepareMove(move, distances, feedrate, queue));
        return move;
    };
    PrintLine* predecessor = nullptr;
    for (unsigned n = 0; n < 10; ++n) {
        predecessor = &preparePhysicalX(1600, 8.0f);
        MotionPlanner::updateLookahead(queue);
        queue.publish(true);
    }
    assert(queue.count() == 10);
    // Represent the already fixed join preceding the mutable window.
    predecessor->setEndSpeedFixed(true);
    const auto fixedEnd = predecessor->stepProfile.vEnd;
    PrintLine& shortMove = preparePhysicalX(1, 72 * 0.1f);
    assert(shortMove.lookahead.accelerationPrim == 100000);
    // The full rate is not reachable within the short segment.
    assert(uint32_t(shortMove.stepProfile.vMax)*shortMove.stepProfile.vMax >
           uint32_t(639)*639 + 2UL*shortMove.lookahead.accelerationPrim);
    MotionPlanner::updateLookahead(queue);
    queue.publish(true);
    PrintLine& successor = preparePhysicalX(1600, 8.0f);
    MotionPlanner::updateLookahead(queue);
    assert(predecessor->stepProfile.vEnd == fixedEnd);
    assert(shortMove.isStepProfileReady() && !shortMove.isBlocked());
    assert(successor.isStepProfileReady() && !successor.isBlocked());
    // Each segment quantizes the common path speed in its own step coordinate.
    assert(successor.stepProfile.vStart == 448);
    const auto& quantized = shortMove.stepProfile;
    const uint64_t required = uint64_t(quantized.vEnd) * quantized.vEnd -
                              uint64_t(quantized.vStart) * quantized.vStart;
    const uint64_t available = 2ULL * shortMove.lookahead.accelerationPrim *
                               uint32_t(shortMove.stepsRemaining);
    assert(quantized.vStart==0 && quantized.vEnd==447);
    assert(required<=available && available==200000);
    assert(uint64_t(quantized.vEnd+1)*(quantized.vEnd+1)>available);
    // Mirror the same short segment at the queue tail: it must be
    // possible to brake from the backward-planned entry to its safe exit.
    queue.clear();
    for(unsigned n=0;n<10;++n) {
        predecessor=&preparePhysicalX(1600,8.0f);
        MotionPlanner::updateLookahead(queue);
        queue.publish(true);
    }
    PrintLine& braking=preparePhysicalX(1,72*0.1f);
    MotionPlanner::updateLookahead(queue);
    assert(braking.stepProfile.vStart==447 && braking.stepProfile.vEnd==0);
    const uint64_t brake=uint64_t(braking.stepProfile.vStart)*braking.stepProfile.vStart-
                         uint64_t(braking.stepProfile.vEnd)*braking.stepProfile.vEnd;
    assert(brake<=2ULL*braking.lookahead.accelerationPrim*uint32_t(braking.stepsRemaining));
    queue.clear();

    // Repeated actual-source append/retire across every ring slot. The
    // old admitted endpoints form a feasible lower envelope on append.
    // Check both the exact energy bound and immutable/previously
    // published joins, including independent safe floors at E transitions.
    uint32_t random=0x3201572;
    const auto nextRandom=[&]() {
        random^=random<<13;random^=random>>17;random^=random<<5;
        return random;
    };
    unsigned checked=0;
    for(bool advance:{false,true}) {
        Printer::extrusionOutput.setAdvanceEnabled(advance);
        for(unsigned n=0;n<5000;++n) {
            if(queue.count()==MoveQueue::capacity-1 || (queue.count() && nextRandom()%5==0)) {
                if(!queue.active())queue.activateFront();
                queue.retireFront();
                HAL::allowInterrupts();
            }
            if(queue.count()&&!queue.active())queue.activateFront()->fixStartAndEndSpeed();
            const uint8_t depth=queue.count();
            uint16_t oldStart[MoveQueue::capacity],oldEnd[MoveQueue::capacity];
            uint8_t oldFlags[MoveQueue::capacity];
            uint8_t index=queue.readIndex();
            for(unsigned i=0;i<depth;++i,MoveQueue::nextIndex(index)) {
                const auto& m=queue.slot(index);
                oldStart[i]=m.stepProfile.vStart;oldEnd[i]=m.stepProfile.vEnd;
                oldFlags[i]=m.joinFlags;
            }
            PrintLine& m=queue.writeSlot();
            m=PrintLine{};
            const int32_t count=1+(nextRandom()%4?nextRandom()%40:nextRandom()%3200);
            const int32_t signedCount=nextRandom()&1?count:-count;
            int32_t steps[4]={};
            switch(nextRandom()%8) {
            case 0:steps[X_AXIS]=signedCount;break;
            case 1:steps[Y_AXIS]=signedCount;break;
            case 2:steps[Z_AXIS]=signedCount;break;
            case 3:steps[E_AXIS]=signedCount;break;
            case 4:steps[X_AXIS]=signedCount;steps[E_AXIS]=count/3;break;
            case 5:steps[Y_AXIS]=signedCount;steps[E_AXIS]=-(count/3);break;
            case 6:steps[X_AXIS]=signedCount;steps[Y_AXIS]=count/2;break;
            default:steps[X_AXIS]=signedCount;steps[Z_AXIS]=count/4;steps[E_AXIS]=count/3;break;
            }
            float distance[4];
            for(uint8_t axis=0;axis<4;++axis) {
                m.setAxisSteps(axis,steps[axis]);
                distance[axis]=std::abs(steps[axis])*Printer::mmPerStep(axis);
            }
            m.setSegmentGeometry(distance);
            const float feed=2.0f+(nextRandom()%1000)*.1f;
            assert(MotionPlanner::prepareMove(m,distance,feed,queue));
            MotionPlanner::updateLookahead(queue);
            index=queue.readIndex();
            for(unsigned i=0;i<=depth;++i,MoveQueue::nextIndex(index)) {
                auto& planned = queue.slot(index);
                const auto& p=planned.stepProfile;
                assert(planned.isStepProfileReady()&&!planned.isBlocked());
                const uint64_t a=uint64_t(p.vStart)*p.vStart,b=uint64_t(p.vEnd)*p.vEnd;
                const uint64_t reach=2ULL*planned.lookahead.accelerationPrim*uint32_t(planned.stepsRemaining);
                assert(a<=reach && b<=reach);
                assert((a>b?a-b:b-a)<=reach);
                assert(p.vStart<=p.vMax&&p.vEnd<=p.vMax);
                if(i<depth) {
                    assert(p.vStart>=oldStart[i]&&p.vEnd>=oldEnd[i]);
                    assert(p.vStart==oldStart[i]);
                    if(i<2 || i+1<depth || (oldFlags[i]&FLAG_JOIN_END_FIXED))
                        assert(p.vEnd==oldEnd[i]);
                }
                if(i==depth)assert(!p.vEnd);
                ++checked;
            }
            queue.publish(true);
        }
        queue.clear();
    }
    assert(checked>100000);
    std::printf("lookahead append energy and fixed joins: %u exact profile checks\n",checked);
}

// Compare the real current planner with a fixture-only root substitution.
// No production selection, altered slot layout, or approximate energy root.
void fastRootComposition() {
    // Both exponent parities and every binary32 mantissa. Uniformly
    // biased table must reproduce the historical upper output exactly.
    for(uint32_t exponent:{126UL,127UL})for(uint32_t mantissa=0;mantissa<(1UL<<23);++mantissa) {
        const uint32_t bits=(exponent<<23)|mantissa;
        float input; std::memcpy(&input,&bits,4);
        const float got=fastGeometryUpperRoot(input), prior=shared98(input,true);
        uint32_t a,b; std::memcpy(&a,&got,4);std::memcpy(&b,&prior,4);
        assert(a==b);
    }
    for(uint32_t bits:{0UL,0x80000000UL,1UL,0x007fffffUL,0x7f800000UL,0xbf800000UL,0x7fc00000UL}) {
        float input; std::memcpy(&input,&bits,4);
        const float a=fastGeometryUpperRoot(input),b=shared98(input,true);
        assert((std::isnan(a)&&std::isnan(b)) || a==b);
    }
    std::printf("FastRoot98 upper-only: 16777216 parity/mantissa bit equivalences and exceptional values PASS\\n");
    uint32_t state=0x32003998;
    const auto next=[&]() { state^=state<<13;state^=state>>17;state^=state<<5;return state; };
    unsigned paired=0, changed=0, directChecked=0, joins=0, movingJoins=0, rejected=0;
    double maxDistanceError=0,maxRateError=0,maxJunctionDelta=0,maxFullSpeedError=0,maxTimeError=0;
    unsigned increases=0, increasesDepth3=0, directIncreases=0;
    uint16_t worstOld=0,worstNew=0;
    uint8_t worstDepth=0;
    bool worstDirect=false;
    struct Positive {
        unsigned count=0, absDelta=0, periodDrop=0, depthCount[24]={};
        uint16_t absOld=0,absNew=0,relOld=0,relNew=0;
        uint8_t absDepth=0,relDepth=0;
        double rel=0,path=0,axis[4]={},durationDrop=0;
    } positive[2];
    const auto rateDelta=[&](uint16_t oldRate,uint16_t newRate,uint8_t depth,bool direct,
                             uint32_t steps,float exactDistance,const float d[4],
                             uint32_t oldTime,uint32_t newTime) {
        const double error=std::abs(double(newRate)/oldRate-1);
        if(error>maxRateError) {
            maxRateError=error;worstOld=oldRate;worstNew=newRate;worstDepth=depth;worstDirect=direct;
        }
        if(newRate>oldRate) {
            auto& p=positive[direct];
            const unsigned delta=unsigned(newRate)-oldRate;
            ++p.count;++p.depthCount[depth];
            if(delta>p.absDelta) {
                p.absDelta=delta;p.absOld=oldRate;p.absNew=newRate;p.absDepth=depth;
            }
            if(error>p.rel) {
                p.rel=error;p.relOld=oldRate;p.relNew=newRate;p.relDepth=depth;
            }
            p.path=std::max(p.path,double(exactDistance)*delta/steps);
            for(unsigned axis=0;axis<4;++axis)
                p.axis[axis]=std::max(p.axis[axis],double(d[axis])*delta/steps);
            const unsigned periodOld=(F_CPU+oldRate-1)/oldRate;
            const unsigned periodNew=(F_CPU+newRate-1)/newRate;
            p.periodDrop=std::max(p.periodDrop,periodOld-periodNew);
            if(oldTime>newTime)
                p.durationDrop=std::max(p.durationDrop,double(oldTime-newTime)/oldTime);
            if(direct)++directIncreases;
            else {++increases;if(depth>=3)++increasesDepth3;}
        }
    };
    const auto geometry=[&](PrintLine& m,const int32_t steps[4],float d[4],bool fast) {
        m=PrintLine{};
        for(uint8_t a=0;a<4;++a) {
            m.setAxisSteps(a,steps[a]);
            d[a]=std::abs(steps[a])*Printer::mmPerStep(a);
        }
        m.setSegmentGeometry(d,fast);
    };
    const auto check=[&](const PrintLine& m) {
        const auto& p=m.stepProfile;
        const uint64_t reach=2ULL*m.lookahead.accelerationPrim*uint32_t(m.stepsRemaining);
        const uint64_t a=uint64_t(p.vStart)*p.vStart,b=uint64_t(p.vEnd)*p.vEnd;
        assert(p.vStart<=p.vMax && p.vEnd<=p.vMax);
        assert(a<=reach && b<=reach && (a>b?a-b:b-a)<=reach);
        const auto* caps=Printer::accelerationSteps(m.isEPositiveMove());
        for(uint8_t axis=0;axis<4;++axis)
            assert(uint64_t(m.lookahead.accelerationPrim)*m.delta[axis]<=uint64_t(caps[axis])*m.stepsRemaining);
    };
    for(unsigned n=0;n<20000;++n) {
        int32_t s[2][4];
        float f[2];
        for(unsigned j=0;j<2;++j) {
            const unsigned mask=1+next()%15;
            for(unsigned axis=0;axis<4;++axis) {
                const int32_t amount=1+(next()%4?next()%128:next()%3200);
                s[j][axis]=(mask&(1<<axis))?(next()&1?amount:-amount):0;
            }
            f[j]=0.5f+(next()%2000)*0.1f;
        }
        const uint8_t depth=next()%24;
        Extruder::current->advanceL=(next()&1)?0.0f:250.0f;
        PrintLine ref{},alt{};
        float d0[4],d1[4];
        geometry(ref,s[0],d0,false);geometry(alt,s[0],d1,true);
        assert(ref.primaryAxis==alt.primaryAxis && ref.dir==alt.dir && ref.stepsRemaining==alt.stepsRemaining);
        for(unsigned a=0;a<4;++a)assert(ref.delta[a]==alt.delta[a] && d0[a]==d1[a]);
        assert(alt.lookahead.distance>=ref.lookahead.distance);
        const double rel=double(alt.lookahead.distance)/ref.lookahead.distance-1;
        assert(rel<0.000367);
        maxDistanceError=std::max(maxDistanceError,rel);
        const bool ok0=MotionPlanner::prepareCheckedMove(ref,d0,f[0],depth);
        const bool ok1=MotionPlanner::prepareCheckedMove(alt,d1,f[0],depth);
        if(!ok0||!ok1) { ++rejected; continue; }
        assert(ref.lookahead.accelerationPrim==alt.lookahead.accelerationPrim);
        assert(ref.stepProfile.advanceL==alt.stepProfile.advanceL);
        // Independent axis interval ceilings, using the existing explicitly
        // truncated per-axis interval contract. Do not equate this with
        // sustainable interrupt service admission.
        for(unsigned axis=0;axis<4;++axis)if(alt.delta[axis]) {
            const float interval=d1[axis]*(float(F_CPU)/alt.stepsRemaining)/Printer::axisMaxFeedrate(axis);
            if(interval>=1)assert(alt.stepProfile.vMax<=F_CPU/uint32_t(interval));
        }
        PrintLine gated{}; float dg[4];
        geometry(gated,s[0],dg,depth>=MOVE_CACHE_LOW);
        assert(MotionPlanner::prepareCheckedMove(gated,dg,f[0],depth));
        assert(gated.stepProfile.vMax<=ref.stepProfile.vMax);
        assert(gated.timeInTicks>=ref.timeInTicks);
        if(depth<MOVE_CACHE_LOW)assert(gated.lookahead.distance==ref.lookahead.distance);
        ++paired;
        if(ref.stepProfile.vMax!=alt.stepProfile.vMax)++changed;
        rateDelta(ref.stepProfile.vMax,alt.stepProfile.vMax,depth,false,ref.stepsRemaining,
                  ref.lookahead.distance,d0,ref.timeInTicks,alt.timeInTicks);
        maxFullSpeedError=std::max(maxFullSpeedError,std::abs(double(alt.fullSpeed)/ref.fullSpeed-1));
        maxTimeError=std::max(maxTimeError,std::abs(double(alt.timeInTicks)/ref.timeInTicks-1));
        // Real two-slot lookahead, in both metric variants.
        uint16_t end[2]={}, start[2]={};
        for(bool fast:{false,true}) {
            MoveQueue q;
            // Two protected prefix slots ensure the real lookahead joins
            // the two tested moves rather than taking the empty-tail path.
            float ds[4];
            const int32_t prefix[4]={160,0,0,0};
            for(unsigned j=0;j<2;++j) {
                auto& m=q.writeSlot();
                geometry(m,prefix,ds,fast);
                assert(MotionPlanner::prepareMove(m,ds,10.0f,q));
                MotionPlanner::updateLookahead(q);
                q.publish(true);
            }
            for(unsigned j=0;j<2;++j) {
                auto& m=q.writeSlot();
                geometry(m,s[j],ds,fast);
                if(!MotionPlanner::prepareMove(m,ds,f[j],q))break;
                MotionPlanner::updateLookahead(q);
                q.publish(true);
            }
            if(q.count()!=4)continue;
            uint8_t i=q.readIndex();MoveQueue::nextIndex(i);MoveQueue::nextIndex(i);
            const auto& a=q.slot(i);
            MoveQueue::nextIndex(i);const auto& b=q.slot(i);
            check(a);check(b);
            end[fast]=a.stepProfile.vEnd;start[fast]=b.stepProfile.vStart;
            double jump[4];
            for(unsigned axis=0;axis<4;++axis) {
                const double mm=Printer::mmPerStep(axis);
                jump[axis]=std::abs(mm*(double(s[0][axis])*end[fast]/a.stepsRemaining-
                                        double(s[1][axis])*start[fast]/b.stepsRemaining));
            }
            // Quantized endpoint velocities. The actual continuation
            // transfer is separately covered by the linked queue replay.
            assert(jump[X_AXIS]+jump[Y_AXIS]<=Printer::xyJerkLimit()+1e-5);
            assert(jump[Z_AXIS]<=Printer::zJerkLimit()+1e-5);
            assert(jump[E_AXIS]<=Extruder::current->maxEJerk+1e-5);
            ++joins;
            if(end[fast] && start[fast])++movingJoins;
        }
        maxJunctionDelta=std::max(maxJunctionDelta,double(std::max(std::abs(int(end[0])-int(end[1])),
                                                                  std::abs(int(start[0])-int(start[1])))));
        // Ordinary direct planner uses a different time coordinate.
        if(n%8==0) {
            auto& m=PrintLine::direct;
            geometry(m,s[0],d0,false);
            const bool a=MotionPlanner::prepareCheckedMove(m,d0,f[0],depth);
            const auto v=m.stepProfile.vMax;
            const auto distance=m.lookahead.distance;
            const auto ticks=m.timeInTicks;
            const auto acceleration=m.lookahead.accelerationPrim;
            geometry(m,s[0],d0,true);
            const bool b=MotionPlanner::prepareCheckedMove(m,d0,f[0],depth);
            if(a&&b) {
                assert(acceleration==m.lookahead.accelerationPrim);
                rateDelta(v,m.stepProfile.vMax,depth,true,m.stepsRemaining,distance,d0,ticks,m.timeInTicks);
                ++directChecked;
            }
        }
    }
    assert(paired>19000 && joins>38000 && movingJoins>1000 && directChecked>2300);
    std::printf("FastRoot98 composition: %u paired, %u changed rates, %u direct, %u joins (%u moving), %u rejected; max relative distance %.9g, rate %.9g, junction step/s delta %.0f\n",
                paired,changed,directChecked,joins,movingJoins,rejected,maxDistanceError,maxRateError,maxJunctionDelta);
    std::printf("FastRoot98 quantization witness: %u->%u steps/s depth=%u direct=%u; increases queue=%u (depth>=3 %u), direct=%u; fullSpeed error %.9g time error %.9g\n",
                unsigned(worstOld),unsigned(worstNew),unsigned(worstDepth),unsigned(worstDirect),
                increases,increasesDepth3,directIncreases,maxFullSpeedError,maxTimeError);
    // The historical low-depth pacing term has negative slope at depth
    // 0/1. This raw upper-root experiment must report increases rather
    // than falsely equating a larger metric with a slower admitted rate.
    for(unsigned mode=0;mode<2;++mode) {
        const auto& p=positive[mode];
        assert(p.count==(mode?directIncreases:increases));
        std::printf("FastRoot98 positive %s: count=%u abs=%u (%u->%u depth=%u) rel=%.9g (%u->%u depth=%u) path=%.9g mm/s axes=%.9g,%.9g,%.9g,%.9g mm/s ceil-cruise-period-drop=%u ticks nominal-duration-drop=%.9g\n",
                    mode?"direct":"queue",p.count,p.absDelta,unsigned(p.absOld),unsigned(p.absNew),unsigned(p.absDepth),
                    p.rel,unsigned(p.relOld),unsigned(p.relNew),unsigned(p.relDepth),p.path,
                    p.axis[0],p.axis[1],p.axis[2],p.axis[3],p.periodDrop,p.durationDrop);
        std::printf("FastRoot98 positive depth histogram %s:",mode?"direct":"queue");
        for(unsigned n:p.depthCount)std::printf(" %u",n);
        std::printf("\n");
    }
    assert(increasesDepth3==0);
    // Continuous curved sequences. Hold actual mutable tail behind the
    // reserved prefix and retire only already published slots. Independent
    // signed geometry sums and energy/junction constraints, not just
    // aggregate path length or isolated random pairs.
    unsigned curvedSegments=0, curvedJoins=0;
    double curveTimeError=0;
    for(double radius:{1.35,10.0,100.0})for(double chord:{0.02,0.2,0.6}) {
        int32_t initial[4]={int32_t(std::lround(radius*Printer::stepsPerMm(X_AXIS))),0,0,0};
        double times[2]={};
        for(bool fast:{false,true}) {
            MoveQueue q;
            int32_t previous[4];std::copy(initial,initial+4,previous);
            int64_t total[4]={};
            for(unsigned n=1;n<=300;++n) {
                const double angle=n*chord/radius;
                int32_t target[4]={
                    int32_t(std::lround(radius*std::cos(angle)*Printer::stepsPerMm(X_AXIS))),
                    int32_t(std::lround(radius*std::sin(angle)*Printer::stepsPerMm(Y_AXIS))),
                    0,int32_t(std::lround(n*chord*.05*Printer::stepsPerMm(E_AXIS)))};
                int32_t delta[4];bool nonzero=false;
                for(unsigned a=0;a<4;++a){delta[a]=target[a]-previous[a];nonzero|=delta[a]!=0;}
                if(!nonzero)continue;
                if(q.count()==MoveQueue::capacity-1) {
                    if(!q.active())q.activateFront()->fixStartAndEndSpeed();
                    q.retireFront();HAL::allowInterrupts();
                }
                if(q.count()&&!q.active())q.activateFront()->fixStartAndEndSpeed();
                auto& m=q.writeSlot();float d[4];
                geometry(m,delta,d,fast);
                assert(MotionPlanner::prepareMove(m,d,100.0f,q));
                MotionPlanner::updateLookahead(q);check(m);
                for(unsigned a=0;a<4;++a) {
                    assert(m.delta[a]==std::abs(delta[a]));
                    total[a]+=m.isMoveOfAxis(a)?(m.isPositiveMoveOfAxis(a)?int64_t(m.delta[a]):-int64_t(m.delta[a])):0;
                    previous[a]=target[a];
                }
                times[fast]+=m.timeInTicks;
                if(q.count()>=3) {
                    uint8_t i=q.writeIndex();MoveQueue::previousIndex(i);
                    const auto& prior=q.slot(i);check(prior);
                    double jump[4];
                    for(unsigned a=0;a<4;++a) {
                        const double sign0=prior.isPositiveMoveOfAxis(a)?1:-1;
                        const double sign1=m.isPositiveMoveOfAxis(a)?1:-1;
                        jump[a]=Printer::mmPerStep(a)*std::abs(sign0*prior.delta[a]*prior.stepProfile.vEnd/prior.stepsRemaining-
                                    sign1*m.delta[a]*m.stepProfile.vStart/m.stepsRemaining);
                    }
                    assert(jump[X_AXIS]+jump[Y_AXIS]<=Printer::xyJerkLimit()+1e-5);
                    assert(jump[Z_AXIS]<=Printer::zJerkLimit()+1e-5);
                    assert(jump[E_AXIS]<=Extruder::current->maxEJerk+1e-5);
                    if(prior.stepProfile.vEnd && m.stepProfile.vStart)++curvedJoins;
                }
                q.publish(true);++curvedSegments;
            }
            for(unsigned a=0;a<4;++a)assert(total[a]==int64_t(previous[a])-initial[a]);
        }
        curveTimeError=std::max(curveTimeError,std::abs(times[1]/times[0]-1));
    }
    assert(curvedSegments>5000 && curvedJoins>1000);
    std::printf("FastRoot98 curves: %u segments, %u moving joins, exact signed planned sums; max nominal time delta %.9g\n",
                curvedSegments,curvedJoins,curveTimeError);
}

void plannerAccelerationLimits() {
    MoveQueue queue;
    const auto plan = [&](int32_t x, int32_t y, int32_t e, float requestedTicks) {
        PrintLine move{};
        move.setAxisSteps(X_AXIS, x);
        move.setAxisSteps(Y_AXIS, y);
        move.setAxisSteps(E_AXIS, e);
        const float distances[] = {
            x * Printer::mmPerStep(X_AXIS), y * Printer::mmPerStep(Y_AXIS), 0, e * Printer::mmPerStep(E_AXIS)
        };
        move.setSegmentGeometry(distances);
        const float feedrate = F_CPU * move.lookahead.distance / requestedTicks;
        assert(MotionPlanner::prepareMove(move, distances, feedrate, queue));
        assert(move.primaryAxis == X_AXIS);
        return move.lookahead.accelerationPrim;
    };

    Printer::maxTravelAccelerationStepsPerSquareSecond[X_AXIS] = 240000;
    Printer::maxTravelAccelerationStepsPerSquareSecond[Y_AXIS] = 40000;
    assert(plan(400, 200, 0, 410280) == 80000);

    // This axis allowance exceeds 32 bits before division.
    Printer::maxTravelAccelerationStepsPerSquareSecond[Y_AXIS] = 165000;
    assert(plan(38400, 32000, 0, 90000000) == 198000);

    // Printing uses a separate set of limits, including the active extruder.
    Printer::maxPrintAccelerationStepsPerSquareSecond[E_AXIS] = 5000;
    assert(plan(6400, 0, 3200, 3000000) == 10000);

    // The independent non-host policy still rejects the old signed
    // nominal duration overflow, while ordinary host motion is now
    // admitted by per-step interval without storing a total duration.
    const float saved=Printer::maxFeedrate[X_AXIS];
    const auto slowAxis = [&](float maximum, bool admitted) {
        Printer::maxFeedrate[X_AXIS]=maximum;
        PrintLine m{};
        m.setAxisSteps(X_AXIS,16000);
        const float distance[4]={16000*Printer::mmPerStep(X_AXIS),0,0,0};
        m.setSegmentGeometry(distance);
        const float feed=m.lookahead.distance; // initially exactly 1 s
        assert(MotionPlanner::prepareMove(m,distance,feed,queue)==admitted);
        const uint64_t ticks=uint64_t(distance[0]*(float(F_CPU)/16000)/maximum)*16000;
        assert(admitted==(ticks<=INT32_MAX));
        if(admitted)assert(m.timeInTicks==int32_t(ticks));
        assert(MotionPlanner::prepareCheckedMove(m,distance,feed,0,true));
        assert(m.timeInTicks==double(ticks));
        assert(m.stepProfile.vMax==F_CPU/(ticks/16000));
    };
    slowAxis(2.0f,true);
    slowAxis(0.5f,false);
    Printer::maxFeedrate[X_AXIS]=saved;
}

void hostStepDomain() {
    // All four physical primaries, including E-only and mixed motion.
    unsigned cases=0;
    for(uint8_t primary=0;primary<4;++primary)
    for(int32_t n:{1,2,134,135,16000,200000000})
    for(uint8_t depth:{0,1,2,9,10,23}) {
        PrintLine m{};
        m.setAxisSteps(primary,n);
        if(primary==X_AXIS && n>1) m.setAxisSteps(Y_AXIS,n/2);
        float d[4]={};
        for(uint8_t a=0;a<4;++a)d[a]=m.delta[a]*Printer::mmPerStep(a);
        m.setSegmentGeometry(d);
        const float floor=m.lookahead.distance/n;
        for(float feed:{std::numeric_limits<float>::denorm_min(),floor*.5f,
                        std::nextafter(floor,0.0f),floor,std::nextafter(floor,INFINITY),floor*2}) {
            assert(MotionPlanner::prepareCheckedMove(m,d,feed,depth,true));
            assert(m.stepProfile.vMax==(feed==floor*2 ? 2 : 1) ||
                   (feed==floor*2 && m.stepProfile.vMax==1)); // binary32 interval quantization
            assert(m.stepProfile.vMax && m.stepsRemaining==n);
            if(feed<=floor)assert(m.timeInTicks==double(F_CPU)*n);
            MoveQueue isolated{};
            auto& first = isolated.writeSlot();
            first = m;
            first.stepProfile.vStart = first.stepProfile.vEnd = 1;
            MotionPlanner::updateLookahead(isolated);
            assert(first.stepProfile.vStart == 0 && first.stepProfile.vEnd == 0);
            ++cases;
        }
        // No uplift in independent internal preparation.
        assert(!MotionPlanner::prepareCheckedMove(m,d,floor*.5f,depth,false));
    }
    PrintLine m{};
    m.setAxisSteps(X_AXIS,160);
    float d[4]={160*Printer::mmPerStep(X_AXIS),0,0,0};
    m.setSegmentGeometry(d);
    const float saved=Printer::maxFeedrate[X_AXIS];
    Printer::maxFeedrate[X_AXIS]=Printer::mmPerStep(X_AXIS)*.5f;
    // A hardware rate below 1 step/s must never be overridden.
    assert(!MotionPlanner::prepareCheckedMove(m,d,1,0,true));
    Printer::maxFeedrate[X_AXIS]=saved;
    m.abortAtEndstops=true;
    assert(!MotionPlanner::prepareCheckedMove(m,d,1,0,true));
    auto& direct=PrintLine::direct;
    direct=PrintLine{};
    direct.setAxisSteps(X_AXIS,160);direct.setSegmentGeometry(d);
    assert(!MotionPlanner::prepareCheckedMove(direct,d,1,0,true));
    assert(!MotionPlanner::prepareCheckedMove(direct,d,Printer::mmPerStep(X_AXIS)*.5f,0,false));
    std::printf("Host step domain: %u floor/adjacent/long-duration cases, internal and safety exemptions PASS\n",cases);
}

void shortMovePacing() {
    constexpr unsigned prefill = 12, segmentCount = 300;
    constexpr uint32_t sendPeriod = F_CPU / 200;
    // Forty bytes per line with 8N1 framing at the configured UART rate.
    constexpr uint32_t wireTicks = (uint64_t(F_CPU) * 40 * 10 + fixtureWireBaudrate - 1) / fixtureWireBaudrate;
    constexpr float radius = 1.35f, feedrate = 100.0f;
    for (const float chord : {0.2f, 0.6f}) {
        const double angle = 2 * std::asin(chord / (2 * radius));
        double referenceDistance = 0;
        for (const unsigned groupSize : {1U, 32U, 96U}) {
            MoveQueue queue;
            unsigned admitted = 0, retired = 0, stretched = 0, limitedJoins = 0;
            unsigned emptyGaps = 0, deferred = 0, speedJumps = 0;
            uint32_t now = 0, endOfMove = 0, emptyTicks = 0, longestGap = 0;
            uint32_t longestSlotInterval = 0, prefillTicks = 0;
            float lastFullSpeed = 0;
            double distance = 0;
            int32_t previous[4] = {static_cast<int32_t>(std::lround(radius * Printer::stepsPerMm(X_AXIS))), 0, 0, 0};

            const auto arrival = [&](unsigned segment) {
                const unsigned offset = segment - prefill;
                return offset / groupSize * groupSize * sendPeriod + (offset % groupSize + 1) * wireTicks;
            };
            const auto admitMove = [&] {
                const unsigned segment = admitted + 1;
                const int32_t target[4] = {
                    static_cast<int32_t>(std::lround(radius * std::cos(segment * angle) * Printer::stepsPerMm(X_AXIS))),
                    static_cast<int32_t>(std::lround(radius * std::sin(segment * angle) * Printer::stepsPerMm(Y_AXIS))),
                    0,
                    static_cast<int32_t>(std::lround(chord * segment * 0.05f * Printer::stepsPerMm(E_AXIS)))
                };

                PrintLine& move = queue.writeSlot();
                move = PrintLine{};
                float distances[4];
                for (uint8_t axis = 0; axis < 4; ++axis) {
                    const int32_t steps = target[axis] - previous[axis];
                    distances[axis] = std::abs(steps) * Printer::mmPerStep(axis);
                    move.setAxisSteps(axis, steps);
                    previous[axis] = target[axis];
                }
                move.setSegmentGeometry(distances);
                assert(move.isEPositiveMove() && move.isXOrYMove() && move.stepsRemaining);
                distance += move.lookahead.distance;
                assert(MotionPlanner::prepareMove(move, distances, feedrate, queue));
                const float requestedTicks = float(F_CPU) * move.lookahead.distance / feedrate;
                stretched += move.timeInTicks > requestedTicks + 1;
                if (admitted < prefill)
                    prefillTicks += move.timeInTicks;
                speedJumps += admitted >= prefill && std::abs(move.fullSpeed - lastFullSpeed) > 20.0f;
                lastFullSpeed = move.fullSpeed;
                MotionPlanner::updateLookahead(queue);
                if (queue.count()) {
                    uint8_t tail = queue.writeIndex();
                    MoveQueue::previousIndex(tail);
                    const PrintLine& previousMove = queue.slot(tail);
                    const float full = std::min(previousMove.fullSpeed, move.fullSpeed);
                    const uint16_t fullExit = MotionNumericDomain::quantizedProfileRate(
                        full, previousMove.lookahead.invFullSpeed, previousMove.stepProfile.vMax);
                    const uint16_t fullEntry = MotionNumericDomain::quantizedProfileRate(
                        full, move.lookahead.invFullSpeed, move.stepProfile.vMax);
                    limitedJoins += previousMove.stepProfile.vEnd > 0
                        && (previousMove.stepProfile.vEnd < fullExit || move.stepProfile.vStart < fullEntry);
                }
                queue.publish(true);
                ++admitted;
            };
            const auto moveDuration = [&](PrintLine move) {
                // Independent stationary-tail distance reference for
                // pacing only. Continuous linked handoff is a separate
                // gate; never call the retired queue time integrator.
                const uint64_t ceiling=uint64_t(move.stepProfile.vMax)*move.stepProfile.vMax;
                const uint64_t drop=2ULL*move.lookahead.accelerationPrim;
                uint64_t energy=0;
                uint32_t duration=0;
                while(move.stepsRemaining) {
                    const uint64_t end=std::min({ceiling,energy+drop,drop*uint32_t(--move.stepsRemaining)});
                    assert(energy<=end+drop);
                    uint32_t denom=uint32_t(std::sqrt(double(energy)))+uint32_t(std::sqrt(double(end)));
                    if(!denom)denom=uint32_t(std::sqrt(double(std::min(ceiling,drop/2))));
                    assert(denom);
                    const uint32_t period=(32000000UL+denom-1)/denom;
                    assert(period<=UINT32_MAX-duration);
                    duration+=period;
                    longestSlotInterval=std::max(longestSlotInterval,period);
                    energy=end;
                }
                assert(!energy);
                return duration;
            };

            // Start both schedules with the same already planned motion.
            while (admitted < prefill)
                admitMove();
            while (retired < segmentCount) {
                if (queue.active() && now == endOfMove) {
                    queue.retireFront();
                    HAL::allowInterrupts();
                    if (++retired == segmentCount)
                        break;
                }
                while (admitted < segmentCount && queue.count() < MoveQueue::capacity && arrival(admitted) <= now) {
                    deferred += arrival(admitted) < now;
                    admitMove();
                }
                if (!queue.active() && queue.count()) {
                    PrintLine& move = *queue.activateFront();
                    assert(move.isStepProfileReady() && !move.isBlocked());
                    move.fixStartAndEndSpeed();
                    endOfMove = now + moveDuration(move);
                }
                const uint32_t input = admitted < segmentCount && queue.count() < MoveQueue::capacity ? arrival(admitted) : UINT32_MAX;
                const uint32_t output = queue.active() ? endOfMove : UINT32_MAX;
                const uint32_t next = std::min(input, output);
                assert(next > now && next != UINT32_MAX);
                if (!queue.active()) {
                    const uint32_t gap = next - now;
                    ++emptyGaps;
                    emptyTicks += gap;
                    longestGap = std::max(longestGap, gap);
                }
                now = next;
            }
            assert(admitted == segmentCount && queue.count() == 0 && interruptsEnabled);
            if (groupSize == 1)
                referenceDistance = distance;
            else
                assert(distance == referenceDistance);
            std::printf("Stationary-tail distance short-move reference %.2f mm, group %u: %.2f mm/s, initial reserve %.2f ms, stretched %u/%u, limited joins %u, "
                        "speed jumps %u, empty gaps %u (%.2f ms total, %.2f ms max), "
                        "max slot interval %.2f ms, deferred %u\n",
                        chord, groupSize, distance * F_CPU / now, prefillTicks * 1000.0 / F_CPU,
                        stretched, segmentCount, limitedJoins, speedJumps,
                        emptyGaps, emptyTicks * 1000.0 / F_CPU, longestGap * 1000.0 / F_CPU,
                        longestSlotInterval * 1000.0 / F_CPU, deferred);
        }
    }
}

void directRamp() {
    PrintLine& move = PrintLine::direct;
    const int32_t steps[4] = {161, 0, 0, 0};
    const auto reserve = [&] {
        move = PrintLine{};
        InterruptProtectedBlock lock;
        PrintLine::reserveDirectMove(true);
    };

    reserve();
    PrintLine::prepareDirectMove(steps, true);
    assert(interruptsEnabled && move.task == DIRECT_PREPARED_STOPPABLE);
    assert(move.isStepProfileReady() && move.stepsRemaining == 161);
    assert(move.stepProfile.vStart == move.stepProfile.vEnd);
    const auto prepared=move.directProfile;
    assert(prepared.valid && prepared.drop==2*Printer::accelerationSteps(false)[X_AXIS]);
    assert(prepared.exitEnergy==uint32_t(move.stepProfile.vEnd)*move.stepProfile.vEnd);
    assert(prepared.ceiling==uint32_t(move.stepProfile.vMax)*move.stepProfile.vMax);
    assert(move.stepProfile.vEnd>0 && prepared.rise==prepared.drop); // Keep the legacy direct ramp.

    // Exercise real direct preparation for the guarded and ordinary alternatives.
    // Check the short guard at the same configured feedrate as ordinary X motion.
    const float testFeed=move.fullSpeed;
    for (float feed : {5.0f,30.0f}) {
        reserve();
        PrintLine::prepareDirectMove(steps,true,feed,GuardedStop::Normal,true);
        assert(move.task==DIRECT_PREPARED_STOPPABLE && move.directProfile.valid);
        assert(std::abs(move.fullSpeed-feed)<.01f);
        assert(move.stepProfile.vStart==0 && move.stepProfile.vEnd==0);
        const uint32_t expectedRise=4UL*move.stepProfile.vMax/3;
        assert(move.directProfile.rise==expectedRise && expectedRise<prepared.drop);
        assert(move.directProfile.exitEnergy==0 && move.directProfile.drop==prepared.drop);
    }
    reserve();
    interruptBeforeLock=1;
    onInterrupt=[] {
        InterruptProtectedBlock lock;
        PrintLine::abortDirectMoveForEmergency();
    };
    PrintLine::prepareDirectMove(steps,true,5,GuardedStop::Normal,true);
    assert(interruptBeforeLock==0 && !PrintLine::directMoveActive() && move.stepsRemaining==0);
    const int32_t oneStep[4] = {1,0,0,0};
    for (float feed : {0.0f, Printer::mmPerStep(X_AXIS)}) {
        reserve();
        PrintLine::prepareDirectMove(oneStep,true,feed,GuardedStop::Normal,true);
        assert(!PrintLine::directMoveActive() && move.stepsRemaining==0);
    }
    reserve();
    PrintLine::prepareDirectMove(oneStep,true,2*Printer::mmPerStep(X_AXIS),GuardedStop::Normal,true);
    assert(move.task==DIRECT_PREPARED_STOPPABLE && move.stepsRemaining==1);
    assert(move.stepProfile.vMax==2 && move.directProfile.exitEnergy==0);
    reserve();
    PrintLine::prepareDirectMove(steps, true, testFeed, GuardedStop::Distance);
    // M3028 uses the same prepared energy limits as ordinary direct
    // motion, with the caller's calibrated feed and full acceleration.
    assert(move.directProfile.valid && move.directProfile.rise==move.directProfile.drop);
    assert(move.directProfile.drop==2*Printer::accelerationSteps(false)[X_AXIS]);
    assert(move.directProfile.exitEnergy==uint32_t(move.stepProfile.vEnd)*move.stepProfile.vEnd);
    assert(move.directProfile.ceiling==uint32_t(move.stepProfile.vMax)*move.stepProfile.vMax);
    assert(std::abs(move.fullSpeed-testFeed)<.01f);
    // The short triangular profile and zero endpoint are checked on the
    // real armDirectStep path by stepClock(), not via the retired fitter.
    reserve();
    PrintLine::prepareDirectMove(steps,true,testFeed,GuardedStop::Distance);
    const auto initialRamp=move.directProfile;
    {
        InterruptProtectedBlock lock;
        PrintLine::stopDirectMove();
    }
    assert(move.task==DIRECT_PREPARED_CANCELLED && move.stepsRemaining==161);
    assert(move.directProfile.valid==initialRamp.valid && move.directProfile.rise==initialRamp.rise
        && move.directProfile.drop==initialRamp.drop && move.directProfile.exitEnergy==initialRamp.exitEnergy
        && move.directProfile.ceiling==initialRamp.ceiling && move.directProfile.horizon==initialRamp.horizon
        && move.directProfile.plateauTicks==initialRamp.plateauTicks);

    reserve();
    interruptBeforeLock = 1;
    onInterrupt = [] {
        assert(interruptsEnabled && PrintLine::hasStoppableDirectMove());
        InterruptProtectedBlock lock;
        PrintLine::stopDirectMove();
        assert(PrintLine::direct.task == DIRECT_PREPARING_STOPPED);
    };
    PrintLine::prepareDirectMove(steps, true);
    assert(interruptBeforeLock == 0 && interruptsEnabled);
    assert(move.task==DIRECT_PREPARED_CANCELLED && move.stepsRemaining==161);
    assert(move.directProfile.drop==prepared.drop && move.directProfile.horizon==prepared.horizon);

    reserve();
    PrintLine::prepareDirectMove(steps, true);
    {
        InterruptProtectedBlock lock;
        move.task = DIRECT_RUNNING_STOPPABLE;
        PrintLine::stopDirectMove();
        assert(move.task==DIRECT_RUNNING_STOPPABLE_STOPPING && PrintLine::hasStoppableDirectMove());
        assert(move.stepsRemaining==161 && move.directProfile.drop==prepared.drop);
        PrintLine::stopDirectMove();
        assert(move.stepsRemaining==161);
    }

    reserve();
    const int32_t noSteps[4] = {};
    PrintLine::prepareDirectMove(noSteps, true);
    assert(!PrintLine::directMoveActive() && move.stepsRemaining == 0);
}

// Dispatch the replay's runtime fixture to the same four specializations used
// by the firmware. Do not duplicate the limit decision or its state changes.
static bool replayCanStepXY(uint8_t axis, PrintLine* move, bool queued) {
    assert(axis == X_AXIS || axis == Y_AXIS);
    if (axis == X_AXIS)
        return queued ? canStepXY<X_AXIS, true>(move) : canStepXY<X_AXIS, false>(move);
    return queued ? canStepXY<Y_AXIS, true>(move) : canStepXY<Y_AXIS, false>(move);
}

void xyLimits() {
    // A diagonal Timer1 step carries both counters into a new high byte.
    // Arms at the first and second lock entry distinguish one coherent XY
    // snapshot from two individually safe reads.
    const auto carry = [] {
        Printer::xyMotion.advanceNominal(X_AXIS, 1);
        Printer::xyMotion.advanceNominal(Y_AXIS, -1);
        Printer::xyMotion.recordMotorStep(X_AXIS, 1);
    };
    for (unsigned at : {1U, 2U}) {
        auto& xy = Printer::xyMotion;
        xy.setNominalSteps(X_AXIS, 255);
        xy.setNominalSteps(Y_AXIS, 256);
        xy.setMotorSteps(X_AXIS, 255);
        onInterrupt = carry;
        interruptBeforeLock = at;
        const auto pair = xy.nominalSnapshot();
        assert(pair.x == (at == 1 ? 256 : 255));
        assert(pair.y == (at == 1 ? 255 : 256));
        assert(interruptBeforeLock == at - 1 && interruptsEnabled);
        assert(xy.motorSteps(X_AXIS) == 256 && !interruptBeforeLock);
        assert(xy.nominalSteps(Y_AXIS) == 255);
    }
    onInterrupt = nullptr;

    for (uint8_t axis = X_AXIS; axis <= Y_AXIS; ++axis) {
        const uint8_t positive = 17 << axis, negative = 16 << axis;
        PrintLine move;
        move.dir = positive;
        Printer::xyMaxHit[axis] = true;
        assert(!replayCanStepXY(axis, &move, true));
        assert(!replayCanStepXY(axis, &move, true));
        assert(Printer::xyMotion.queuedOvertravel(axis) == 2);

        move.dir = negative;
        assert(!replayCanStepXY(axis, &move, true));
        Printer::xyMaxHit[axis] = false;
        assert(!replayCanStepXY(axis, &move, true));
        assert(replayCanStepXY(axis, &move, true) && !Printer::xyMotion.queuedOvertravel(axis));

        Printer::xyMinHit[axis] = true;
        assert(!replayCanStepXY(axis, &move, true));
        assert(Printer::xyMotion.queuedOvertravel(axis) == -1);
        move.dir = positive;
        move.abortAtEndstops = true;
        assert(replayCanStepXY(axis, &move, false)); // A direct retreat leaves the queue's debt alone.
        assert(Printer::xyMotion.queuedOvertravel(axis) == -1);
        assert(!replayCanStepXY(axis, &move, true));
        assert(replayCanStepXY(axis, &move, true) && !Printer::xyMotion.queuedOvertravel(axis));

        move.dir = negative;
        move.abortAtEndstops = false;
        assert(!replayCanStepXY(axis, &move, true));
        move.abortAtEndstops = true;
        assert(!replayCanStepXY(axis, &move, true));
        assert(!move.isNegativeMoveOfAxis(axis) && !Printer::xyMotion.queuedOvertravel(axis));
        assert(Printer::stoppedDirectAxis != axis);

        move.dir = negative;
        assert(!replayCanStepXY(axis, &move, false));
        assert(!move.isNegativeMoveOfAxis(axis) && Printer::stoppedDirectAxis == axis);
        Printer::xyMinHit[axis] = false;

        auto& xy = Printer::xyMotion;
        xy.setNominalSteps(axis, 320);
        xy.setMotorSteps(axis, 319);
        xy.requestDirect(axis, -4);
        xy.recordMotorStep(axis, -1);
        xy.advanceDirect(axis, -1);
        assert(xy.nominalSteps(axis) == 320 && xy.motorSteps(axis) == 318);
        assert(xy.directPosition(axis).remaining() == -3);
        xy.stopDirect(axis);
        assert(xy.directPosition(axis).steps() == -1 && xy.directPosition(axis).remaining() == 0);
    }
}

void initializeOffsets() {
    planMove(256, true);
    Printer::zMotion.setNominalSteps(256);
    Printer::zMotion.setMotorReference(256 + Printer::directCurrentSteps[Z_AXIS]);
    Printer::zOffset.setManualMicrometers(50, zStepsPerMm);
    Printer::senseOffsetControl.setThresholdDigits(senseThreshold);
    assert(Printer::senseOffsetControl.publishStoredLimits(senseThreshold,SENSIBLE_PRESSURE_MAX_OFFSET));
    // Supplied initial physical clearance for the independent motion tests.
    // Learning cases below supply unique conversion events for every increment.
    const auto initial = Printer::zOffset.prepareSenseIncrement(initialClearance,
        SENSIBLE_PRESSURE_MAX_OFFSET, zStepsPerMm);
    {
        InterruptProtectedBlock lock;
        Printer::zOffset.applySenseIncrement(initial);
        Printer::senseOffsetControl.expectOffsetLocked(Printer::zOffset.effectiveSteps());
    }
    assert(Printer::zOffset.senseMicrometers() == initialClearance);
    sample(3 * senseThreshold, 10);
    sample(printingForce, 40);
}

int main(int argc, char** argv) {
    fixtureReference(g_offsetZCompensationSteps);
    Printer::zMotion.enableCompensation();
    Printer::zMotion.configureTravel(zStepsPerMm, Printer::axisLengthMm(Z_AXIS));
    assert(argc == 2);
    Printer::extrusionOutput.setStepInterval(15); // settled calibration in lifecycle fixture
    Printer::xyMotion.setNominalSteps(X_AXIS, 6400);
    Printer::xyMotion.setNominalSteps(Y_AXIS, 12800);
    const bool digitFlowReplay = !std::strcmp(argv[1], "digit-flow");
    if (!digitFlowReplay && std::strcmp(argv[1], "digit-zero") && std::strncmp(argv[1], "pressure-", 9))
        initializeOffsets();
    Printer::pause.restoreDefaultParking();
    if (std::strcmp(argv[1], "print-job"))
        Printer::printJob.admitPrintMotion();

    if (!std::strcmp(argv[1], "direct-stop-positive") || !std::strcmp(argv[1], "direct-stop-negative") || !std::strcmp(argv[1], "direct-stop-terminal")) {
        directStopTail(std::strcmp(argv[1], "direct-stop-negative")!=0, !std::strcmp(argv[1], "direct-stop-terminal"));
        return 0;
    }
    if (!std::strcmp(argv[1], "stop-drain-wait") || !std::strcmp(argv[1], "stop-drain-pause")) {
        stopDrainWaitHandoff(!std::strcmp(argv[1], "stop-drain-pause"));
        return 0;
    }
    if (!std::strcmp(argv[1], "controlled-stop")) {
        controlledPrintStop();
        return 0;
    }
    if (!std::strcmp(argv[1], "park"))
        parkAndResume();
    else if (!std::strcmp(argv[1], "panel-e-ownership"))
        panelExtrusionOwnership();
    else if (!std::strcmp(argv[1], "pause-manual-e"))
        manualExtrusionDuringPause(false);
    else if (!std::strcmp(argv[1], "pause-manual-e-advance"))
        manualExtrusionDuringPause(true);
    else if (!std::strcmp(argv[1], "short-pause"))
        pauseBetweenPolls();
    else if (!std::strcmp(argv[1], "interrupt"))
        interruptDuringLearning();
    else if (!std::strcmp(argv[1], "panel"))
        panelSequence();
    else if (!std::strcmp(argv[1], "return"))
        clippedReturn();
    else if (!std::strcmp(argv[1], "cu056-pause-maximum"))
        cu056PauseLimit(false, false);
    else if (!std::strcmp(argv[1], "cu056-pause-adjusted"))
        cu056PauseLimit(true, false);
    else if (!std::strcmp(argv[1], "cu056-pause-mixed"))
        cu056PauseLimit(false, true);
    else if (!std::strcmp(argv[1], "cu056-pause-mixed-adjusted"))
        cu056PauseLimit(true, true);
    else if (!std::strcmp(argv[1], "cu057-pause-target-lost"))
        cu057PauseTargetLost(false);
    else if (!std::strcmp(argv[1], "cu057-pause-after-ready-lost"))
        cu057PauseTargetLost(true);
#if NUM_EXTRUDER > 1
    else if (!std::strcmp(argv[1], "cu057-pause-simultaneous"))
        cu057PauseSimultaneous();
#endif
    else if (!std::strcmp(argv[1], "jog"))
        overlappingJog();
    else if (!std::strcmp(argv[1], "cancel"))
        cancelAndCleanup();
    else if (!std::strcmp(argv[1], "queue"))
        queuedPause();
    else if (!std::strcmp(argv[1], "home"))
        homeBetweenPrints();
    else if (!std::strcmp(argv[1], "layer-fade"))
        layerFadeAndZHop();
    else if (!std::strcmp(argv[1], "layer-scale"))
        layerScaleTransitions();
    else if (!std::strcmp(argv[1], "pre-layer-fade"))
        preLayerFade();
    else if (!std::strcmp(argv[1], "compensation-bounds"))
        compensationBoundaries();
    else if (digitFlowReplay)
        digitFlowSamples();
    else if (!std::strcmp(argv[1], "prime-complete"))
        primeFlowCleanup(0, 0);
    else if (!std::strcmp(argv[1], "prime-skip"))
        primeFlowCleanup(8, 0);
    else if (!std::strcmp(argv[1], "prime-abort"))
        primeFlowCleanup(0, 8);
    else if (!std::strcmp(argv[1], "prime-parameters"))
        primeParameters();
    else if (!std::strcmp(argv[1], "prime-coordinate-staging"))
        primeCoordinateStaging();
    else if (!std::strcmp(argv[1], "sense-window"))
        senseOffsetWindow();
    else if (!std::strcmp(argv[1], "sense-settings"))
        senseOffsetSettings();
    else if (!std::strcmp(argv[1], "sense-limit-interrupt"))
        senseOffsetLimitInterrupt();
    else if (!std::strcmp(argv[1], "pressure-pause"))
        pressurePause();
    else if (!std::strcmp(argv[1], "pressure-stop"))
        pressureStop();
    else if (!std::strcmp(argv[1], "pressure-frozen-z"))
        pressureWithFrozenZ();
    else if (!std::strcmp(argv[1], "digit-zero"))
        digitZero();
    else if (!std::strcmp(argv[1], "pressure-measurement"))
        pressureMeasurement();
    else if (!std::strcmp(argv[1], "extrusion-planning"))
        extrusionPlanning();
    else if (!std::strcmp(argv[1], "output-safety-lock"))
        outputSafetyLock();
    else if (!std::strcmp(argv[1], "gcode-target"))
        gcodeTarget();
    else if (!std::strcmp(argv[1], "automatic-compensation"))
        automaticCompensation();
    else if (!std::strcmp(argv[1], "scan-extrusion-admission"))
        scanExtrusionAdmission();
    else if (!std::strcmp(argv[1], "queued-transaction"))
        queuedTransaction();
    else if (!std::strcmp(argv[1], "queued-panel-jog"))
        queuedMoveAfterPanelJog();
    else if (!std::strcmp(argv[1], "wobble-target"))
        wobbleTarget();
    else if (!std::strcmp(argv[1], "cartesian-planning"))
        cartesianPlanning();
    else if (!std::strcmp(argv[1], "segment-geometry"))
        segmentGeometry();
    else if (!std::strcmp(argv[1], "move-queue"))
        moveQueue();
    else if (!std::strcmp(argv[1], "move-reserve"))
        moveReserve();
    else if (!std::strcmp(argv[1], "idle-status"))
        idleStatusTransitions();
    else if (!std::strcmp(argv[1], "print-job"))
        printJob();
    else if (!std::strcmp(argv[1], "queue-grid")) {
#include "task0044-stream.inc"
    }
    else if (!std::strcmp(argv[1], "substep-extrusion"))
        substepExtrusionJunctions();
    else if (!std::strcmp(argv[1], "advance-profile"))
        advanceProfileReport();
    else if (!std::strcmp(argv[1], "ecmp-stepping"))
        ecmpStepping();
    else if (!std::strcmp(argv[1], "advance-heater-expiry"))
        advanceHeaterExpiry();
    else if (!std::strcmp(argv[1], "advance-timer"))
        advanceTimer();
    else if (!std::strcmp(argv[1], "advance-mode"))
        advanceModeChange();
    else if (!std::strcmp(argv[1], "motion-wait"))
        motionWait();
    else if (!std::strcmp(argv[1], "advance-cancel"))
        advanceCancel();
    else if (!std::strcmp(argv[1], "pressure-advance-pause"))
        advancePauseWithPressureLimit();
    else if (!std::strcmp(argv[1], "advance-output"))
        finishAdvanceBeforeAndAfterOutput();
#if NUM_EXTRUDER > 1
    else if (!std::strcmp(argv[1], "dual-pause-off-hot"))
        dualPauseThermal(false, false);
    else if (!std::strcmp(argv[1], "dual-pause-both-hot"))
        dualPauseThermal(true, false);
    else if (!std::strcmp(argv[1], "dual-pause-heat-abort"))
        dualPauseThermal(true, true);
    else if (!std::strcmp(argv[1], "advance-tool"))
        advanceToolChange();
#endif
    else if (!std::strcmp(argv[1], "step-clock"))
        stepClock();
    else if (!std::strcmp(argv[1], "lookahead"))
        lookaheadMoves();
    else if (!std::strcmp(argv[1], "fast-root-composition"))
        fastRootComposition();
    else if (!std::strcmp(argv[1], "acceleration-limits"))
        plannerAccelerationLimits();
    else if (!std::strcmp(argv[1], "host-step-domain"))
        hostStepDomain();
    else if (!std::strcmp(argv[1], "short-move-pacing"))
        shortMovePacing();
    else if (!std::strcmp(argv[1], "direct-ramp"))
        directRamp();
    else if (!std::strcmp(argv[1], "xy-limits"))
        xyLimits();
    else
        return 1;
    std::printf("Print lifecycle replay passed (%s)\n", argv[1]);
}

