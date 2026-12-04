/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

#include "Repetier.h"
#include "DiagnosticHistory.h"
#include "BedMesh.h"
#include "ScanProbe.h"
#include "GCodeInput.h"

constexpr int heatBedScanDelayMs = 1000;

namespace {

using Calibration::PressureResult;
using Calibration::ProbeProgress;

class HeatBedScan {
public:
    bool active() const { return phase_ != Phase::Idle; }
    void startOrCancel();
    void tick();
    void discard();

private:
    enum class Phase : uint8_t {
        Idle,
        Initialize,
        HomeForMesh,
        MoveToMeshStart,
        MeasureInitialPressure,
        InitializeGrid,
        AdvanceColumn,
        StartColumn,
        RetryHomeY,
        RetryHomeZ,
        RetryReturnToPoint,
        RetryMeasureBaseline,
        ArmPointRetries,
        CheckPointPressure,
        MeasureMeshPoint,
        FinishMeshPoint,
        RevisitMissing,
        HomeAfterMesh,
        UpdateMeshExtents,
        YieldBeforeMeshPreparation,
        PrepareMesh,
        CheckFinalPressure,
        SaveMesh,
        Aborting,
    };

    void abort();
    void finish();
    void showStatus();
    void initialize();
    void homeForMesh();
    void moveToMeshStart();
    void measureInitialPressure();
    void initializeGrid();
    void advanceColumn();
    void startColumn();
    void retryHomeY();
    void retryHomeZ();
    void retryReturnToPoint();
    void retryMeasureBaseline();
    void armPointRetries();
    void checkProbePressure();
    void measureMeshPoint();
    void finishMeshPoint();
    void advanceGrid();
    void revisitMissing();
    bool liftForRevisit();
    bool recordPoint(short z);
    void homeAfterMesh();
    void updateMeshExtents();
    void prepareMesh();
    void checkFinalPressure();
    void saveMesh();

    volatile Phase phase_ = Phase::Idle;
    millis_t lastCheckMs_ = 0;
    long xSteps_ = 0;
    long ySteps_ = 0;
    long yStrideSteps_ = 0;
    uint8_t xIndex_ = 0;
    uint8_t yIndex_ = 0;
    int8_t yIndexDirection_ = 0;
    short baselineDigits_ = 0;
    bool revisiting_ = false;
    bool stabilityRequired_ = false;
};

HeatBedScan heatBedScan;

void HeatBedScan::startOrCancel() {
    if (phase_ == Phase::Aborting)
        return;
    if (active()) {
        Calibration::scanSession.requestAbort(ScanAbort::Canceled);
        return;
    }

    if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration() || GCodeInput::flashScriptActive()) {
        Com::printFLN(Com::tPrintingIsInProcessError);
        showError((void*)ui_text_heat_bed_scan, (void*)ui_text_operation_denied);
        return;
    }

#if NUM_EXTRUDER > 1
    // Mesh headers use the reference nozzle's coordinates. A shared load
    // cell cannot identify which nozzle made contact.
    if (Extruder::current->id != 0) {
        showError(ui_text_heat_bed_scan, PSTR("Select T0 first"));
        return;
    }
#endif
    // Pause requests may be published by Timer1. Check and publish the
    // mutually exclusive scan phase with interrupts masked.
    InterruptProtectedBlock lock;
    if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration())
        return;
    Calibration::scanSession.reset();
    phase_ = Phase::Initialize;
}

