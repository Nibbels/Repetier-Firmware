#include <array>
#include <cmath>
#include "Constants.h"
#include "ManualMotion.h"
#include "ScanSettings.h"
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include "CalibrationScan.h"
#include "BedMesh.h"
#include "PressureMeasurement.h"
#include "scan-strain-gauge.h"
using millis_t = uint32_t;
#include "ScanProbe.h"
#include "scan-traverse-plant.h"

namespace {
enum { COMPENSATION_MESH_MAX_X = 12, COMPENSATION_MESH_MAX_Y = 12 };
#include "RMathBounds.h"

#define PSTR(text) text
#define pgm_read_byte(address) (*(address))
ScanDriftPlant drift;
#define UI_STATUS(text) drift.status(text)
#define UI_STATUS_UPD(text) drift.status(text)
constexpr char UI_TEXT_HEAT_BED_SCAN[] = "Scan",
               UI_TEXT_HEAT_BED_SCAN_DONE[] = "Done", UI_TEXT_OK[] = "OK";
constexpr char ui_text_heat_bed_scan[] = "Scan", ui_text_operation_denied[] = "Busy", ui_text_saving_success[] = "Saved";
constexpr char ui_text_mesh_save_failed[] = "Mesh save failed";

ScanSettings scanSettings = [] {
    ScanSettings settings(1.0f);
    settings.fastApproachSteps = -4;
    settings.slowRetreatSteps = 2;
    settings.fastRetreatSteps = 20;
    settings.maxTravelSteps = 600;
    settings.x.startSteps = 100;
    settings.y.startSteps = 100;
    settings.x.strideSteps = 100;
    settings.y.strideSteps = 100;
    settings.x.maxPositionSteps = 300;
    settings.y.maxPositionSteps = 300;
    return settings;
}();

bool clearanceOverload = false, withdrewFromContact = false;
unsigned xyAtClearanceFault = 0;
bool injectNoise = false, injectDisconnection = false, injectOverload = false, invalidGrid = false;
bool lostHoming = false;
unsigned saveAttempts = 0, cmpDisables = 0;
bool meshPrepared = false, meshSaved = false, saveFailed = false;
bool finalNoise = false, finalRetryObserved = false;
bool deferNoise = false, persistentDeferNoise = false;
unsigned deferredVisits = 0, negativeMovesAtDeferred = 0;
ScanAbort deferredFault = ScanAbort::None;
bool failRevisitXY = false;
TraversePlant traverse;
constexpr double traverseZScale = 12.8; // 1280 steps/mm; oracle units remain 10 um.
bool unsupportedCoarseZ = false;
bool largeGrid = false;
uint8_t gridVisits[10][10]{};
unsigned finalNoiseStart = 0;
unsigned keepAlives = 0, homedXY = 0, homedZ = 0, pressureReads = 0, negativeMoves = 0,
         disabled = 0, loaded = 0, completed = 0, errors = 0;
ScanAbort aborted = ScanAbort::None;
uint32_t lastMoveAt = 0, acceptedAt = 0;
bool moved = false;
// Bed, tool 0 and tool 1 are independent settings. Record even redundant writes.
std::array<int, 3> heaterTargets, expectedTargets;
unsigned heaterWrites = 0;
void checkHeaterTargets() { assert(heaterTargets == expectedTargets && heaterWrites == 0); }

bool injectPauseAtAdmission = false;
struct InterruptProtectedBlock { InterruptProtectedBlock(); };

namespace HAL {
millis_t now = 0;
millis_t timeInMilliseconds() { return now; }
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
struct {
    int32_t steps[2]={};
    int32_t lastQueuedSteps(uint8_t axis) const { return steps[axis]; }
} cartesianPlanner;
int32_t xyMotor[2]={};
bool areAxisHomed() { return homedZ != 0 && !lostHoming; }
ScanStrainGauge strainGauge;
float axisStepsPerMM[3] = {100, 100, 100}, homingFeedrate[3] = {60, 60, 5};
float stepsPerMm(uint8_t axis) { return axisStepsPerMM[axis]; }
float mmPerStep(uint8_t axis) { return 1.0f / axisStepsPerMM[axis]; }
float axisHomingFeedrate(uint8_t axis) { return homingFeedrate[axis]; }
struct { bool busy=false, blocked=false, completion=false; bool isIdle() const { return !busy && !blocked && !completion; } bool isBusy() const { return busy || completion; } bool commandsBlocked() const { return blocked; } bool emergencyLocked()const{return locked;} bool locked=false; } printJob;
struct { bool paused=false, servicing=false; bool isPaused() const { return paused; } bool blocksCalibration() const { return paused || servicing; } } pause;
struct { void recordActivity(millis_t) {} } inactivity;
struct { void cancel() {} void schedule(millis_t) {} } idleStatus;
struct {
    long position = 0, motor = 0, nominal = 0, correction = 0;
    bool cmp = false;
    long scanSteps() const { return position; }
    long motorSteps() const { return motor; }
    long nominalSteps() const { return nominal; }
    bool correctionCleared() const { return correction == 0; }
    bool compensationEnabled() const { return cmp; }
} zMotion;
void disableCMPnow() { ++cmpDisables; }
void disableCMPnow(bool wait) { assert(wait); }
bool isZMinEndstopHit() { return std::strcmp(homeFault, "switch"); }
bool homeAxis(bool x, bool y, bool z) {
    assert(x || y || z);
    if (y)
        ++homedXY;
    if (x) cartesianPlanner.steps[X_AXIS] = xyMotor[X_AXIS] = 0;
    if (y) cartesianPlanner.steps[Y_AXIS] = xyMotor[Y_AXIS] = 0;
    if (z) {
        ++homedZ;
        zMotion.position = !std::strcmp(homeFault, "scan") ? -11 : 0;
        zMotion.motor = !std::strcmp(homeFault, "motor") ? 17 : 0;
        zMotion.nominal = !std::strcmp(homeFault, "nominal") ? 29 : 0;
        zMotion.correction = !std::strcmp(homeFault, "correction") ? -13 : 0;
        zMotion.cmp = !std::strcmp(homeFault, "cmp");
        expectFirstLift = homedZ == 1 && !*homeFault;
    }
    return std::strcmp(homeFault, "refused");
}
void disableAllSteppersNow() { ++disabled; }
bool queueRelativeMMCoordinates(float x, float y, float z, float e, float feedrate, bool wait, QueueMoveMode mode, uint16_t xyAccelerationLimit = 0) {
    assert(feedrate > 0 && feedrate <= 40 && xyAccelerationLimit == 500);
    assert(!z && !e && wait && mode == QueueMoveMode::StopAtEndstop);
    const bool fail=++xyMoveCount==failXYAt;
    if(fail&&!truncateXY) return false;
    const int32_t dx=std::lround(x*stepsPerMm(X_AXIS)),dy=std::lround(y*stepsPerMm(Y_AXIS));
    if (failRevisitXY && deferredVisits == 1 && xyMotor[X_AXIS] + dx == 100 && xyMotor[Y_AXIS] + dy == 200) {
        failXYAt = xyMoveCount;
        return false;
    }
    if (traverse.enabled) {
        traverse.evaluate(xyMotor[X_AXIS], xyMotor[Y_AXIS], dx, dy, double(zMotion.scanSteps()) / traverseZScale);
        // A plane with a loaded destination invalidates the unloaded-baseline
        // assumption. End that diagnostic at the first infeasible segment.
        // On the hidden ridge all sampled nodes are flat; count the entire
        // counterfactual path without simulating mechanical collision.
        if (traverse.contacts && traverse.shape != TraversePlant::Shape::Ridge)
            return false;
    }
    cartesianPlanner.steps[X_AXIS]+=dx;cartesianPlanner.steps[Y_AXIS]+=dy;
    xyMotor[X_AXIS]+=dx;xyMotor[Y_AXIS]+=dy;
    if(fail) { if(dx) xyMotor[X_AXIS]-=dx>0?1:-1; else xyMotor[Y_AXIS]-=dy>0?1:-1; }
    if ((deferNoise || deferredFault != ScanAbort::None) && xyMotor[X_AXIS] == 100 && xyMotor[Y_AXIS] == 200) {
        ++deferredVisits;
        negativeMovesAtDeferred = negativeMoves;
        if (deferredFault == ScanAbort::DmsUnavailable)
            strainGauge.disconnected = true;
    }
    if (largeGrid && xyMotor[X_AXIS] >= 100 && xyMotor[X_AXIS] <= 1000 &&
        xyMotor[Y_AXIS] >= 100 && xyMotor[Y_AXIS] <= 1000) {
        assert(xyMotor[X_AXIS] % 100 == 0 && xyMotor[Y_AXIS] % 100 == 0);
        auto& visits = gridVisits[xyMotor[X_AXIS] / 100 - 1][xyMotor[Y_AXIS] / 100 - 1];
        if (++visits > 1)
            assert(zMotion.scanSteps() >= 100);
    }
    return true;
}
}

static bool eMotorPowered = true, oldOutputsDrained = false;
namespace Commands {
enum class MotionWait { QueueAndZ, AllOutputs };
enum class PauseWait { Resume, Cancel };
bool waitForMotion(MotionWait motion, PauseWait pause) {
    if (motion == MotionWait::AllOutputs) {
        assert(pause == PauseWait::Cancel);
        oldOutputsDrained = true;
    } else {
        assert(motion == MotionWait::QueueAndZ && pause == PauseWait::Resume);
    }
    return true;
}
}
InterruptProtectedBlock::InterruptProtectedBlock() {
    // Simulate Timer1 publishing a pause just before the scan takes its
    // admission lock, after the optimistic initial phase check.
    if (injectPauseAtAdmission) {
        injectPauseAtAdmission = false;
        Printer::pause.paused = true;
    }
}

namespace Extruder {
struct Tool { uint8_t id; };
Tool tools[] = {{0}, {1}};
Tool* current = &tools[0];
void disableAllExtruders() { assert(oldOutputsDrained); eMotorPowered = false; }
inline void setHeatedBedTemperature(int target) {
    ++heaterWrites;
    heaterTargets[0] = target;
}
inline void setTemperatureForAllExtruders(int target) {
    ++heaterWrites;
    heaterTargets[1] = heaterTargets[2] = target;
}
}
namespace Com {
const char* tPrintingIsInProcessError = "Busy";
unsigned unloadHints = 0;
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
void printFLN(const char* text) {
    if (!std::strcmp(text, "Scan: Keep the hotend unloaded. Relieve filament tension; allow DMS readings to settle.")) {
        assert(oldOutputsDrained && !eMotorPowered);
        ++unloadHints;
    }
}
template<typename... T> void printErrorFLN(T...) {}
}
enum { Calibrating };
namespace GCodeInput {
void keepAlive(int state) { assert(state == Calibrating); ++keepAlives; }
}
namespace RMath { using std::min; using std::max; }

const char* lastError = nullptr;
void showError(const char*, const char* reason) {
    lastError = reason;
    ++errors;
}
void showAbortScanReason(const char*, ScanAbort reason) { aborted = reason; }
void showInformation(const char*, const char*, const char*) { ++completed; }
unsigned unpublishedRetreats = 0, clearedPublications = 0;
bool publishedCells[COMPENSATION_MESH_MAX_X][COMPENSATION_MESH_MAX_Y]{};
void assertCellNotPublishedBeforeRetreat(long distance);
bool moveZ(long distance) {
    if (expectFirstLift) {
        expectFirstLift = false;
        if (aborted == ScanAbort::None) {
            assert(Printer::zMotion.scanSteps() == 0 && Printer::zMotion.motorSteps() == 0);
            assert(distance == long(Printer::stepsPerMm(Z_AXIS) * scanSettings.startLiftMm));
            ++firstLifts;
        }
    }
    if (clearanceOverload && distance > 0 && Printer::zMotion.scanSteps() < -122.5)
        withdrewFromContact = true;
    assertCellNotPublishedBeforeRetreat(distance);
    if (traverse.enabled) {
        if (traverse.partialLift && !traverse.failedLift && negativeMoves &&
            distance > 0 && Printer::zMotion.scanSteps() >= traverse.height(traverse.lattice(Printer::xyMotor[X_AXIS]), traverse.lattice(Printer::xyMotor[Y_AXIS])) * traverseZScale) {
            traverse.failedLift = true;
            traverse.movesAtFailure = xyMoveCount;
            Printer::zMotion.position += distance / 2;
            Calibration::scanSession.requestAbort(ScanAbort::MaxCompensation);
            return false;
        }
        traverse.zTravel += std::abs(distance);
    }
    if (distance < 0) {
        assert(!eMotorPowered);
        assert(!Printer::strainGauge.disconnected && (!injectOverload || !negativeMoves));
        assert(!moved || static_cast<int32_t>(acceptedAt - lastMoveAt) > 0);
        drift.approach(HAL::now);
        ++negativeMoves;
        if (injectDisconnection)
            Printer::strainGauge.disconnected = true;
    } else if (Printer::strainGauge.disconnected || (injectOverload && negativeMoves)) {
        checkHeaterTargets();
    }
    lastMoveAt = HAL::now;
    moved = true;
    Printer::zMotion.position += distance;
    return true;
}
void updateDigitCompensation(int16_t) {
    ++pressureReads;
    acceptedAt = Printer::strainGauge.latestStart();
}
int16_t probeDigits() {
    if (clearanceOverload && withdrewFromContact &&
        Printer::zMotion.scanSteps() >= -122.5 + scanSettings.fastRetreatSteps) {
        if (!xyAtClearanceFault) xyAtClearanceFault = xyMoveCount;
        return -10000;
    }
    if (injectOverload && negativeMoves)
        return 10000;
    if (drift.mode == ScanDriftPlant::Mode::RawSpike && drift.baseline(HAL::now) == 10000)
        return 10000;
    if (injectNoise && pressureReads < 15)
        return pressureReads % 2 ? 700 : 500;
    if (Printer::xyMotor[X_AXIS] == 100 && Printer::xyMotor[Y_AXIS] == 200) {
        if (deferredFault == ScanAbort::IdlePressure)
            return 7600;
        if (deferredFault == ScanAbort::DmsOverload)
            return 10000;
    }
    if (deferNoise && Printer::xyMotor[X_AXIS] == 100 && Printer::xyMotor[Y_AXIS] == 200 &&
        (deferredVisits == 1 || persistentDeferNoise))
        return pressureReads % 2 ? 700 : 500;
    if (largeGrid && Printer::xyMotor[X_AXIS] == 1000 && Printer::xyMotor[Y_AXIS] == 100 &&
        gridVisits[9][0] == 1)
        return pressureReads % 2 ? 700 : 500;
    if (finalNoise && meshPrepared && pressureReads - finalNoiseStart < 15)
        return pressureReads % 2 ? 700 : 500;
    if (traverse.enabled) {
        const double h = traverse.height(traverse.lattice(Printer::xyMotor[X_AXIS]), traverse.lattice(Printer::xyMotor[Y_AXIS]));
        return int16_t(500 - std::lround(std::max(0.0, h * traverseZScale - Printer::zMotion.scanSteps()) * (1000 / traverseZScale)));
    }
    // A sub-step elastic root rounds to -123; a fitted root must never
    // be mistaken for the executed free or final clearance coordinate.
    return int16_t(drift.baseline(HAL::now) -
        std::lround(std::max(0.0, (unsupportedCoarseZ ? -123.0 : -122.5) - Printer::zMotion.scanSteps()) * 1000));
}
} // namespace

