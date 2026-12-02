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
#include "ZScrewAdjustment.h"
#include "GCodeCommands.h"
#include "GCodeInput.h"
#include "ScanRandom.h"

FSTRINGVALUE(ui_text_heat_bed_zoffset_search_status, UI_TEXT_HEAT_BED_ZOFFSET_SEARCH_STATUS)
FSTRINGVALUE(ui_text_heat_bed_zoffset_fix_z1, UI_TEXT_HEAT_BED_ZOFFSET_FIX_Z1)
FSTRINGVALUE(ui_text_heat_bed_zoffset_fix_z2, UI_TEXT_HEAT_BED_ZOFFSET_FIX_Z2)
FSTRINGVALUE(ui_text_statusmsg, UI_TEXT_STATUSMSG)

constexpr int zOffsetScanContactPressureDelta = 33;
constexpr int zOffsetScanRetryPressureDelta = 30;
constexpr int zOffsetScanRetryDelayMs = 1000;

namespace {

using Calibration::PressureResult;
using Calibration::ProbeProgress;

class ZOffsetScan {
public:
    struct Settings {
        ZOffsetScanPoint point{defaultZOffsetScanIndex, defaultZOffsetScanIndex};
        float learningRate = 1.0f;
        float learningGradient = 0.0f;
    };

    Settings settings() const { return settings_; }
    void configure(const Settings& settings) { settings_ = settings; }
    void restorePoint(ZOffsetScanPoint point) { settings_.point = point; }

    bool active() const { return phase_ != Phase::Idle; }
    void startOrCancel(bool levelMesh);
    void tick();
    void discard() {
        phase_ = Phase::Idle;
        levelingPass_ = LevelingPass::None;
        Calibration::scanProbe.reset();
        Calibration::scanProbe.forgetPreviousPoint();
        Calibration::scanSession.reset();
    }

private:
    enum class Phase : uint8_t {
        Idle,
        Initialize,
        HomeForProbe,
        LiftForProbe,
        LoadMesh,
        PositionProbe,
        ArmPressureRetries,
        RetreatForRetry,
        MeasureBaseline,
        MeasureSurface,
        ApplyMeshCorrection,
        ContinueLeveling,
        RetreatForFinish,
        ReportScrewAdjustment,
        Aborting,
    };
    enum class LevelingPass : uint8_t {
        None, MinXMinY, MaxXMinY, MaxXMaxY, MinXMaxY, Center
    };

    void abort(bool reloadMesh);
    bool selectTiltBounds();
    void initialize();
    void homeForProbe();
    void liftForProbe();
    void loadMesh();
    void positionProbe();
    void armPressureRetries();
    void beginRetryWait();
    void retreatForRetry();
    void measureBaseline();
    void measureSurface();
    void applyMeshCorrection();
    void continueLeveling();
    void retreatForFinish();
    void reportScrewAdjustment();





    volatile Phase phase_ = Phase::Idle;
    LevelingPass levelingPass_ = LevelingPass::None;
    Settings settings_;
    BedMesh::TiltMeasurements tilt_{};
    void retryProbe(ScanAbort failure);
    long probeZSteps_ = 0;
    millis_t retryWaitStartedMs_ = 0;
};

ZOffsetScan zOffsetScan;

void ZOffsetScan::startOrCancel(bool levelMesh) {
    if (phase_ == Phase::Aborting)
        return;
    if (active()) {
        Calibration::scanSession.requestAbort(ScanAbort::Canceled);
        return;
    }

    // Like a mesh scan, Z-offset calibration must not begin inside a
    // print, filament program or the pending post-stop output phase.
    if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration() || GCodeInput::flashScriptActive()) {
        Com::printFLN(PSTR("Z-offset scan requires idle printer"));
        return;
    }
    {
        InterruptProtectedBlock lock;
        if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration())
            return;
        Calibration::scanSession.reset();
        levelingPass_ = levelMesh ? LevelingPass::MinXMinY : LevelingPass::None;
        phase_ = Phase::Initialize;
    }
    Com::printFLN(PSTR("Z-offset scan started"));
}

