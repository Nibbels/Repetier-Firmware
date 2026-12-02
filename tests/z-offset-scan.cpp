#include "ScanSettings.h"
#include "ScanRandom.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <utility>
#include <vector>
#include "CalibrationScan.h"
#include "BedCompensation.h"
#include "BedMesh.h"
#include "PressureMeasurement.h"
#include "scan-strain-gauge.h"

namespace {
using millis_t = uint32_t;
enum { X_AXIS, Y_AXIS, Z_AXIS };
enum { EEPROM_FORMAT = 42, COMPENSATION_MESH_MAX_X = 10, COMPENSATION_MESH_MAX_Y = 10 };
enum { EEPROM_SECTOR_SIZE = 4096, EEPROM_OFFSET_DIMENSION_X = 2, EEPROM_OFFSET_DIMENSION_Y = 4 };
template<class T>
T constrain(T value, T minimum, T maximum) { return std::min(std::max(value, minimum), maximum); }

constexpr uint8_t I2C_ADDRESS_EXTERNAL_EEPROM = 0x50;
constexpr int heatBedScanXStartMm = 15, heatBedScanYStartMm = 30, heatBedScanXEndMm = 5, heatBedScanYEndMm = 5, zOffsetScanRetryDelayMs = 1000;
constexpr uint8_t defaultZOffsetScanIndex = 5;
constexpr int zOffsetScanContactPressureDelta = 33, zOffsetScanRetryPressureDelta = 30;
#define PSTR(text) text
#define UI_STATUS_UPD(text) ((void)(text))
constexpr char UI_TEXT_ZCALIB[] = "z calibrate", UI_TEXT_DO_MHIER_BED_SCAN[] = "scan";
constexpr char ui_text_heat_bed_zoffset_search_status[] = "status", ui_text_heat_bed_zoffset_fix_z1[] = "z1",
               ui_text_heat_bed_zoffset_fix_z2[] = "z2", ui_text_statusmsg[] = "message";

ScanSettings scanSettings = [] {
    ScanSettings settings(1.0f);
    settings.fastApproachSteps = -4;
    settings.slowApproachSteps = -2;
    settings.slowRetreatSteps = 2;
    settings.fastRetreatSteps = 20;
    settings.maxTravelSteps = 600;
    settings.idlePressureMin = -7500;
    settings.idlePressureMax = 7500;
    settings.pressureReadCount = 2;
    settings.pressureReadDelayMs = 15;
    settings.pressureTolerance = 15;
    settings.slowStepDelayMs = 100;
    settings.fastStepDelayMs = 1;
    return settings;
}();
uint8_t fixtureLast = 9;
struct {
    uint32_t messageReturnAt = 0;
    void scheduleMessageReturn(uint32_t deadline) { messageReturnAt = deadline; }
} uid;

unsigned homedZ = 0, homedXY = 0, reported = 0, positiveRetryRetreats = 0, loaded = 0, shutdowns = 0, serviced = 0;
unsigned corrected = 0, pressureSamples = 0, tickCount = 0, negativeMoves = 0;
bool injectNoise = false, injectDisconnection = false, injectOverload = false;
bool tiltSurface = false, tiltOutlier = false;
uint32_t lastUnstableAt = 0;
uint32_t lastMoveAt = 0, acceptedAt = 0;
bool moved = false, returningToZero = false;
ScanAbort abortedWith = ScanAbort::None;
bool meshAvailable = true, tinyFixture = false;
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
namespace Printer {
struct {
    int32_t steps[2]={};
    int32_t lastQueuedSteps(uint8_t axis) const { return steps[axis]; }
} cartesianPlanner;
int32_t xyMotor[2]={};
bool areAxisHomed() { return homedZ != 0; }
ScanStrainGauge strainGauge;
bool blockAll = false;
struct { bool busy=false, blocked=false; bool isIdle() const { return !busy && !blocked; } bool isBusy() const { return busy; } bool commandsBlocked() const { return blocked; } bool emergencyLocked()const{return false;} } printJob;
struct { bool paused=false, servicing=false; bool isPaused() const { return paused; } bool blocksCalibration() const { return paused || servicing; } } pause;
struct { void cancel() {} void schedule(uint32_t) {} } idleStatus;
struct { void recordActivity(uint32_t) {} } inactivity;
struct {
    long position = 0;
    long scanSteps() const { return position; }
} zMotion;
float axisStepsPerMM[3] = {160, 160, 100};
float axisMMPerSteps[3] = {1.0f / 160, 1.0f / 160, 1.0f / 100};
float homingFeedrate[3] = {60, 60, 5};
float stepsPerMm(uint8_t axis) { return axisStepsPerMM[axis]; }
float axisLengthMm(uint8_t) { return 100; }
float mmPerStep(uint8_t axis) { return axisMMPerSteps[axis]; }
float axisHomingFeedrate(uint8_t axis) { return homingFeedrate[axis]; }
void homeAxis(bool x, bool y, bool z) {
    assert(y);
    if (onHome)
        onHome();
    if (z) {
        assert(x);
        ++homedZ;
        zMotion.position = 0;
    } else {
        ++homedXY;
        returningToZero = true;
    }
}
bool queueRelativeMMCoordinates(float x, float y, float z, float e, float, bool wait, bool endstop) {
    assert(wait && endstop && !e && !z);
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
bool scriptActive=false;
bool flashScriptActive(){return scriptActive;}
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
template<class... Args> void printF(Args...) {}
template<class... Args> void printFLN(Args...) {}
}

void showAbortScanReason(const char*, ScanAbort reason) { abortedWith = reason; }
void showMyPage(void*, void*, void*, void*) {}
namespace ExternalEeprom {
uint16_t readWord(int address, unsigned int offset) {
    assert(address == I2C_ADDRESS_EXTERNAL_EEPROM);
    assert(offset == EEPROM_SECTOR_SIZE + EEPROM_OFFSET_DIMENSION_X || offset == EEPROM_SECTOR_SIZE + EEPROM_OFFSET_DIMENSION_Y);
    return 9;
}
}
bool moveZ(long steps) {
    if (steps < 0 && !returningToZero) {
        assert(!Printer::strainGauge.disconnected && (!injectOverload || !negativeMoves));
        assert(!moved || static_cast<int32_t>(acceptedAt - lastMoveAt) > 0);
        ++negativeMoves;
        if (injectDisconnection)
            Printer::strainGauge.disconnected = true;
    } else if (!returningToZero && injectNoise && steps == scanSettings.fastRetreatSteps) {
        assert(HAL::now - lastUnstableAt >= zOffsetScanRetryDelayMs);
        ++positiveRetryRetreats;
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
    if (injectOverload && negativeMoves)
        return -10000;
    if (injectNoise && pressureSamples < 10)
        return Printer::strainGauge.conversionsStarted() % 2 ? 700 : 500;
    long contact = -124;
    if (tiltSurface && !probePoints.empty()) {
        const auto xy = probePoints.back();
        contact += long((xy.first - 50) / 5 + (xy.second - 60) / 5);
        if (tiltOutlier && probePoints.size() == 2) contact += 60;
    }
    return Printer::zMotion.scanSteps() <= contact ? 600 : 500;
}
namespace ZScrewAdjustment {
void calculate() {
    assert(Printer::zMotion.scanSteps() == 0);
    ++reported;
}
}
} // namespace

namespace EEPROM { bool settingsReady(){return true;} }
namespace PrintLine {
bool hasLines() { return false; }
bool directMoveActive() { return false; }
int32_t guardedAxisPosition(uint8_t axis) { return Printer::xyMotor[axis]; }
}
#include "scan-pressure-firmware.inc"
#include "BedMeshState.h"
#include "BedMeshInterpolation.h"

namespace {
WorkingBedMesh workingMesh{};
void discardMeshOffsetTransfer() {}
long getZMeshDepth_CurrentXY() {
    assert(!probePoints.empty());
    const auto point = probePoints.back();
    // Exercise the real bilinear interpolation at executed nominal XY.
    return workingMesh.depthAt(std::lround(point.first * Printer::stepsPerMm(X_AXIS)),
                                 std::lround(point.second * Printer::stepsPerMm(Y_AXIS)));
}
}

char WorkingBedMesh::loadSector(unsigned int address, void (*)()) {
    assert(address == EEPROM_SECTOR_SIZE);
    ++loaded;
    if (!meshAvailable)
        return 1;
    cells_[0][0] = EEPROM_FORMAT;
    for (unsigned x = 1; x <= fixtureLast; ++x) {
        recordScanColumn(x, x == 1 ? 0 : x == fixtureLast ? 100 : tinyFixture ? 40 : x * 10);
        for (unsigned y = 1; y <= fixtureLast; ++y)
            recordScanPoint(x, y, y == 1 ? 0 : y == fixtureLast ? 100 : tinyFixture ? 50 : y * 10 + 10, -100);
    }
    return 0;
}
void WorkingBedMesh::updateExtents() { ++corrected; }
void WorkingBedMesh::report(char mode) const { assert(mode == 1); }

#include "bed-mesh-scan-firmware.inc"

const ScanSettings& Calibration::probeSettings() { return scanSettings; }
bool Calibration::moveZ(int32_t steps, bool) { return ::moveZ(steps); }
void Calibration::showAbortScanReason(const void* text, ScanAbort reason) {
    ::showAbortScanReason(static_cast<const char*>(text), reason);
}

bool isAnyScanRunning();

#include "DiagnosticHistory.h"
namespace DiagnosticHistory {
void recordScan(ScanAbort,ScanKind){}
}
#include "z-offset-scan-firmware.inc"

bool heatBedScanRunning() { return false; }
bool Calibration::zOffsetScanRunning() { return zOffsetScan.active(); }
void Calibration::tickHeatBedScan() { assert(false); }
void Calibration::discardHeatBedScan() {}
void Calibration::tickZOffsetScan() { zOffsetScan.tick(); }
void Calibration::discardZOffsetScan() { zOffsetScan.discard(); }

#include "scan-dispatch-firmware.inc"

int main(int argc, char** argv) {
    assert(argc == 2);
    if (!std::strcmp(argv[1], "plane-math")) {
        assert(BedMesh::reloadActive());
        // Non-planar reference geometry, affine change in actual mm.
        // Include irregular edge intervals; index-space slopes are wrong.
        const auto old = [](unsigned x,unsigned y) { return short(-1000 + 2*x*x - y*y); };
        const auto shift = [](int32_t x,int32_t y) { return int32_t(12 + 2*x - 3*y); };
        for(unsigned x=1;x<=9;++x)
            for(unsigned y=1;y<=9;++y)
                workingMesh.recordScanPoint(x,y,workingMesh.entry(0,y),old(x,y));
        BedMesh::TiltMeasurements m{20,80,30,90,{
            shift(20,30),shift(80,30),shift(80,90),shift(20,90),shift(50,60)}};
        bool above=false;
        const auto unchanged = [&] {
            for(unsigned x=1;x<=9;++x)
                for(unsigned y=1;y<=9;++y) assert(workingMesh.entry(x,y)==old(x,y));
            assert(!workingMesh.hasUnsavedChanges() && !corrected);
        };
        m.residual[1]+=60;
        assert(BedMesh::applyTilt(m,5,96,above)==ScanAbort::UnevenBed);
        unchanged();
        m.residual[1]-=60;
        m.residual[4]+=60;
        assert(BedMesh::applyTilt(m,5,96,above)==ScanAbort::UnevenBed);
        unchanged();
        m.residual[4]-=60;
        assert(BedMesh::applyTilt(m,5,-1500,above)==ScanAbort::MeshHeight);
        unchanged();
        auto overflow=m;
        for(auto& d:overflow.residual) d-=32768;
        assert(BedMesh::applyTilt(overflow,5,96,above)==ScanAbort::MeshOverflow);
        unchanged();
        auto collapsed=m;collapsed.x1=collapsed.x0;
        assert(BedMesh::applyTilt(collapsed,5,96,above)==ScanAbort::MeshDimensions);
        unchanged();
        assert(BedMesh::applyTilt(m,5,96,above)==ScanAbort::None);
        assert(!above && corrected==1 && workingMesh.hasUnsavedChanges());
        for(unsigned x=1;x<=9;++x)
            for(unsigned y=1;y<=9;++y)
                assert(workingMesh.entry(x,y)==old(x,y)+shift(workingMesh.entry(x,0),workingMesh.entry(0,y)));
        return 0;
    }
    if (!std::strcmp(argv[1], "busy-admission")) {
        Printer::printJob.busy=true;
        zOffsetScan.startOrCancel(false);
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::printJob.busy=false;
        Printer::printJob.blocked=true;
        zOffsetScan.startOrCancel(true);
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::printJob.blocked=false;
        Printer::pause.paused=true;
        zOffsetScan.startOrCancel(false);
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::pause.paused=false;
        Printer::pause.servicing=true;
        zOffsetScan.startOrCancel(false);
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::pause.servicing=false;
        GCodeInput::scriptActive=true;
        zOffsetScan.startOrCancel(false);
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        GCodeInput::scriptActive=false;
        injectPauseAtAdmission=true;
        zOffsetScan.startOrCancel(false);
        assert(!injectPauseAtAdmission && Printer::pause.paused);
        assert(!zOffsetScan.active() && !homedZ && !homedXY);
        Printer::pause.paused=false;
        zOffsetScan.startOrCancel(false);
        assert(zOffsetScan.active());
        Printer::printJob.busy=true;
        zOffsetScan.startOrCancel(false);
        assert(Calibration::scanSession.aborting());
        return 0;
    }
    tiltOutlier = !std::strcmp(argv[1], "level-outlier");
    tiltSurface = tiltOutlier || !std::strcmp(argv[1], "level-tilt");
    const bool levelCancel = !std::strcmp(argv[1], "level-cancel");
    bool cancelIssued=false;
    const bool levelTiny = !std::strcmp(argv[1], "level-tiny");
    const bool level = !std::strcmp(argv[1], "level") || tiltSurface || levelCancel || levelTiny;
    const bool retry = !std::strcmp(argv[1], "retry");
    if (!std::strcmp(argv[1], "xy-refused")) failXYAt=1;
    if (!std::strcmp(argv[1], "xy-truncated")) { failXYAt=1; truncateXY=true; }
    const bool missing = !std::strcmp(argv[1], "missing-mesh");
    const bool cancel = !std::strcmp(argv[1], "cancel-during-home");
    const bool stop = !std::strcmp(argv[1], "stop-during-home");
    const bool tinyMesh = !std::strcmp(argv[1], "tiny-mesh");
    const bool noInterior = !std::strcmp(argv[1], "no-interior");
    const bool weighted = !std::strcmp(argv[1], "weighted");
    tinyFixture = tinyMesh || noInterior || levelTiny;
    if (tinyFixture)
        fixtureLast = noInterior ? 2 : 3;
    if (cancel) {
        onHome = [] {
            onHome = nullptr;
            zOffsetScan.startOrCancel(false);
            assert(zOffsetScan.active() && abortedWith == ScanAbort::None);
        };
    }
    if (stop) {
        onHome = [] {
            onHome = nullptr;
            Printer::blockAll = true;
            discardScans();
            assert(zOffsetScan.active());
        };
    }
    meshAvailable = !missing;
    injectNoise = retry;
    injectDisconnection = !std::strcmp(argv[1], "disconnected");
    injectOverload = !std::strcmp(argv[1], "overload");
    HAL::now = retry ? UINT32_MAX - 900 : 0;
    zOffsetScan.restorePoint({3, 4});
    if (weighted) {
        auto settings = zOffsetScan.settings();
        settings.learningGradient = 1.0f;
        zOffsetScan.configure(settings);
    }
    zOffsetScan.startOrCancel(level);
    while (zOffsetScan.active()) {
        assert(++tickCount <= 15000);
        Printer::strainGauge.service(HAL::now, probeDigits());
        handleScanWorkTasks(true);
        assert(serviced == tickCount);
        HAL::now += 10;
        if(levelCancel && !cancelIssued && zOffsetScan.active() && probePoints.size()==2) {
            cancelIssued=true;
            zOffsetScan.startOrCancel(true);
        }
    }
    if (levelCancel || tiltOutlier || levelTiny) {
        assert(abortedWith == (levelCancel ? ScanAbort::Canceled :
                               tiltOutlier ? ScanAbort::UnevenBed : ScanAbort::MeshDimensions));
        assert(!corrected && !reported && !workingMesh.hasUnsavedChanges());
        for(unsigned x=1;x<=fixtureLast;++x)
            for(unsigned y=1;y<=fixtureLast;++y)
                assert(workingMesh.entry(x,y)==-100);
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
    } else if (missing) {
        assert(abortedWith == ScanAbort::MissingMesh && shutdowns == 1);
        assert(tickCount == 4 && loaded == 1 && homedZ == 2 && !reported && !corrected);
    } else {
        assert(abortedWith == ScanAbort::None && reported == 1 && uid.messageReturnAt != 0 && workingMesh.hasUnsavedChanges());
        assert(homedZ == (level ? 5u : 1u) && corrected == 1 && homedXY == homedZ);
        assert(loaded == 1 && negativeMoves > 0);
        const int checkX = tinyMesh ? 2 : weighted ? 3 : 4;
        const int checkY = tinyMesh ? 2 : 4;
        if (tiltSurface) {
            for(unsigned x=1;x<=9;++x)
                for(unsigned y=1;y<=9;++y) {
                    const long expected=-123+(workingMesh.entry(x,0)-50)/5+(workingMesh.entry(0,y)-60)/5;
                    assert(std::abs(long(workingMesh.entry(x,y))-expected)<=2);
                }
        } else assert(workingMesh.entry(checkX, checkY) == -123);
        if(level) {
            const auto saved=zOffsetScan.settings();
            assert(saved.point.x==3 && saved.point.y==4 && saved.learningRate==1.0f && saved.learningGradient==0.0f);
        }
        assert(positiveRetryRetreats == static_cast<unsigned>(retry));
        const std::vector<std::pair<float, float>> expected = level
            ? std::vector<std::pair<float, float>>{{20, 30}, {80, 30}, {80, 90}, {20, 90}, {50, 60}}
            : tinyMesh ? std::vector<std::pair<float, float>>{{40, 50}}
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

            if (level || weighted || tinyMesh) {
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
    std::printf("Z-offset scan replay passed (%s)\n", argv[1]);
}