namespace EEPROM { bool ready = true; bool settingsReady() { return ready; } }
bool offsetScanActive = false;
bool Calibration::zOffsetScanRunning() { return offsetScanActive; }
namespace PrintLine {
bool hasLines() { return false; }
bool directMoveActive() { return false; }
int32_t guardedAxisPosition(uint8_t axis) { return Printer::xyMotor[axis]; }
}
#include "scan-pressure-firmware.inc"
#include "BedMeshState.h"

namespace {
WorkingBedMesh workingMesh{}, storedMesh{};

void assertCellNotPublishedBeforeRetreat(long distance) {
    const double contact = traverse.enabled ? traverse.height(traverse.lattice(Printer::xyMotor[X_AXIS]),
                                                              traverse.lattice(Printer::xyMotor[Y_AXIS])) * traverseZScale : unsupportedCoarseZ ? -123.0 : -122.5;
    const long current = Printer::zMotion.scanSteps();
    // Both positive clearance segments execute before publication. This
    // also checks failed candidates which later consume a bounded retry.
    if (distance <= 0 || current < contact || current >= contact + scanSettings.fastRetreatSteps ||
        workingMesh.format() != BedMesh::scanGridMarker)
        return;
    const auto x = Printer::xyMotor[X_AXIS] / 100;
    const auto y = Printer::xyMotor[Y_AXIS] / 100;
    if (x < 1 || y < 1 || x >= COMPENSATION_MESH_MAX_X || y >= COMPENSATION_MESH_MAX_Y)
        return;
    const auto cell = workingMesh.entry(x, y);
    assert(cell == BedMesh::missingScanPoint);
    if (current + distance >= contact + scanSettings.fastRetreatSteps)
        ++unpublishedRetreats;
}
}

