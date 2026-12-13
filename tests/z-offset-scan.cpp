// Standalone single-hotend fixture; settings layout now depends on fitted tools.
#define NUM_EXTRUDER 1
#include "Constants.h"
#include "ManualMotion.h"
#include "ScanSettings.h"
#include "ScanRandom.h"
#include "MotionNumericDomain.h"
#include "EepromZonePatch.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <initializer_list>
#include <string>
#include <utility>
#include <vector>
#include "CalibrationScan.h"
#include "BedCompensation.h"
#include "BedMesh.h"
#include "ZOffset.h"
#include "PressureMeasurement.h"
#include "scan-strain-gauge.h"

namespace {
using millis_t = uint32_t;
enum { COMPENSATION_MESH_MAX_X = 10, COMPENSATION_MESH_MAX_Y = 10 };
#include "RMathBounds.h"

int heatBedScanXStartMm = 15; // The settings replay also exercises a grid starting at X=0.
constexpr int heatBedScanYStartMm = 30, heatBedScanXEndMm = 5, heatBedScanYEndMm = 5;
constexpr millis_t expectedZOffsetScanRetryDelayMs = 1000;
#define PSTR(text) text
ScanDriftPlant drift;
#define UI_STATUS(text) drift.status(text)
#define UI_STATUS_UPD(text) drift.status(text)
constexpr char UI_TEXT_ZCALIB[] = "z calibrate", UI_TEXT_DO_MHIER_BED_SCAN[] = "scan";
constexpr char ui_text_heat_bed_zoffset_search_status[] = "status", ui_text_heat_bed_zoffset_fix_z1[] = "z1",
               ui_text_heat_bed_zoffset_fix_z2[] = "z2", ui_text_statusmsg[] = "message";

ScanSettings scanSettings = [] {
    ScanSettings settings(1.0f);
    settings.fastApproachSteps = -4;
    settings.slowRetreatSteps = 2;
    settings.fastRetreatSteps = 20;
    settings.maxTravelSteps = 600;
    return settings;
}();
uint8_t fixtureLast = 9;
struct {
    uint32_t messageReturnAt = 0;
    void scheduleMessageReturn(uint32_t deadline) { messageReturnAt = deadline; }
} uid;

unsigned homedZ = 0, homedXY = 0, reported = 0, positiveRetryRetreats = 0, loaded = 0, shutdowns = 0, serviced = 0;
unsigned saveAttempts = 0, saveErrors = 0, cmpEnables = 0, cmpDisables = 0, corrected = 0, pressureSamples = 0, tickCount = 0, negativeMoves = 0;
bool clearanceOverload = false, withdrewFromContact = false;
unsigned xyAtClearanceFault = 0;
bool injectNoise = false, injectDisconnection = false, injectOverload = false;
bool budgetPhysical=false, budgetCeiling=false;
int16_t budgetIdle=500;
int budgetPolarity=-1;
long budgetSlope=131072;
unsigned loadedReleaseMoves=0;
uint32_t lastUnstableAt = 0;
uint32_t lastMoveAt = 0, acceptedAt = 0;
bool moved = false, returningToZero = false;
ScanAbort abortedWith = ScanAbort::None;
bool meshAvailable = true, tinyFixture = false, failSave = false, lostHoming = false;
short seedDepth = -100;
void (*onHome)() = nullptr;
std::vector<std::pair<float, float>> probePoints;
std::vector<uint32_t> probeTimes;

bool injectPauseAtAdmission = false;
struct InterruptProtectedBlock { InterruptProtectedBlock(); };

namespace HAL {
uint32_t now = 0;
uint32_t timeInMilliseconds() { return now; }
}

unsigned xyMoveCount=0, failXYAt=0;
bool truncateXY=false;
// Lower-level homing/guarded-pulse replays cover the driver. Here inject each
// bad post-home ledger independently into the scanner's real first-lift admission.
bool thermalDuringSave = false;
const char* homeFault = "";
bool expectFirstLift = false;
unsigned firstLifts = 0;

namespace Printer {
ZOffset zOffset;
struct {
    int32_t steps[2]={};
    int32_t lastQueuedSteps(uint8_t axis) const { return steps[axis]; }
} cartesianPlanner;
int32_t xyMotor[2]={};
bool areAxisHomed() { return homedZ != 0 && !lostHoming; }
bool legacyJobRejected = false;
bool legacySimulationRejected() { return legacyJobRejected; }
void setFeedrate(float) { assert(false); }
void disableCMPnow() { ++cmpDisables; }
void disableCMPnow(bool wait) { assert(wait); }
void enableCMPnow() { assert(areAxisHomed()); ++cmpEnables; }
ScanStrainGauge strainGauge;
bool injectedFault = false;
struct { bool busy=false, blocked=false, completion=false; bool isIdle() const { return !busy && !blocked && !completion; } bool isBusy() const { return busy || completion; } bool commandsBlocked() const { return blocked; } bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked()const{return locked;} bool locked=false; } printJob;
struct { bool paused=false, servicing=false; bool isPaused() const { return paused; } bool blocksCalibration() const { return paused || servicing; } } pause;
struct { void cancel() {} void schedule(uint32_t) {} } idleStatus;
struct { void recordActivity(uint32_t) {} } inactivity;
struct {
    long position = 0, motor = 0, nominal = 0, correction = 0;
    bool cmp = false;
    long scanSteps() const { return position; }
    long motorSteps() const { return motor; }
    long nominalSteps() const { return nominal; }
    bool correctionCleared() const { return correction == 0; }
    bool compensationEnabled() const { return cmp; }
} zMotion;
float axisStepsPerMM[3] = {160, 160, 100};
float axisMMPerSteps[3] = {1.0f / 160, 1.0f / 160, 1.0f / 100};
float homingFeedrate[3] = {60, 60, 5};
float stepsPerMm(uint8_t axis) { return axisStepsPerMM[axis]; }
float axisLengthMm(uint8_t) { return 100; }
float mmPerStep(uint8_t axis) { return axisMMPerSteps[axis]; }
float axisHomingFeedrate(uint8_t axis) { return homingFeedrate[axis]; }
bool isZMinEndstopHit() { return std::strcmp(homeFault, "switch"); }
bool homeAxis(bool x, bool y, bool z) {
    assert(y);
    if (onHome)
        onHome();
    if (x) cartesianPlanner.steps[X_AXIS] = xyMotor[X_AXIS] = 0;
    if (y) cartesianPlanner.steps[Y_AXIS] = xyMotor[Y_AXIS] = 0;
    if (z) {
        assert(x);
        ++homedZ;
        zMotion.position = !std::strcmp(homeFault, "scan") ? -11 : 0;
        zMotion.motor = !std::strcmp(homeFault, "motor") ? 17 : 0;
        zMotion.nominal = !std::strcmp(homeFault, "nominal") ? 29 : 0;
        zMotion.correction = !std::strcmp(homeFault, "correction") ? -13 : 0;
        zMotion.cmp = !std::strcmp(homeFault, "cmp");
        expectFirstLift = homedZ == 1 && !*homeFault;
    } else {
        ++homedXY;
        returningToZero = true;
    }
    return std::strcmp(homeFault, "refused");
}
bool queueRelativeMMCoordinates(float x, float y, float z, float e, float feedrate, bool wait, QueueMoveMode mode, uint16_t xyAccelerationLimit = 0) {
    assert(feedrate > 0 && feedrate <= 40 && xyAccelerationLimit == 500);
    assert(wait && mode == QueueMoveMode::StopAtEndstop && !e && !z);
    const bool fail=++xyMoveCount==failXYAt;
    if(fail&&!truncateXY) return false;
    probePoints.emplace_back(x, y);
    probeTimes.push_back(HAL::now);
    const int32_t dx=std::lround(x*stepsPerMm(X_AXIS)),dy=std::lround(y*stepsPerMm(Y_AXIS));
    cartesianPlanner.steps[X_AXIS]+=dx;cartesianPlanner.steps[Y_AXIS]+=dy;
    xyMotor[X_AXIS]+=dx;xyMotor[Y_AXIS]+=dy;
    if(fail) { if(dx) xyMotor[X_AXIS]-=dx>0?1:-1; else xyMotor[Y_AXIS]-=dy>0?1:-1; }
    return true;
}
void disableAllSteppersNow() { ++shutdowns; }
}

InterruptProtectedBlock::InterruptProtectedBlock() {
    // Simulate Timer1 publishing a pause just before the scan takes its
    // admission lock, after the optimistic initial phase check.
    if (injectPauseAtAdmission) {
        injectPauseAtAdmission = false;
        Printer::pause.paused = true;
    }
}

constexpr int Calibrating = 1;
namespace GCodeInput {
void keepAlive(int state) {
    assert(state == Calibrating);
    ++serviced;
}
}
namespace RMath {
using std::min;
using std::max;
}
namespace Com {
constexpr char tUnknownCommand[] = "unknown command";
// Host-only transcript capture; real AVR number/CRLF formatting is checked
// by communication-format/host-messages, not by this modeled serial sink.
std::string pending;
std::vector<std::string> transcript;
struct Correction { float millimeters; uint8_t precision; };
std::vector<Correction> corrections;
void printF(const char* text) { pending += text; }
template<class T> void printF(const char* text, T value) {
    pending += text;
    pending += std::to_string(value);
}
void printF(const char* text, float value, uint8_t digits = 2) {
    char buffer[64];
    const int n = std::snprintf(buffer, sizeof(buffer), "%.*f", int(digits), double(value));
    assert(n >= 0 && unsigned(n) < sizeof(buffer));
    pending += text;
    pending += buffer;
}
void printFLN(const char* text) {
    printF(text);
    transcript.push_back(pending);
    pending.clear();
}
template<class T> void printFLN(const char* text, T value) {
    printF(text, value);
    printFLN("");
}
void printFLN(const char* text, float value, uint8_t digits = 2) {
    if (!std::strcmp(text, "Z correction [mm]: "))
        corrections.push_back({value, digits});
    printF(text, value, digits);
    printFLN("");
}
void printErrorFLN(const char* text) {
    printF("Error:");
    printFLN(text);
}
void expect(std::initializer_list<std::string> expected) {
    assert(pending.empty());
    assert(transcript == std::vector<std::string>(expected));
    transcript.clear();
}
unsigned count(const char* text) {
    return unsigned(std::count(transcript.begin(), transcript.end(), text));
}
}

void showAbortScanReason(const char*, ScanAbort reason) { abortedWith = reason; }
void showMyPage(const char* first, const char* second, const char* third, const char* fourth) {
    assert(first == ui_text_heat_bed_zoffset_search_status && second == ui_text_heat_bed_zoffset_fix_z1);
    assert(third == ui_text_heat_bed_zoffset_fix_z2 && fourth == ui_text_statusmsg);
}
constexpr char ui_text_mesh_save_failed[] = "Mesh save failed";
void showError(const char*, const char* message) { assert(message == ui_text_mesh_save_failed); ++saveErrors; }
static bool eMotorPowered = true, oldOutputsDrained = false;
bool moveZ(long steps) {
    if (expectFirstLift) {
        expectFirstLift = false;
        if (abortedWith == ScanAbort::None) {
            assert(Printer::zMotion.scanSteps() == 0 && Printer::zMotion.motorSteps() == 0);
            assert(steps == long(Printer::stepsPerMm(Z_AXIS) * scanSettings.startLiftMm));
            ++firstLifts;
        }
    }
    if (clearanceOverload && steps > 0 && Printer::zMotion.scanSteps() < -122.5)
        withdrewFromContact = true;
    if (steps < 0 && !returningToZero) {
        assert(!eMotorPowered);
        assert(!Printer::strainGauge.disconnected && (!injectOverload || !negativeMoves));
        assert(!moved || static_cast<int32_t>(acceptedAt - lastMoveAt) > 0);
        drift.approach(HAL::now);
        ++negativeMoves;
        if (injectDisconnection)
            Printer::strainGauge.disconnected = true;
    } else if (!returningToZero && injectNoise && steps == scanSettings.fastRetreatSteps) {
        assert(HAL::now - lastUnstableAt >= expectedZOffsetScanRetryDelayMs);
        ++positiveRetryRetreats;
    }
    if (budgetPhysical && steps > 0 && Printer::zMotion.scanSteps() < -1600) {
        assert(static_cast<int32_t>(acceptedAt - lastMoveAt) > scanSettings.slowStepDelayMs);
        ++loadedReleaseMoves;
    }
    returningToZero = false;
    lastMoveAt = HAL::now;
    moved = true;
    Printer::zMotion.position += steps;
    return true;
}
void updateDigitCompensation(int16_t) {
    acceptedAt = Printer::strainGauge.latestStart();
    if (++pressureSamples <= 10 && injectNoise)
        lastUnstableAt = HAL::now;
}
int16_t probeDigits() {
    if (clearanceOverload && withdrewFromContact &&
        Printer::zMotion.scanSteps() >= -122.5 + scanSettings.fastRetreatSteps) {
        if (!xyAtClearanceFault) xyAtClearanceFault = xyMoveCount;
        return -10000;
    }
    if (budgetCeiling) return negativeMoves ? int16_t(budgetIdle + budgetPolarity * 8000) : budgetIdle;
    if (budgetPhysical) {
        const long displacement=std::max(0L,-1600L-Printer::zMotion.scanSteps());
        const long load=(displacement*budgetSlope+1279)/1280;
        const long value=budgetIdle+budgetPolarity*load;
        assert(load<=8000 && std::abs(value)<10000);
        return int16_t(value);
    }
    if (injectOverload && negativeMoves)
        return -10000;
    if (injectNoise && pressureSamples > 0 && pressureSamples < 10)
        return Printer::strainGauge.conversionsStarted() % 2 ? 700 : 500;
    if (drift.mode == ScanDriftPlant::Mode::RawSpike && drift.baseline(HAL::now) == 10000)
        return 10000;
    return int16_t(drift.baseline(HAL::now) -
        std::lround(std::max(0.0, -122.5 - Printer::zMotion.scanSteps()) * 1000));
}
namespace ZScrewAdjustment {
unsigned captures = 0;
long measuredTop = 0;
void capture(long top, long relief, uint16_t reach) {
    assert(relief == 75 && reach == scanSettings.maxTravelSteps);
    measuredTop = top;
    ++captures;
}
void report() {
    assert(Printer::zMotion.scanSteps() == 0 && captures == 1);
    assert(measuredTop == (budgetPhysical ? -1600 : -123));
    ++reported;
}
}
} // namespace

