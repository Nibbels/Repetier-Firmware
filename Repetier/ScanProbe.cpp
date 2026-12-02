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
#include "ScanProbe.h"

namespace Calibration {

ScanSession scanSession;
ScanPressure scanPressure;
ScanProbe scanProbe;

static PressureMeasurement::Settings pressureMeasurementSettings() {
    return {static_cast<uint8_t>(probeSettings().pressureReadCount), probeSettings().pressureReadDelayMs,
            static_cast<uint16_t>(probeSettings().pressureTolerance)};
}

static ScanAbort servicePressureMeasurement(PressureMeasurement& measurement, millis_t now, bool scanning = false) {
    const auto& gauge = Printer::strainGauge;
    StrainGauge::Sample sample;
    const auto availability = scanning ? gauge.latestForScan(now, sample) : gauge.latest(now, sample);
    if (availability == StrainGauge::Availability::Waiting)
        return ScanAbort::None;
    if (availability == StrainGauge::Availability::Fault) {
        measurement.readFailed();
        return ScanAbort::DmsUnavailable;
    }
    const int16_t digits = gauge.correctedDigits(sample);
    if (scanning && abs(static_cast<int32_t>(digits)) >= scanOverloadDigits) {
        measurement.readFailed();
        return ScanAbort::DmsOverload;
    }
    if (measurement.record(sample.startedAtMs, sample.readAtMs, digits))
        updateDigitCompensation(digits);
    return ScanAbort::None;
}

static void reportPressureReadFailure(const PressureMeasurement& measurement) {
    if (measurement.result() == PressureMeasurement::Result::Unstable) {
        Com::printF(PSTR("Pressure unstable: "), measurement.minimum());
        Com::printF(PSTR(" / "), measurement.average());
        Com::printFLN(PSTR(" / "), measurement.maximum());
    } else {
        Com::printFLN(PSTR("Pressure read failed"));
    }
}

PressureResult ScanPressure::average(short& digits, uint16_t settleMs, bool unloadedBaseline) {
    // Align the fresh local-zero window with the bounded ADC trigger hold.
    // Other averages keep their established acquisition cadence.
    synchronize_ = unloadedBaseline;
    unloadedBaseline_ = unloadedBaseline;
    if (recoveringBaseline_)
        return PressureResult::Pending;
    return measure(digits, settleMs, pressureMeasurementSettings());
}

PressureResult ScanPressure::afterStep(short& digits, uint16_t settleMs, bool synchronize) {
    unloadedBaseline_ = false;
    synchronize_ = synchronize;
    return measure(digits, settleMs, {1, 0, 1});
}

PressureResult ScanPressure::idle(short& digits) {
    const auto result = average(digits, idleComparisons_ ? 500 : 0);
    if (result != PressureResult::Stable) {
        if (result != PressureResult::Pending)
            reset();
        return result;
    }

    if (abs(static_cast<int32_t>(digits) - previousIdle_) <= 5) {
        reset();
        if (digits >= probeSettings().idlePressureMin && digits <= probeSettings().idlePressureMax)
            return PressureResult::Stable;
        return PressureResult::Unstable;
    }
    if (++idleComparisons_ >= 5) {
        reset();
        return PressureResult::Unstable;
    }
    previousIdle_ = digits;
    return PressureResult::Pending;
}

bool ScanPressure::service(millis_t now) {
    if (recoveringBaseline_) {
        // Only at caller-established clearance, never during contact.
        // Do not keep any part of the interrupted averaging window.
        StrainGauge::Sample sample;
        const auto& gauge = Printer::strainGauge;
        const auto status = gauge.latestForScan(now, sample);
        if (status == StrainGauge::Availability::Ready &&
            abs(static_cast<int32_t>(gauge.correctedDigits(sample))) >= scanOverloadDigits) {
            scanSession.requestAbort(ScanAbort::DmsOverload);
        } else if (now - recoveryStartedAt_ >= 500) {
            scanSession.requestAbort(ScanAbort::DmsUnavailable);
        } else if (status == StrainGauge::Availability::Ready) {
            recoveringBaseline_ = false;
            measurement_.begin(pressureMeasurementSettings(), now, probeSettings().idleDelayMs);
        }
        return false;
    }
    if (measurement_.result() != PressureResult::Pending)
        return false;
    const auto fault = servicePressureMeasurement(measurement_, now, true);
    if (fault == ScanAbort::DmsUnavailable && unloadedBaseline_ && scanSession.consumeRetry()) {
        recoveringBaseline_ = true;
        recoveryStartedAt_ = now;
        return false;
    }
    if (fault != ScanAbort::None)
        scanSession.requestAbort(fault);
    return measurement_.result() != PressureResult::Pending;
}

void ScanPressure::reset() {
    recoveringBaseline_ = false;
    unloadedBaseline_ = false;
    synchronize_ = false;
    measurement_.reset();
    idleComparisons_ = 0;
    previousIdle_ = 0;
}

PressureResult ScanPressure::measure(short& digits, uint16_t settleMs, PressureMeasurement::Settings settings) {
    if (measurement_.result() == PressureResult::Idle)
        measurement_.begin(settings, HAL::timeInMilliseconds(), settleMs);

    const auto result = measurement_.result();
    if (result == PressureResult::Pending)
        return result;

    if (result == PressureResult::Stable) {
        digits = measurement_.average();
    } else {
        reportPressureReadFailure(measurement_);
        if (result == PressureResult::ReadError)
            scanSession.requestAbort(ScanAbort::DmsUnavailable);
    }
    measurement_.reset();
    return result;
}

ProbeProgress ScanProbe::preparePoint(uint16_t contactDelta, uint16_t retryDelta, uint16_t settleMs, bool deferUnstable) {
    if (scanSession.aborting())
        return ProbeProgress::Failed;
    // The caller has positioned at clearance. Never re-zero while
    // probing: residual contact force is not an unloaded reference.
    if (pointPhase_ != PointPhase::Baseline) {
        scanSession.requestAbort(ScanAbort::IdlePressure);
        return ProbeProgress::Failed;
    }
    short baseline;
    const auto result = scanPressure.average(baseline, settleMs, true);
    if (result == PressureResult::Pending)
        return ProbeProgress::Pending;
    if (scanSession.aborting())
        return ProbeProgress::Failed;
    if (result != PressureResult::Stable ||
        baseline < probeSettings().idlePressureMin || baseline > probeSettings().idlePressureMax) {
        // No Z approach has taken place. Preserve completed mesh cells,
        // stay at this XY and use the point's finite retry budget.
        // Each averaging call already retries five complete windows.
        // Allow one further attempt on a fresh first-pass cell; defer
        // persistent instability sooner without reducing recovery budgets.
        if (deferUnstable && result == PressureResult::Unstable &&
            scanSession.retriesRemaining() < heatBedScanRetries)
            return ProbeProgress::Deferred;
        if (scanSession.consumeRetry())
            return ProbeProgress::Pending;
        scanSession.requestAbort(ScanAbort::IdlePressure);
        return ProbeProgress::Failed;
    }
    setPressureLimits(baseline, contactDelta, retryDelta);
    pointPhase_ = PointPhase::FirstApproach;
    return ProbeProgress::Done;
}

void ScanProbe::setPressureLimits(short baseline, uint16_t contactDelta, uint16_t retryDelta) {
    idleDigits_ = baseline;
    contactMin_ = baseline - contactDelta;
    contactMax_ = baseline + contactDelta;
    releaseMin_ = baseline - retryDelta;
    releaseMax_ = baseline + retryDelta;
    // The point's idle reference follows positioning and settling.
    // Start conservatively here until a guarded point move completes.
    phaseStartedAt_ = HAL::timeInMilliseconds();
}

ProbeProgress ScanProbe::measurePoint() {
    if (scanSession.aborting())
        return ProbeProgress::Failed;
    if (pointPhase_ == PointPhase::Baseline) {
        scanSession.requestAbort(ScanAbort::IdlePressure);
        return ProbeProgress::Failed;
    }
    const bool firstApproach = pointPhase_ == PointPhase::FirstApproach;
    if (firstApproach)
        pointPhase_ = PointPhase::ApproachCoarse;
    const bool coarseApproach = pointPhase_ == PointPhase::ApproachCoarse;
    if (coarseApproach || pointPhase_ == PointPhase::ApproachFine) {
        const auto limit = approachLimit(Printer::zMotion.scanSteps());
        if (limit == ProbeProgress::Failed)
            return limit;
    }

    short digits;
    const auto& gauge = Printer::strainGauge;
    StrainGauge::Sample sample;
    // No motion between the completed baseline and the first approach.
    // Use the latest actual reading, not the averaged zero. A delayed
    // dispatch, stale publication or unavailable sample must take the
    // normal fresh-read path. The deadline is not renewed by consuming
    // a baseline result that was already waiting in the foreground.
    const millis_t now = HAL::timeInMilliseconds();
    if (firstApproach && now - phaseStartedAt_ <= 20 &&
        gauge.latest(now, sample) == StrainGauge::Availability::Ready &&
        now - sample.readAtMs <= 20) {
        digits = gauge.correctedDigits(sample);
        if (abs(static_cast<int32_t>(digits)) >= scanOverloadDigits) {
            scanSession.requestAbort(ScanAbort::DmsOverload);
            return ProbeProgress::Failed;
        }
    } else {
        const auto result = scanPressure.afterStep(digits,
            coarseApproach ? probeSettings().fastStepDelayMs : probeSettings().slowStepDelayMs,
            coarseApproach);
        if (result == PressureResult::Pending)
            return ProbeProgress::Pending;
        if (result != PressureResult::Stable) {
            scanSession.requestAbort(ScanAbort::AveragePressure);
            return ProbeProgress::Failed;
        }
    }
    if (contactOverload(digits, idleDigits_)) {
        scanSession.requestAbort(ScanAbort::DmsOverload);
        return ProbeProgress::Failed;
    }

    ProbeProgress progress;
    switch (pointPhase_) {
    case PointPhase::Baseline:
    case PointPhase::FirstApproach:
        return ProbeProgress::Failed;
    case PointPhase::ApproachCoarse:
        progress = approach(false, digits);
        if (progress != ProbeProgress::Done)
            return progress;
        pointPhase_ = PointPhase::ReleaseCoarse;
        // A new conversion is still mandatory, but credit elapsed
        // mechanical settling since the last completed point movement.
        // Arm before yielding so the bounded ADC hold can align its start.
        {
            const millis_t elapsed = HAL::timeInMilliseconds() - phaseStartedAt_;
            const uint16_t slow = probeSettings().slowStepDelayMs;
            const uint16_t remaining = elapsed < slow ? slow - elapsed : 0;
            scanPressure.afterStep(digits, remaining, true);
        }
        return ProbeProgress::Pending;
    case PointPhase::ReleaseCoarse:
        progress = release(1, digits);
        if (progress != ProbeProgress::Done)
            return progress;
        pointPhase_ = PointPhase::ApproachFine;
        // No move on Done; the same slow-settled sample is sufficient.
        // fall through
    case PointPhase::ApproachFine:
        progress = approach(true, digits);
        if (progress != ProbeProgress::Done)
            return progress;
        pointPhase_ = PointPhase::ReleaseFine;
        // No move on Done; again use the same slow-settled sample.
        // fall through
    case PointPhase::ReleaseFine:
        progress = release(8, digits);
        if (progress == ProbeProgress::Done) {
            measuredZ_ = Printer::zMotion.scanSteps();
            pointPhase_ = PointPhase::Baseline;
        }
        return progress;
    }
    return ProbeProgress::Failed;
}

ProbeProgress ScanProbe::approachLimit(long currentZ) const {
    if (currentZ <= RMath::max(-static_cast<long>(probeSettings().maxTravelSteps), -32768L)) {
        Com::printFLN(PSTR("Probe reached the Z scan limit: "), currentZ);
        return travelLimit(ScanAbort::MaxCompensation);
    }
    return ProbeProgress::Done;
}

ProbeProgress ScanProbe::approach(bool fine, short digits) {
    const long currentZ = Printer::zMotion.scanSteps();
    if (approachLimit(currentZ) == ProbeProgress::Failed)
        return ProbeProgress::Failed;
    const long limit = RMath::max(-static_cast<long>(probeSettings().maxTravelSteps), -32768L);
    if (digits > contactMax_ || digits < contactMin_)
        return ProbeProgress::Done;

    // Keep fine resolution and the old 20 um mesh-height margin. Coarse
    // approach may use up to three old increments, bounded by the most
    // recent valid settled DMS value and the remaining travel.
    const int32_t requested = fine ? -int32_t(probeSettings().slowApproachSteps)
                                   : -3L * probeSettings().fastApproachSteps;
    const int32_t step = approachStepBudget(Printer::stepsPerMm(Z_AXIS), digits, idleDigits_, requested);
    if (step <= 0) {
        scanSession.requestAbort(ScanAbort::IdlePressure);
        return ProbeProgress::Failed;
    }
    if (!moveZ(RMath::max(-static_cast<long>(step), limit - currentZ)))
        return ProbeProgress::Failed;
    if (!fine) {
        phaseStartedAt_ = HAL::timeInMilliseconds();
        // The guarded move has completed. Arm the next fresh conversion
        // now instead of waiting for the next 10-ms scan dispatch.
        scanPressure.afterStep(digits, probeSettings().fastStepDelayMs, true);
    }
    return ProbeProgress::Pending;
}

ProbeProgress ScanProbe::release(uint8_t divisor, short digits) {
    if (!releaseStarted_) {
        releaseStartZ_ = Printer::zMotion.scanSteps();
        releaseStarted_ = true;
    }

    if (digits < releaseMax_ && digits > releaseMin_) {
        releaseStarted_ = false;
        return ProbeProgress::Done;
    }

    long step = RMath::max(1, probeSettings().slowRetreatSteps / divisor);
    const long currentZ = Printer::zMotion.scanSteps();
    const long nextZ = currentZ + step;
    const long startHeight = static_cast<long>(Printer::stepsPerMm(Z_AXIS) * probeSettings().startLiftMm);
    if (nextZ > startHeight || nextZ > 32767)
        return travelLimit(ScanAbort::AboveStart);

    const int retryAllowance = constrain(heatBedScanRetries - scanSession.retriesRemaining(), 0, 2);
    const long fastRetreatSteps = probeSettings().fastRetreatSteps;
    if (lastProbeZ_ && abs(nextZ - lastProbeZ_) > fastRetreatSteps * (2 + retryAllowance))
        return travelLimit(ScanAbort::UnevenBed);
    const long releaseTravelLimit = fastRetreatSteps * 2 / divisor;
    if (abs(nextZ - releaseStartZ_) > releaseTravelLimit)
        return travelLimit(ScanAbort::StepDeltaOutOfRange);

    // Check the historical minimum step first, then extend only the
    // coarse release within exactly the same Z bounds. The final fine
    // release, which defines measuredZ_, retains its original increment.
    if (divisor == 1) {
        long upper = RMath::min(RMath::min(startHeight, 32767L), releaseStartZ_ + releaseTravelLimit);
        if (lastProbeZ_)
            upper = RMath::min(upper, lastProbeZ_ + fastRetreatSteps * (2 + retryAllowance));
        const long room = upper - currentZ;
        step = RMath::max(step, RMath::min(room, long(coarseReleaseStep(Printer::stepsPerMm(Z_AXIS), digits, idleDigits_))));
    }
    return moveZ(step) ? ProbeProgress::Pending : ProbeProgress::Failed;
}

ProbeProgress ScanProbe::retreat() {
    const millis_t now = HAL::timeInMilliseconds();
    switch (retreatPhase_) {
    case RetreatPhase::Idle:
        lastProbeZ_ = Printer::zMotion.scanSteps();
        phaseStartedAt_ = now;
        retreatPhase_ = RetreatPhase::BeforeMove;
        return ProbeProgress::Pending;
    case RetreatPhase::BeforeMove:
        if (now - phaseStartedAt_ < probeSettings().fastStepDelayMs)
            return ProbeProgress::Pending;
        if (!moveZ(probeSettings().fastRetreatSteps))
            return ProbeProgress::Failed;
        retreatPhase_ = RetreatPhase::AfterMove;
        return ProbeProgress::Pending;
    case RetreatPhase::AfterMove:
        short digits;
        const auto result = scanPressure.average(digits);
        if (result == PressureResult::Pending)
            return ProbeProgress::Pending;
        // A noisy window after a completed retreat does not require
        // another Z move. Recheck at this position using the finite
        // point budget; do not retry an actual sensor/protection fault.
        if (result == PressureResult::Unstable && scanSession.consumeRetry())
            return ProbeProgress::Pending;
        retreatPhase_ = RetreatPhase::Idle;
        if (result == PressureResult::Stable)
            return ProbeProgress::Done;
        scanSession.requestAbort(ScanAbort::AveragePressure);
        return ProbeProgress::Failed;
    }
    return ProbeProgress::Failed;
}

// Scan phases own the queue and wait for every XY move. The general
// queue API reports settlement, not whether an endstop truncated travel.
bool moveXY(float dx, float dy, float feedrate) {
    if (scanSession.aborting())
        return false;
    if (!Printer::areAxisHomed() || PrintLine::hasLines() || PrintLine::directMoveActive()) {
        scanSession.requestAbort(ScanAbort::PositioningFailed);
        return false;
    }
    const int32_t startX = PrintLine::guardedAxisPosition(X_AXIS);
    const int32_t startY = PrintLine::guardedAxisPosition(Y_AXIS);
    const int32_t planX = Printer::cartesianPlanner.lastQueuedSteps(X_AXIS);
    const int32_t planY = Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS);
    // Compare executed displacement to the actual published plan, including
    // rounding and any tool-reference displacement from homing.
    const bool settled = Printer::queueRelativeMMCoordinates(dx, dy, 0, 0, feedrate, true, true);
    if (!settled || !Printer::areAxisHomed() ||
        uint32_t(PrintLine::guardedAxisPosition(X_AXIS)) - uint32_t(startX) !=
            uint32_t(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)) - uint32_t(planX) ||
        uint32_t(PrintLine::guardedAxisPosition(Y_AXIS)) - uint32_t(startY) !=
            uint32_t(Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS)) - uint32_t(planY)) {
        scanSession.requestAbort(ScanAbort::PositioningFailed);
        return false;
    }
    return !scanSession.aborting();
}