void assertGridPublication() {
    if (workingMesh.format() != BedMesh::scanGridMarker) return;
    for (unsigned x = 1; x < COMPENSATION_MESH_MAX_X; ++x) {
        for (unsigned y = 1; y < COMPENSATION_MESH_MAX_Y; ++y) {
            const auto cell = workingMesh.entry(x, y);
            if (cell == BedMesh::missingScanPoint || publishedCells[x][y]) continue;
            assert(Printer::zMotion.scanSteps() >= cell + scanSettings.fastRetreatSteps);
            assert(Printer::zMotion.scanSteps() != cell);
            assert(static_cast<int32_t>(acceptedAt - lastMoveAt) > scanSettings.slowStepDelayMs);
            publishedCells[x][y] = true;
            ++clearedPublications;
        }
    }
}

char WorkingBedMesh::prepareGrid() {
    assert(format() == BedMesh::scanGridMarker);
    for (uint8_t x = 1; x <= lastIndex_[X_AXIS]; ++x)
        for (uint8_t y = 1; y <= lastIndex_[Y_AXIS]; ++y)
            assert(cells_[x][y] != BedMesh::missingScanPoint);
    meshPrepared = !invalidGrid;
    finalNoiseStart = pressureReads;
    if (meshPrepared)
        normalizeRawGrid();
    return invalidGrid ? -1 : 0;
}
bool WorkingBedMesh::loadSector(unsigned int address, bool) {
    assert(address == BedMeshProfile::slotAddress(2));
    ++loaded;
    if (!storedMesh.available()) {
        clearWorking();
        return false;
    }
    *this = storedMesh;
    return true;
}
bool WorkingBedMesh::saveSector(unsigned int address) {
    assert(meshPrepared && address == BedMeshProfile::slotAddress(2) && disabled == 1 && homedZ >= 2);
    ++saveAttempts;
    if (thermalDuringSave) {
        Printer::printJob.locked = Printer::printJob.blocked = true;
        return false;
    }
    if (saveFailed)
        return false;
    meshSaved = true;
    publishVerifiedGeometry(slot_);
    storedMesh = *this;
    return true;
}
bool WorkingBedMesh::selectSlot(char slot) {
    assert(slot == 0 || slot == 2);
    slot_ = slot;
    return true;
}