namespace EEPROM {
bool outputsAdmitted = true;
bool settingsReady() { return outputsAdmitted && !Printer::injectedFault; }
unsigned pointWrites = 0;
using EepromZones::Field;
using EepromZones::Patch;
std::vector<Patch> pointEdits;
void persist(const Patch* edits, uint8_t count) {
    ++pointWrites;
    pointEdits.assign(edits, edits + count);
}
void storeScanPoint(uint8_t x, uint8_t y, bool saveX, bool saveY);
}
#include "zos-store-point-firmware.inc"
namespace PrintLine {
bool hasLines() { return false; }
bool directMoveActive() { return false; }
int32_t guardedAxisPosition(uint8_t axis) { return Printer::xyMotor[axis]; }
}
#include "scan-pressure-firmware.inc"
#include "BedMeshState.h"
#include "BedMeshInterpolation.h"

namespace {
WorkingBedMesh workingMesh{}, storedMesh{};
long getZMeshDepth_CurrentXY() {
    assert(!probePoints.empty());
    const long fitted = budgetPhysical ? -1600 : -123;
    assert(Printer::zMotion.scanSteps() >= fitted + scanSettings.fastRetreatSteps);
    assert(static_cast<int32_t>(acceptedAt - lastMoveAt) > scanSettings.slowStepDelayMs);
    const auto point = probePoints.back();
    // Exercise the real bilinear interpolation at executed nominal XY.
    return workingMesh.depthAt(std::lround(point.first * Printer::stepsPerMm(X_AXIS)),
                                 std::lround(point.second * Printer::stepsPerMm(Y_AXIS)));
}
}