void HeatBedScan::tick() {
    if (!active())
        return;
    if (Calibration::scanSession.aborting()) {
        abort();
        return;
    }

    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    GCodeInput::keepAlive(Calibrating);
    showStatus();
    if (Calibration::scanSession.takeRetryRequest()) {
        Calibration::scanProbe.reset();
        phase_ = Phase::RetryHomeY;
    }

    // A single phase runs before the foreground services the firmware again.
    switch (phase_) {
    case Phase::Idle:
    case Phase::Aborting: break;
    case Phase::Initialize: initialize(); break;
    case Phase::HomeForMesh: homeForMesh(); break;
    case Phase::MoveToMeshStart: moveToMeshStart(); break;
    case Phase::MeasureInitialPressure: measureInitialPressure(); break;
    case Phase::InitializeGrid: initializeGrid(); break;
    case Phase::AdvanceColumn: advanceColumn(); break;
    case Phase::StartColumn: startColumn(); break;
    case Phase::RetryHomeY: retryHomeY(); break;
    case Phase::RetryHomeZ: retryHomeZ(); break;
    case Phase::RetryReturnToPoint: retryReturnToPoint(); break;
    case Phase::RetryMeasureBaseline: retryMeasureBaseline(); break;
    case Phase::ArmPointRetries: armPointRetries(); break;
    case Phase::CheckPointPressure: checkProbePressure(); break;
    case Phase::MeasureMeshPoint: measureMeshPoint(); break;
    case Phase::FinishMeshPoint: finishMeshPoint(); break;
    case Phase::RevisitMissing: revisitMissing(); break;
    case Phase::HomeAfterMesh: homeAfterMesh(); break;
    case Phase::UpdateMeshExtents: updateMeshExtents(); break;
    case Phase::YieldBeforeMeshPreparation: phase_ = Phase::PrepareMesh; break;
    case Phase::PrepareMesh: prepareMesh(); break;
    case Phase::CheckFinalPressure: checkFinalPressure(); break;
    case Phase::SaveMesh: saveMesh(); break;
    }
}

void HeatBedScan::showStatus() {
    if (phase_ == Phase::MeasureInitialPressure || stabilityRequired_) {
        if (Calibration::scanPressure.driftWaiting()) {
            UI_STATUS("Relax or wait");
        } else {
            UI_STATUS("Checking DMS");
        }
        return;
    }
    UI_STATUS(UI_TEXT_HEAT_BED_SCAN);
}

void HeatBedScan::abort() {
    phase_ = Phase::Aborting;
    const auto reason = Calibration::scanSession.takeAbort();
    DiagnosticHistory::recordScan(reason,DiagnosticHistory::ScanKind::HeatBed);
    Calibration::showAbortScanReason((void*)ui_text_heat_bed_scan, reason);

    const bool retreated = Calibration::moveZ(int(Printer::stepsPerMm(Z_AXIS) * 5));
    if (retreated && !ScanSession::retreatOnly(reason))
        Printer::homeAxis(true, true, true);
    // A nested move/homing wait can latch the terminal stop. Let the
    // outer scan dispatcher perform the deferred discard without releasing torque.
    if(Printer::printJob.emergencyLocked())return;
    Printer::disableAllSteppersNow();

    Printer::idleStatus.schedule(HAL::timeInMilliseconds() + 30000);
    if (!BedMesh::reloadActive())
        BedMesh::clearWorking();

    finish();
}

void HeatBedScan::discard() {
    // An admitted scan has replaced the RAM mesh once initialization ran.
    if (active() && phase_ != Phase::Initialize)
        BedMesh::clearWorking();
    finish();
}

void HeatBedScan::finish() {
    phase_ = Phase::Idle;
    Calibration::scanProbe.reset();
    Calibration::scanProbe.forgetPreviousPoint();
    Calibration::scanSession.reset();
    stabilityRequired_ = false;
}

void HeatBedScan::initialize() {
    // Drain the old motion/Advance owner before removing E holding torque.
    // The local DMS baseline must be taken with the extruder motors off.
    if (!Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Cancel) ||
        Calibration::scanSession.aborting())
        return;
    Extruder::disableAllExtruders();
    Printer::idleStatus.cancel();
    Calibration::scanProbe.reset();
    stabilityRequired_ = false;
    Com::printFLN(PSTR("Scan: free hotend; release filament or wait"));

    // Suspend compensation before replacing its working mesh.
    Printer::disableCMPnow(false);
    BedMesh::clearWorking();

    phase_ = Phase::HomeForMesh;
}

