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

constexpr uint32_t preciseBedScanWarmupSeconds = 600;
constexpr uint32_t preciseBedScanCalibrationSeconds = 600;
constexpr int heatBedScanProbeNozzleC = 100;
constexpr int heatBedScanAbsBedC = 100;
constexpr int heatBedScanAbsNozzleC = 240;

constexpr int heatBedScanCalibrationPointMm = 100;
constexpr int heatBedScanDelayMs = 1000;

static short testExtruderTemperature(void) // Funktion ist speziell für HBS Scan.
{
    if (Extruder::current->tempControl.targetTemperatureC > MAX_ROOM_TEMPERATURE) {
        // we have to wait until the target temperature is reached
        if ((Extruder::current->tempControl.currentTemperatureC + TEMP_TOLERANCE) < Extruder::current->tempControl.targetTemperatureC) {
            // wait until the extruder has reached its target temperature
            UI_STATUS_UPD(UI_TEXT_HEATING_UP);
            return -1;
        }
        if ((Extruder::current->tempControl.currentTemperatureC - TEMP_TOLERANCE) > Extruder::current->tempControl.targetTemperatureC) {
            // wait until the extruder has reached its target temperature
            UI_STATUS_UPD(UI_TEXT_COOLING_DOWN);
            return -1;
        }
        /* else (inside temp_tolerance), return 0, dont wait anymore */
    } else {
        // we have to wait until the current temperatur is below something which would be too warm
        if (Extruder::current->tempControl.currentTemperatureC > MAX_ROOM_TEMPERATURE + 20 /*orig: 65+*/) {
            // wait until the extruder has reached its target temperature
            UI_STATUS_UPD(UI_TEXT_COOLING_DOWN);
            return -1;
        }
    }

    // at this point we have reached the proper temperature
    return 0;

} // testExtruderTemperature

static short testHeatBedTemperature(void) // Funktion ist speziell für HBS Scan.
{
    if (heatedBedController.targetTemperatureC > (MAX_ROOM_TEMPERATURE >= heatBedScanPlaBedC - TEMP_TOLERANCE
                                                      ? heatBedScanPlaBedC - TEMP_TOLERANCE
                                                      : MAX_ROOM_TEMPERATURE))
    /* Evtl. sollte man abfangen, fallst die MAX_ROOM_TEMPERATURE hier höher als die PLA-Scan-TEMP eingestellt ist. Darum der Ternary */
    {
        // we have to wait until the target temperature is reached
        if ((Extruder::getHeatedBedTemperature() + TEMP_TOLERANCE) < heatedBedController.targetTemperatureC) {
            // wait until the heat bed has reached its target temperature
            UI_STATUS_UPD(UI_TEXT_HEATING_UP);
            return -1;
        }
        if ((Extruder::getHeatedBedTemperature() - TEMP_TOLERANCE) > heatedBedController.targetTemperatureC) {
            // wait until the heat bed has reached its target temperature
            UI_STATUS_UPD(UI_TEXT_COOLING_DOWN);
            return -1;
        }
        /* else (inside temp_tolerance), return 0, dont wait anymore */
    } else {
        // we have to wait until the current temperatur is below something which would be too warm
        if (Extruder::getHeatedBedTemperature() > MAX_ROOM_TEMPERATURE + 10 /*orig: 50+*/) {
            // wait until the heat bed has reached its target temperature
            UI_STATUS_UPD(UI_TEXT_COOLING_DOWN);
            return -1;
        }
    }

    // at this point we have reached the proper temperature
    return 0;
} // testHeatBedTemperature

// The only caller prints a 1..600 second countdown. No general
// string concatenation, signed decimal conversion, or reverse buffer.
static void showHeatingCountdown(uint16_t seconds) {
    static_assert(preciseBedScanWarmupSeconds <= 999 && preciseBedScanCalibrationSeconds <= 999,
                  "Heating countdown has three decimal columns");
    constexpr uint8_t prefixLength = sizeof(UI_TEXT_HEATING) - 1;
    char status[prefixLength + 7];
    const char* prefix = PSTR(UI_TEXT_HEATING);
    for (uint8_t i = 0; i < prefixLength; ++i)
        status[i] = pgm_read_byte(prefix + i);
    char* out = status + prefixLength;
    uint8_t hundreds = 0, tens = 0;
    while (seconds >= 100) { seconds -= 100; ++hundreds; }
    while (seconds >= 10) { seconds -= 10; ++tens; }
    *out++ = hundreds ? '0' + hundreds : ' ';
    *out++ = hundreds || tens ? '0' + tens : ' ';
    *out++ = '0' + seconds;
    *out++ = '[';
    *out++ = 's';
    *out++ = ']';
    *out = 0;
    UI_STATUS_UPD_RAM(status);
}