bool WorkingBedMesh::selectSlot(char slot) { slot_ = slot; return true; }
uint8_t activeBedMeshSlot() { return workingMesh.activeSlot(); }
long bedMeshHighestZSteps() { return workingMesh.highestZSteps(); }
short bedMeshLowestZSteps() { return workingMesh.lowestZSteps(); }
bool WorkingBedMesh::loadSector(unsigned int address, bool) {
    assert(address == BedMeshProfile::slotAddress(1));
    ++loaded;
    if (!meshAvailable) return false;
    if (storedMesh.available()) {
        *this = storedMesh;
        int32_t fine;
        assert(BedMeshProfile::stepsToFine(highestZSteps(),Printer::stepsPerMm(Z_AXIS),fine));
        assert(Printer::zOffset.setPersistentOffset({fine,0},0,Printer::stepsPerMm(Z_AXIS)));
        return true;
    }
    beginScanGrid();
    for (unsigned x = 1; x <= fixtureLast; ++x) {
        recordScanColumn(x, x == 1 ? 0 : x == fixtureLast ? 100 : tinyFixture ? 40 : x * 10);
        for (unsigned y = 1; y <= fixtureLast; ++y)
            recordScanPoint(x, y, y == 1 ? 0 : y == fixtureLast ? 100 : tinyFixture ? 50 : y * 10 + 10, x == 1 && y == 1 ? seedDepth - 75 : seedDepth);
    }
    normalizeRawGrid();
    publishVerifiedGeometry(1);
    int32_t fine;
    assert(BedMeshProfile::stepsToFine(highestZSteps(),Printer::stepsPerMm(Z_AXIS),fine));
    assert(Printer::zOffset.setPersistentOffset({fine,0},0,Printer::stepsPerMm(Z_AXIS)));
    storedMesh = *this;
    return true;
}
bool WorkingBedMesh::reload() {
    Printer::disableCMPnow(true);
    if(slot_ && loadSector(activeAddress(),false)) return true;
    clearWorking();
    return false;
}
bool WorkingBedMesh::saveProfileOffset(const BedMeshProfile::Offset& offset,int16_t sense) {
    assert(homedXY==1 && Printer::zMotion.scanSteps()==0);
    const auto before=Printer::zOffset.persistentOffset();
    if (before.referenceFine==offset.referenceFine && before.manualMicrometers==offset.manualMicrometers)
        return Printer::zOffset.setPersistentOffset(offset,sense,Printer::stepsPerMm(Z_AXIS));
    ++saveAttempts;
    if (thermalDuringSave) {
        Printer::printJob.locked = Printer::printJob.blocked = true;
        clearWorking();
        return false;
    }
    if (failSave) {
        Printer::injectedFault=true;
        clearWorking();
        return false;
    }
    int32_t reference;
    assert(referenceFits(offset.referenceFine,reference));
    assert(Printer::zOffset.setPersistentOffset(offset,sense,Printer::stepsPerMm(Z_AXIS)));
    referenceZSteps_=int16_t(reference);
    storedMesh = *this;
    ++corrected;
    return true;
}
#include "bed-mesh-scan-firmware.inc"

#include "scan-home-firmware.inc"

const ScanSettings& Calibration::probeSettings() { return scanSettings; }
void Calibration::refreshScanGeometry() {}
bool Calibration::moveZ(int32_t steps, bool) { return ::moveZ(steps); }
void Calibration::showAbortScanReason(const char* text, ScanAbort reason) {
    ::showAbortScanReason(text, reason);
}

bool isAnyScanRunning();

#include "DiagnosticHistory.h"
namespace DiagnosticHistory {
void recordScan(ScanAbort,ScanKind){}
}
namespace Commands {
enum class MotionWait { AllOutputs };
enum class PauseWait { Cancel };
bool waitForMotion(MotionWait motion, PauseWait pause) {
    assert(motion == MotionWait::AllOutputs && pause == PauseWait::Cancel);
    oldOutputsDrained = true;
    return true;
}
}
namespace Extruder {
void disableAllExtruders() { assert(oldOutputsDrained); eMotorPowered = false; }
void selectExtruderById(int, bool) { assert(false); }
}
#include "z-offset-scan-firmware.inc"

