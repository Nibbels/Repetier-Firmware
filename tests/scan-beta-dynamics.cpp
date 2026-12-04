// Active beta diagnostic: actual unmodified ScanProbe and StrainGauge.
// Independent unchanged timed Plant and exact conversion Aperture.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
using millis_t = uint32_t;
#include "ScanProbe.h"
#include "scan-dynamic-plant.h"

#define PSTR(x) x
#define I2C_ADDRESS_STRAIN_GAUGE 0x49
#define constrain(x,a,b) std::max(int(a),std::min(int(b),int(x)))
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
namespace Com {
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
}
namespace RMath { using std::max; using std::min; }
namespace HAL {
uint32_t now = UINT32_MAX - 200;
uint32_t timeInMilliseconds() { return now; }
}
constexpr int Z_AXIS = 2;
static float calibration = 1280;
namespace Printer {
StrainGauge strainGauge;
struct {
    long position = 0;
    long scanSteps() const { return position; }
} zMotion;
float stepsPerMm(int) { return calibration; }
}

#include "settings.inc"
ScanSettings settings(1.0f);
static ScanDynamic::Config config;
static ScanDynamic::Plant plant(config, 0, 0);
static ScanDynamic::Aperture adc;
static std::string scenario;
static bool disconnected = false, stuckBusy = false;
static bool checkedReady = false, moved = false, timedOut = false;
static uint32_t clockBase = UINT32_MAX - 200;
static uint64_t elapsedUs = 0, motionUs = 0;
static uint32_t acceptedAt = 0, lastMoveAt = 0;
static unsigned conversions = 0, moves = 0, negativeMoves = 0;
static unsigned saturations = 0;
static int maxAdcMagnitude = 0;
static double conversionMs = 125;
static unsigned stepUs = 200;
static double pointPeak = 0;

static double toUm(long steps) { return double(steps) * 1000 / calibration; }
static void advanceUs(uint64_t us) {
    adc.advance(plant, double(us) / 1000);
    pointPeak = std::max(pointPeak, plant.force());
    elapsedUs += us;
    HAL::now = clockBase + uint32_t(elapsedUs / 1000);
}

TwiTransfer* TwiTransfer::active_ = nullptr;
bool TwiTransfer::write(uint8_t addr, const uint8_t* b, uint8_t len, uint32_t) {
    assert(addr == I2C_ADDRESS_STRAIN_GAUGE && len == 1 && !active_);
    active_ = this;
    state_ = disconnected ? State::Error : State::Done;
    if (disconnected) return true;
    if (b[0] == 0x9c) {
        assert(!adc.active());
        adc.start(plant, conversionMs);
        checkedReady = false;
        ++conversions;
    } else {
        assert(b[0] == 0x1c);
    }
    return true;
}
bool TwiTransfer::read(uint8_t addr, uint8_t len, uint32_t) {
    assert(addr == I2C_ADDRESS_STRAIN_GAUGE && len == 3 && !active_);
    active_ = this;
    state_ = disconnected ? State::Error : State::Done;
    if (disconnected) return true;
    // At configuration there is no conversion in flight. Preserve the old
    // data/status race: the first idle status frame carries stale data.
    const bool ready = !stuckBusy && !adc.active();
    const int16_t value = ready && checkedReady && adc.ready() ? adc.result() : int16_t(0x8000);
    const uint16_t bits = uint16_t(value);
    bytes_[0] = bits >> 8;
    bytes_[1] = bits & 255;
    bytes_[2] = ready ? 0x1c : 0x9c;
    if (ready && !checkedReady && adc.ready()) {
        maxAdcMagnitude = std::max(maxAdcMagnitude, std::abs(int(adc.result())));
        saturations += adc.saturated();
    }
    checkedReady = ready;
    return true;
}
void TwiTransfer::service(uint32_t) { if (busy()) active_ = nullptr; }
#include "gauge.inc"

void updateDigitCompensation(int16_t) {
    StrainGauge::Sample sample;
    assert(Printer::strainGauge.latest(HAL::now, sample) == StrainGauge::Availability::Ready);
    acceptedAt = sample.startedAtMs;
}

static bool serviceAcquisition(bool consumePressure = true) {
    if (scenario == "lost-contact" && plant.force() > 0) disconnected = true;
    Printer::strainGauge.service(HAL::now, Calibration::scanPressure.conversionMode(HAL::now));
    // The real scan dispatcher excludes nested scan-pressure consumption
    // while a guarded move runs inside an active scan dispatch. The ADC can
    // still progress through ordinary periodic work.
    return consumePressure && Calibration::scanPressure.service(HAL::now);
}