namespace {

using Calibration::PressureResult;
using Calibration::ProbeProgress;

class HeatBedScan {
public:
    bool active() const { return phase_ != Phase::Idle; }
    void startOrCancel(HeatBedScanMode mode);
    void tick();
    void discard();

private:
    enum class Phase : uint8_t {
        Idle,
        Initialize,
        PrepareProbeTemperature,
        WaitForBedTemperature,
        WaitForProbeTemperature,
        WarmupAndHome,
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
        MoveToThermalProbe,
        LiftForThermalProbe,
        ExtendThermalClearance,
        HeatNozzleForCalibration,
        WaitForCalibrationTemperature,
        StabilizeCalibrationTemperature,
        ThermalRetryHomeY,
        ThermalRetryHomeZ,
        ThermalRetryReturnToPoint,
        ThermalRetryMeasureBaseline,
        CheckThermalProbePressure,
        MeasureThermalProbe,
        ApplyThermalOffset,
        HomeAfterThermalProbe,
        SwitchOffAfterScan,
        SaveMesh,
        Aborting,
    };

    void abort();
    void finish();
    void showStatus();
    void initialize();
    void prepareProbeTemperature();
    void waitForBedTemperature();
    void waitForProbeTemperature();
    void warmupAndHome();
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
    void checkProbePressure(Phase next);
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
    void moveToThermalProbe();
    void liftForThermalProbe();
    void extendThermalClearance();
    void heatNozzleForCalibration();
    void waitForCalibrationTemperature();
    void stabilizeCalibrationTemperature();
    void thermalRetryHomeY();
    void thermalRetryHomeZ();
    void thermalRetryReturnToPoint();
    void thermalRetryMeasureBaseline();
    void measureThermalProbe();
    void applyThermalOffset();
    void homeAfterThermalProbe();
    void switchOffAfterScan();
    void saveMesh();



    volatile Phase phase_ = Phase::Idle;
    Phase retryPhase_ = Phase::Idle;
    HeatBedScanMode mode_ = HeatBedScanMode::Standard;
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

void HeatBedScan::startOrCancel(HeatBedScanMode mode) {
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

    if (mode != HeatBedScanMode::Standard && !Extruder::allHeatersCalibrated()) {
        Com::printFLN(PSTR("Error: PID tune required before heated scan"));
        return;
    }
    if(mode!=HeatBedScanMode::Standard) {
        const int requested=mode==HeatBedScanMode::Pla?heatBedScanPlaBedC:heatBedScanAbsBedC;
        if(requested>heatedBedController.maximumTargetC()) {
            Com::printErrorFLN(PSTR("Bed safety limit too low for heated scan"));
            return;
        }
    }
    // Pause requests may be published by Timer1. Check and publish the
    // mutually exclusive scan phase with interrupts masked.
    InterruptProtectedBlock lock;
    if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration())
        return;
    Calibration::scanSession.reset();
    mode_ = mode;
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
        phase_ = retryPhase_;
    }