void ZOffsetScan::tick() {
    if (!active())
        return;

    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    GCodeInput::keepAlive(Calibrating);
    if (Calibration::scanSession.aborting()) {
        abort(false);
        return;
    }

    // Run one phase per service call. Calibration waits still pump the foreground.
    switch (phase_) {
    case Phase::Idle:
    case Phase::Aborting: break;
    case Phase::Initialize: initialize(); break;
    case Phase::HomeForProbe: homeForProbe(); break;
    case Phase::LiftForProbe: liftForProbe(); break;
    case Phase::LoadMesh: loadMesh(); break;
    case Phase::PositionProbe: positionProbe(); break;
    case Phase::ArmPressureRetries: armPressureRetries(); break;
    case Phase::RetreatForRetry: retreatForRetry(); break;
    case Phase::MeasureBaseline: measureBaseline(); break;
    case Phase::MeasureSurface: measureSurface(); break;
    case Phase::ApplyMeshCorrection: applyMeshCorrection(); break;
    case Phase::ContinueLeveling: continueLeveling(); break;
    case Phase::RetreatForFinish: retreatForFinish(); break;
    case Phase::ReportScrewAdjustment: reportScrewAdjustment(); break;
    }
}

bool ZOffsetScan::selectTiltBounds() {
    // Use real interior support coordinates and current travel margins.
    // Exclude synthetic outer headers, and reject a collapsed rectangle.
    for (uint8_t axis = X_AXIS; axis <= Y_AXIS; ++axis) {
        const int16_t lower = axis == X_AXIS ? heatBedScanXStartMm : heatBedScanYStartMm;
        const int16_t upper = ScanPointSpread::safeUpperMm(Printer::axisLengthMm(axis),
            axis == X_AXIS ? heatBedScanXEndMm : heatBedScanYEndMm);
        int16_t first = -1, last = -1;
        for (uint8_t i = 2; i < BedMesh::maxIndex(axis); ++i) {
            const int16_t mm = axis == X_AXIS ? BedMesh::entry(i, 0) : BedMesh::entry(0, i);
            if (mm < lower || mm > upper)
                continue;
            if (first < 0)
                first = mm;
            last = mm;
        }
        if (first < 0 || last <= first)
            return false;
        if (axis == X_AXIS) { tilt_.x0 = first; tilt_.x1 = last; }
        else { tilt_.y0 = first; tilt_.y1 = last; }
    }
    return true;
}

void ZOffsetScan::initialize() {
    Printer::idleStatus.cancel();
    phase_ = Phase::HomeForProbe;
    probeZSteps_ = long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm); // Nur nutzen wenn kleiner.
}

void ZOffsetScan::homeForProbe() {
    probeZSteps_ = long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm);
    // start at the home position
    Printer::homeAxis(true, true, true); //home z resets ZCMP
    if (Calibration::scanSession.aborting())
        return;
    phase_ = Phase::LiftForProbe;
}

void ZOffsetScan::liftForProbe() {
    // Keep the lift in scan coordinates. The probe uses its own Z travel counter.
    if (!Calibration::moveZ(probeZSteps_))
        return;
    UI_STATUS_UPD(UI_TEXT_ZCALIB);
    phase_ = Phase::LoadMesh;
}

void ZOffsetScan::loadMesh() {
    // load the unaltered compensation mesh from the EEPROM
    if (!bedMeshAvailable() || (levelingPass_ == LevelingPass::None && settings_.learningRate == 1.0f)) {
        if (!BedMesh::reloadActive()) {
            // Error: there is no valid compensation mesh available
            BedMesh::clearWorking();
        }
    }

    // safety check on the current mesh
    if (!bedMeshAvailable()) {
        Com::printFLN(PSTR("Bed mesh unavailable"));
        Calibration::scanSession.requestAbort(ScanAbort::MissingMesh);
        abort(false);
        return;
    }
    if (levelingPass_ == LevelingPass::MinXMinY && !selectTiltBounds()) {
        Calibration::scanSession.requestAbort(ScanAbort::MeshDimensions);
        return;
    }
    phase_ = Phase::PositionProbe;
}

