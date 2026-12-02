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
        None, Center, MinXMinY, MaxXMaxY, CenterYMinusOne, MinXMaxY, MaxXMinY, CenterYPlusOne
    };

    void abort(bool reloadMesh);
    void selectLevelingPoint(unsigned short maxX, unsigned short maxY);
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
    void retryProbe(ScanAbort failure);
    long probeZSteps_ = 0;
    millis_t retryWaitStartedMs_ = 0;
};

ZOffsetScan zOffsetScan;

void ZOffsetScan::startOrCancel(bool levelMesh) {
    if (phase_ == Phase::Aborting)
        return;
    if (active()) {
        Com::printFLN(PSTR("Z-offset scan cancelled"));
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
        levelingPass_ = levelMesh ? LevelingPass::Center : LevelingPass::None;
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

void ZOffsetScan::selectLevelingPoint(unsigned short maxX, unsigned short maxY) {
    const LevelingPass pass = levelingPass_;
    switch (pass) {
    case LevelingPass::None: return;
    case LevelingPass::Center:
        settings_.point = {uint8_t(maxX / 2), uint8_t(maxY / 2)};
        levelingPass_ = LevelingPass::MinXMinY;
        break;
    case LevelingPass::MinXMinY:
        settings_.point = {1, 1};
        levelingPass_ = LevelingPass::MaxXMaxY;
        break;
    case LevelingPass::MaxXMaxY:
        settings_.point = {uint8_t(maxX), uint8_t(maxY)};
        levelingPass_ = LevelingPass::CenterYMinusOne;
        break;
    case LevelingPass::CenterYMinusOne:
        settings_.point = {uint8_t(maxX / 2), uint8_t(maxY / 2 - 1)};
        levelingPass_ = LevelingPass::MinXMaxY;
        break;
    case LevelingPass::MinXMaxY:
        settings_.point = {1, uint8_t(maxY)};
        levelingPass_ = LevelingPass::MaxXMinY;
        break;
    case LevelingPass::MaxXMinY:
        settings_.point = {uint8_t(maxX), 1};
        levelingPass_ = LevelingPass::CenterYPlusOne;
        break;
    case LevelingPass::CenterYPlusOne:
        settings_.point = {uint8_t(maxX / 2), uint8_t(maxY / 2 + 1)};
        levelingPass_ = LevelingPass::None;
        break;
    }

    settings_.learningRate = pass == LevelingPass::Center ? 1.0f : 0.8f;
    settings_.learningGradient = pass == LevelingPass::Center ? 0.0f : 1.0f;
    probeZSteps_ = long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm);
    Com::printF(Com::tAutoMeshLeveling, settings_.point.x);
    Com::printFLN(PSTR(" Y:"), settings_.point.y);
}

void ZOffsetScan::initialize() {
    Printer::idleStatus.cancel();
    Com::printFLN(PSTR("Preparing Z-offset scan"));
    phase_ = Phase::HomeForProbe;
    probeZSteps_ = long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm); // Nur nutzen wenn kleiner.
}

void ZOffsetScan::homeForProbe() {
    // Bissel übertrieben, sollte aber jede eventualität abfangen: Wir brauchen die maximale Mesh-Dimension auch schon hier (ganz grob) und wollen nicht so lange warten.
    unsigned short uDimensionX, uDimensionY;
    if (bedMeshAvailable()) {
        uDimensionX = BedMesh::maxIndex(X_AXIS) - 1;
        uDimensionY = BedMesh::maxIndex(Y_AXIS) - 1;
    } else {
        uDimensionX = BedMesh::storedMaxIndex(X_AXIS) - 1;
        uDimensionY = BedMesh::storedMaxIndex(Y_AXIS) - 1;
    }
    if (uDimensionX > COMPENSATION_MESH_MAX_X - 1)
        uDimensionX = (unsigned char)(COMPENSATION_MESH_MAX_X - 1);
    if (uDimensionY > COMPENSATION_MESH_MAX_Y - 1)
        uDimensionY = (unsigned char)(COMPENSATION_MESH_MAX_Y - 1);

    selectLevelingPoint(uDimensionX, uDimensionY);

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
    if (!bedMeshAvailable() || settings_.learningRate == 1.0) {
        Com::printFLN(PSTR("Loading saved bed mesh"));
        if (!BedMesh::reloadActive()) {
            // Error: there is no valid compensation mesh available
            BedMesh::clearWorking();
        }
    } else {
        Com::printFLN(PSTR("Reusing bed mesh"));
    }

    // safety check on the current mesh
    if (!bedMeshAvailable()) {
        Com::printFLN(PSTR("Bed mesh unavailable"));
        Calibration::scanSession.requestAbort(ScanAbort::MissingMesh);
        abort(false);
        return;
    }
    phase_ = Phase::PositionProbe;
}