struct {
    bool active = false;
    unsigned requests = 0;
    void startOrCancel() {
        ++requests;
        active = !active;
    }
} heatBedScan;
bool heatBedScanRunning() { return heatBedScan.active; }
void Calibration::tickHeatBedScan() { assert(false); }
void Calibration::discardHeatBedScan() {}
void Calibration::tickZOffsetScan() { zOffsetScan.tick(); }
void Calibration::discardZOffsetScan() { zOffsetScan.discard(); }

#include "hbs-admission-firmware.inc"
#include "scan-dispatch-firmware.inc"

// Exercise the real command handler with the decoded parameter interface.
struct GCode {
    int M = 3900;
    int T = 0;
    float X = 2, Y = 3;
    float F = 0;
    long S = 50;
    bool r = false, p = false;
    bool x = true, y = true, s = true;
    bool hasG() const { return false; }
    bool hasM() const { return true; }
    bool hasT() const { return false; }
    bool hasF() const { return false; }
    bool hasR() const { return r; }
    bool hasP() const { return p; }
    bool hasX() const { return x; }
    bool hasY() const { return y; }
    bool hasS() const { return s; }
    void printCommand() { assert(false); }
};
namespace Commands {
void executeGCode(GCode* command);
void checkForPeriodicalActions(int) { assert(false); }
}
#include "zos-command-firmware.inc"

namespace GCodeCommands {
bool rejectLegacySimulation(GCode*) { return false; }
void reportRejectedJob(const char*) {}
void dispatchMotion(GCode*) { assert(false); }
}
#include "zos-host-dispatch-firmware.inc"

static void checkRejectedScanPoint(bool badX) {
    assert(BedMesh::reloadActive());
    GCode seed;
    seed.M = 3901;
    seed.X = 4;
    seed.Y = 6;
    seed.S = 75;
    Commands::executeGCode(&seed);
    Com::expect({"M3900/M3901 X:4 Y:6 S:0.75"});
    const auto before = zOffsetScan.settings();
    assert(before.point.x == 4 && before.point.y == 6 && before.learningRate == 0.75f);
    assert(EEPROM::pointWrites == 1);
    EEPROM::pointEdits.clear();

    // With both axes marked present a bad Y must also roll back the valid X.
    const float belowZero = std::nextafter(0.0f, -1.0f);
    for (int command : {3901, 3900}) {
        for (float value : {badX ? 256.0f : -1.0f, badX ? -1.0f : 256.0f, -0.5f, belowZero,
                            std::nextafter(256.0f, 257.0f), 1e30f, -1e30f,
                            NAN, -NAN, std::numeric_limits<float>::signaling_NaN(), INFINITY, -INFINITY}) {
            for (bool withOtherAxis : {false, true}) {
                GCode code;
                code.M = command;
                code.x = badX || withOtherAxis;
                code.y = !badX || withOtherAxis;
                code.X = badX ? value : 7;
                code.Y = badX ? 3 : value;
                code.S = 10;
                Commands::executeGCode(&code);
                Com::expect({"M3900/M3901: Invalid settings; use X/Y mesh indices and S (0..100%)."});
                const auto after = zOffsetScan.settings();
                assert(after.point.x == before.point.x && after.point.y == before.point.y);
                assert(after.learningRate == before.learningRate);
                assert(EEPROM::pointWrites == 1 && EEPROM::pointEdits.empty());
                assert(!isAnyScanRunning() && !Calibration::zOffsetHostCommandPending());
                assert(!homedZ && !homedXY && !xyMoveCount && !moved && !oldOutputsDrained);
            }
        }
    }
}

static void checkValidScanPoints() {
    using EepromZones::Field;
    assert(BedMesh::reloadActive());
    assert(BedMesh::maxIndex(X_AXIS) == 9 && BedMesh::maxIndex(Y_AXIS) == 9);
    // The low word 0x5555 gives independent spread samples X=255 and Y=0.
    HAL::now = 0x5555;
    auto check = [](GCode code, uint8_t expectedX, uint8_t expectedY, float expectedRate) {
        const auto writes = EEPROM::pointWrites;
        EEPROM::pointEdits.clear();
        Commands::executeGCode(&code);
        assert(expectedRate == 0.25f || expectedRate == 0.5f);
        Com::expect({"M3900/M3901 X:" + std::to_string(expectedX) + " Y:" +
            std::to_string(expectedY) + (expectedRate == 0.25f ? " S:0.25" : " S:0.50")});
        const auto result = zOffsetScan.settings();
        assert(result.point.x == expectedX && result.point.y == expectedY);
        assert(result.learningRate == expectedRate);
        assert(EEPROM::pointWrites == writes + unsigned(code.x || code.y));
        assert(EEPROM::pointEdits.size() == unsigned(code.x) + unsigned(code.y));
        unsigned i = 0;
        const auto checkByte = [&](Field field, uint8_t value) {
            const auto& edit = EEPROM::pointEdits.at(i++);
            assert(edit.pos == EepromZones::address(field) && edit.width == 1 && edit.bits == value);
        };
        if (code.x) checkByte(Field::F_RF_MOD_ZOS_SCAN_POINT_X, expectedX);
        if (code.y) checkByte(Field::F_RF_MOD_ZOS_SCAN_POINT_Y, expectedY);
        assert(zOffsetScan.active() == (code.M == 3900));
        assert(Calibration::zOffsetHostCommandPending() == (code.M == 3900));
    };

    GCode code;
    code.M = 3901;
    code.X = 4.75f; code.Y = 6.25f; code.S = 25;
    check(code, 4, 6, 0.25f);
    code.s = false;
    code.X = -0.0f; code.Y = 0.0f;
    check(code, 8, 2, 0.25f);
    code.y = false; code.Y = NAN;
    code.X = std::nextafter(1.0f, 0.0f);
    check(code, 8, 2, 0.25f); // Truncation to zero selects the spread point.
    code.X = std::nextafter(0.0f, 1.0f);
    check(code, 8, 2, 0.25f);
    code.X = 1.0f;
    check(code, 2, 2, 0.25f); // Skip the initial dummy mesh line.
    code.x = false; code.X = NAN; code.y = true;
    code.Y = 255.0f;
    check(code, 2, 8, 0.25f);
    code.y = false; code.Y = NAN; code.s = true; code.S = 50;
    check(code, 2, 8, 0.5f);
    heatBedScanXStartMm = 0;
    code.x = code.y = true; code.X = code.Y = 1;
    check(code, 2, 2, 0.5f); // Real X=0 is outside the 1mm probe safety margin.
    code.X = std::nextafter(256.0f, 0.0f); code.Y = 5.5f;
    code.M = 3900;
    check(code, 8, 5, 0.5f);
}