void HeatBedScan::homeForMesh() {
    // start at the home position
    Printer::homeAxis(true, true, true);
    if (Calibration::scanSession.aborting())
        return;
    if (!Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))
        return;

    // move a bit away from the heat bed in order to achieve better measurements in case of hardware configurations where the extruder is very close to the heat bed after the z-homing
    if (!Calibration::moveZ(long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm)))
        return;

    phase_ = Phase::MoveToMeshStart;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::moveToMeshStart() {
    // move to the first position
    if (!Calibration::moveXYSteps(Calibration::probeSettings().x.startSteps, 0, Printer::axisHomingFeedrate(X_AXIS)))
        return;
    if (!Calibration::moveXYSteps(0, Calibration::probeSettings().y.startSteps, Printer::axisHomingFeedrate(Y_AXIS)))
        return;

    phase_ = Phase::MeasureInitialPressure;
    Calibration::scanPressure.resetStability();
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::measureInitialPressure() {
    if (HAL::timeInMilliseconds() - lastCheckMs_ < heatBedScanDelayMs)
        return;

    const auto result = Calibration::scanPressure.waitForStability(baselineDigits_);
    if (result == PressureResult::Pending)
        return;
    if (result != PressureResult::Stable) {
        Calibration::scanSession.requestAbort(ScanAbort::AveragePressure);
        return;
    }

    phase_ = Phase::InitializeGrid;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::initializeGrid() {
    revisiting_ = false;
    xSteps_ = Calibration::probeSettings().x.startSteps;
    ySteps_ = Calibration::probeSettings().y.startSteps;
    yStrideSteps_ = Calibration::probeSettings().y.strideSteps; // we start to move the heat bed from the back to the front
    yIndexDirection_ = 1;
    xIndex_ = 2;
    yIndex_ = 2;

    // store also the version of this heat bed compensation mesh
    BedMesh::beginScanGrid();

    phase_ = Phase::StartColumn;
}

void HeatBedScan::advanceColumn() {
    const long nextPosition = xSteps_ + Calibration::probeSettings().x.strideSteps;
    if (nextPosition > Calibration::probeSettings().x.maxPositionSteps) {
        // Complete the raw grid before any preparation or publication.
        revisiting_ = true;
        phase_ = Phase::RevisitMissing;
        return;
    }

    // move to the next x-position
    if (!Calibration::moveXYSteps(Calibration::probeSettings().x.strideSteps, 0, Printer::axisHomingFeedrate(X_AXIS)))
        return;
    xSteps_ += Calibration::probeSettings().x.strideSteps;
    xIndex_++;

    if (xIndex_ >= COMPENSATION_MESH_MAX_X) {
        Calibration::scanSession.requestAbort(ScanAbort::MeshDimensions);
        return;
    }

    if (yStrideSteps_ > 0) {
        // we were moving from the front to the back during this column, so we have to move from the back to the front during the next column
        yStrideSteps_ = -Calibration::probeSettings().y.strideSteps; // we start to move the heat bed from the back to the front
        yIndexDirection_ = -1;
    } else {
        // we were moving from the back to the front during this column, so we have to move from the front to the back during the next column
        yStrideSteps_ = Calibration::probeSettings().y.strideSteps; // we start to move the heat bed from the back to the front
        yIndexDirection_ = 1;
    }

    phase_ = Phase::StartColumn;
}

void HeatBedScan::startColumn() {
    // safety checks
    if (xSteps_ <= Calibration::probeSettings().x.maxPositionSteps) {
        // remember also the exact x-position of this row/column
        const float mm = float(xSteps_) / Printer::stepsPerMm(X_AXIS) + 0.5f;
        if (!(mm >= 0.0f && mm < 32768.0f)) {
            Calibration::scanSession.requestAbort(ScanAbort::MeshDimensions);
            return;
        }
        BedMesh::recordScanColumn(xIndex_, int16_t(mm));

        phase_ = Phase::ArmPointRetries;
        lastCheckMs_ = HAL::timeInMilliseconds();

        return;
    }

    // we end up here when the scan is complete
    phase_ = Phase::HomeAfterMesh;
}

__attribute__((noinline, noclone)) void HeatBedScan::retryHomeY() {
    if (!Calibration::moveZ(long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm)))
        return;
    Printer::homeAxis(false, true, false);                             //Home Y
    if (Calibration::scanSession.aborting())
        return;

    Calibration::scanSession.consumeRetry();
    phase_ = Phase::RetryHomeZ;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

__attribute__((noinline, noclone)) void HeatBedScan::retryHomeZ() {
    // home the z-axis in order to find the starting point again
    Printer::homeAxis(false, false, true);                             // Neben Bett: Home Z
    if (Calibration::scanSession.aborting())
        return;
    if (!Calibration::moveZ(long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm)))
        return;
    Calibration::scanProbe.forgetPreviousPoint();

    phase_ = Phase::RetryReturnToPoint;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::retryReturnToPoint() {
    if (!Calibration::moveXYSteps(0, ySteps_, Printer::axisHomingFeedrate(Y_AXIS)))
        return;

    phase_ = Phase::RetryMeasureBaseline;
    Calibration::scanPressure.resetStability();
    stabilityRequired_ = true;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

__attribute__((noinline, noclone)) void HeatBedScan::retryMeasureBaseline() {
    if (HAL::timeInMilliseconds() - lastCheckMs_ < heatBedScanDelayMs)
        return;

    // The full recovery has already restored clearance and waited 1 s.
    // Use the same fresh, retryable zero as for every other point.
    checkProbePressure();
}

void HeatBedScan::armPointRetries() {
    Calibration::scanSession.armRetries(Calibration::heatBedScanRetries);
    phase_ = Phase::CheckPointPressure;
}

void HeatBedScan::checkProbePressure() {
    // Re-establish unloaded stability after recovery,
    // while keeping the ordinary per-node zero window short.
    if (stabilityRequired_) {
        const auto result = Calibration::scanPressure.waitForStability(baselineDigits_);
        if (result == PressureResult::Pending)
            return;
        if (result != PressureResult::Stable) {
            Calibration::scanSession.requestAbort(ScanAbort::AveragePressure);
            return;
        }
        stabilityRequired_ = false;
    }
    const auto& settings = Calibration::probeSettings();
    const millis_t elapsed = HAL::timeInMilliseconds() - lastCheckMs_;
    const uint16_t remaining = elapsed < settings.idleDelayMs ? settings.idleDelayMs - elapsed : 0;
    const auto progress = Calibration::scanProbe.preparePoint(settings.contactPressureDelta, settings.retryPressureDelta, remaining,
                                                              !revisiting_);
    if (progress == ProbeProgress::Deferred) {
        // No approach occurred. Return to the same clearance used for
        // the initial XY positioning before leaving this unknown point.
        if (!recordPoint(BedMesh::missingScanPoint) || !liftForRevisit())
            return;
        Calibration::scanProbe.reset();
        Calibration::scanProbe.forgetPreviousPoint();
        advanceGrid();
        return;
    }
    if (progress != ProbeProgress::Done)
        return;
    phase_ = Phase::MeasureMeshPoint;
}

void HeatBedScan::measureMeshPoint() {
    if (Calibration::scanProbe.measurePoint() == ProbeProgress::Done)
        phase_ = Phase::FinishMeshPoint;
}

bool HeatBedScan::recordPoint(short z) {
    // remember the z-position and the exact y-position of this row/column
    const float mm = float(ySteps_) / Printer::stepsPerMm(Y_AXIS) + 0.5f;
    if (!(mm >= 0.0f && mm < 32768.0f)) {
        Calibration::scanSession.requestAbort(ScanAbort::MeshDimensions);
        return false;
    }
    BedMesh::recordScanPoint(xIndex_, yIndex_, int16_t(mm), z);
    return true;
}

void HeatBedScan::finishMeshPoint() {
    // Keep the candidate in ScanProbe until the retreat and its settled
    // pressure check have succeeded. A retry or fault cannot publish a cell.
    const long z = Calibration::scanProbe.measuredZ();
    if (z < INT16_MIN || z >= BedMesh::missingScanPoint) {
        Calibration::scanSession.requestAbort(ScanAbort::MeshOverflow);
        return;
    }
    if (Calibration::scanProbe.retreat() != ProbeProgress::Done || Calibration::scanSession.aborting())
        return;
    if (!recordPoint(short(z)))
        return;
    if (revisiting_) {
        phase_ = Phase::RevisitMissing;
        return;
    }
    advanceGrid();
}

bool HeatBedScan::liftForRevisit() {
    const long clearance = long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm);
    const long current = Printer::zMotion.scanSteps();
    return !Calibration::scanSession.aborting() &&
           (current >= clearance || Calibration::moveZ(clearance - current));
}

void HeatBedScan::revisitMissing() {
    const auto& settings = Calibration::probeSettings();
    for (uint8_t x = 2; x <= BedMesh::maxIndex(X_AXIS); ++x) {
        for (uint8_t y = 2; y <= BedMesh::maxIndex(Y_AXIS); ++y) {
            if (BedMesh::entry(x, y) != BedMesh::missingScanPoint)
                continue;
            const long nextX = settings.x.startSteps + long(x - 2) * settings.x.strideSteps;
            const long nextY = settings.y.startSteps + long(y - 2) * settings.y.strideSteps;
            if (!liftForRevisit())
                return;
            if (!Calibration::moveXYSteps(nextX - xSteps_, nextY - ySteps_,
                                          RMath::min(Printer::axisHomingFeedrate(X_AXIS), Printer::axisHomingFeedrate(Y_AXIS))))
                return;
            xSteps_ = nextX;
            ySteps_ = nextY;
            xIndex_ = x;
            yIndex_ = y;
            Calibration::scanProbe.forgetPreviousPoint();
            phase_ = Phase::ArmPointRetries;
            lastCheckMs_ = HAL::timeInMilliseconds();
            return;
        }
    }
    phase_ = Phase::HomeAfterMesh;
}

void HeatBedScan::advanceGrid() {
    const long nextPosition = ySteps_ + yStrideSteps_;
    const bool columnComplete = yStrideSteps_ > 0 ? nextPosition > Calibration::probeSettings().y.maxPositionSteps
                                                  : nextPosition < Calibration::probeSettings().y.startSteps;
    if (columnComplete) {
        phase_ = Phase::AdvanceColumn;
        return;
    }

    // move to the next y-position
    if (!Calibration::moveXYSteps(0, yStrideSteps_, Printer::axisHomingFeedrate(Y_AXIS)))
        return;
    ySteps_ += yStrideSteps_;
    yIndex_ += yIndexDirection_;

    if (yIndex_ >= COMPENSATION_MESH_MAX_Y) {
        Calibration::scanSession.requestAbort(ScanAbort::MeshDimensions);
        return;
    }

    phase_ = Phase::ArmPointRetries;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::homeAfterMesh() {
    // avoid to crash the extruder against the heat bed during the following homing
    if (!Calibration::moveZ(int(Printer::stepsPerMm(Z_AXIS) * 5)))
        return;

    // move back to the home position
    Printer::homeAxis(true, true, true);
    if (Calibration::scanSession.aborting())
        return;

    phase_ = Phase::UpdateMeshExtents;
}

void HeatBedScan::updateMeshExtents() {
    BedMesh::updateExtents();

    phase_ = Phase::YieldBeforeMeshPreparation;
}

void HeatBedScan::prepareMesh() {

    // prepare the heat bed compensation mesh for fast usage during the actual printing
    if (BedMesh::prepareWorking()) {
        Calibration::scanSession.requestAbort(ScanAbort::MeshDimensions);
        return;
    }

    Calibration::scanSession.armRetries(Calibration::heatBedScanRetries);
    phase_ = Phase::CheckFinalPressure;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::checkFinalPressure() {
    short pressure;
    if ((HAL::timeInMilliseconds() - lastCheckMs_) < heatBedScanDelayMs) {
        // do not check too early
        return;
    }

    // Require a stable final force window before publishing the scan.
    // No original-idle comparison: local zero may legitimately drift.
    const auto result = Calibration::scanPressure.average(pressure);
    if (result == PressureResult::Pending)
        return;
    if (result != PressureResult::Stable) {
        if (result == PressureResult::Unstable && Calibration::scanSession.consumeRetry())
            return;
        Calibration::scanSession.requestAbort(ScanAbort::AveragePressure);
        return;
    }

    Printer::disableAllSteppersNow();
    phase_ = Phase::SaveMesh;
}

void HeatBedScan::saveMesh() {
    // save the determined values to the EEPROM
    const bool saved = BedMesh::saveScannedGrid();
    Printer::idleStatus.schedule(HAL::timeInMilliseconds());
    if (!saved) {
        showError(ui_text_heat_bed_scan, ui_text_mesh_save_failed);
        finish();
        return;
    }

    showInformation(PSTR(UI_TEXT_HEAT_BED_SCAN_DONE), (void*)ui_text_saving_success, PSTR(UI_TEXT_OK)); // Tell user the scan was a success

    finish();
}

} // namespace

bool heatBedScanRunning() {
    return heatBedScan.active();
}

void startHeatBedScan() {
    if(!EEPROM::settingsReady())return;
    if (!Calibration::zOffsetScanRunning())
        heatBedScan.startOrCancel();
}

void Calibration::tickHeatBedScan() { heatBedScan.tick(); }
void Calibration::discardHeatBedScan() { heatBedScan.discard(); }