void ZOffsetScan::positionProbe() {
    auto& point = settings_.point;
    float xScanPosition, yScanPosition;
    if (levelingPass_ != LevelingPass::None) {
        switch (levelingPass_) {
        case LevelingPass::MinXMinY: xScanPosition=tilt_.x0; yScanPosition=tilt_.y0; break;
        case LevelingPass::MaxXMinY: xScanPosition=tilt_.x1; yScanPosition=tilt_.y0; break;
        case LevelingPass::MaxXMaxY: xScanPosition=tilt_.x1; yScanPosition=tilt_.y1; break;
        case LevelingPass::MinXMaxY: xScanPosition=tilt_.x0; yScanPosition=tilt_.y1; break;
        default: xScanPosition=(float(tilt_.x0)+tilt_.x1)*0.5f;
                 yScanPosition=(float(tilt_.y0)+tilt_.y1)*0.5f; break;
        }
    } else if (settings_.learningGradient != 0.0f) {
        const int minX = heatBedScanXStartMm == 0 ? 1 : 2;
        const int minY = heatBedScanYStartMm == 0 ? 1 : 2;
        point.x = RMath::min(RMath::max(int(point.x), minX), BedMesh::maxIndex(X_AXIS) - 1);
        point.y = RMath::min(RMath::max(int(point.y), minY), BedMesh::maxIndex(Y_AXIS) - 1);
        xScanPosition = BedMesh::entry(point.x, 0);
        yScanPosition = BedMesh::entry(0, point.y);
    } else {
        const auto spread = ScanPointSpread::fromMillis(HAL::timeInMilliseconds());
        // A saved mesh has no real-vs-copied edge provenance bit. The
        // helper excludes both outer headers, even if the current travel
        // length differs from the saved one; respect current HBS margins.
        const auto x = ScanPointSpread::nearSupport(spread.x, point.x,
            BedMesh::maxIndex(X_AXIS), RMath::max(1, heatBedScanXStartMm),
            ScanPointSpread::safeUpperMm(Printer::axisLengthMm(X_AXIS), RMath::max(1, heatBedScanXEndMm)),
            [](uint8_t i) { return BedMesh::entry(i, 0); });
        const auto y = ScanPointSpread::nearSupport(spread.y, point.y,
            BedMesh::maxIndex(Y_AXIS), RMath::max(1, heatBedScanYStartMm),
            ScanPointSpread::safeUpperMm(Printer::axisLengthMm(Y_AXIS), RMath::max(1, heatBedScanYEndMm)),
            [](uint8_t i) { return BedMesh::entry(0, i); });
        if (!x.valid || !y.valid) {
            Calibration::scanSession.requestAbort(ScanAbort::MeshDimensions);
            abort(false);
            return;
        }
        // Persist neither the chosen neighbor nor its jitter as the user's
        // anchor. Otherwise successive scans would random-walk across the bed.
        point.x = x.anchor;
        point.y = y.anchor;
        xScanPosition = x.position;
        yScanPosition = y.position;
    }

    if (!Calibration::moveXY(xScanPosition, yScanPosition, RMath::min(Printer::axisHomingFeedrate(X_AXIS), Printer::axisHomingFeedrate(Y_AXIS))))
        return;
    phase_ = Phase::ArmPressureRetries;
}

void ZOffsetScan::armPressureRetries() {
    Calibration::scanSession.armRetries(20);
    phase_ = Phase::MeasureBaseline;
}

void ZOffsetScan::beginRetryWait() {
    Calibration::scanProbe.reset();
    retryWaitStartedMs_ = HAL::timeInMilliseconds();
    phase_ = Phase::RetreatForRetry;
}

void ZOffsetScan::retreatForRetry() {
    if (HAL::timeInMilliseconds() - retryWaitStartedMs_ < zOffsetScanRetryDelayMs)
        return;
    if (Calibration::scanProbe.retreat() == ProbeProgress::Done)
        phase_ = Phase::MeasureBaseline;
}

void ZOffsetScan::measureBaseline() {
    short baseline;
    const auto result = Calibration::scanPressure.idle(baseline);
    if (result == PressureResult::Pending)
        return;
    if (result != PressureResult::Stable) {
        retryProbe(ScanAbort::IdlePressure);
        return;
    }

    Calibration::scanProbe.setPressureLimits(baseline, zOffsetScanContactPressureDelta, zOffsetScanRetryPressureDelta);

    Calibration::scanProbe.forgetPreviousPoint();
    phase_ = Phase::MeasureSurface;
}

