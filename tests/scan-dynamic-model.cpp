// Research harness: actual ScanProbe and StrainGauge, independent timed plant.
// No production selector. The generated probe.inc contains only a request cap.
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
static std::string policy, scenario;
static bool snapshot = false, disconnected = false, stuckBusy = false;
static bool checkedReady = false, moved = false, timedOut = false;
static uint32_t clockBase = UINT32_MAX - 200;
static uint64_t elapsedUs = 0, motionUs = 0;
static uint32_t acceptedAt = 0, lastMoveAt = 0;
static unsigned conversions = 0, moves = 0, caps = 0, negativeMoves = 0;
static unsigned saturations = 0;
static int maxAdcMagnitude = 0;
static double conversionMs = 125;
static unsigned stepUs = 200;

static double toUm(long steps) { return double(steps) * 1000 / calibration; }
static void advanceUs(uint64_t us) {
    adc.advance(plant, double(us) / 1000);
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
        adc.start(plant, conversionMs, snapshot);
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
    if (n < 0) {
        assert(!moved || int32_t(acceptedAt - lastMoveAt) > 0);
        ++negativeMoves;
    }
    ++moves;
    const int sign = n > 0 ? 1 : -1;
    const uint32_t count = uint32_t(n > 0 ? n : -int64_t(n));
    // Same constant step rate as the source scan profile at the configured
    // 100-us high + 100-us low defaults. No ISR/jitter/inertial proof here.
    // The zero-duration control isolates effects hidden by earlier fixtures.
    for (uint32_t i = 0; i < count; ++i) {
        const uint32_t beforeMs = HAL::now;
        advanceUs(stepUs);
        motionUs += stepUs;
        Printer::zMotion.position += sign;
        plant.moveTo(toUm(Printer::zMotion.position));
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

// Only this function sees the predicted landing; it never reads plant truth.
static int32_t candidateRequest(bool fine, long anchor, long z, int32_t requested) {
    if (fine || !anchor || policy == "old") return requested;
    int32_t depth = 0;
    if (policy == "um12_5") depth = std::lround(calibration * .0125);
    else if (policy == "um25") depth = std::lround(calibration * .025);
    else if (policy == "fine3") depth = -3L * settings.slowApproachSteps;
    else if (policy == "fine6") depth = -6L * settings.slowApproachSteps;
    else assert(false);
    assert(depth > 0);
    const long aim = anchor - depth;
    const int32_t reduced = z > aim ? std::min<long>(requested, z - aim) : requested;
    assert(reduced > 0 && reduced <= requested);
    caps += reduced < requested;
    return reduced;
}
#include "probe.inc"
using P = Calibration::ProbeProgress;

template<class F> static P run(F operation) {
    const uint64_t start = elapsedUs;
    uint32_t dispatchAt = HAL::now;
    while (elapsedUs - start < 180000000ULL) {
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
    long steps;
    double truth, actual, freeSurface, force, time;
};

int main(int argc, char** argv) {
    // policy, nuisance, steps/mm, K_inst digits/um, conversion ms,
    // fractional truth um, seed, slow settle ms, pulse interval us,
    // ADC model, polarity, retreat um, point count, clock start.
    assert(argc == 15);
    policy = argv[1]; scenario = argv[2]; calibration = std::atof(argv[3]);
    config.stiffnessDigitsPerUm = std::atof(argv[4]);
    conversionMs = std::atof(argv[5]);
    const double phaseUm = std::atof(argv[6]);
    config.seed = std::strtoul(argv[7], nullptr, 10);
    const int settle = std::atoi(argv[8]);
    stepUs = std::strtoul(argv[9], nullptr, 10);
    snapshot = std::string(argv[10]) == "snapshot";
    config.polarity = std::atoi(argv[11]);
    const double retreatUm = std::atof(argv[12]);
    const unsigned pointCount = std::strtoul(argv[13], nullptr, 10);
    clockBase = uint32_t(std::strtoull(argv[14], nullptr, 10));
    HAL::now = clockBase;
    config.baselineDigits = 500;
    assert(calibration > 0 && pointCount > 0 && pointCount <= 10);
    if (scenario == "relax31" || scenario == "relax73" || scenario == "relax211") {
        config.relaxedFraction = .5;
        config.tauMs = std::atof(scenario.c_str() + 5);
    } else if (scenario == "play") config.backlashUm = 1.5;
    else if (scenario == "drift+") config.driftDigitsPerSecond = 4;
    else if (scenario == "drift-") config.driftDigitsPerSecond = -4;
    else if (scenario == "wave") {
        config.waveAmplitude = 12; config.wavePeriodMs = 1700;
    } else if (scenario == "noise") {
        config.noiseAmplitude = 8; config.noiseBinMs = 73;
    } else if (scenario == "combined") {
        config.relaxedFraction = .65; config.tauMs = 137;
        config.backlashUm = 1.5; config.driftDigitsPerSecond = 1;
        config.noiseAmplitude = 4; config.noiseBinMs = 37;
    } else if (scenario == "free-pulse") {
        config.noContact = true;
        config.pulseAmplitude = -80; config.pulseStartMs = 2000; config.pulseDurationMs = 500;
    } else if (scenario == "rail") {
        config.pulseAmplitude = 40000; config.pulseStartMs = 0; config.pulseDurationMs = 60000;
    } else if (scenario == "relative-overload") {
        config.noContact = true; config.baselineDigits = 4500;
        config.pulseAmplitude = -9000; config.pulseStartMs = 1500; config.pulseDurationMs = 60000;
    } else if (scenario == "lost-contact") {
        // Failure event depends on physical contact, never a firmware label.
    } else if (scenario == "busy") stuckBusy = true;
    else assert(scenario == "elastic");

    // Source ScanSettings conversion convention: truncate configured mm to
    // steps, retaining the actual pressure thresholds and settling windows.
    settings.fastApproachSteps = short(calibration * heatBedScanUpFastMm);
    settings.slowApproachSteps = short(calibration * heatBedScanUpSlowMm);
    settings.slowRetreatSteps = short(calibration * heatBedScanDownSlowMm);
    settings.fastRetreatSteps = short(calibration * retreatUm / 1000);
    settings.maxTravelSteps = short(calibration * 1.3f);
    settings.fastStepDelayMs = heatBedScanFastStepDelayMs;
    settings.slowStepDelayMs = settle;
    settings.idleDelayMs = heatBedScanIdleDelayMs;
    settings.pressureReadCount = heatBedScanPressureReads;
    settings.pressureReadDelayMs = heatBedScanPressureReadDelayMs;
    settings.pressureTolerance = heatBedScanPressureTolerance;
    settings.idlePressureMin = heatBedScanIdlePressureMin;
    settings.idlePressureMax = heatBedScanIdlePressureMax;
    assert(settings.slowApproachSteps < 0 && settings.fastRetreatSteps > 0);
    Printer::zMotion.position = std::lround(calibration);
    plant = ScanDynamic::Plant(config, toUm(Printer::zMotion.position), -500 + phaseUm);
    Printer::strainGauge.begin(HAL::now);
    Calibration::scanProbe.reset();
    assert(Calibration::scanProbe.measurePoint() == P::Failed && moves == 0);
    assert(Calibration::scanSession.takeAbort() == ScanAbort::IdlePressure);

    std::vector<Observation> points;
    unsigned completed = 0, falseAccepts = 0;
    double minClearance = 1e30, maxError = 0, maxPhysicalGap = 0, bias = 0;
    const char* status = "done";
    for (unsigned i = 0; i < pointCount; ++i) {
        const double truth = -500 + phaseUm + (i % 3 == 1 ? 20 : i % 3 == 2 ? -20 : 0);
        // No real XY path is simulated. This only records the minimum gap
        // at the two endpoint heights, never a no-scrape guarantee.
        minClearance = std::min(minClearance, plant.actualZ() - std::max(plant.surface(), truth));
        plant.setSurface(truth);
        Calibration::scanSession.armRetries(5);
        if (run([]{ return Calibration::scanProbe.preparePoint(
                heatBedScanContactPressureDelta, heatBedScanRetryPressureDelta, settings.idleDelayMs); }) != P::Done) {
            status = "prepare-failed"; break;
        }
        if (run([]{ return Calibration::scanProbe.measurePoint(); }) != P::Done) {
            status = "measure-failed"; break;
        }
        const long measured = Calibration::scanProbe.measuredZ();
        const double error = toUm(measured) - truth;
        const double gap = plant.actualZ() - plant.freeSurface();
        points.push_back({measured, truth, plant.actualZ(), plant.freeSurface(), plant.force(), plant.timeMs()});
        maxError = std::max(maxError, std::abs(error));
        maxPhysicalGap = std::max(maxPhysicalGap, gap);
        bias += error;
        // A broad diagnostic 20-um free-space error, not a new firmware
        // acceptance threshold. Every signed error remains in the raw rows.
        falseAccepts += config.noContact || gap > 20;
        if (run([]{ return Calibration::scanProbe.retreat(); }) != P::Done) {
            status = "retreat-failed"; break;
        }
        ++completed;
    }
    if (timedOut) status = "harness-timeout";
    const auto reason = Calibration::scanSession.takeAbort();
    const bool retry = Calibration::scanSession.takeRetryRequest();
    // A real fault must not allow subsequent approach while it is latched.
    if (reason != ScanAbort::None) {
        const unsigned before = negativeMoves;
        Calibration::scanSession.requestAbort(reason);
        assert(Calibration::scanProbe.measurePoint() == P::Failed);
        assert(negativeMoves == before);
    }
    std::printf("{\"status\":\"%s\",\"completed\":%u,\"measured\":%zu,\"false_accepts\":%u,"
                "\"elapsed_ms\":%.3f,\"motion_ms\":%.3f,\"moves\":%u,\"conversions\":%u,\"caps\":%u,"
                "\"peak_force_digits\":%.6f,\"peak_adc_abs\":%d,\"saturations\":%u,"
                "\"max_error_um\":%.9f,\"mean_error_um\":%.9f,\"max_gap_um\":%.9f,"
                "\"min_endpoint_clearance_um\":%.9f,\"abort\":%d,\"retry\":%s,\"points\":[",
                status, completed, points.size(), falseAccepts, elapsedUs / 1000., motionUs / 1000.,
                moves, conversions, caps, plant.peakForce(), maxAdcMagnitude, saturations,
                maxError, points.empty() ? 0 : bias / points.size(), maxPhysicalGap, minClearance,
                int(reason), retry ? "true" : "false");
    for (size_t i = 0; i < points.size(); ++i) {
        const auto& p = points[i];
        std::printf("%s{\"steps\":%ld,\"truth_um\":%.9f,\"actual_um\":%.9f,\"free_surface_um\":%.9f,"
                    "\"force_digits\":%.9f,\"at_ms\":%.3f}", i ? "," : "", p.steps, p.truth,
                    p.actual, p.freeSurface, p.force, p.time);
    }
    std::puts("]}");
}