namespace Calibration {
const ScanSettings& probeSettings() { return settings; }
bool moveZ(int32_t n, bool) {
    assert(n != 0 && !scanSession.aborting());
    assert(!moved || int32_t(acceptedAt - lastMoveAt) > 0);
    if (n < 0) {
        ++negativeMoves;
    }
    ++moves;
    const int sign = n > 0 ? 1 : -1;
    const uint32_t count = uint32_t(n > 0 ? n : -int64_t(n));
    // Same constant step rate as the source scan profile at the configured
    // 100-us high + 100-us low defaults. No ISR/jitter/inertial proof here.
    for (uint32_t i = 0; i < count; ++i) {
        const uint32_t beforeMs = HAL::now;
        advanceUs(stepUs);
        motionUs += stepUs;
        Printer::zMotion.position += sign;
        plant.moveTo(toUm(Printer::zMotion.position));
        pointPeak = std::max(pointPeak, plant.force());
        if (HAL::now != beforeMs) {
            serviceAcquisition(false);
            if (scanSession.aborting()) return false;
        }
    }
    moved = true;
    lastMoveAt = HAL::now;
    return true;
}
}

#include "probe.inc"
using P = Calibration::ProbeProgress;
template<class F> static P run(F operation, uint32_t limitMs = 180000) {
    const uint64_t start = elapsedUs;
    uint32_t dispatchAt = HAL::now;
    while (elapsedUs - start < uint64_t(limitMs) * 1000) {
        const bool ready = serviceAcquisition();
        if (Calibration::scanSession.aborting()) return P::Failed;
        if (ready || int32_t(HAL::now - dispatchAt) >= 0) {
            dispatchAt = HAL::now + 10;
            const P status = operation();
            if (status != P::Pending) return status;
        }
        advanceUs(1000);
    }
    timedOut = true;
    return P::Failed;
}

struct Observation {
    unsigned index;
    long steps, executedSteps;
    double truth, actual, freeSurface, force, pointPeak, time, error;
    double fitSteps, fitSlope, fitBaseline, fitSse;
    unsigned loaded, free;
};

