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

static ScanAbort servicePressureMeasurement(PressureMeasurement& measurement, millis_t now, bool scanning = false,
                                           const int16_t* localReference = nullptr) {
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
    if (scanning && (RMath::absolute(static_cast<int32_t>(digits)) >= scanOverloadDigits ||
        (localReference && contactOverload(digits, *localReference)))) {
        measurement.readFailed();
        return ScanAbort::DmsOverload;
    }
    if (measurement.record(sample.startedAtMs, sample.readAtMs, digits, sample.sequence))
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

PressureResult ScanPressure::average(short& digits, uint16_t settleMs, bool unloadedBaseline, bool synchronize) {
    // Align the fresh local-zero window with the bounded ADC trigger hold.
    // Other averages keep their established acquisition cadence.
    synchronize_ = unloadedBaseline || synchronize;
    unloadedBaseline_ = unloadedBaseline;
    if (unloadedBaseline)
        relativeGuard_ = false;
    if (recoveringBaseline_)
        return PressureResult::Pending;
    return measure(digits, settleMs, pressureMeasurementSettings());
}

PressureResult ScanPressure::afterStep(short& digits, uint16_t settleMs, bool synchronize) {
    unloadedBaseline_ = false;
    synchronize_ = synchronize;
    return measure(digits, settleMs, {2, 0, static_cast<uint16_t>(probeSettings().pressureTolerance)});
}

PressureResult ScanPressure::waitForStability() {
    if (scanSession.aborting())
        return PressureResult::ReadError;
    const millis_t now = HAL::timeInMilliseconds();
    if (!stabilityActive_) {
        measurement_.reset();
        recoveringBaseline_ = false;
        relativeGuard_ = false;
        synchronize_ = false;
        // No point trace survives the start of unloaded drift analysis.
        // Preserve the internal generation; no pending fit/window survives.
        traceEpoch_ = analysis_.trace.epoch();
        fitting_ = false;
        haveWindow_ = false;
        new (&analysis_) AnalysisStorage(AnalysisStorage::DriftMode{});
        analysis_.drift.begin(now);
        stabilityStartedAt_ = now;
        stabilityActive_ = true;
        driftWaiting_ = false;
    }
    if (now - stabilityStartedAt_ >= 600000UL) {
        resetStability();
        scanSession.requestAbort(ScanAbort::Drift);
        return PressureResult::Unstable;
    }
    const auto state = analysis_.drift.state(now);
    driftWaiting_ = state == PressureMeasurement::Drift::DriftState::Drifting;
    if (state == PressureMeasurement::Drift::DriftState::Invalid) {
        resetStability();
        scanSession.requestAbort(ScanAbort::DmsUnavailable);
        return PressureResult::ReadError;
    }
    if (state == PressureMeasurement::Drift::DriftState::Stable) {
        const short digits = analysis_.drift.mean();
        resetStability();
        return digits >= probeSettings().idlePressureMin && digits <= probeSettings().idlePressureMax
            ? PressureResult::Stable : PressureResult::Unstable;
    }
    return PressureResult::Pending;
}

void ScanPressure::resetStability() {
    if (stabilityActive_)
        new (&analysis_) AnalysisStorage(traceEpoch_);
    stabilityActive_ = false;
    driftWaiting_ = false;
}

void ScanPressure::beginPoint(short baseline) {
    if (stabilityActive_) {
        scanSession.requestAbort(ScanAbort::IdlePressure);
        return;
    }
    localReference_ = baseline;
    relativeGuard_ = true;
    fitting_ = false;
    analysis_.trace.reset();
    haveWindow_ = false;
}

void ScanPressure::beginTrace() {
    if (stabilityActive_) {
        scanSession.requestAbort(ScanAbort::IdlePressure);
        return;
    }
    traceEpoch_ = analysis_.trace.begin(HAL::timeInMilliseconds());
    haveWindow_ = false;
}

bool ScanPressure::recordTrace(int32_t actualZ) {
    if (stabilityActive_ || !haveWindow_)
        return false;
    haveWindow_ = false;
    return analysis_.trace.append(traceEpoch_, actualZ, lastWindow_);
}

PressureMeasurement::ProbeTrace::FitStatus ScanPressure::beginTraceFit() {
    if (stabilityActive_)
        return PressureMeasurement::ProbeTrace::FitStatus::Invalid;
    const auto status = analysis_.trace.beginFit(traceEpoch_);
    fitting_ = status == PressureMeasurement::ProbeTrace::FitStatus::Pending;
    synchronize_ = false;
    return status;
}

PressureMeasurement::ProbeTrace::FitStatus ScanPressure::fitTrace(PressureMeasurement::ProbeTrace::Fit& fit) {
    if (stabilityActive_)
        return PressureMeasurement::ProbeTrace::FitStatus::Invalid;
    const auto status = analysis_.trace.advanceFit(traceEpoch_, fit);
    fitting_ = status == PressureMeasurement::ProbeTrace::FitStatus::Pending;
    return status;
}

bool ScanPressure::service(millis_t now) {
    if (stabilityActive_) {
        StrainGauge::Sample sample;
        const auto& gauge = Printer::strainGauge;
        const auto status = gauge.latestForScan(now, sample);
        if (status == StrainGauge::Availability::Fault) {
            scanSession.requestAbort(ScanAbort::DmsUnavailable);
        } else if (status == StrainGauge::Availability::Ready) {
            const int16_t digits = gauge.correctedDigits(sample);
            if (RMath::absolute(static_cast<int32_t>(digits)) >= scanOverloadDigits)
                scanSession.requestAbort(ScanAbort::DmsOverload);
            else
                analysis_.drift.record(sample.startedAtMs, sample.readAtMs, sample.sequence, digits);
        }
        return false;
    }
    if (recoveringBaseline_) {
        // Only at caller-established clearance, never during contact.
        // Do not keep any part of the interrupted averaging window.
        StrainGauge::Sample sample;
        const auto& gauge = Printer::strainGauge;
        const auto status = gauge.latestForScan(now, sample);
        if (status == StrainGauge::Availability::Ready &&
            RMath::absolute(static_cast<int32_t>(gauge.correctedDigits(sample))) >= scanOverloadDigits) {
            scanSession.requestAbort(ScanAbort::DmsOverload);
        } else if (now - recoveryStartedAt_ >= 500) {
            scanSession.requestAbort(ScanAbort::DmsUnavailable);
        } else if (status == StrainGauge::Availability::Ready) {
            recoveringBaseline_ = false;
            measurement_.begin(pressureMeasurementSettings(), now, probeSettings().idleDelayMs);
        }
        return false;
    }
    // The sealed fit does not need another averaging window, but every new
    // raw sample and availability fault still receives the same protection.
    if (measurement_.result() != PressureResult::Pending && !fitting_)
        return false;
    const auto fault = servicePressureMeasurement(measurement_, now, true,
                                                  relativeGuard_ ? &localReference_ : nullptr);
    if (fault == ScanAbort::DmsUnavailable && unloadedBaseline_ && scanSession.consumeRetry()) {
        recoveringBaseline_ = true;
        recoveryStartedAt_ = now;
        return false;
    }
    if (fault != ScanAbort::None)
        scanSession.requestAbort(fault);
    // Each positive result admits one scan phase only after the caller has
    // completed the ordinary foreground services. A fit need not wait for
    // the next scan timer tick between its bounded slices.
    return fitting_ || measurement_.result() != PressureResult::Pending;
}

void ScanPressure::reset() {
    fitting_ = false;
    recoveringBaseline_ = false;
    unloadedBaseline_ = false;
    synchronize_ = false;
    relativeGuard_ = false;
    haveWindow_ = false;
    measurement_.reset();
    resetStability();
    analysis_.trace.reset();
}

PressureResult ScanPressure::measure(short& digits, uint16_t settleMs, PressureMeasurement::Settings settings) {
    if (measurement_.result() == PressureResult::Idle) {
        haveWindow_ = false;
        measurement_.begin(settings, HAL::timeInMilliseconds(), settleMs);
    }

    const auto result = measurement_.result();
    if (result == PressureResult::Pending)
        return result;

    if (result == PressureResult::Stable) {
        lastWindow_ = measurement_.window();
        digits = lastWindow_.mean;
        lastMinimum_ = measurement_.allMinimum();
        lastMaximum_ = measurement_.allMaximum();
        haveWindow_ = true;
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
    scanPressure.beginPoint(baseline);
    clearanceComplete_ = false;
    pointPhase_ = PointPhase::FirstApproach;
    return ProbeProgress::Done;
}

void ScanProbe::setPressureLimits(short baseline, uint16_t contactDelta, uint16_t retryDelta) {
    idleDigits_ = baseline;
    // One approach must leave enough loaded spatial support for the return
    // curve. A 10-digit first crossing can be less than one motor step deep.
    // This beta acquisition target does not change either raw force ceiling.
    constexpr uint16_t minimumCurveLoad = 1024;
    contactMin_ = baseline - RMath::max(contactDelta, minimumCurveLoad);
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
    if (pointPhase_ == PointPhase::Fit)
        return finishFit();
    if (pointPhase_ == PointPhase::Baseline) {
        scanSession.requestAbort(ScanAbort::IdlePressure);
        return ProbeProgress::Failed;
    }
    const bool firstApproach = pointPhase_ == PointPhase::FirstApproach;
    if (firstApproach)
        pointPhase_ = PointPhase::ApproachCoarse;
    const bool coarseApproach = pointPhase_ == PointPhase::ApproachCoarse;
    if (coarseApproach && approachLimit(Printer::zMotion.scanSteps()) == ProbeProgress::Failed)
        return ProbeProgress::Failed;

    short digits;
    short minimum;
    short maximum;
    const auto& gauge = Printer::strainGauge;
    StrainGauge::Sample sample;
    // The completed baseline and this first read have no intervening motion.
    // Every later movement/reversal needs its own post-settle conversion.
    const millis_t now = HAL::timeInMilliseconds();
    if (firstApproach && now - phaseStartedAt_ <= 20 &&
        gauge.latest(now, sample) == StrainGauge::Availability::Ready &&
        now - sample.readAtMs <= 20) {
        digits = gauge.correctedDigits(sample);
        minimum = maximum = digits;
        if (RMath::absolute(static_cast<int32_t>(digits)) >= scanOverloadDigits) {
            scanSession.requestAbort(ScanAbort::DmsOverload);
            return ProbeProgress::Failed;
        }
    } else {
        const auto result = pointPhase_ == PointPhase::ClearanceEnd
            ? scanPressure.average(digits, probeSettings().slowStepDelayMs, false, true)
            : scanPressure.afterStep(digits,
                coarseApproach ? probeSettings().fastStepDelayMs : probeSettings().slowStepDelayMs, true);
        if (result == PressureResult::Pending)
            return ProbeProgress::Pending;
        if (result != PressureResult::Stable) {
            if (result == PressureResult::Unstable)
                return travelLimit(ScanAbort::AveragePressure);
            scanSession.requestAbort(ScanAbort::AveragePressure);
            return ProbeProgress::Failed;
        }
        minimum = scanPressure.minimum();
        maximum = scanPressure.maximum();
    }
    // Raw samples are protected in service(), including discarded windows.
    // Retain this check for the motion-free first-reading shortcut as well.
    if (contactOverload(minimum, idleDigits_) || contactOverload(maximum, idleDigits_)) {
        scanSession.requestAbort(ScanAbort::DmsOverload);
        return ProbeProgress::Failed;
    }

    switch (pointPhase_) {
    case PointPhase::Baseline:
    case PointPhase::FirstApproach:
    case PointPhase::Fit:
        return ProbeProgress::Failed;
    case PointPhase::ApproachCoarse: {
        const auto progress = approach(digits, minimum, maximum);
        if (progress != ProbeProgress::Done)
            return progress;
        pointPhase_ = PointPhase::ReleaseCoarse;
        releaseStartZ_ = Printer::zMotion.scanSteps();
        splitRelease_ = false;
        releaseRemainder_ = 0;
        scanPressure.beginTrace();
        // Begin on the settled return window, not the preceding fast sample.
        const millis_t elapsed = HAL::timeInMilliseconds() - phaseStartedAt_;
        const uint16_t slow = probeSettings().slowStepDelayMs;
        const uint16_t remaining = elapsed < slow ? slow - elapsed : 0;
        scanPressure.afterStep(digits, remaining, true);
        return ProbeProgress::Pending;
    }
    case PointPhase::ReleaseCoarse:
        if (!scanPressure.recordTrace(Printer::zMotion.scanSteps()))
            return travelLimit(ScanAbort::AveragePressure);
        return release(digits);
    case PointPhase::ClearanceMiddle:
        if (!plateauAgrees(digits) || !scanPressure.recordTrace(Printer::zMotion.scanSteps()))
            return travelLimit(ScanAbort::AveragePressure);
        if (!moveZ(clearanceRemainder_))
            return ProbeProgress::Failed;
        pointPhase_ = PointPhase::ClearanceEnd;
        scanPressure.average(digits, probeSettings().slowStepDelayMs, false, true);
        return ProbeProgress::Pending;
    case PointPhase::ClearanceEnd:
        return finishClearance(digits);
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

ProbeProgress ScanProbe::approach(short digits, short minimum, short maximum) {
    const long currentZ = Printer::zMotion.scanSteps();
    if (approachLimit(currentZ) == ProbeProgress::Failed)
        return ProbeProgress::Failed;
    const long limit = RMath::max(-static_cast<long>(probeSettings().maxTravelSteps), -32768L);
    // Compression lowers the DMS code. Tension cannot qualify as bed contact.
    if (digits > contactMax_)
        return travelLimit(ScanAbort::AveragePressure);
    if (digits < contactMin_)
        return ProbeProgress::Done;

    const int32_t requested = -3L * probeSettings().fastApproachSteps;
    const int32_t step = RMath::min(
        approachStepBudget(Printer::stepsPerMm(Z_AXIS), minimum, idleDigits_, requested),
        approachStepBudget(Printer::stepsPerMm(Z_AXIS), maximum, idleDigits_, requested));
    if (step <= 0) {
        scanSession.requestAbort(ScanAbort::IdlePressure);
        return ProbeProgress::Failed;
    }
    if (!moveZ(RMath::max(-static_cast<long>(step), limit - currentZ)))
        return ProbeProgress::Failed;
    phaseStartedAt_ = HAL::timeInMilliseconds();
    // Arm immediately after the guarded move has completed.
    scanPressure.afterStep(digits, probeSettings().fastStepDelayMs, true);
    return ProbeProgress::Pending;
}

// Both the full segment and its observed remainder use the same guard.
// Keep one copy instead of expanding it twice into the phase dispatcher.
__attribute__((noinline)) bool ScanProbe::admitRelease(long step) {
    const long currentZ = Printer::zMotion.scanSteps();
    const long nextZ = currentZ + step;
    const long startHeight = static_cast<long>(Printer::stepsPerMm(Z_AXIS) * probeSettings().startLiftMm);
    if (step <= 0 || nextZ > startHeight || nextZ > 32767) {
        travelLimit(ScanAbort::AboveStart);
        return false;
    }
    const int retryAllowance = RMath::clamp(heatBedScanRetries - scanSession.retriesRemaining(), 0, 2);
    const long fastRetreatSteps = probeSettings().fastRetreatSteps;
    if (lastProbeZ_ && RMath::absolute(nextZ - lastProbeZ_) > fastRetreatSteps * (2 + retryAllowance)) {
        travelLimit(ScanAbort::UnevenBed);
        return false;
    }
    if (nextZ - releaseStartZ_ > fastRetreatSteps * 2) {
        travelLimit(ScanAbort::StepDeltaOutOfRange);
        return false;
    }
    return true;
}

bool ScanProbe::moveRelease(long step) {
    if (!admitRelease(step) || !moveZ(step))
        return false;
    phaseStartedAt_ = HAL::timeInMilliseconds();
    short unused;
    scanPressure.afterStep(unused, probeSettings().slowStepDelayMs, true);
    return true;
}

ProbeProgress ScanProbe::release(short digits) {
    if (digits > contactMax_)
        return travelLimit(ScanAbort::AveragePressure);
    if (digits < releaseMax_ && digits > releaseMin_)
        return beginClearance(digits);

    long step = releaseRemainder_;
    releaseRemainder_ = 0;
    if (!step) {
        step = RMath::max(1L, long(probeSettings().slowRetreatSteps));
        const long currentZ = Printer::zMotion.scanSteps();
        const long startHeight = static_cast<long>(Printer::stepsPerMm(Z_AXIS) * probeSettings().startLiftMm);
        const int retryAllowance = RMath::clamp(heatBedScanRetries - scanSession.retriesRemaining(), 0, 2);
        const long fastRetreatSteps = probeSettings().fastRetreatSteps;
        long upper = RMath::min(RMath::min(startHeight, 32767L), releaseStartZ_ + fastRetreatSteps * 2);
        if (lastProbeZ_)
            upper = RMath::min(upper, lastProbeZ_ + fastRetreatSteps * (2 + retryAllowance));
        step = RMath::max(step, RMath::min(upper - currentZ,
            long(coarseReleaseStep(Printer::stepsPerMm(Z_AXIS), digits, idleDigits_))));
        // One observation inside an otherwise admitted positive segment.
        // The remainder is rechecked after its own fresh observation.
        if (!splitRelease_ && step >= 2) {
            if (!admitRelease(step))
                return ProbeProgress::Failed;
            releaseRemainder_ = step - step / 2;
            step /= 2;
            splitRelease_ = true;
        }
    }
    return moveRelease(step) ? ProbeProgress::Pending : ProbeProgress::Failed;
}

// First-free, middle and final-clearance observations share this exact test.
__attribute__((noinline)) bool ScanProbe::plateauAgrees(short digits) {
    if (!(digits > releaseMin_ && digits < releaseMax_))
        return false;
    plateauMin_ = RMath::min(plateauMin_, scanPressure.minimum());
    plateauMax_ = RMath::max(plateauMax_, scanPressure.maximum());
    return int32_t(plateauMax_) - plateauMin_ < probeSettings().pressureTolerance;
}

ProbeProgress ScanProbe::beginClearance(short digits) {
    freeZ_ = Printer::zMotion.scanSteps();
    plateauMin_ = scanPressure.minimum();
    plateauMax_ = scanPressure.maximum();
    if (!plateauAgrees(digits))
        return travelLimit(ScanAbort::AveragePressure);
    const long distance = probeSettings().fastRetreatSteps;
    if (distance < 2)
        return travelLimit(ScanAbort::StepDeltaOutOfRange);
    const long first = distance / 2;
    clearanceRemainder_ = distance - first;
    if (!moveZ(first))
        return ProbeProgress::Failed;
    pointPhase_ = PointPhase::ClearanceMiddle;
    scanPressure.afterStep(digits, probeSettings().slowStepDelayMs, true);
    return ProbeProgress::Pending;
}

ProbeProgress ScanProbe::finishClearance(short digits) {
    // The complete configured clearance has actually executed before a mark
    // is published. A model estimate never changes the motion coordinate.
    if (!plateauAgrees(digits) || !scanPressure.recordTrace(Printer::zMotion.scanSteps()))
        return travelLimit(ScanAbort::AveragePressure);
    if (scanPressure.beginTraceFit() != PressureMeasurement::ProbeTrace::FitStatus::Pending)
        return travelLimit(ScanAbort::AveragePressure);
    pointPhase_ = PointPhase::Fit;
    return ProbeProgress::Pending;
}

ProbeProgress ScanProbe::finishFit() {
    // A distinct phase keeps the completed clearance/window immutable while
    // ordinary foreground thermal, sensor, keepalive and cancel service runs.
    PressureMeasurement::ProbeTrace::Fit fit;
    const auto status = scanPressure.fitTrace(fit);
    if (status == PressureMeasurement::ProbeTrace::FitStatus::Pending)
        return ProbeProgress::Pending;
    if (status != PressureMeasurement::ProbeTrace::FitStatus::Ready ||
        fit.zSteps < releaseStartZ_ || fit.zSteps > freeZ_)
        return travelLimit(ScanAbort::AveragePressure);
    measuredZ_ = fit.zSteps;
    clearanceComplete_ = true;
    // Previous-point travel bounds use an observed/executed free position,
    // never the extrapolated fitted mark or the raised clearance endpoint.
    lastProbeZ_ = freeZ_;
    pointPhase_ = PointPhase::Baseline;
    return ProbeProgress::Done;
}

ProbeProgress ScanProbe::retreat() {
    if (clearanceComplete_)
        return scanSession.aborting() ? ProbeProgress::Failed : ProbeProgress::Done;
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
    // Scan traversal uses a moderate XY profile without changing the saved
    // axis configuration or the guarded Z contact moves.
    const bool settled = Printer::queueRelativeMMCoordinates(dx, dy, 0, 0,
        RMath::min(feedrate, 40.0f), true, QueueMoveMode::StopAtEndstop, 500);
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

void showAbortScanReason(const char* scanName, ScanAbort reason) {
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
    static_assert(count==uint8_t(ScanAbort::Drift)-firstReason+1,
                  "scan reason catalogue must cover contiguous enum values");
    const char* first = PSTR(UI_TEXT_FAIL);
    const char* second = nullptr;
    if(reason==ScanAbort::Canceled)first=PSTR(UI_TEXT_SCAN_ABORTED);
    else {
        const uint8_t index=uint8_t(uint8_t(reason)-firstReason);
        if(index<count){
            first=reinterpret_cast<const char*>(pgm_read_word(&descriptions[index][0]));
            second=reinterpret_cast<const char*>(pgm_read_word(&descriptions[index][1]));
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

bool homeAndLiftForScan(bool homeXY) {
    if (!Printer::homeAxis(homeXY, homeXY, true) || scanSession.aborting())
        return false;
    // The verified Z-switch contact owns the origin for this scan. A
    // different ledger value cannot be repaired by zeroing it in software.
    const auto& z = Printer::zMotion;
    if (!Printer::areAxisHomed() || !Printer::isZMinEndstopHit() ||
        z.motorSteps() != 0 || z.nominalSteps() != 0 || z.scanSteps() != 0 ||
        z.compensationEnabled() || !z.correctionCleared()) {
        scanSession.requestAbort(ScanAbort::EndstopProtection);
        return false;
    }
    return moveZ(long(Printer::stepsPerMm(Z_AXIS) * probeSettings().startLiftMm));
}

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
        if (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked())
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
