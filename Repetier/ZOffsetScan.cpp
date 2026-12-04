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
    };

    Settings settings() const { return settings_; }
    void configure(const Settings& settings) { settings_ = settings; }
    void restorePoint(ZOffsetScanPoint point) { settings_.point = point; }

    bool active() const { return phase_ != Phase::Idle; }
    bool hostCommandPending() const { return hostCommandPending_; }
    void startOrCancel(bool fromHost);
    void tick();
    void discard() {
        phase_ = Phase::Idle;
        hostCommandPending_ = false;
        Calibration::scanProbe.reset();
        Calibration::scanProbe.forgetPreviousPoint();
        Calibration::scanSession.reset();
    }

private:
    enum class Phase : uint8_t {
        Idle,
        Initialize,
        HomeForProbe,
        PositionProbe,
        ArmPressureRetries,
        RetreatForRetry,
        WaitForStability,
        MeasureBaseline,
        MeasureSurface,
        RetreatForFinish,
        CommitMeshCorrection,
        Aborting,
    };
    void abort();
    void initialize();
    void homeForProbe();
    void positionProbe();
    void armPressureRetries();
    void beginRetryWait();
    void retreatForRetry();
    void waitForStability();
    void measureBaseline();
    void measureSurface();
    void retreatForFinish();
    void commitMeshCorrection();


    volatile Phase phase_ = Phase::Idle;
    bool hostCommandPending_ = false;
    Settings settings_;
    void retryProbe(ScanAbort failure);
    long probeZSteps_ = 0;
    millis_t retryWaitStartedMs_ = 0;
};

ZOffsetScan zOffsetScan;

void ZOffsetScan::startOrCancel(bool fromHost) {
    if (phase_ == Phase::Aborting)
        return;
    if (active()) {
        Calibration::scanSession.requestAbort(ScanAbort::Canceled);
        return;
    }
    if (!EEPROM::settingsReady())
        return;

    // Like a mesh scan, Z-offset calibration must not begin inside a
    // print, filament program or the pending post-stop output phase.
    if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration() || GCodeInput::flashScriptActive()) {
        Com::printFLN(PSTR("Z-offset scan requires idle printer"));
        return;
    }
    if (!activeBedMeshSlot()) {
        Calibration::showAbortScanReason(PSTR(UI_TEXT_DO_MHIER_BED_SCAN), ScanAbort::MissingMesh);
        return;
    }
    {
        InterruptProtectedBlock lock;
        if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration())
            return;
        Printer::disableCMPnow();
        Calibration::scanSession.reset();
        hostCommandPending_ = fromHost;
        phase_ = Phase::Initialize;
    }
}

void ZOffsetScan::tick() {
    if (!active())
        return;

    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    GCodeInput::keepAlive(Calibrating);
    if (Calibration::scanSession.aborting()) {
        abort();
        return;
    }

    // Run one phase per service call. Calibration waits still pump the foreground.
    switch (phase_) {
    case Phase::Idle:
    case Phase::Aborting: break;
    case Phase::Initialize: initialize(); break;
    case Phase::HomeForProbe: homeForProbe(); break;
    case Phase::PositionProbe: positionProbe(); break;
    case Phase::ArmPressureRetries: armPressureRetries(); break;
    case Phase::RetreatForRetry: retreatForRetry(); break;
    case Phase::WaitForStability: waitForStability(); break;
    case Phase::MeasureBaseline: measureBaseline(); break;
    case Phase::MeasureSurface: measureSurface(); break;
    case Phase::RetreatForFinish: retreatForFinish(); break;
    case Phase::CommitMeshCorrection: commitMeshCorrection(); break;
    }
}

void ZOffsetScan::initialize() {
    // Drain the old motion/Advance owner before removing E holding torque.
    // The local DMS baseline must be taken with the extruder motors off.
    if (!Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Cancel) ||
        Calibration::scanSession.aborting())
        return;
    // Probe only a measured, readable sector belonging to the selected bed.
    const bool loaded = BedMesh::reloadActive();
    if (Printer::printJob.emergencyLocked())
        return;
    if (!loaded) {
        DiagnosticHistory::recordScan(ScanAbort::MissingMesh, DiagnosticHistory::ScanKind::ZOffset);
        Calibration::showAbortScanReason(PSTR(UI_TEXT_DO_MHIER_BED_SCAN), ScanAbort::MissingMesh);
        discard();
        return;
    }
    Calibration::refreshScanGeometry();
    Extruder::disableAllExtruders();
    Printer::idleStatus.cancel();
    Calibration::scanProbe.reset();
    Com::printFLN(PSTR("Scan: free hotend; release filament or wait"));
    phase_ = Phase::HomeForProbe;
}