void ZOffsetScan::retryProbe(ScanAbort failure) {
    if (Calibration::scanSession.consumeRetry()) {
        beginRetryWait();
        return;
    }
    Calibration::scanSession.requestAbort(failure);
}

void ZOffsetScan::measureSurface() {
    const auto progress = Calibration::scanProbe.measurePoint();
    if (progress == ProbeProgress::Pending)
        return;
    if (progress == ProbeProgress::Failed) {
        retryProbe(ScanAbort::AveragePressure);
        return;
    }

    const long measuredZ = Calibration::scanProbe.measuredZ();
    if (measuredZ < probeZSteps_)
        probeZSteps_ = measuredZ;
    phase_ = Phase::ApplyMeshCorrection;
}

void ZOffsetScan::applyMeshCorrection() {
    // compute number of steps we need to shift the entire mesh by
    const long meshDepth = getZMeshDepth_CurrentXY();
    long nZ = probeZSteps_ - meshDepth;
    if (levelingPass_ != LevelingPass::None) {
        tilt_.residual[uint8_t(levelingPass_) - 1] = nZ;
        phase_ = Phase::ContinueLeveling;
        return;
    }

    nZ = (long)((float)nZ * settings_.learningRate);
    const auto& settings = Calibration::probeSettings();
    const long maximumHeight = long(Printer::stepsPerMm(Z_AXIS) * settings.startLiftMm) + settings.fastApproachSteps;
    const auto result = BedMesh::applyZOffset(nZ, settings_.point, settings_.learningGradient, maximumHeight);

    // fail if overflow occurred
    if (result.overflow) {
        // load the unaltered compensation mesh from the EEPROM since the current in-memory mesh is invalid
        Com::printFLN(PSTR("Bed mesh shift out of range"));
        Calibration::scanSession.requestAbort(ScanAbort::MeshOverflow);
        abort(true);
        return;
    }
    // fail if z>(Starthöhe - ein bisschen) occurred
    if (result.tooHigh) {
        // load the unaltered compensation mesh from the EEPROM since the current in-memory mesh is bigger than z=zero
        Com::printFLN(PSTR("Bed mesh too high for probe start"));
        Calibration::scanSession.requestAbort(ScanAbort::MeshHeight);
        abort(true);
        return;
    }
    // fail if z>0 occurred
    if (result.aboveZero) {
        // load the unaltered compensation mesh from the EEPROM since the current in-memory mesh is bigger than z=zero
        Com::printFLN(PSTR("Warning: clean nozzle and check Z screw"));
    }
    // determine the minimal distance between extruder and heat bed
    BedMesh::finishZOffset();
    Com::printFLN(PSTR("Z correction [mm]: "), nZ * Printer::mmPerStep(Z_AXIS), 4);

    phase_ = Phase::ContinueLeveling;
}

void ZOffsetScan::continueLeveling() {
    if (levelingPass_ == LevelingPass::None || levelingPass_ == LevelingPass::Center) {
        phase_ = Phase::RetreatForFinish;
        return;
    }
    levelingPass_ = LevelingPass(uint8_t(levelingPass_) + 1);
    phase_ = Phase::HomeForProbe;
    if (!Calibration::moveZ(Printer::stepsPerMm(Z_AXIS)))
        return;
    Printer::homeAxis(true, true, false);
    if (Calibration::scanSession.aborting())
        return;
    if (!Calibration::moveZ(-Printer::zMotion.scanSteps()))
        return;
}

void ZOffsetScan::retreatForFinish() {
    if (!Calibration::moveZ(Printer::stepsPerMm(Z_AXIS)))
        return;
    Printer::homeAxis(false, true, false);
    if (Calibration::scanSession.aborting())
        return;
    if (!Calibration::moveZ(-Printer::zMotion.scanSteps()))
        return;
    phase_ = Phase::ReportScrewAdjustment;    // No AUTO_MESH_LEVELING
}

