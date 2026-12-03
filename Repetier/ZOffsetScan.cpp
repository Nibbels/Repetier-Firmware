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
    void startOrCancel();
    void tick();
    void discard() {
        phase_ = Phase::Idle;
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
        WaitForStability,
        MeasureBaseline,
        MeasureSurface,
        ApplyMeshCorrection,
        RetreatForFinish,
        ReportScrewAdjustment,
        Aborting,
    };
    void abort(bool reloadMesh);
    void initialize();
    void homeForProbe();
    void liftForProbe();
    void loadMesh();
    void positionProbe();
    void armPressureRetries();
    void beginRetryWait();
    void retreatForRetry();
    void waitForStability();
    void measureBaseline();
    void measureSurface();
    void applyMeshCorrection();
    void retreatForFinish();
    void reportScrewAdjustment();





    volatile Phase phase_ = Phase::Idle;
    Settings settings_;
    void retryProbe(ScanAbort failure);
    long probeZSteps_ = 0;
    millis_t retryWaitStartedMs_ = 0;
};

ZOffsetScan zOffsetScan;

void ZOffsetScan::startOrCancel() {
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
    case Phase::WaitForStability: waitForStability(); break;
    case Phase::MeasureBaseline: measureBaseline(); break;
    case Phase::MeasureSurface: measureSurface(); break;
    case Phase::ApplyMeshCorrection: applyMeshCorrection(); break;
    case Phase::RetreatForFinish: retreatForFinish(); break;
    case Phase::ReportScrewAdjustment: reportScrewAdjustment(); break;
    }
}

void ZOffsetScan::initialize() {
    // Drain the old motion/Advance owner before removing E holding torque.
    // The local DMS baseline must be taken with the extruder motors off.
    if (!Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Cancel) ||
        Calibration::scanSession.aborting())
        return;
    Extruder::disableAllExtruders();
    Printer::idleStatus.cancel();
    Calibration::scanProbe.reset();
    Com::printFLN(PSTR("Scan: free hotend; release filament or wait"));
    phase_ = Phase::HomeForProbe;
    probeZSteps_ = long(Printer::stepsPerMm(Z_AXIS) * Calibration::probeSettings().startLiftMm); // Nur nutzen wenn kleiner.
}

void ZOffsetScan::homeForProbe() {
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
        abort(false);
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
    phase_ = Phase::ApplyMeshCorrection;
}

void ZOffsetScan::applyMeshCorrection() {
    // compute number of steps we need to shift the entire mesh by
    const long meshDepth = getZMeshDepth_CurrentXY();
    long nZ = probeZSteps_ - meshDepth;

    nZ = (long)((float)nZ * settings_.learningRate);
    const auto& settings = Calibration::probeSettings();
    const long maximumHeight = long(Printer::stepsPerMm(Z_AXIS) * settings.startLiftMm) + settings.fastApproachSteps;
    const auto result = BedMesh::applyZOffset(nZ, maximumHeight);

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

    phase_ = Phase::RetreatForFinish;
}

void ZOffsetScan::retreatForFinish() {
    if (!Calibration::moveZ(Printer::stepsPerMm(Z_AXIS)))
        return;
    Printer::homeAxis(false, true, false);
    if (Calibration::scanSession.aborting())
        return;
    if (!Calibration::moveZ(-Printer::zMotion.scanSteps()))
        return;
    phase_ = Phase::ReportScrewAdjustment;
}

void ZOffsetScan::reportScrewAdjustment() {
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

void startZOScan() {
    if (!heatBedScanRunning())
        zOffsetScan.startOrCancel();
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
    // Reject unsupported parameters before changing settings or moving.
    if (pCommand->hasR() || pCommand->hasP()) {
        Com::printFLN(PSTR("M3900/M3901: invalid settings"));
        return;
    }
    bool err3900r = false;
    if (!bedMeshAvailable()) {
        // we load the z compensation mesh before its first usage because this can take some time
        prepareZCompensation();
    }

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
                // M3900 S set learning rate to limit changes caused of z-Offset Scan. This might proof handy for multiple positions scans.
                if (pCommand->S >= 0 && pCommand->S <= 100) {
                    settings.learningRate = (float)pCommand->S * 0.01f;
                } else {
                    Com::printFLN(PSTR("M3900/M3901: S outside 0..100"));
                    err3900r = true;
                }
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
            if (err3900r) {
                Com::printFLN(PSTR("M3900: invalid settings; scan skipped"));
            } else {
                startZOScan();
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