void ZOffsetScan::homeForProbe() {
    if (!Calibration::homeAndLiftForScan(true))
        return;
    probeZSteps_ = Printer::zMotion.scanSteps();
    UI_STATUS_UPD(UI_TEXT_ZCALIB);
    phase_ = Phase::PositionProbe;
}

static __attribute__((noinline, noclone)) ScanPointSpread::Neighborhood scanNeighborhood(uint8_t axis, uint8_t sample, uint8_t requested) {
    const int16_t minimum = axis == X_AXIS ? RMath::max(1, heatBedScanXStartMm) : RMath::max(1, heatBedScanYStartMm);
    const int16_t margin = axis == X_AXIS ? RMath::max(1, heatBedScanXEndMm) : RMath::max(1, heatBedScanYEndMm);
    return ScanPointSpread::nearSupport(sample, requested, BedMesh::maxIndex(axis), minimum,
        ScanPointSpread::safeUpperMm(Printer::axisLengthMm(axis), margin),
        [axis](uint8_t i) { return axis == X_AXIS ? BedMesh::entry(i, 0) : BedMesh::entry(0, i); });
}

void ZOffsetScan::positionProbe() {
    auto& point = settings_.point;
    const auto spread = ScanPointSpread::fromMillis(HAL::timeInMilliseconds());
    // A saved mesh has no real-vs-copied edge provenance bit. The
    // helper excludes both outer headers, even if the current travel
    // length differs from the saved one; respect current HBS margins.
    const auto x = scanNeighborhood(X_AXIS, spread.x, point.x);
    const auto y = scanNeighborhood(Y_AXIS, spread.y, point.y);
    if (!x.valid || !y.valid) {
        Calibration::scanSession.requestAbort(ScanAbort::MeshDimensions);
        abort();
        return;
    }
    // Persist neither the chosen neighbor nor its jitter as the user's
    // anchor. Otherwise successive scans would random-walk across the bed.
    point.x = x.anchor;
    point.y = y.anchor;

    if (!Calibration::moveXY(x.position, y.position, RMath::min(Printer::axisHomingFeedrate(X_AXIS), Printer::axisHomingFeedrate(Y_AXIS))))
        return;
    phase_ = Phase::ArmPressureRetries;
}

void ZOffsetScan::armPressureRetries() {
    Calibration::scanSession.armRetries(20);
    Calibration::scanPressure.resetStability();
    phase_ = Phase::WaitForStability;
}

void ZOffsetScan::beginRetryWait() {
    Calibration::scanProbe.reset();
    retryWaitStartedMs_ = HAL::timeInMilliseconds();
    phase_ = Phase::RetreatForRetry;
}

void ZOffsetScan::retreatForRetry() {
    if (HAL::timeInMilliseconds() - retryWaitStartedMs_ < zOffsetScanRetryDelayMs)
        return;
    if (Calibration::scanProbe.retreat() == ProbeProgress::Done) {
        Calibration::scanPressure.resetStability();
        phase_ = Phase::WaitForStability;
    }
}

void ZOffsetScan::waitForStability() {
    short digits;
    const auto result = Calibration::scanPressure.waitForStability(digits);
    if (result == PressureResult::Pending) {
        if (Calibration::scanPressure.driftWaiting()) {
            UI_STATUS("Relax or wait");
        } else {
            UI_STATUS("Checking DMS");
        }
        return;
    }
    if (result != PressureResult::Stable) {
        Calibration::scanSession.requestAbort(ScanAbort::AveragePressure);
        return;
    }
    UI_STATUS(UI_TEXT_ZCALIB);
    phase_ = Phase::MeasureBaseline;
}

void ZOffsetScan::measureBaseline() {
    if (Calibration::scanProbe.preparePoint(zOffsetScanContactPressureDelta, zOffsetScanRetryPressureDelta,
                                            Calibration::probeSettings().idleDelayMs) != ProbeProgress::Done)
        return;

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
    // Capture the correction at the measured XY before homing moves away.
    probeZSteps_ = long(float(probeZSteps_ - getZMeshDepth_CurrentXY()) * settings_.learningRate);
    phase_ = Phase::RetreatForFinish;
}