void ZOffsetScan::positionProbe() {
    auto& point = settings_.point;
    float xScanPosition, yScanPosition;
    // The automatic seven-point leveling pass and distance-weighted scans
    // retain their explicit mesh anchors and no longer jitter around them.
    if (levelingPass_ != LevelingPass::None || settings_.learningGradient != 0.0f) {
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

    Printer::queueRelativeMMCoordinates(xScanPosition, yScanPosition, 0, 0, RMath::min(Printer::axisHomingFeedrate(X_AXIS), Printer::axisHomingFeedrate(Y_AXIS)), true, true);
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

    Com::printFLN(PSTR("Approaching bed"));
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
    Com::printFLN(PSTR("Z = "), measuredZ * Printer::mmPerStep(Z_AXIS), 4);
    phase_ = Phase::ApplyMeshCorrection;
}

void ZOffsetScan::applyMeshCorrection() {
    // compute number of steps we need to shift the entire mesh by
    const long meshDepth = getZMeshDepth_CurrentXY();
    long nZ = probeZSteps_ - meshDepth;

    Com::printFLN(PSTR("Mesh Z [steps] "), meshDepth);
    Com::printF(PSTR("Probe Z [steps] "), probeZSteps_);
    Com::printFLN(PSTR(" shift "), nZ);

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
        Com::printFLN(PSTR("Warning: clean the nozzle"));
        Com::printFLN(PSTR("Check Z screw adjustment"));
    }
    // determine the minimal distance between extruder and heat bed
    BedMesh::finishZOffset();

    phase_ = Phase::ContinueLeveling;
}

void ZOffsetScan::continueLeveling() {
    if (levelingPass_ == LevelingPass::None) {
        phase_ = Phase::RetreatForFinish;
        return;
    }
    phase_ = Phase::HomeForProbe;
    if (!Calibration::moveZ(Printer::stepsPerMm(Z_AXIS)))
        return;
    Printer::homeAxis(true, true, false);
    if (Calibration::scanSession.aborting())
        return;
    if (!Calibration::moveZ(-Printer::zMotion.scanSteps()))
        return;
    BedMesh::report(1);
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
    discard();
    ZScrewAdjustment::calculate();

    showMyPage((void*)ui_text_heat_bed_zoffset_search_status, (void*)ui_text_heat_bed_zoffset_fix_z1, (void*)ui_text_heat_bed_zoffset_fix_z2, (void*)ui_text_statusmsg);
    uid.scheduleMessageReturn(HAL::timeInMilliseconds() + 30000);
    Printer::idleStatus.schedule(HAL::timeInMilliseconds() + 30000);

    //Printer::zMotion.scanSteps() is 0 now.
    Com::printFLN(PSTR("Z-offset scan finished"));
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
        Com::printFLN(PSTR("Loading bed mesh"));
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
                    Com::printFLN(PSTR("M3900/M3901 S:"), settings.learningRate);
                } else {
                    Com::printFLN(PSTR("M3900/M3901: S outside 0..100"));
                    err3900r = true;
                }
            }

            if (pCommand->hasP()) {
                // M3900 P set distance weight: This can be used as something like the auto-bed-leveling (if used in all corners) but technically affects the Z_Mesh
                if (pCommand->P >= 0 && pCommand->P <= 100) {
                    settings.learningGradient = (float)pCommand->P * 0.01f;
                    Com::printFLN(PSTR("M3900/M3901 P:"), settings.learningGradient);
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
