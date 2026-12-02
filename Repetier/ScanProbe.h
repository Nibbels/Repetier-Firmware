#ifndef SCAN_PROBE_H
#define SCAN_PROBE_H

#include "CalibrationScan.h"
#include "PressureMeasurement.h"
#include "ScanSettings.h"
#include "StrainGauge.h"
#include "ScanApproachBudget.h"

namespace Calibration {

using PressureResult = PressureMeasurement::Result;
constexpr int heatBedScanRetries = 5;

const ScanSettings& probeSettings();
extern ScanSession scanSession;

bool moveZ(int32_t steps, bool emergencyRetreat = false);
bool moveXY(float dx, float dy, float feedrate);
bool moveXYSteps(int32_t dx, int32_t dy, float feedrate);
void showAbortScanReason(const void* scanName, ScanAbort reason);

bool zOffsetScanRunning();
void tickHeatBedScan();
void tickZOffsetScan();
void discardHeatBedScan();
void discardZOffsetScan();

class ScanPressure {
public:
    PressureResult average(short& digits, uint16_t settleMs = 0, bool unloadedBaseline = false);

    PressureResult afterStep(short& digits, uint16_t settleMs, bool synchronize = false);

    PressureResult idle(short& digits);

    bool service(millis_t now);
    StrainGauge::TriggerMode conversionMode(millis_t now) const {
        using Mode = StrainGauge::TriggerMode;
        return !synchronize_ ? Mode::Free :
            measurement_.acceptsSample(now) ? Mode::Ready : Mode::Hold;
    }

    void reset();

private:
    PressureResult measure(short& digits, uint16_t settleMs, PressureMeasurement::Settings settings);

    PressureMeasurement measurement_;
    millis_t recoveryStartedAt_ = 0;
    bool recoveringBaseline_ = false;
    bool unloadedBaseline_ = false;
    bool synchronize_ = false;
    uint8_t idleComparisons_ = 0;
    short previousIdle_ = 0;
};

extern ScanPressure scanPressure;

enum class ProbeProgress : uint8_t { Pending, Done, Failed, Deferred };

class ScanProbe {
public:
    // The same measurement is used for a mesh cell, hot-nozzle calibration and Z-offset correction.
    ProbeProgress measurePoint();
    ProbeProgress retreat();
    long measuredZ() const { return measuredZ_; }

    // Call at a mechanically unloaded point, after XY positioning.
    // Retry an unstable baseline in place, before admitting any approach.
    ProbeProgress preparePoint(uint16_t contactDelta, uint16_t retryDelta, uint16_t settleMs = 0, bool deferUnstable = false);

    void forgetPreviousPoint() { lastProbeZ_ = 0; }

    void reset() {
        scanPressure.reset();
        releaseStarted_ = false;
        pointPhase_ = PointPhase::Baseline;
        retreatPhase_ = RetreatPhase::Idle;
    }

private:
    enum class PointPhase : uint8_t { Baseline, FirstApproach, ApproachCoarse, ReleaseCoarse, ApproachFine, ReleaseFine };
    enum class RetreatPhase : uint8_t { Idle, BeforeMove, AfterMove };

    void setPressureLimits(short baseline, uint16_t contactDelta, uint16_t retryDelta);
    ProbeProgress approach(bool fine, short digits);
    ProbeProgress release(uint8_t divisor, short digits);
    ProbeProgress approachLimit(long currentZ) const;
    ProbeProgress travelLimit(ScanAbort reason) const {
        scanSession.requestRetryOrAbort(reason);
        return ProbeProgress::Failed;
    }

    long lastProbeZ_ = 0;
    long releaseStartZ_ = 0;
    long measuredZ_ = 0;
    int16_t idleDigits_ = 0;
    short contactMin_ = 0;
    short contactMax_ = 0;
    short releaseMin_ = 0;
    short releaseMax_ = 0;
    PointPhase pointPhase_ = PointPhase::Baseline;
    // Point probing and inter-point retreat are mutually exclusive.
    millis_t phaseStartedAt_ = 0;
    bool releaseStarted_ = false;
    RetreatPhase retreatPhase_ = RetreatPhase::Idle;
};

extern ScanProbe scanProbe;

} // namespace Calibration

#endif