int main(int argc, char** argv) {
    // Scenario, stiffness, point count, preflight, physical prelude ms,
    // signal baseline, noise seed, aperture duration ms, uint32 clock base.
    assert(argc == 10);
    scenario = argv[1];
    config.stiffnessDigitsPerUm = std::atof(argv[2]);
    const unsigned pointCount = std::strtoul(argv[3], nullptr, 10);
    const bool preflight = std::atoi(argv[4]) != 0;
    const double preludeMs = std::atof(argv[5]);
    config.baselineDigits = std::atof(argv[6]);
    config.seed = std::strtoul(argv[7], nullptr, 10);
    conversionMs = std::atof(argv[8]);
    clockBase = uint32_t(std::strtoull(argv[9], nullptr, 10));
    HAL::now = clockBase;
    assert(pointCount > 0 && pointCount <= 100);
    if (scenario == "relax73" || scenario == "relax211") {
        config.relaxedFraction = .5;
        config.tauMs = std::atof(scenario.c_str() + 5);
    } else if (scenario == "play") config.backlashUm = 1.5;
    else if (scenario == "drift+") config.driftDigitsPerSecond = 4;
    else if (scenario == "drift-") config.driftDigitsPerSecond = -4;
    else if (scenario == "wave" || scenario == "no-contact-wave") {
        config.waveAmplitude = 12;
        config.wavePeriodMs = 1700;
        config.noContact = scenario == "no-contact-wave";
    } else if (scenario == "noise" || scenario == "quiet-noise") {
        // The extra quiet case uses the owner's observed approximate range,
        // but the same synthetic law; it is not a recorded hardware stream.
        config.noiseAmplitude = scenario == "noise" ? 8 : 1;
        config.noiseBinMs = 73;
    } else if (scenario == "combined") {
        config.relaxedFraction = .65; config.tauMs = 137;
        config.backlashUm = 1.5; config.driftDigitsPerSecond = 1;
        config.noiseAmplitude = 4; config.noiseBinMs = 37;
    } else if (scenario == "late-release") {
        // Original fixed challenge: +8 before 11200 ms, -8 until 20000 ms,
        // then +8 again. Timing is not retuned to this beta implementation.
        // The existing Plant pulse integrates the identical absolute-time law.
        config.baselineDigits += 8;
        config.pulseAmplitude = -16;
        config.pulseStartMs = 11200;
        config.pulseDurationMs = 8800;
    } else if (scenario == "free-pulse") {
        config.noContact = true;
        config.pulseAmplitude = -80; config.pulseStartMs = 2000; config.pulseDurationMs = 500;
    } else if (scenario == "rail") {
        config.pulseAmplitude = 40000; config.pulseStartMs = 0; config.pulseDurationMs = 60000;
    } else if (scenario == "relative-overload") {
        config.noContact = true; config.baselineDigits = 4500;
        config.pulseAmplitude = -9000; config.pulseStartMs = 1500; config.pulseDurationMs = 60000;
    } else if (scenario == "lost-contact") {
        // Fault event depends on physical force, not an algorithm label.
    } else if (scenario == "busy") stuckBusy = true;
    else assert(scenario == "elastic");

    settings.fastApproachSteps = short(calibration * heatBedScanUpFastMm);
    settings.slowRetreatSteps = short(calibration * heatBedScanDownSlowMm);
    settings.fastRetreatSteps = short(calibration * .2f);
    settings.maxTravelSteps = short(calibration * .8f);
    settings.fastStepDelayMs = heatBedScanFastStepDelayMs;
    settings.slowStepDelayMs = heatBedScanSlowStepDelayMs;
    settings.idleDelayMs = heatBedScanIdleDelayMs;
    settings.pressureReadCount = heatBedScanPressureReads;
    settings.pressureReadDelayMs = heatBedScanPressureReadDelayMs;
    settings.pressureTolerance = heatBedScanPressureTolerance;
    settings.idlePressureMin = heatBedScanIdlePressureMin;
    settings.idlePressureMax = heatBedScanIdlePressureMax;
    Printer::zMotion.position = std::lround(calibration);
    plant = ScanDynamic::Plant(config, toUm(Printer::zMotion.position), -499.609375);
    advanceUs(uint64_t(std::llround(preludeMs * 1000)));
    const uint64_t scanStarted = elapsedUs;
    Printer::strainGauge.begin(HAL::now);
    Calibration::scanSession.reset();
    Calibration::scanProbe.reset();
    assert(Calibration::scanProbe.measurePoint() == P::Failed && moves == 0);
    assert(Calibration::scanSession.takeAbort() == ScanAbort::IdlePressure);

    std::vector<Observation> points;
    unsigned falseAccepts = 0;
    double minClearance = 1e30;
    const char* status = "done";
    uint64_t preflightUs = 0;
    if (preflight) {
        Calibration::scanPressure.resetStability();
        short digits;
        const auto gate = run([&] {
            const auto r = Calibration::scanPressure.waitForStability(digits);
            return r == Calibration::PressureResult::Pending ? P::Pending
                : r == Calibration::PressureResult::Stable ? P::Done : P::Failed;
        }, 610000);
        preflightUs = elapsedUs - scanStarted;
        assert(moves == 0);
        if (gate != P::Done) status = "preflight-failed";
    }
    const uint64_t kernelStarted = elapsedUs;
    if (std::string(status) == "done") for (unsigned i = 0; i < pointCount; ++i) {
        // Repeat one fixed physical surface. No XY or new geometric oracle is
        // supplied to firmware. Preserve compliance memory between points.
        pointPeak = plant.force();
        Calibration::scanSession.armRetries(5);
        if (run([] { return Calibration::scanProbe.preparePoint(
                heatBedScanContactPressureDelta, heatBedScanRetryPressureDelta, settings.idleDelayMs); }) != P::Done) {
            status = "prepare-failed"; break;
        }
        if (run([] { return Calibration::scanProbe.measurePoint(); }) != P::Done) {
            status = "measure-failed"; break;
        }
        const long mark = Calibration::scanProbe.measuredZ();
        const double truth = plant.surface();
        const double error = toUm(mark) - truth;
        const double clearance = plant.actualZ() - plant.freeSurface();
        PressureMeasurement::ProbeTrace::Fit fit;
        assert(Calibration::scanPressure.fitTrace(fit) == PressureMeasurement::ProbeTrace::FitStatus::Ready);
        assert(fit.zSteps == mark);
        minClearance = std::min(minClearance, clearance);
        falseAccepts += pointPeak == 0;
        points.push_back({i, mark, Printer::zMotion.scanSteps(), truth, plant.actualZ(),
                          plant.freeSurface(), plant.force(), pointPeak, plant.timeMs(), error,
                          fit.zUnroundedSteps, fit.slopeDigitsPerStep, fit.baselineDigits,
                          fit.residualSse, fit.loadedCount, fit.freeCount});
        assert(Printer::zMotion.scanSteps() > mark);
        const unsigned beforeMoves = moves;
        const long beforeZ = Printer::zMotion.scanSteps();
        assert(run([] { return Calibration::scanProbe.retreat(); }) == P::Done);
        assert(beforeMoves == moves && beforeZ == Printer::zMotion.scanSteps());
    }
    if (timedOut) status = "harness-timeout";
    StrainGauge::Sample stoppedSample{};
    const auto stoppedAvailability = Printer::strainGauge.latest(HAL::now, stoppedSample);
    const bool stoppedReady = stoppedAvailability == StrainGauge::Availability::Ready;
    PressureMeasurement::ProbeTrace::Fit stoppedFit{};
    // Diagnostic recomputation only; this does not assert that the failed
    // production phase reached its fit or that this status caused a retry.
    auto stoppedFitStatus = Calibration::scanPressure.beginTraceFit();
    for (unsigned slice = 0;
         stoppedFitStatus == PressureMeasurement::ProbeTrace::FitStatus::Pending && slice < 43;
         ++slice)
        stoppedFitStatus = Calibration::scanPressure.fitTrace(stoppedFit);
    if (stoppedFitStatus == PressureMeasurement::ProbeTrace::FitStatus::Ready)
        stoppedFitStatus = Calibration::scanPressure.fitTrace(stoppedFit);
    assert(stoppedFitStatus != PressureMeasurement::ProbeTrace::FitStatus::Pending);
    const auto reason = Calibration::scanSession.takeAbort();
    const bool retry = Calibration::scanSession.takeRetryRequest();
    if (reason != ScanAbort::None) {
        const unsigned before = negativeMoves;
        Calibration::scanSession.requestAbort(reason);
        assert(Calibration::scanProbe.measurePoint() == P::Failed);
        assert(negativeMoves == before);
    }
    std::printf("{\"status\":\"%s\",\"completed\":%zu,\"requested\":%u,\"false_accepts\":%u,"
                "\"elapsed_ms\":%.3f,\"preflight_ms\":%.3f,\"kernel_ms\":%.3f,\"motion_ms\":%.3f,"
                "\"moves\":%u,\"conversions\":%u,\"peak_force_digits\":%.9f,\"peak_adc_abs\":%d,"
                "\"saturations\":%u,\"min_endpoint_clearance_um\":%.9f,\"abort\":%d,\"retry\":%s,"
                "\"stop\":{\"motor_steps\":%ld,\"actual_um\":%.9f,\"free_surface_um\":%.9f,"
                "\"force_digits\":%.9f,\"sample_ready\":%s,\"sample_digits\":%d,\"sample_age_ms\":%u,"
                "\"last_cached_min\":%d,\"last_cached_max\":%d,\"recomputed_fit_status\":%u,"
                "\"recomputed_fit_steps\":%.9f,\"recomputed_fit_sse\":%.9f},\"points\":[",
                status, points.size(), pointCount, falseAccepts, (elapsedUs-scanStarted)/1000., preflightUs/1000.,
                (elapsedUs-kernelStarted)/1000., motionUs/1000., moves, conversions, plant.peakForce(), maxAdcMagnitude,
                saturations, points.empty() ? 0 : minClearance, int(reason), retry ? "true" : "false",
                Printer::zMotion.scanSteps(), plant.actualZ(), plant.freeSurface(), plant.force(),
                stoppedReady ? "true" : "false", stoppedReady ? Printer::strainGauge.correctedDigits(stoppedSample) : 0,
                stoppedReady ? unsigned(HAL::now - stoppedSample.readAtMs) : 0,
                int(Calibration::scanPressure.minimum()), int(Calibration::scanPressure.maximum()), unsigned(stoppedFitStatus),
                double(stoppedFit.zUnroundedSteps), double(stoppedFit.residualSse));
    for (size_t i = 0; i < points.size(); ++i) {
        const auto& p = points[i];
        std::printf("%s{\"index\":%u,\"mark_steps\":%ld,\"executed_steps\":%ld,\"truth_um\":%.9f,"
                    "\"actual_um\":%.9f,\"free_surface_um\":%.9f,\"force_digits\":%.9f,\"point_peak_digits\":%.9f,"
                    "\"at_ms\":%.3f,\"error_um\":%.9f,\"fit_steps\":%.9f,\"fit_slope_digits_per_step\":%.9f,"
                    "\"fit_baseline_digits\":%.9f,\"fit_sse\":%.9f,\"loaded\":%u,\"free\":%u}",
                    i ? "," : "", p.index, p.steps, p.executedSteps, p.truth,
                    p.actual, p.freeSurface, p.force, p.pointPeak, p.time, p.error,
                    p.fitSteps, p.fitSlope, p.fitBaseline, p.fitSse, p.loaded, p.free);
    }
    std::puts("]}");
}