static void checkEepromScanAdmission() {
    using Commands::executeGCode;
    assert(BedMesh::reloadActive() && bedMeshAvailable());
    Printer::zMotion.cmp = true;
    const auto initial = zOffsetScan.settings();

    const auto unchanged = [&] {
        assert(zOffsetScan.settings().point.x == initial.point.x);
        assert(zOffsetScan.settings().point.y == initial.point.y);
        assert(zOffsetScan.settings().learningRate == initial.learningRate);
        assert(EEPROM::pointWrites == 0);
    };
    const auto checkPendingState = [&] {
        for (unsigned tick = 0; tick < 100; ++tick) {
            assert(!isAnyScanRunning() && !Calibration::zOffsetHostCommandPending());
            handleScanWorkTasks(true);
        }
        assert(Printer::zMotion.cmp && cmpDisables == 0 && cmpEnables == 0 && eMotorPowered);
        assert(!homedZ && !homedXY && !moved && !xyMoveCount && !shutdowns && !oldOutputsDrained);
        unchanged();
    };

    EEPROM::outputsAdmitted = false;
    startZOScan(); // Same entry used by the panel.
    checkPendingState();
    GCode command;
    executeGCode(&command); // M3900 with valid parameters and mesh.
    checkPendingState();
    command.M = 3901;
    executeGCode(&command);
    checkPendingState();
    assert(!EEPROM::settingsReady());

    // Model successful confirmation from the EEPROM owner.
    EEPROM::outputsAdmitted = true;
    assert(EEPROM::settingsReady());
    startHeatBedScan();
    assert(heatBedScanRunning() && heatBedScan.requests == 1);
    startZOScan();
    command.M = 3900;
    executeGCode(&command);
    assert(!zOffsetScan.active() && heatBedScanRunning() && cmpDisables == 0);
    unchanged();
    startHeatBedScan();
    assert(!heatBedScanRunning() && heatBedScan.requests == 2);

    startZOScan();
    assert(zOffsetScan.active() && cmpDisables == 1);
    assert(!Calibration::zOffsetHostCommandPending());
    startHeatBedScan();
    assert(!heatBedScanRunning() && heatBedScan.requests == 2);
    EEPROM::outputsAdmitted = false;
    startZOScan();
    assert(Calibration::scanSession.takeAbort() == ScanAbort::Canceled);
    Calibration::discardZOffsetScan();

    EEPROM::outputsAdmitted = true;
    startZOScan(); // A menu start leaves the host command loop free to dispatch.
    assert(zOffsetScan.active() && cmpDisables == 2);
    assert(!Calibration::zOffsetHostCommandPending());
    GCode repeated;
    repeated.X = 4;
    repeated.Y = 5;
    repeated.S = 25;
    repeated.M = 3901;
    const auto rejectedRepeat = [&] {
        executeGCode(&repeated);
        assert(zOffsetScan.active() && !Calibration::scanSession.aborting());
        unchanged();
    };
    rejectedRepeat();
    repeated.M = 3900;
    rejectedRepeat();
    EEPROM::outputsAdmitted = false;
    rejectedRepeat();
    EEPROM::outputsAdmitted = true;
    Printer::printJob.locked = true;
    rejectedRepeat();
    Printer::printJob.locked = false;
    Printer::legacyJobRejected = true;
    rejectedRepeat();
    Printer::legacyJobRejected = false;
    repeated.r = true;
    rejectedRepeat();
    repeated.r = false;
    repeated.p = true;
    rejectedRepeat();
    repeated.p = false;
    repeated.S = 101;
    rejectedRepeat();

    repeated.S = 25;
    rejectedRepeat();
    EEPROM::outputsAdmitted = false;
    startZOScan();
    assert(Calibration::scanSession.takeAbort() == ScanAbort::Canceled);
    unchanged();
    Calibration::discardZOffsetScan();

    EEPROM::outputsAdmitted = true;
    executeGCode(&command);
    assert(zOffsetScan.active() && Calibration::zOffsetHostCommandPending());
    const auto settings = zOffsetScan.settings();
    assert(settings.point.x == 2 && settings.point.y == 3 && settings.learningRate == 0.5f);
    assert(cmpDisables == 3 && EEPROM::pointWrites == 1);

    executeGCode(&repeated);
    assert(zOffsetScan.active() && !Calibration::scanSession.aborting());
    EEPROM::outputsAdmitted = false;
    executeGCode(&repeated);
    assert(zOffsetScan.active() && !Calibration::scanSession.aborting());
    assert(zOffsetScan.settings().point.x == settings.point.x);
    assert(zOffsetScan.settings().point.y == settings.point.y);
    assert(zOffsetScan.settings().learningRate == settings.learningRate);
    startZOScan();
    assert(Calibration::scanSession.takeAbort() == ScanAbort::Canceled);
    assert(Calibration::zOffsetHostCommandPending() && EEPROM::pointWrites == 1);
    Printer::printJob.blocked = true;
    handleScanWorkTasks(true);
    assert(!isAnyScanRunning() && !Calibration::zOffsetHostCommandPending());
    assert(!homedZ && !homedXY && !moved && eMotorPowered);
    std::puts("Pending EEPROM confirmation blocks both Z-offset start routes; confirmation, cancellation and bed-scan exclusion passed.");
}