bool WorkingBedMesh::reload() {
    Printer::disableCMPnow(true);
    if (slot_ && loadSector(activeAddress(),false)) return true;
    clearWorking();
    return false;
}
void WorkingBedMesh::restoreAtStartup(bool) {
    // Simulated durable selection is unchanged in this scan-motion fixture.
    if (Printer::printJob.emergencyLocked()) clearWorking();
    else reload();
}
uint8_t activeBedMeshSlot() { return workingMesh.activeSlot(); }
void reportMeshWriteFailure() { assert(saveFailed || thermalDuringSave); }
#include "bed-mesh-scan-firmware.inc"

#include "scan-home-firmware.inc"

const ScanSettings& Calibration::probeSettings() { return scanSettings; }
void Calibration::refreshScanGeometry() {}
bool Calibration::moveZ(int32_t steps, bool) { return ::moveZ(steps); }
void Calibration::showAbortScanReason(const char* text, ScanAbort reason) { ::showAbortScanReason(text, reason); }

#include "DiagnosticHistory.h"
namespace DiagnosticHistory {
void recordScan(ScanAbort,ScanKind){}
}
#include "heat-bed-scan-firmware.inc"

int main(int argc, char** argv) {
    assert(workingMesh.selectSlot(2));
    assert(argc == 2 || (argc == 3 && !std::strcmp(argv[2], "timed")));
    thermalDuringSave = !std::strcmp(argv[1], "thermal-save");
    if (!std::strncmp(argv[1], "bad-reference-", 14)) homeFault = argv[1] + 14;
    // The previous manual/jog/compensated coordinate differs from switch zero.
    Printer::zMotion.position = 19;
    Printer::zMotion.motor = 83;
    Printer::zMotion.nominal = -37;
    Printer::zMotion.correction = 41;
    if (!std::strcmp(homeFault, "refused")) {
        // A refused home can leave apparently valid reference flags and ledgers.
        assert(!Calibration::homeAndLiftForScan(true));
        assert(homedZ == 1 && Printer::areAxisHomed() && !Printer::zMotion.scanSteps());
        return 0;
    }
    if (!std::strcmp(argv[1], "slot-off")) {
        workingMesh.selectSlot(0);
        startHeatBedScan();
        assert(!heatBedScanRunning() && aborted == ScanAbort::MissingMesh);
        assert(!homedZ && !loaded && !saveAttempts && !cmpDisables);
        assert(!Com::unloadHints);
        return 0;
    }
    const bool cold = !std::strcmp(argv[1], "cold");
    const bool changeTargets = !std::strcmp(argv[1], "targets-changed");
    expectedTargets = cold ? std::array<int, 3>{{0, 0, 0}} : std::array<int, 3>{{61, 207, 183}};
    heaterTargets = expectedTargets;
    drift.configure(argv[1], HAL::now);
    unsupportedCoarseZ = !std::strcmp(argv[1], "coarse-z-refused");
    if (!std::strcmp(argv[1], "wrong-tool")) {
        // Declining the scan must preserve the selected tool and the working mesh.
        Extruder::current = &Extruder::tools[1];
        workingMesh.beginScanGrid();
        workingMesh.recordScanPoint(2, 2, 12, -47);
        startHeatBedScan();
        assert(!heatBedScanRunning() && errors == 1 && !std::strcmp(lastError, "Select T0 first"));
        assert(Extruder::current == &Extruder::tools[1]);
        assert(workingMesh.format() == BedMesh::scanGridMarker && workingMesh.entry(2, 2) == -47);
        assert(!oldOutputsDrained && eMotorPowered && !homedZ && !xyMoveCount && !negativeMoves);
        assert(!loaded && !meshSaved && !completed);
        assert(!Com::unloadHints);
        checkHeaterTargets();
        return 0;
    }
    if (!std::strcmp(argv[1], "busy-admission")) {
        EEPROM::ready = false;
        startHeatBedScan();
        assert(!heatBedScanRunning());
        EEPROM::ready = true;
        offsetScanActive = true;
        startHeatBedScan();
        assert(!heatBedScanRunning());
        offsetScanActive = false;
        Printer::printJob.busy=true;
        startHeatBedScan();
        assert(!heatBedScanRunning() && !homedZ && !homedXY);
        Printer::printJob.busy=false;
        Printer::printJob.blocked=true;
        startHeatBedScan();
        assert(!heatBedScanRunning() && !homedZ && !homedXY);
        Printer::printJob.blocked=false;
        Printer::pause.paused=true;
        startHeatBedScan();
        assert(!heatBedScanRunning() && !homedZ && !homedXY);
        Printer::pause.paused=false;
        Printer::pause.servicing=true;
        startHeatBedScan();
        assert(!heatBedScanRunning() && !homedZ && !homedXY);
        Printer::pause.servicing=false;
        Printer::printJob.completion=true;
        startHeatBedScan();
        assert(!heatBedScanRunning() && !homedZ && !homedXY);
        Printer::printJob.completion=false;
        injectPauseAtAdmission=true;
        startHeatBedScan();
        assert(!injectPauseAtAdmission && Printer::pause.paused);
        assert(!heatBedScanRunning() && !homedZ && !homedXY);
        Printer::pause.paused=false;
        startHeatBedScan();
        assert(heatBedScanRunning());
        Printer::printJob.busy=true;
        startHeatBedScan();
        assert(Calibration::scanSession.aborting()); // cancel remains allowed
        assert(!Com::unloadHints);
        checkHeaterTargets();
        return 0;
    }
    const bool retry = !std::strcmp(argv[1], "retry");
    if (!std::strcmp(argv[1], "xy-refused")) failXYAt=1;
    if (!std::strcmp(argv[1], "xy-truncated")) { failXYAt=3; truncateXY=true; }
    const bool cancelFinal = !std::strcmp(argv[1], "cancel-final-with-mesh");
    const bool motorOff = !std::strcmp(argv[1], "motor-off-final-with-mesh");
    const bool withPriorMesh = std::strstr(argv[1], "-with-mesh") != nullptr;
    const bool cancel = !std::strcmp(argv[1], "cancel") || !std::strcmp(argv[1], "cancel-with-mesh");
    const bool cancelOnOverload = !std::strcmp(argv[1], "overload-and-cancel");
    const bool stop = !std::strcmp(argv[1], "stop-mid-grid");
    injectNoise = retry;
    finalNoise = !std::strcmp(argv[1], "final-noise");
    persistentDeferNoise = !std::strcmp(argv[1], "defer-persistent");
    largeGrid = !std::strcmp(argv[1], "defer-grid100");
    if (!std::strncmp(argv[1], "traverse-", 9)) {
        traverse.enabled = largeGrid = true;
        Printer::axisStepsPerMM[X_AXIS] = Printer::axisStepsPerMM[Y_AXIS] = 5;
        const std::string scenario(argv[1]);
        if (scenario.find("rising") != std::string::npos) traverse.shape = TraversePlant::Shape::Rising;
        if (scenario.find("falling") != std::string::npos) traverse.shape = TraversePlant::Shape::Falling;
        if (scenario.find("saddle") != std::string::npos) traverse.shape = TraversePlant::Shape::Saddle;
        if (scenario.find("ridge") != std::string::npos) traverse.shape = TraversePlant::Shape::Ridge;
        traverse.partialLift = scenario.find("partial") != std::string::npos;
        Printer::axisStepsPerMM[Z_AXIS] = 100 * traverseZScale;
        scanSettings.fastApproachSteps = -25;
        scanSettings.slowRetreatSteps = 5;
        scanSettings.maxTravelSteps = 7680;
        scanSettings.fastRetreatSteps = scenario.find("100um") != std::string::npos ? 128 : 256;
    }
    if (largeGrid) {
        scanSettings.x.maxPositionSteps = 1000;
        scanSettings.y.maxPositionSteps = 1000;
    }
    failRevisitXY = !std::strcmp(argv[1], "defer-xy-fault");
    deferNoise = largeGrid || persistentDeferNoise || failRevisitXY || !std::strcmp(argv[1], "defer-recovered");
    if (!std::strcmp(argv[1], "defer-idle-range"))
        deferredFault = ScanAbort::IdlePressure;
    if (!std::strcmp(argv[1], "defer-overload"))
        deferredFault = ScanAbort::DmsOverload;
    if (!std::strcmp(argv[1], "defer-disconnected"))
        deferredFault = ScanAbort::DmsUnavailable;
    clearanceOverload = !std::strcmp(argv[1], "clearance-overload");
    injectDisconnection = !std::strcmp(argv[1], "disconnected");
    injectOverload = cancelOnOverload || !std::strcmp(argv[1], "overload");
    invalidGrid = !std::strcmp(argv[1], "invalid-grid") || !std::strcmp(argv[1], "invalid-grid-with-mesh");
    saveFailed = !std::strcmp(argv[1], "save-failed") || !std::strcmp(argv[1], "save-failed-with-mesh");

    if (withPriorMesh) {
        const bool injectInvalidGrid = invalidGrid;
        invalidGrid = false;
        workingMesh.beginScanGrid();
        // Two real supports on each axis, no fabricated edges.
        for (uint8_t x = 1; x <= 2; ++x) {
            workingMesh.recordScanColumn(x, 10*x);
            for (uint8_t y = 1; y <= 2; ++y)
                workingMesh.recordScanPoint(x, y, 12*y, -47);
        }
        assert(!workingMesh.prepareGrid());
        workingMesh.publishVerifiedGeometry(2);
        storedMesh = workingMesh;
        meshPrepared = false;
        invalidGrid = injectInvalidGrid;
    }
    startHeatBedScan();
    checkHeaterTargets();
    bool externalTargetChange = false;
    bool checkedInitialGrid = false;
    assert(cmpDisables == 1);
    unsigned ticks = 0;
    while (heatBedScanRunning()) {
        assert(++ticks <= 1000000u);
        Printer::strainGauge.service(HAL::now, probeDigits(),
            Calibration::scanPressure.conversionMode(HAL::now));
        if (!Calibration::scanSession.aborting())
            Calibration::scanPressure.service(HAL::now);
        if (cancelOnOverload && Calibration::scanSession.aborting())
            startHeatBedScan();
        if (changeTargets && !externalTargetChange && clearedPublications) {
            // A different owner edits the targets between completed grid points.
            expectedTargets = {{0, 184, 222}};
            heaterTargets = expectedTargets;
            externalTargetChange = true;
        }
        Calibration::tickHeatBedScan();
        if (Printer::printJob.emergencyLocked()) {
            assert(thermalDuringSave && heatBedScanRunning());
            Calibration::discardHeatBedScan();
        }
        if (!checkedInitialGrid && !homedZ && withPriorMesh) {
            assert(!workingMesh.maxIndex(X_AXIS) && !workingMesh.maxIndex(Y_AXIS));
            for (unsigned x = 0; x < COMPENSATION_MESH_MAX_X; ++x)
                for (unsigned y = 0; y < COMPENSATION_MESH_MAX_Y; ++y)
                    assert(!workingMesh.entry(x, y));
            checkedInitialGrid = true;
        }
        if (meshPrepared && !Calibration::scanSession.aborting() && !disabled) {
            if (cancelFinal) startHeatBedScan();
            if (motorOff) lostHoming = true;
        }
        checkHeaterTargets();
        assert(Extruder::current == &Extruder::tools[0]);
        assertGridPublication();
        drift.waitingObserved |= Calibration::scanPressure.driftWaiting();
        if (drift.cancelDue(HAL::now) && !Calibration::scanSession.aborting())
            startHeatBedScan();
        if (finalNoise && meshPrepared && Calibration::scanSession.retriesRemaining() == Calibration::heatBedScanRetries - 1)
            finalRetryObserved = true;
        if (cancel && ticks == 3)
            startHeatBedScan();
        if (stop && negativeMoves) {
            assert(workingMesh.entry(0, 0) == BedMesh::scanGridMarker);
            Calibration::discardHeatBedScan();
        }
        HAL::now += 10;
    }
    checkHeaterTargets();
    assert(Com::unloadHints == 1);
    assert(externalTargetChange == changeTargets);
    if (thermalDuringSave) {
        assert(saveAttempts == 1 && Printer::printJob.emergencyLocked() && !completed && !errors);
        assert(!storedMesh.available() && !workingMesh.available());
        return 0;
    }
    if (*homeFault) {
        assert(aborted == ScanAbort::EndstopProtection);
        assert(!firstLifts && !negativeMoves && !saveAttempts);
        return 0;
    }
    if (clearanceOverload) {
        assert(aborted == ScanAbort::DmsOverload && xyAtClearanceFault == xyMoveCount);
        assert(!clearedPublications && !meshSaved && !completed && loaded == 1 && disabled == 1);
        assert(negativeMoves > 1 && unpublishedRetreats == 1);
        std::puts("Cleared endpoint raw overload: no cell publication or subsequent XY");
        return 0;
    }
    if (unsupportedCoarseZ) {
        assert(aborted == ScanAbort::AveragePressure && !meshSaved && !completed && !clearedPublications);
        assert(negativeMoves && homedZ > 1 && loaded == 1 && disabled == 1);
        std::printf("Coarse Z fixture: insufficient loaded coordinates rejected with bounded recovery (%u ticks)\n", ticks);
        return 0;
    }
    if (drift.enabled() && drift.mode != ScanDriftPlant::Mode::Relaxes) {
        const ScanAbort expected = drift.mode == ScanDriftPlant::Mode::RawSpike ? ScanAbort::DmsOverload
            : drift.mode == ScanDriftPlant::Mode::Cancel ? ScanAbort::Canceled : ScanAbort::Drift;
        assert(aborted == expected && !negativeMoves && !meshSaved && !completed);
        assert(loaded == 1 && disabled == 1);
        if (drift.mode == ScanDriftPlant::Mode::Sustained)
            assert(drift.elapsed(HAL::now) >= 600000 && drift.elapsed(HAL::now) < 615000);
        if (drift.mode != ScanDriftPlant::Mode::RawSpike)
            assert(drift.waitingObserved && drift.relaxMessages);
        std::printf("Heat bed scan drift guard passed (%s, elapsed_ms=%u)\n", argv[1], drift.elapsed(HAL::now));
        return 0;
    }
    if (traverse.failedLift) {
        assert(aborted == ScanAbort::MaxCompensation && xyMoveCount == traverse.movesAtFailure);
        assert(!meshSaved && !completed);
        std::puts("failed lift: no subsequent XY enqueue or mesh save");
        return 0;
    }
    if (traverse.enabled) {
        std::printf("%s segments=%u diagonal=%u gap_um=%.2f contacts=%u ticks=%u adc=%u z_mm=%.2f saved=%d abort=%u\n",
                    argv[1], traverse.segments, traverse.diagonals, traverse.minimum * 10,
                    traverse.contacts, ticks, Printer::strainGauge.conversionsStarted(), traverse.zTravel / (100. * traverseZScale), meshSaved, unsigned(aborted));
        std::fflush(stdout);
        assert(!traverse.partialLift);
        const double geometricLift = double(scanSettings.fastRetreatSteps) / traverseZScale;
        if (traverse.shape == TraversePlant::Shape::Ridge) {
            assert(traverse.minimum >= geometricLift - 30 && traverse.minimum <= geometricLift - 30 + scanSettings.slowRetreatSteps / traverseZScale);
            assert(traverse.contacts > 0 && meshSaved);
        }
        if (traverse.shape == TraversePlant::Shape::Flat)
            assert(traverse.minimum >= geometricLift && traverse.minimum <= geometricLift + scanSettings.slowRetreatSteps / traverseZScale && !traverse.contacts);

        if (traverse.shape == TraversePlant::Shape::Rising || traverse.shape == TraversePlant::Shape::Falling)
            assert(traverse.minimum >= geometricLift - 18 && traverse.minimum <= geometricLift - 18 + scanSettings.slowRetreatSteps / traverseZScale);
        if (traverse.shape == TraversePlant::Shape::Saddle)
            assert(traverse.minimum >= geometricLift - 10 && traverse.minimum <= geometricLift - 10 + scanSettings.slowRetreatSteps / traverseZScale);
        if (meshSaved) {
            double maxInteriorError = 0;
            for (int x = 1; x < 10; ++x) {
                for (int y = 1; y < 10; ++y) {
                    const double interpolated = (workingMesh.entry(x,y) + workingMesh.entry(x+1,y) +
                                                 workingMesh.entry(x,y+1) + workingMesh.entry(x+1,y+1)) / (4. * traverseZScale);
                    maxInteriorError = std::max(maxInteriorError,
                        std::abs(interpolated - traverse.height(x - 0.5, y - 0.5)));
                }
            }
            // The surface geometry is unchanged. The fitted nodes now
            // include at most half a 1280-step/mm motor step of rounding.
            assert(std::abs(maxInteriorError - (traverse.shape == TraversePlant::Shape::Ridge ? 30 : 0)) <= .5 / traverseZScale);
            std::printf("81 cell centers: largest ideal bilinear error %.2f um\n", maxInteriorError * 10);
        }
        // A rising edge higher than the lift can already load the sensor
        // on arrival; the original retry logic is allowed to abort.
        if (aborted != ScanAbort::None) {
            assert(aborted == ScanAbort::PositioningFailed && traverse.contacts && !meshSaved && !completed);
            return 0;
        }
    }
    if (failXYAt) {
        assert(aborted==ScanAbort::PositioningFailed && homedZ==1 && disabled==1 && loaded==1);
        assert(xyMoveCount==failXYAt && !meshSaved && !completed);
        if (failRevisitXY)
            assert(deferredVisits == 1 && negativeMoves > negativeMovesAtDeferred);
        else if(!truncateXY) assert(!negativeMoves);
    } else if (deferredFault != ScanAbort::None) {
        assert(aborted == deferredFault && deferredVisits == 1);
        assert(negativeMoves == negativeMovesAtDeferred);
        assert(!meshPrepared && !meshSaved && !completed && loaded == 1);
    } else if (injectDisconnection || injectOverload) {
        assert(aborted == (injectOverload ? ScanAbort::DmsOverload : ScanAbort::DmsUnavailable) && negativeMoves == 1);
        assert(homedZ == 1 && disabled == 1 && loaded == 1 && !meshSaved);
    } else if (persistentDeferNoise) {
        assert(aborted == ScanAbort::IdlePressure && deferredVisits == 2);
        assert(!meshPrepared && !meshSaved && !completed && loaded == 1);
    } else if (invalidGrid) {
        assert(aborted == ScanAbort::MeshDimensions && loaded == 1 && disabled == 1);
        assert(!meshPrepared && !meshSaved && !completed);
        assert(workingMesh.available() == withPriorMesh);
        if (withPriorMesh) assert(workingMesh.entry(2, 2) == -47);
    } else if (cancelFinal || motorOff) {
        assert(aborted == (cancelFinal ? ScanAbort::Canceled : ScanAbort::EndstopProtection));
        assert(checkedInitialGrid && !saveAttempts && !completed);
        assert(workingMesh.entry(2, 2) == -47 && storedMesh.entry(2, 2) == -47);
    } else if (saveFailed) {
        assert(aborted == ScanAbort::None && errors == 1 && disabled == 1);
        assert(meshPrepared && !meshSaved && !completed && loaded == 1 && saveAttempts == 1);
        assert(storedMesh.available() == withPriorMesh && workingMesh.available() == withPriorMesh);
        if (withPriorMesh) assert(storedMesh.entry(2, 2) == -47 && workingMesh.entry(2, 2) == -47);
    } else if (stop) {
        assert(aborted == ScanAbort::None && !workingMesh.entry(0, 0) && !meshSaved);
    } else if (cancel) {
        assert(aborted == ScanAbort::Canceled && loaded == 1 && disabled == 1);
        assert(!meshSaved && !completed && ticks == 4 && keepAlives == 3);
        assert(workingMesh.available() == withPriorMesh);
        if (withPriorMesh) assert(workingMesh.entry(2, 2) == -47);
    } else {
        assert(aborted == ScanAbort::None && !errors && !loaded && meshSaved && completed == 1 && disabled == 1);
        const int last = largeGrid ? 10 : 3;
        assert(workingMesh.maxIndex(X_AXIS) == last && workingMesh.maxIndex(Y_AXIS) == last);
        assert(unpublishedRetreats >= unsigned(last * last));
        assert(clearedPublications == unsigned(last * last));
        for (int x = 1; x <= last; ++x) {
            assert(workingMesh.entry(x, 0) == x * (traverse.enabled ? 20 : 1));
            for (int y = 1; y <= last; ++y) {
                const auto expected = traverse.enabled ? std::lround(traverse.height(x - 1, y - 1) * traverseZScale) : -123;
                assert(workingMesh.entry(x, y) == expected && storedMesh.entry(x, y) == expected);
            }
        }
        assert(keepAlives == ticks && negativeMoves > 9);
        assert(storedMesh.available() && saveAttempts == 1 && firstLifts == 1);
        assert(homedXY == 2 && homedZ == homedXY);
        assert(drift.preflightEpochs == 1); // No additional thermal probe or per-cell drift gate.
    }
    if (drift.mode == ScanDriftPlant::Mode::Relaxes) {
        assert(drift.approached && drift.waitingObserved && drift.relaxMessages && meshSaved);
        std::printf("Relaxation preflight: first approach after %u ms\n", drift.firstApproachAt);
    }
    if (finalNoise)
        assert(finalRetryObserved && meshSaved && !loaded && completed == 1);
    if (deferNoise && !persistentDeferNoise && !failRevisitXY)
        assert(deferredVisits == 2 && meshSaved && !loaded);
    if (largeGrid) {
        for (unsigned x = 0; x < 10; ++x)
            for (unsigned y = 0; y < 10; ++y)
                assert(gridVisits[x][y] == ((x == 0 && y == 1) || (x == 9 && y == 0) ? 2 : 1));
        std::puts("100 points: 98 single visits, two recovered cells visited twice");
    }
    std::printf("Heat bed scan replay passed (%s, %u ticks)\n", argv[1], ticks);
}