bool moveXYSteps(int32_t dx, int32_t dy, float feedrate) {
    return moveXY(dx * Printer::mmPerStep(X_AXIS), dy * Printer::mmPerStep(Y_AXIS), feedrate);
}

void showAbortScanReason(const void* scanName, ScanAbort reason) {
    // Explicit flash tables: GCC's automatic switch conversion placed two
    // pointer tables (80 bytes) in AVR .data. Never spend SRAM on these
    // immutable diagnostics. All near-flash pointers are audited in CI.
#define RF_SCAN_TEXT(name, value, code, shortText, hint) \
    static const char name##_short[] PROGMEM = shortText; \
    static const char name##_hint[] PROGMEM = hint;
    RF_SCAN_FAULTS(RF_SCAN_TEXT)
#undef RF_SCAN_TEXT
    static const char* const descriptions[][2] PROGMEM = {
#define RF_SCAN_ROW(name, value, code, shortText, hint) \
        {name##_short, sizeof(hint)>1?name##_hint:nullptr},
        RF_SCAN_FAULTS(RF_SCAN_ROW)
#undef RF_SCAN_ROW
    };
    constexpr uint8_t firstReason=uint8_t(ScanAbort::StartPressure);
    constexpr uint8_t count=sizeof(descriptions)/sizeof(descriptions[0]);
    static_assert(count==uint8_t(ScanAbort::PositioningFailed)-firstReason+1,
                  "scan reason catalogue must cover contiguous enum values");
    const void* first = PSTR(UI_TEXT_FAIL);
    const void* second = nullptr;
    if(reason==ScanAbort::Canceled)first=PSTR(UI_TEXT_SCAN_ABORTED);
    else {
        const uint8_t index=uint8_t(uint8_t(reason)-firstReason);
        if(index<count){
            first=reinterpret_cast<const void*>(pgm_read_word(&descriptions[index][0]));
            second=reinterpret_cast<const void*>(pgm_read_word(&descriptions[index][1]));
        }
    }
    showError(scanName, first, second);
}

bool moveZ(int32_t nSteps, bool emergencyRetreat) {
    const auto result = PrintLine::runScanMove(nSteps, emergencyRetreat);
    if (result.status == GuardedMoveStatus::PositionReached)
        return true;
    if (result.status != GuardedMoveStatus::Cancelled) {
        if (!emergencyRetreat)
            scanSession.requestAbort(ScanAbort::MaxCompensation);
        Com::printFLN(PSTR("Z-Endstop protection"));
        UI_STATUS_UPD("Z-Endstop protection");
    }
    return false;
} // moveZ

} // namespace Calibration

short readAveragePressure(short* average) {
    using namespace Calibration;
    PressureMeasurement measurement;
    measurement.begin(pressureMeasurementSettings(), HAL::timeInMilliseconds());
    while (measurement.result() == PressureMeasurement::Result::Pending) {
        servicePressureMeasurement(measurement, HAL::timeInMilliseconds());
        if (measurement.result() != PressureMeasurement::Result::Pending)
            break;
        Commands::checkForPeriodicalActions(Processing);
        if (Printer::blockAll || Printer::printJob.commandsBlocked())
            measurement.readFailed();
    }

    if (measurement.result() == PressureMeasurement::Result::Stable) {
        *average = measurement.average();
        return 0;
    }
    reportPressureReadFailure(measurement);
    *average = 0;
    return -1;
} // readAveragePressure