void ZOffsetScan::reportScrewAdjustment() {
    if (levelingPass_ != LevelingPass::None) {
        const auto& settings = Calibration::probeSettings();
        const long maximumHeight = long(Printer::stepsPerMm(Z_AXIS) * settings.startLiftMm) + settings.fastApproachSteps;
        bool aboveZero;
        // Candidate consistency threshold, pending physical repeatability
        // qualification. Refuse nonplanar data rather than warp the mesh.
        const auto result = BedMesh::applyTilt(tilt_, 0.05f * Printer::stepsPerMm(Z_AXIS), maximumHeight, aboveZero);
        if (result != ScanAbort::None) {
            Calibration::scanSession.requestAbort(result);
            abort(false);
            return;
        }
        if (aboveZero)
            Com::printFLN(PSTR("Warning: clean nozzle and check Z screw"));
        Com::printFLN(PSTR("Bed tilt corrected"));
    }
    discard();
    ZScrewAdjustment::calculate();

    showMyPage((void*)ui_text_heat_bed_zoffset_search_status, (void*)ui_text_heat_bed_zoffset_fix_z1, (void*)ui_text_heat_bed_zoffset_fix_z2, (void*)ui_text_statusmsg);
    uid.scheduleMessageReturn(HAL::timeInMilliseconds() + 30000);
    Printer::idleStatus.schedule(HAL::timeInMilliseconds() + 30000);

    //Printer::zMotion.scanSteps() is 0 now.
    Com::printFLN(PSTR("Z-offset scan complete; mesh not saved"));
}

void ZOffsetScan::abort(bool reloadMesh) {
    phase_ = Phase::Aborting;
    const auto reason = Calibration::scanSession.takeAbort();
    DiagnosticHistory::recordScan(reason,DiagnosticHistory::ScanKind::ZOffset);
    Calibration::showAbortScanReason(PSTR(UI_TEXT_DO_MHIER_BED_SCAN), reason);

    if (reloadMesh) {
        if (!BedMesh::reloadActive()) {
            // Error: there is no valid compensation mesh available
            BedMesh::clearWorking();
        }
    }
    // the search has been aborted
    Com::printFLN(PSTR("Z-offset scan aborted"));

    // The scan's physical ledger owns the clearance lift, including abort.
    // Never rehome unless the bounded common-drive retreat actually completed.
    const bool retreated = Calibration::moveZ(int(Printer::stepsPerMm(Z_AXIS) * 5));
    if (retreated && !ScanSession::retreatOnly(reason))
        Printer::homeAxis(true, true, true);

    // turn off all steppers and extruders
    // A nested wait may have latched the terminal stop. Deferred discard
    // belongs to the scan dispatcher, not the normal mechanical abort.
    if(Printer::printJob.emergencyLocked())return;
    Printer::disableAllSteppersNow();

    discard();
    Printer::idleStatus.schedule(HAL::timeInMilliseconds() + 30000);
}

} // namespace

void startZOScan(bool autoLevelMesh) {
    if (!heatBedScanRunning())
        zOffsetScan.startOrCancel(autoLevelMesh);
}

bool Calibration::zOffsetScanRunning() {
    return zOffsetScan.active();
}

ZOffsetScanPoint zOffsetScanPoint() {
    return zOffsetScan.settings().point;
}

void restoreZOffsetScanPoint(ZOffsetScanPoint point) {
    zOffsetScan.restorePoint(point);
}

void Calibration::tickZOffsetScan() { zOffsetScan.tick(); }
void Calibration::discardZOffsetScan() { zOffsetScan.discard(); }