void ZOffsetScan::commitMeshCorrection() {
    if (!Printer::areAxisHomed()) {
        Calibration::scanSession.requestAbort(ScanAbort::EndstopProtection);
        return;
    }
    const auto& settings = Calibration::probeSettings();
    const long maximumHeight = long(Printer::stepsPerMm(Z_AXIS) * settings.startLiftMm) + settings.fastApproachSteps;
    const auto result = BedMesh::applyZOffset(probeZSteps_, maximumHeight);

    // fail if overflow occurred
    if (result.overflow) {
        Com::printFLN(PSTR("Bed mesh shift out of range"));
        Calibration::scanSession.requestAbort(ScanAbort::MeshOverflow);
        abort();
        return;
    }
    // fail if z>(Starthöhe - ein bisschen) occurred
    if (result.tooHigh) {
        Com::printFLN(PSTR("Bed mesh too high for probe start"));
        Calibration::scanSession.requestAbort(ScanAbort::MeshHeight);
        abort();
        return;
    }
    // fail if z>0 occurred
    if (result.aboveZero) {
        Com::printFLN(PSTR("Warning: clean nozzle and check Z screw"));
    }
    const bool saved = !probeZSteps_ || BedMesh::saveScannedGrid();
    if (Printer::printJob.emergencyLocked())
        return;
    if (!saved) {
        showError(PSTR(UI_TEXT_DO_MHIER_BED_SCAN), ui_text_mesh_save_failed);
        discard();
        return;
    }
    Com::printFLN(PSTR("Z correction [mm]: "), probeZSteps_ * Printer::mmPerStep(Z_AXIS), 4);
    discard();
    Printer::enableCMPnow();
    ZScrewAdjustment::calculate();

    showMyPage((void*)ui_text_heat_bed_zoffset_search_status, (void*)ui_text_heat_bed_zoffset_fix_z1, (void*)ui_text_heat_bed_zoffset_fix_z2, (void*)ui_text_statusmsg);
    uid.scheduleMessageReturn(HAL::timeInMilliseconds() + 30000);
    Printer::idleStatus.schedule(HAL::timeInMilliseconds() + 30000);

    //Printer::zMotion.scanSteps() is 0 now.
    Com::printFLN(PSTR("Z-offset scan complete"));
}

void ZOffsetScan::retreatForFinish() {
    if (!Calibration::moveZ(Printer::stepsPerMm(Z_AXIS)))
        return;
    if (!Printer::homeAxis(false, true, false) || Calibration::scanSession.aborting())
        return;
    if (!Calibration::moveZ(-Printer::zMotion.scanSteps()))
        return;
    phase_ = Phase::CommitMeshCorrection;
}

void ZOffsetScan::abort() {
    phase_ = Phase::Aborting;
    const auto reason = Calibration::scanSession.takeAbort();
    DiagnosticHistory::recordScan(reason,DiagnosticHistory::ScanKind::ZOffset);
    Calibration::showAbortScanReason(PSTR(UI_TEXT_DO_MHIER_BED_SCAN), reason);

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

void startZOScan(bool fromHost) {
    if (!heatBedScanRunning())
        zOffsetScan.startOrCancel(fromHost);
}

bool Calibration::zOffsetScanRunning() {
    return zOffsetScan.active();
}

bool Calibration::zOffsetHostCommandPending() {
    return zOffsetScan.hostCommandPending();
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
    // Reject unsupported parameters before changing settings or moving.
    if (pCommand->hasR() || pCommand->hasP()) {
        Com::printFLN(PSTR("M3900/M3901: invalid settings"));
        return;
    }
    const bool invalidRate = pCommand->hasS() && (pCommand->S < 0 || pCommand->S > 100);
    if (isAnyScanRunning()) {
        if (pCommand->M == 3900 && ::Calibration::zOffsetScanRunning()) {
            if (invalidRate)
                Com::printFLN(PSTR("M3900/M3901: S outside 0..100"));
            else
                startZOScan(); // A valid repeated start requests cancellation.
        } else {
            Com::printFLN(PSTR("M3900/M3901: scan in progress"));
        }
        return;
    }
    if (!EEPROM::settingsReady())
        return;
    if (bedMeshAvailable()) {
        {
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
                if (invalidRate)
                    Com::printFLN(PSTR("M3900/M3901: S outside 0..100"));
                else
                    settings.learningRate = (float)pCommand->S * 0.01f;
            }

            if(pCommand->hasX() || pCommand->hasY())
                EEPROM::storeScanPoint(settings.point.x,settings.point.y,pCommand->hasX(),pCommand->hasY());
            if (pCommand->hasX() || pCommand->hasY() || pCommand->hasS())
                zOffsetScan.configure(settings);

            // Report the actual settings once. The explanatory formula,
            // mode descriptions and usage examples belong in documentation.
            Com::printF(PSTR("M3900/M3901 X:"), settings.point.x);
            Com::printF(PSTR(" Y:"), settings.point.y);
            Com::printFLN(PSTR(" S:"), settings.learningRate);
        }
        if (pCommand->M == 3900) {
            if (invalidRate) {
                Com::printFLN(PSTR("M3900: invalid settings; scan skipped"));
                return;
            }
            startZOScan(true);
        }
    } else {
        Com::printErrorFLN(PSTR(" Run a bed scan first"));
    }
}

} // namespace Calibration
} // namespace GCodeCommands