    // A single phase runs before the foreground services the firmware again.
    switch (phase_) {
    case Phase::Idle:
    case Phase::Aborting: break;
    case Phase::Initialize: initialize(); break;
    case Phase::PrepareProbeTemperature: prepareProbeTemperature(); break;
    case Phase::WaitForBedTemperature: waitForBedTemperature(); break;
    case Phase::WaitForProbeTemperature: waitForProbeTemperature(); break;
    case Phase::WarmupAndHome: warmupAndHome(); break;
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
    case Phase::CheckPointPressure: checkProbePressure(Phase::MeasureMeshPoint); break;
    case Phase::MeasureMeshPoint: measureMeshPoint(); break;
    case Phase::FinishMeshPoint: finishMeshPoint(); break;
    case Phase::RevisitMissing: revisitMissing(); break;
    case Phase::HomeAfterMesh: homeAfterMesh(); break;
    case Phase::UpdateMeshExtents: updateMeshExtents(); break;
    case Phase::YieldBeforeMeshPreparation: phase_ = Phase::PrepareMesh; break;
    case Phase::PrepareMesh: prepareMesh(); break;
    case Phase::CheckFinalPressure: checkFinalPressure(); break;
    case Phase::MoveToThermalProbe: moveToThermalProbe(); break;
    case Phase::LiftForThermalProbe: liftForThermalProbe(); break;
    case Phase::ExtendThermalClearance: extendThermalClearance(); break;
    case Phase::HeatNozzleForCalibration: heatNozzleForCalibration(); break;
    case Phase::WaitForCalibrationTemperature: waitForCalibrationTemperature(); break;
    case Phase::StabilizeCalibrationTemperature: stabilizeCalibrationTemperature(); break;
    case Phase::ThermalRetryHomeY: thermalRetryHomeY(); break;
    case Phase::ThermalRetryHomeZ: thermalRetryHomeZ(); break;
    case Phase::ThermalRetryReturnToPoint: thermalRetryReturnToPoint(); break;
    case Phase::ThermalRetryMeasureBaseline: thermalRetryMeasureBaseline(); break;
    case Phase::CheckThermalProbePressure: checkProbePressure(Phase::MeasureThermalProbe); break;
    case Phase::MeasureThermalProbe: measureThermalProbe(); break;
    case Phase::ApplyThermalOffset: applyThermalOffset(); break;
    case Phase::HomeAfterThermalProbe: homeAfterThermalProbe(); break;
    case Phase::SwitchOffAfterScan: switchOffAfterScan(); break;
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
    switch (phase_) {
    case Phase::WaitForBedTemperature:
    case Phase::WaitForProbeTemperature:
    case Phase::WarmupAndHome:
    case Phase::WaitForCalibrationTemperature:
    case Phase::StabilizeCalibrationTemperature:
        return; // Keep the heater or countdown message during these phases.
    default:
        UI_STATUS(UI_TEXT_HEAT_BED_SCAN);
    }
}

void HeatBedScan::abort() {
    phase_ = Phase::Aborting;
    const auto reason = Calibration::scanSession.takeAbort();
    DiagnosticHistory::recordScan(reason,DiagnosticHistory::ScanKind::HeatBed);
    Extruder::setHeatedBedTemperature(0);
    Extruder::setTemperatureForAllExtruders(0);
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
    retryPhase_ = Phase::Idle;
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


    phase_ = Phase::PrepareProbeTemperature;
}

void HeatBedScan::prepareProbeTemperature() {
    // the scan is performed with the left extruder
    if (!Extruder::selectExtruderById(0))
        return;

    if (mode_ == HeatBedScanMode::Pla) {
        Extruder::setHeatedBedTemperature(heatBedScanPlaBedC);
        Extruder::setTemperatureForAllExtruders(heatBedScanProbeNozzleC);
    } else if (mode_ == HeatBedScanMode::Abs) {
        Extruder::setHeatedBedTemperature(heatBedScanAbsBedC);
        Extruder::setTemperatureForAllExtruders(heatBedScanProbeNozzleC);
    }

    if(mode_!=HeatBedScanMode::Standard) {
        const int requested=mode_==HeatBedScanMode::Pla?heatBedScanPlaBedC:heatBedScanAbsBedC;
        if(heatedBedController.targetTemperatureC!=requested) {
            Com::printErrorFLN(PSTR("Heated scan bed target not admitted"));
            Calibration::scanSession.requestAbort(ScanAbort::HeaterTargetRejected);
            return;
        }
    }
    phase_ = Phase::WaitForBedTemperature;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::waitForBedTemperature() {
    if(mode_!=HeatBedScanMode::Standard) {
        const int requested=mode_==HeatBedScanMode::Pla?heatBedScanPlaBedC:heatBedScanAbsBedC;
        if(heatedBedController.targetTemperatureC!=requested) {
            Com::printErrorFLN(PSTR("Heated scan bed target changed"));
            Calibration::scanSession.requestAbort(ScanAbort::HeaterTargetChanged);
            return;
        }
    }
    if ((HAL::timeInMilliseconds() - lastCheckMs_) < heatBedScanDelayMs) {
        // do not check too often
        return;
    }

    if (testHeatBedTemperature()) {
        // we did not reach the proper temperature
        lastCheckMs_ = HAL::timeInMilliseconds();
        return;
    }
    phase_ = Phase::WaitForProbeTemperature;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::waitForProbeTemperature() {
    if ((HAL::timeInMilliseconds() - lastCheckMs_) < heatBedScanDelayMs) {
        // do not check too often
        return;
    }

    if (testExtruderTemperature()) {
        // we did not reach the proper temperature
        lastCheckMs_ = HAL::timeInMilliseconds();
        return;
    }
    phase_ = Phase::WarmupAndHome;
    lastCheckMs_ = HAL::timeInMilliseconds();

}

void HeatBedScan::warmupAndHome() {
    if (mode_ != HeatBedScanMode::Standard) {
        // wait some time so that the desired target temperature is reached in all parts of our components
        unsigned long uRemainingSeconds;

        uRemainingSeconds = (HAL::timeInMilliseconds() - lastCheckMs_) / 1000;
        if (uRemainingSeconds < preciseBedScanWarmupSeconds) {
            showHeatingCountdown(uint16_t(preciseBedScanWarmupSeconds - uRemainingSeconds));
            return;
        }
    }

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

void HeatBedScan::retryHomeY() {
    if (!Calibration::moveZ(long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm)))
        return;
    Printer::homeAxis(false, true, false);                             //Home Y
    if (Calibration::scanSession.aborting())
        return;

    Calibration::scanSession.consumeRetry();
    phase_ = Phase::RetryHomeZ;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::retryHomeZ() {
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

void HeatBedScan::retryMeasureBaseline() {
    if (HAL::timeInMilliseconds() - lastCheckMs_ < heatBedScanDelayMs)
        return;

    // The full recovery has already restored clearance and waited 1 s.
    // Use the same fresh, retryable zero as for every other point.
    checkProbePressure(Phase::MeasureMeshPoint);
}

void HeatBedScan::armPointRetries() {
    Calibration::scanSession.armRetries(Calibration::heatBedScanRetries);
    retryPhase_ = Phase::RetryHomeY;
    phase_ = Phase::CheckPointPressure;
}

void HeatBedScan::checkProbePressure(Phase next) {
    // Re-establish unloaded stability after thermal changes or recovery,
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
                                                              next == Phase::MeasureMeshPoint && !revisiting_);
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
    if (next == Phase::MeasureThermalProbe)
        Calibration::scanProbe.forgetPreviousPoint();
    phase_ = next;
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

    if (mode_ == HeatBedScanMode::Standard) {
        // disable all heaters
        Extruder::setHeatedBedTemperature(0);
        Extruder::setTemperatureForAllExtruders(0);
    }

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


    if (mode_ != HeatBedScanMode::Standard) {
        // we have to determine the z-offset which is caused by different extruder temperatures
        phase_ = Phase::MoveToThermalProbe;

    } else {
        // we are done
        phase_ = Phase::SwitchOffAfterScan;

    }
}

void HeatBedScan::moveToThermalProbe() {
    // we are homed at the moment - move to the position where we shall determine the length offset which is caused by the heated up extruder
    if (!Calibration::moveXY(heatBedScanCalibrationPointMm, heatBedScanCalibrationPointMm, RMath::min(Printer::axisHomingFeedrate(X_AXIS), Printer::axisHomingFeedrate(Y_AXIS))))
        return;

    lastCheckMs_ = HAL::timeInMilliseconds();
    phase_ = Phase::LiftForThermalProbe;
}

void HeatBedScan::liftForThermalProbe() {
    // move the heat bed 5mm down
    if (!Calibration::moveZ(int(Printer::stepsPerMm(Z_AXIS) * 5)))
        return;
    lastCheckMs_ = HAL::timeInMilliseconds();
    phase_ = Phase::ExtendThermalClearance;
}

void HeatBedScan::extendThermalClearance() {
    // move the heat bed 5mm down
    if (!Calibration::moveZ(int(Printer::stepsPerMm(Z_AXIS) * 5)))
        return;
    lastCheckMs_ = HAL::timeInMilliseconds();
    phase_ = Phase::HeatNozzleForCalibration;
}

void HeatBedScan::heatNozzleForCalibration() {
    lastCheckMs_ = HAL::timeInMilliseconds();
    // at this point we are homed and we are above the x/y position at which we shall perform the measurement of the z-offset with the hot extruder(s)
    if (mode_ == HeatBedScanMode::Pla) {
        Extruder::setTemperatureForAllExtruders(heatBedScanPlaNozzleC);
    } else if (mode_ == HeatBedScanMode::Abs) {
        Extruder::setTemperatureForAllExtruders(heatBedScanAbsNozzleC);
    }

    phase_ = Phase::WaitForCalibrationTemperature;
}

void HeatBedScan::waitForCalibrationTemperature() {
    if ((HAL::timeInMilliseconds() - lastCheckMs_) < heatBedScanDelayMs) {
        // do not check too often
        return;
    }

    if (testExtruderTemperature()) {
        // we did not reach the proper temperature
        lastCheckMs_ = HAL::timeInMilliseconds();
        return;
    }

    phase_ = Phase::StabilizeCalibrationTemperature;
    lastCheckMs_ = HAL::timeInMilliseconds();


}

void HeatBedScan::stabilizeCalibrationTemperature() {
    if (mode_ != HeatBedScanMode::Standard) {
        // wait some time so that the desired target temperature is reached in all parts of our components
        unsigned long uRemainingSeconds;

        uRemainingSeconds = (HAL::timeInMilliseconds() - lastCheckMs_) / 1000;
        if (uRemainingSeconds < preciseBedScanCalibrationSeconds) {
            showHeatingCountdown(uint16_t(preciseBedScanCalibrationSeconds - uRemainingSeconds));
            return;
        }
    }

    Calibration::scanSession.armRetries(Calibration::heatBedScanRetries);
    retryPhase_ = Phase::ThermalRetryHomeY;
    Calibration::scanPressure.resetStability();
    stabilityRequired_ = true;
    phase_ = Phase::CheckThermalProbePressure;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::thermalRetryHomeY() {
    if (!Calibration::moveZ(long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm)))
        return;
    Printer::homeAxis(false, true, false);                             //Home Y
    if (Calibration::scanSession.aborting())
        return;

    Calibration::scanSession.consumeRetry();
    phase_ = Phase::ThermalRetryHomeZ;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::thermalRetryHomeZ() {
    // home the z-axis in order to find the starting point again
    Printer::homeAxis(false, false, true);                             // Neben Bett: Home Z
    if (Calibration::scanSession.aborting())
        return;
    if (!Calibration::moveZ(long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm)))
        return;
    Calibration::scanProbe.forgetPreviousPoint();

    phase_ = Phase::ThermalRetryReturnToPoint;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::thermalRetryReturnToPoint() {
    if (!Calibration::moveXY(0, heatBedScanCalibrationPointMm, Printer::axisHomingFeedrate(Y_AXIS)))
        return;

    phase_ = Phase::ThermalRetryMeasureBaseline;
    Calibration::scanPressure.resetStability();
    stabilityRequired_ = true;
    lastCheckMs_ = HAL::timeInMilliseconds();
}

void HeatBedScan::thermalRetryMeasureBaseline() {
    if (HAL::timeInMilliseconds() - lastCheckMs_ < heatBedScanDelayMs)
        return;

    checkProbePressure(Phase::MeasureThermalProbe);
}

void HeatBedScan::measureThermalProbe() {
    if (Calibration::scanProbe.measurePoint() == ProbeProgress::Done)
        phase_ = Phase::ApplyThermalOffset;
}

void HeatBedScan::applyThermalOffset() {
    // Align the mesh to the contact measured with the hot nozzle.
    if (!BedMesh::applyThermalOffset(Calibration::scanProbe.measuredZ())) {
        Calibration::scanSession.requestAbort(ScanAbort::MeshOverflow);
        return;
    }
    phase_ = Phase::HomeAfterThermalProbe;
}

void HeatBedScan::homeAfterThermalProbe() {
    // avoid to crash the extruder against the heat bed during the following homing
    if (!Calibration::moveZ(int(Printer::stepsPerMm(Z_AXIS) * 5)))
        return;

    // move back to the home position
    Printer::homeAxis(true, true, true);
    if (Calibration::scanSession.aborting())
        return;
    phase_ = Phase::SwitchOffAfterScan;
}

void HeatBedScan::switchOffAfterScan() {
    // turn off the engines
    Printer::disableAllSteppersNow();

    // disable all heaters
    Extruder::setHeatedBedTemperature(0);
    Extruder::setTemperatureForAllExtruders(0);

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

void startHeatBedScan(HeatBedScanMode mode) {
    if(!EEPROM::settingsReady())return;
    if (!Calibration::zOffsetScanRunning())
        heatBedScan.startOrCancel(mode);
}

void Calibration::tickHeatBedScan() { heatBedScan.tick(); }
void Calibration::discardHeatBedScan() { heatBedScan.discard(); }