int main(int argc, char** argv) {
    assert(argc == 2);
    thermalDuringSave = !std::strcmp(argv[1], "thermal-save");
    if (!std::strncmp(argv[1], "bad-reference-", 14)) homeFault = argv[1] + 14;
    // The previous manual/jog/compensated coordinate differs from switch zero.
    Printer::zMotion.position = 19;
    Printer::zMotion.motor = 83;
    Printer::zMotion.nominal = -37;
    Printer::zMotion.correction = 41;
    if (!std::strcmp(homeFault, "refused")) {
        assert(!Calibration::homeAndLiftForScan(true));
        assert(homedZ == 1 && Printer::areAxisHomed() && !Printer::zMotion.scanSteps());
        return 0;
    }
    workingMesh.selectSlot(1);
    if (!std::strcmp(argv[1], "scan-point-invalid-x") || !std::strcmp(argv[1], "scan-point-invalid-y")) {
        checkRejectedScanPoint(!std::strcmp(argv[1], "scan-point-invalid-x"));
        return 0;
    }
    if (!std::strcmp(argv[1], "scan-point-valid")) {
        checkValidScanPoints();
        return 0;
    }
    if (!std::strcmp(argv[1], "eeprom-admission")) {
        checkEepromScanAdmission();
        return 0;
    }
    if (!std::strcmp(argv[1], "gcode-admission")) {
        const auto initial = zOffsetScan.settings();
        for (int command : {3900, 3901}) {
            for (unsigned flags : {1u, 2u, 3u}) {
                GCode code;
                code.M = command;
                code.r = flags & 1;
                code.p = flags & 2;
                GCodeCommands::Calibration::configureZOffsetScan(&code);
                Com::expect({"M3900/M3901: Invalid settings; use X/Y mesh indices and S (0..100%)."});
                const auto current = zOffsetScan.settings();
                assert(current.point.x == initial.point.x && current.point.y == initial.point.y);
                assert(current.learningRate == initial.learningRate);
                assert(!loaded && !EEPROM::pointWrites && !zOffsetScan.active() && !homedZ && !negativeMoves);
            }
        }
        GCode code;
        code.M = 3901;
        GCodeCommands::Calibration::configureZOffsetScan(&code);
        Com::expect({"Error: Select a valid measured bed mesh or run a bed mesh scan."});
        assert(loaded == 0 && EEPROM::pointWrites == 0 && !zOffsetScan.active());
        // Boot or an explicit slot change supplies the measured grid. A
        // settings query on an empty slot cannot change the motion owner.
        assert(BedMesh::reloadActive());
        GCodeCommands::Calibration::configureZOffsetScan(&code);
        Com::expect({"M3900/M3901 X:2 Y:3 S:0.50"});
        const auto current = zOffsetScan.settings();
        assert(current.point.x == 2 && current.point.y == 3 && current.learningRate == 0.5f);
        assert(loaded == 1 && EEPROM::pointWrites == 1 && !zOffsetScan.active() && !homedZ && !negativeMoves);
        // An invalid S retains the previous rate; only M3900 reports a
        // skipped scan. The existing XY persistence policy is unchanged.
        for (long rate : {-1L, 101L}) {
            GCode invalid;
            invalid.x = invalid.y = false;
            invalid.S = rate;
            invalid.M = 3901;
            GCodeCommands::Calibration::configureZOffsetScan(&invalid);
            Com::expect({"M3900/M3901: S must be 0..100%; previous rate retained.",
                         "M3900/M3901 X:2 Y:3 S:0.50"});
            invalid.M = 3900;
            GCodeCommands::Calibration::configureZOffsetScan(&invalid);
            Com::expect({"M3900/M3901: S must be 0..100%; previous rate retained.",
                         "M3900/M3901 X:2 Y:3 S:0.50",
                         "M3900: invalid settings; scan skipped"});
            assert(zOffsetScan.settings().learningRate == 0.5f &&
                   EEPROM::pointWrites == 1 && !zOffsetScan.active());
        }
        startZOScan();
        assert(zOffsetScan.active() && !Calibration::scanSession.aborting());
        code.X = 4;
        GCodeCommands::Calibration::configureZOffsetScan(&code);
        Com::expect({"M3900/M3901: scan in progress"});
        assert(zOffsetScan.settings().point.x == 2 && EEPROM::pointWrites == 1);
        code.M = 3900;
        GCodeCommands::Calibration::configureZOffsetScan(&code);
        Com::expect({"M3900/M3901: scan in progress"});
        assert(zOffsetScan.active() && !Calibration::scanSession.aborting());
        assert(zOffsetScan.settings().point.x == 2 && EEPROM::pointWrites == 1);
        startZOScan();
        assert(Calibration::scanSession.aborting() && EEPROM::pointWrites == 1);
        std::puts("Z-offset configuration retained during a scan; only the panel action cancels it");
        return 0;
    }
    if (!std::strcmp(argv[1], "budget-math")) {
        using Calibration::approachStepBudget;
        for(float scale : {1.0f,80.0f,100.0f,640.0f,1280.0f,2560.0f,1000000.0f}) {
            for(int16_t idle : {-7500,-4000,-500,0,500,4000,7500}) {
                for(int32_t d=-32768;d<=32767;++d) {
                    const auto n=approachStepBudget(scale,int16_t(d),idle,100000);
                    const auto relative=std::abs(d-idle), absolute=std::abs(d);
                    assert(n>=0 && double(n)/scale<=0.06000001);
                    assert(Calibration::contactOverload(int16_t(d),idle)==(relative>=8000));
                    const auto release=Calibration::coarseReleaseStep(scale,int16_t(d),idle);
                    assert(release>=0);
                    if (relative<=128 || relative>=8000) assert(!release);
                    else assert(double(release)*131072.0/scale+128<=relative+0.02);
                    if(n) {
                        assert(double(n)*131072.0/scale+relative+512<=8000.02);
                        assert(double(n)*131072.0/scale+absolute+512<=10000.02);
                    }
                    if(relative>=7488 || absolute>=9488) assert(!n);
                    assert(approachStepBudget(scale,int16_t(d),idle,1)==std::min(n,int32_t(1)));
                    if(d!=-32768) assert(n==approachStepBudget(scale,int16_t(-d),int16_t(-idle),100000));
                }
            }
        }
        assert(!approachStepBudget(0,0,0,1));
        assert(!approachStepBudget(-1,0,0,1));
        assert(!approachStepBudget(NAN,0,0,1));
        assert(!approachStepBudget(INFINITY,0,0,1));
        assert(!approachStepBudget(1280,0,0,0));
        assert(approachStepBudget(1280,0,0,75)==73);
        assert(approachStepBudget(1280,500,500,75)==73);
        assert(approachStepBudget(1280,7000,0,75)==4);
        assert(approachStepBudget(1280,7500,7500,75)==19);
        assert(approachStepBudget(1280,-7500,-7500,75)==19);
        assert(!approachStepBudget(1280,9488,7500,75));
        assert(!approachStepBudget(1280,-9488,-7500,75));
        assert(Calibration::coarseReleaseStep(1280,4500,500)==37);
        assert(Calibration::coarseReleaseStep(1280,-4500,-500)==37);
        assert(!Calibration::coarseReleaseStep(NAN,4500,500));
        std::puts("Approach budget: full signed DMS domain, seven idle references and scales, both limits and fine cap passed");
        // The old batch-to-batch idle loop was replaced by the time-based
        // preflight. Its historical expectations remain in bc7f925f tests;
        // complete-caller drift profiles below exercise the shipping gate.
        return 0;
    }
    if (!std::strcmp(argv[1], "busy-admission")) {
        Printer::printJob.busy=true;
        startZOScan();
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::printJob.busy=false;
        Printer::printJob.blocked=true;
        startZOScan();
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::printJob.blocked=false;
        Printer::pause.paused=true;
        startZOScan();
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::pause.paused=false;
        Printer::pause.servicing=true;
        startZOScan();
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::pause.servicing=false;
        Printer::printJob.completion=true;
        startZOScan();
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::printJob.completion=false;
        injectPauseAtAdmission=true;
        startZOScan();
        assert(!injectPauseAtAdmission && Printer::pause.paused);
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::pause.paused=false;
        startZOScan();
        assert(zOffsetScan.active());
        Printer::printJob.busy=true;
        startZOScan();
        assert(Calibration::scanSession.aborting());
        return 0;
    }
    const bool preloadPositive = !std::strcmp(argv[1],"budget-preload-positive");
    const bool preloadNegative = !std::strcmp(argv[1],"budget-preload-negative");
    const bool softer = !std::strcmp(argv[1],"budget-soft");
    const bool longSettle = !std::strcmp(argv[1],"budget-long-settle");
    assert(ScanSettings::slowStepDelayMs == (longSettle ? 180 : 100));
    budgetPhysical = !std::strcmp(argv[1],"budget-physical") || !std::strcmp(argv[1],"budget-physical-reference")
                  || preloadPositive || preloadNegative || softer || longSettle;
    if (softer) budgetSlope=65536;
    budgetCeiling = !std::strcmp(argv[1],"budget-ceiling") || !std::strcmp(argv[1],"budget-ceiling-negative");
    if (preloadPositive) budgetIdle=7500;
    if (preloadNegative) { budgetIdle=-7500; budgetPolarity=-1; }
    if (!std::strcmp(argv[1],"budget-ceiling-negative")) { budgetIdle=-500; budgetPolarity=-1; }
    if (budgetPhysical) {
        Printer::axisStepsPerMM[Z_AXIS]=1280;
        Printer::axisMMPerSteps[Z_AXIS]=1.0f/1280;
        scanSettings.fastApproachSteps=!std::strcmp(argv[1],"budget-physical-reference") ? -8 : -25;
        scanSettings.slowRetreatSteps=5;
        scanSettings.fastRetreatSteps=256;
        scanSettings.maxTravelSteps=7680;
    }
    const bool synchronized = !std::strcmp(argv[1], "timing-sync") || budgetPhysical;
    const bool retry = !std::strcmp(argv[1], "retry");
    if (!std::strcmp(argv[1], "xy-refused")) failXYAt=1;
    if (!std::strcmp(argv[1], "xy-truncated")) { failXYAt=1; truncateXY=true; }
    const bool missing = !std::strcmp(argv[1], "missing-mesh");
    const bool cancel = !std::strcmp(argv[1], "cancel-during-home");
    const bool stop = !std::strcmp(argv[1], "stop-during-home");
    const bool tinyMesh = !std::strcmp(argv[1], "tiny-mesh");
    const bool noInterior = !std::strcmp(argv[1], "no-interior");
    tinyFixture = tinyMesh || noInterior;
    if (tinyFixture)
        fixtureLast = noInterior ? 2 : 3;
    if (cancel) {
        onHome = [] {
            onHome = nullptr;
            startZOScan();
            assert(zOffsetScan.active() && abortedWith == ScanAbort::None);
        };
    }
    if (stop) {
        onHome = [] {
            onHome = nullptr;
            Printer::injectedFault = true;
            discardScans();
            assert(zOffsetScan.active());
        };
    }
    const bool off = !std::strcmp(argv[1], "slot-off");
    const bool unchanged = !std::strcmp(argv[1], "unchanged");
    const bool zeroLearning = !std::strcmp(argv[1], "zero-learning");
    const bool halfLearning = !std::strcmp(argv[1], "half-learning");
    const bool cancelFinish = !std::strcmp(argv[1], "cancel-final");
    const bool stopFinish = !std::strcmp(argv[1], "stop-final");
    const bool motorOff = !std::strcmp(argv[1], "motor-off-final");
    failSave = !std::strcmp(argv[1], "save-failed");
    if (off) workingMesh.selectSlot(0);
    if (unchanged) seedDepth = -123;
    if (zeroLearning || halfLearning) {
        auto settings = zOffsetScan.settings();
        settings.learningRate = halfLearning ? 0.5f : 0.0f;
        zOffsetScan.configure(settings);
    }
    meshAvailable = !missing;
    injectNoise = retry;
    clearanceOverload = !std::strcmp(argv[1], "clearance-overload");
    injectDisconnection = !std::strcmp(argv[1], "disconnected");
    injectOverload = !std::strcmp(argv[1], "overload");
    HAL::now = retry ? UINT32_MAX - 900 : 0;
    drift.configure(argv[1], HAL::now);
    zOffsetScan.restorePoint({3, 4});
    startZOScan();
    while (zOffsetScan.active()) {
        assert(++tickCount <= 100000);
        Printer::strainGauge.service(HAL::now, probeDigits(), synchronized ? Calibration::scanPressure.conversionMode(HAL::now) : StrainGauge::TriggerMode::Free);
        handleScanWorkTasks(true);
        if (zOffsetScan.active() && (stopFinish || cancelFinish || motorOff) && homedXY == 1 && !saveAttempts &&
            !Calibration::scanSession.aborting() && !lostHoming) {
            assert(storedMesh.entry(4, 4) == seedDepth && workingMesh.entry(4, 4) == seedDepth);
            if (cancelFinish) startZOScan();
            if (stopFinish) { Printer::injectedFault = true; discardScans(); }
            if (motorOff) lostHoming = true;
        }
        drift.waitingObserved |= Calibration::scanPressure.driftWaiting();
        if (drift.cancelDue(HAL::now) && !Calibration::scanSession.aborting())
            startZOScan();
        assert(serviced == tickCount);
        HAL::now += 10;
    }
    // The existing geometry and persistence assertions below remain
    // authoritative. Check message selection for every complete caller case.
    assert(Com::pending.empty());
    assert(Com::count("Scan: Keep the hotend unloaded. Relieve filament tension; allow DMS readings to settle.") ==
           unsigned(!(off || missing)));
    assert(Com::count("Z-offset scan complete") == reported && Com::corrections.size() == reported);
    if (reported) {
        assert(reported == 1 && Com::transcript.size() >= 2);
        assert(Com::transcript.back() == "Z-offset scan complete");
        assert(Com::transcript[Com::transcript.size()-2].find("Z correction [mm]: ") == 0);
        const auto& output = Com::corrections.front();
        const long expectedSteps = unchanged || zeroLearning ? 0L : halfLearning ? -12L : (budgetPhysical ? -1600L : -123L) - seedDepth;
        assert(output.precision == 4 && output.millimeters == expectedSteps * Printer::mmPerStep(Z_AXIS));
    }
    if (*homeFault) {
        assert(abortedWith == ScanAbort::EndstopProtection);
        assert(!firstLifts && !negativeMoves && !saveAttempts);
        return 0;
    }
    if (thermalDuringSave) {
        assert(saveAttempts == 1 && Printer::printJob.emergencyLocked() && !reported && !saveErrors && !cmpEnables);
        assert(storedMesh.entry(4, 4) == seedDepth && !workingMesh.profileReady());
        return 0;
    }
    if (off || missing) {
        assert(abortedWith == ScanAbort::MissingMesh && !homedZ && !shutdowns && !negativeMoves);
        assert(!saveAttempts && !reported && !cmpEnables && !workingMesh.available());
        assert(loaded == (off ? 0u : 1u));
        return 0;
    }
    if (cancelFinish || motorOff || stopFinish || failSave) {
        assert(abortedWith == (cancelFinish ? ScanAbort::Canceled : motorOff ? ScanAbort::EndstopProtection : ScanAbort::None));
        assert(saveAttempts == (failSave ? 1u : 0u) && saveErrors == saveAttempts);
        assert(!corrected && !reported && !cmpEnables);
        assert(storedMesh.entry(4, 4) == seedDepth && loaded == 1);
        if (failSave)
            assert(Printer::injectedFault && !workingMesh.profileReady());
        else
            assert(workingMesh.entry(4, 4)==seedDepth);
        return 0;
    }
    if (unchanged || zeroLearning) {
        assert(!saveAttempts && reported == 1 && cmpEnables == 1 && homedXY == 1);
        assert(workingMesh.entry(4, 4) == seedDepth && storedMesh.entry(4, 4) == seedDepth);
        return 0;
    }
    if (halfLearning) {
        // From -100 to -123 at 50%, the stored reference rounds to -112.
        // The advisory's fresh observation remains -123, checked by report().
        assert(saveAttempts == 1 && reported == 1 && cmpEnables == 1);
        assert(workingMesh.entry(4, 4) == -112 && storedMesh.entry(4, 4) == -112);
        assert(ZScrewAdjustment::measuredTop == -123);
        return 0;
    }
    if (clearanceOverload) {
        assert(abortedWith == ScanAbort::DmsOverload && xyAtClearanceFault == xyMoveCount);
        assert(!corrected && !reported && !EEPROM::pointWrites && shutdowns == 1);
        assert(negativeMoves > 1);
        std::puts("Cleared endpoint raw overload: no mesh correction or subsequent XY");
        return 0;
    }
    if (drift.enabled() && drift.mode != ScanDriftPlant::Mode::Relaxes) {
        const ScanAbort expected = drift.mode == ScanDriftPlant::Mode::RawSpike ? ScanAbort::DmsOverload
            : drift.mode == ScanDriftPlant::Mode::Cancel ? ScanAbort::Canceled : ScanAbort::Drift;
        assert(abortedWith == expected && !negativeMoves && !corrected && !reported && shutdowns == 1);
        assert(!EEPROM::pointWrites);
        if (drift.mode == ScanDriftPlant::Mode::Sustained)
            assert(drift.elapsed(HAL::now) >= 600000 && drift.elapsed(HAL::now) < 615000);
        if (drift.mode != ScanDriftPlant::Mode::RawSpike)
            assert(drift.waitingObserved && drift.relaxMessages);
        std::printf("Z-offset scan drift guard passed (%s, elapsed_ms=%u)\n", argv[1], drift.elapsed(HAL::now));
        return 0;
    }
    if (budgetCeiling) {
        assert(abortedWith==ScanAbort::DmsOverload);
        assert(negativeMoves==1 && !corrected && !reported && shutdowns==1 && homedZ==1);
    } else if (failXYAt) {
        assert(abortedWith==ScanAbort::PositioningFailed && homedZ==1 && shutdowns==1);
        assert(xyMoveCount==1 && !negativeMoves && !corrected && !reported);
    } else if (injectDisconnection || injectOverload) {
        assert(abortedWith == (injectOverload ? ScanAbort::DmsOverload : ScanAbort::DmsUnavailable) && shutdowns == 1);
        assert(negativeMoves == 1 && homedZ == 1 && !corrected && !reported);
    } else if (cancel) {
        assert(abortedWith == ScanAbort::Canceled && tickCount == 3 && homedZ == 2);
        assert(shutdowns == 1 && probePoints.empty() && !corrected && !reported);
    } else if (stop) {
        assert(abortedWith == ScanAbort::None && tickCount == 2 && homedZ == 1);
        assert(probePoints.empty() && !negativeMoves && !corrected && !reported);
    } else if (noInterior) {
        assert(abortedWith == ScanAbort::MeshDimensions && shutdowns == 1);
        assert(probePoints.empty() && !negativeMoves && !corrected && !reported);
    } else {
        assert(abortedWith == ScanAbort::None && reported == 1 && uid.messageReturnAt != 0 && saveAttempts == 1 && cmpEnables == 1 && cmpDisables == 1);
        assert(homedZ == 1u && corrected == homedZ && homedXY == homedZ);
        assert(loaded == 1 && negativeMoves > 0 && firstLifts == 1);
        assert(drift.preflightEpochs == 1);
        const int checkX = tinyMesh ? 2 : 4;
        const int checkY = tinyMesh ? 2 : 4;
        assert(workingMesh.entry(checkX, checkY) == (budgetPhysical ? -1600 : -123));
        // A bad unloaded baseline must be retried without a retreat.
        assert(positiveRetryRetreats == 0);
        // A single ZOS always shifts the complete measured shape uniformly.
        for (uint8_t x = 1; x <= fixtureLast; ++x)
            for (uint8_t y = 1; y <= fixtureLast; ++y)
                assert(workingMesh.entry(x,y) == (budgetPhysical ? -1600 : -123) - (x == 1 && y == 1 ? 75 : 0) &&
                       storedMesh.entry(x,y) == workingMesh.entry(x,y));
        const std::vector<std::pair<float, float>> expected = tinyMesh
            ? std::vector<std::pair<float, float>>{{40, 50}}
            : std::vector<std::pair<float, float>>{{30, 50}};
        assert(probePoints.size() == expected.size() && probeTimes.size() == expected.size());
        for (unsigned i = 0; i < expected.size(); ++i) {
            // Independent clock bit reference, not the implementation helper.
            unsigned x = 0, y = 0;
            const uint32_t time = probeTimes[i];
            for (unsigned bit = 0; bit < 8; ++bit) {
                x |= (((time >> (2*bit)) ^ (time >> (2*bit+16))) & 1u) << bit;
                y |= (((time >> (2*bit+1)) ^ (time >> (2*bit+17))) & 1u) << bit;
            }

            if (tinyMesh) {
                assert(probePoints[i] == expected[i]);
            } else {
                const std::vector<int> xs{28,29,30,31,32,38,39,40,41,42};
                const std::vector<int> ys{48,49,50,51,52,58,59,60,61,62};
                assert(probePoints[i].first == xs[x*xs.size()/256]);
                assert(probePoints[i].second == ys[y*ys.size()/256]);
                const auto anchor = zOffsetScan.settings().point;
                assert(anchor.x == 3 && anchor.y == 4);
            }
        }
    }
    if (drift.mode == ScanDriftPlant::Mode::Relaxes) {
        assert(drift.approached && drift.waitingObserved && drift.relaxMessages && corrected);
        std::printf("Relaxation preflight: first approach after %u ms\n", drift.firstApproachAt);
    }
    std::printf("Z-offset scan replay passed (%s) ticks=%u conversions=%u loadedReleaseMoves=%u\n",
                argv[1], tickCount, Printer::strainGauge.conversionsStarted(), loadedReleaseMoves);
}