namespace GCodeCommands {
namespace Calibration {

void configureZOffsetScan(GCode* pCommand) {
    if(!EEPROM::settingsReady())return;
    if (heatBedScanRunning()) {
        Com::printFLN(PSTR("M3900/M3901: bed scan in progress"));
        return;
    }
    bool err3900r = false;
    if (!bedMeshAvailable()) {
        // we load the z compensation mesh before its first usage because this can take some time
        prepareZCompensation();
    }

    if (bedMeshAvailable()) {
        if (!pCommand->hasR()) { // Normaler ZOS, kein Auto-Mesh-Leveling.
            auto settings = zOffsetScan.settings();
            const auto spread = ScanPointSpread::fromMillis(HAL::timeInMilliseconds());
            if (pCommand->hasX()) {
                // test and take over the specified value
                unsigned char nTempUC = (unsigned char)pCommand->X;

                // Wessix idee: zufalls-Scanpunkt wegen DDP-Platten-Schonung.
                if (nTempUC == 0)
                    nTempUC = (unsigned char)ScanPointSpread::inRange(spread.x, (heatBedScanXStartMm == 0) ? 1 : 2, BedMesh::maxIndex(X_AXIS)); // ergibt min bis max-1

                // Wenn die Startposition nicht 0 ist, wird eine Dummy-Mesh-Linie ergänzt. Mit der sollten wir nicht arbeiten.
                if (nTempUC < 1 + ((heatBedScanXStartMm == 0) ? 0 : 1))
                    nTempUC = 1 + ((heatBedScanXStartMm == 0) ? 0 : 1);
                if (nTempUC > BedMesh::maxIndex(X_AXIS) - 1)
                    nTempUC = BedMesh::maxIndex(X_AXIS) - 1; //2..n-1

                settings.point.x = nTempUC;


            }

            if (pCommand->hasY()) {
                // test and take over the specified value
                unsigned char nTempUC = (unsigned char)pCommand->Y;

                // Wessix idee: zufalls-Scanpunkt wegen DDP-Platten-Schonung.
                if (nTempUC == 0)
                    nTempUC = (unsigned char)ScanPointSpread::inRange(spread.y, (heatBedScanYStartMm == 0) ? 1 : 2, BedMesh::maxIndex(Y_AXIS)); // ergibt min bis max-1

                if (nTempUC < 1 + ((heatBedScanYStartMm == 0) ? 0 : 1))
                    nTempUC = 1 + ((heatBedScanYStartMm == 0) ? 0 : 1);
                if (nTempUC > BedMesh::maxIndex(Y_AXIS) - 1)
                    nTempUC = BedMesh::maxIndex(Y_AXIS) - 1; //2..n-1

                settings.point.y = nTempUC;


            }

            if (pCommand->hasS()) {
                // M3900 S set learning rate to limit changes caused of z-Offset Scan. This might proof handy for multiple positions scans.
                if (pCommand->S >= 0 && pCommand->S <= 100) {
                    settings.learningRate = (float)pCommand->S * 0.01f;
                } else {
                    Com::printFLN(PSTR("M3900/M3901: S outside 0..100"));
                    err3900r = true;
                }
            }

            if (pCommand->hasP()) {
                // M3900 P set distance weight: This can be used as something like the auto-bed-leveling (if used in all corners) but technically affects the Z_Mesh
                if (pCommand->P >= 0 && pCommand->P <= 100) {
                    settings.learningGradient = (float)pCommand->P * 0.01f;
                } else {
                    Com::printFLN(PSTR("M3900/M3901: P outside 0..100"));
                    err3900r = true;
                }
            }

            if(pCommand->hasX() || pCommand->hasY())
                EEPROM::storeScanPoint(settings.point.x,settings.point.y,pCommand->hasX(),pCommand->hasY());
            if (pCommand->hasX() || pCommand->hasY() || pCommand->hasS() || pCommand->hasP())
                zOffsetScan.configure(settings);

            // Report the actual settings once. The explanatory formula,
            // mode descriptions and usage examples belong in documentation.
            Com::printF(PSTR("M3900/M3901 X:"), settings.point.x);
            Com::printF(PSTR(" Y:"), settings.point.y);
            Com::printF(PSTR(" S:"), settings.learningRate);
            Com::printFLN(PSTR(" P:"), settings.learningGradient);
        }
        if (pCommand->M == 3901) {
            //M3901
            //M3900 wird nicht gestartet - nur preconfig, kein mhier-Scan!
            if (pCommand->hasR())
                Com::printFLN(PSTR("Use M3900 for auto mesh leveling"));
        } else {
            if (err3900r) {
                Com::printFLN(PSTR("M3900: invalid settings; scan skipped"));
            } else {
                // M3900:
                // mit R im GCode macht der Scan ein Auto-Mesh-Leveling, anstatt die anderen Schalter zu bedienen.
                startZOScan(pCommand->hasR());
                // Warte bis Z-Offset-Scan beendet wurde.
                while (::Calibration::zOffsetScanRunning()) {
                    Commands::checkForPeriodicalActions(Calibrating);
                }
            }
        }
    } else {
        Com::printErrorFLN(PSTR(" Run a bed scan first"));
    }
}

} // namespace Calibration
} // namespace GCodeCommands
