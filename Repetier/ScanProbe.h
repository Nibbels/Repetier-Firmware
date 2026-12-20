#pragma once

#include <stddef.h>
#include "CalibrationScan.h"
#include "PressureMeasurement.h"
#include "ScanSettings.h"
#include "StrainGauge.h"
#include "ScanApproachBudget.h"

namespace Calibration {

using PressureResult = PressureMeasurement::Result;
constexpr int heatBedScanRetries = 5;

const ScanSettings& probeSettings();
void refreshScanGeometry();
short fastApproachStepsAt(float stepsPerMm);
extern ScanSession scanSession;

bool moveZ(int32_t steps, bool emergencyRetreat = false);
bool homeAndLiftForScan(bool homeXY);
bool moveXY(float dx, float dy, float feedrate);
bool moveXYSteps(int32_t dx, int32_t dy, float feedrate);
void printScanUnloadHint();
void showPressureStatus();
// scanName is static near-flash text, as for the panel message API.
void showAbortScanReason(const char* scanName, ScanAbort reason);

bool zOffsetScanRunning();
bool zOffsetHostCommandPending();
void tickHeatBedScan();
void tickZOffsetScan();
void discardHeatBedScan();
void discardZOffsetScan();

class ScanPressure {
public:
    PressureResult average(short& digits, uint16_t settleMs = 0, bool unloadedBaseline = false,
                           bool synchronize = false);

    PressureResult afterStep(short& digits, uint16_t settleMs, bool synchronize = false);

    // Called only at established mechanical clearance. Normal drift waits
    // without spending the point retry budget; sensor/protection faults do not.
    PressureResult waitForStability();
    bool driftWaiting() const { return driftWaiting_; }
    void resetStability();

    void beginPoint(short baseline);
    void beginTrace();
    bool recordTrace(int32_t actualZ);
    PressureMeasurement::ProbeTrace::FitStatus beginTraceFit();
    PressureMeasurement::ProbeTrace::FitStatus fitTrace(PressureMeasurement::ProbeTrace::Fit& fit);
    int16_t minimum() const { return lastMinimum_; }
    int16_t maximum() const { return lastMaximum_; }

    bool service(millis_t now);
    StrainGauge::TriggerMode conversionMode(millis_t now) const {
        using Mode = StrainGauge::TriggerMode;
        return !synchronize_ ? Mode::Free :
            measurement_.acceptsSample(now) ? Mode::Ready : Mode::Hold;
    }

    void reset();

private:
    PressureResult measure(short& digits, uint16_t settleMs, PressureMeasurement::Settings settings);

    // Both algorithms are foreground-only and never need their histories
    // simultaneously. stabilityActive_ identifies the live union member:
    // Drift while checking unloaded stability, ProbeTrace otherwise.
    union AnalysisStorage {
        struct DriftMode {};
        PressureMeasurement::Drift drift;
        PressureMeasurement::ProbeTrace trace;

        explicit constexpr AnalysisStorage(uint16_t epoch = 0) noexcept : trace(epoch) {}
        explicit constexpr AnalysisStorage(DriftMode) noexcept : drift{} {}

        // Reconstruct in the same aligned storage, without the Arduino core,
        // heap allocation, a temporary workspace, or an AVR <new> header.
        // Both members have trivial destructors (required by the union).
        static void* operator new(size_t, void* address) noexcept { return address; }
    };
    static_assert(sizeof(AnalysisStorage) == sizeof(PressureMeasurement::ProbeTrace),
                  "scan analysis workspace must not duplicate history");

    PressureMeasurement measurement_;
    AnalysisStorage analysis_{};
    PressureMeasurement::Window lastWindow_{};
    millis_t recoveryStartedAt_ = 0;
    millis_t stabilityStartedAt_ = 0;
    uint16_t traceEpoch_ = 0;
    int16_t localReference_ = 0;
    int16_t lastMinimum_ = 0;
    int16_t lastMaximum_ = 0;
    bool recoveringBaseline_ = false;
    bool unloadedBaseline_ = false;
    bool synchronize_ = false;
    bool relativeGuard_ = false;
    bool haveWindow_ = false;
    bool stabilityActive_ = false;
    bool driftWaiting_ = false;
    bool fitting_ = false;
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
        clearanceComplete_ = false;
        pointPhase_ = PointPhase::Baseline;
        retreatPhase_ = RetreatPhase::Idle;
    }

private:
    enum class PointPhase : uint8_t { Baseline, FirstApproach, ApproachCoarse, ReleaseCoarse, ClearanceMiddle, ClearanceEnd, Fit };
    enum class RetreatPhase : uint8_t { Idle, BeforeMove, AfterMove };

    void setPressureLimits(short baseline, uint16_t contactDelta, uint16_t retryDelta);
    ProbeProgress approach(short digits, short minimum, short maximum);
    ProbeProgress release(short digits);
    ProbeProgress beginClearance(short digits);
    ProbeProgress finishClearance(short digits);
    ProbeProgress finishFit();
    bool plateauAgrees(short digits);
    bool admitRelease(long step);
    bool moveRelease(long step);
    ProbeProgress approachLimit(long currentZ) const;
    ProbeProgress travelLimit(ScanAbort reason) const {
        scanSession.requestRetryOrAbort(reason);
        return ProbeProgress::Failed;
    }

    long lastProbeZ_ = 0;
    long releaseStartZ_ = 0;
    long measuredZ_ = 0;
    long freeZ_ = 0;
    long releaseRemainder_ = 0;
    long clearanceRemainder_ = 0;
    int16_t idleDigits_ = 0;
    short contactMin_ = 0;
    short contactMax_ = 0;
    short releaseMin_ = 0;
    short releaseMax_ = 0;
    short plateauMin_ = 0;
    short plateauMax_ = 0;
    PointPhase pointPhase_ = PointPhase::Baseline;
    // Point probing and inter-point retreat are mutually exclusive.
    millis_t phaseStartedAt_ = 0;
    bool splitRelease_ = false;
    bool clearanceComplete_ = false;
    RetreatPhase retreatPhase_ = RetreatPhase::Idle;
};

extern ScanProbe scanProbe;

} // namespace Calibration

