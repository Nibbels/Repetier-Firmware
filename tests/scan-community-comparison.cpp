// Research-only comparison of extracted Community and current point kernels.
// Both arms use the independent timed plant; this is not a full HBS caller.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
using millis_t = uint32_t;
#include "ScanProbe.h"
#include "scan-dynamic-plant.h"

#define PSTR(x) x
#define I2C_ADDRESS_STRAIN_GAUGE 0x49
#define ACTIVE_STRAIN_GAUGE 0x49
#define FEATURE_ZERO_DIGITS 0
#define FEATURE_DIGIT_Z_COMPENSATION 0
#define FEATURE_DIGIT_FLOW_COMPENSATION 0
#define DEBUG_HEAT_BED_SCAN 0
#define DEBUG_WORK_PART_SCAN 0
#define constrain(x,a,b) std::max(int(a),std::min(int(b),int(x)))
#include "legacy-settings.inc"
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
namespace Com {
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
}
namespace RMath { using std::min; using std::max; }
constexpr int Z_AXIS = 2;
constexpr unsigned stepUs = 200;
constexpr double calibration = 1280;
constexpr double truthUm = -499.609375;
static ScanDynamic::Config config;
static ScanDynamic::Plant plant(config, 1000, truthUm);
static uint64_t elapsedUs = 0, motionUs = 0;
static unsigned moves = 0, stepsMoved = 0, negativeMoves = 0;
static double pointPeakForce = 0;
static bool legacyMode = false, timedOut = false;
static double toUm(long steps) { return double(steps) * 1000 / calibration; }

// Reads see a held, already-quantized result. Apertures restart at their
// physical completion boundaries, including inside long blocking delays.
class ContinuousAdc {
public:
    void begin(ScanDynamic::Plant& p) {
        assert(!started_);
        assert(p.timeMs() == 0);
        started_ = true;
        nextUs_ = 125000;
        ++starts;
    }
    void advance(ScanDynamic::Plant& p, uint64_t deltaUs) {
        assert(started_);
        while (deltaUs) {
            const uint64_t part = std::min(deltaUs, nextUs_ - nowUs_);
            // Integer-microsecond deadlines avoid accumulating a fractional
            // double remainder across the hundreds of 0.2-ms step intervals.
            // The same Plant::elapse integral and Aperture quantizer are used.
            area_ += p.elapse(double(part) / 1000);
            nowUs_ += part;
            deltaUs -= part;
            if (nowUs_ == nextUs_) {
                const double unquantized = area_ / 125;
                assert(std::isfinite(unquantized));
                const double rounded = std::round(unquantized);
                saturated += rounded < -32768.0 || rounded > 32767.0;
                held = rounded < -32768.0 ? int16_t(-32768)
                    : rounded > 32767.0 ? int16_t(32767)
                    : static_cast<int16_t>(std::lround(unquantized));
                ++completed;
                maxMagnitude = std::max(maxMagnitude, std::abs(int(held)));
                area_ = 0;
                ++starts;
                nextUs_ += 125000;
            }
        }
    }
    int16_t held = 0; // No valid result until the first full aperture completes.
    unsigned starts = 0, completed = 0, saturated = 0;
    int maxMagnitude = 0;
private:
    double area_ = 0;
    uint64_t nowUs_ = 0, nextUs_ = 0;
    bool started_ = false;
};
static ContinuousAdc continuous;
static ScanDynamic::Aperture single;
static unsigned singleStarts = 0, singleCompletions = 0;
static unsigned singleSaturations = 0, singleReads = 0;
static int singleMaxMagnitude = 0;
static bool checkedReady = false;
namespace HAL {
uint32_t now = 0;
uint32_t timeInMilliseconds() { return now; }
void delayMilliseconds(uint32_t ms);
}
static void advanceUs(uint64_t us) {
    if (elapsedUs + us > 3600000000ULL)
        throw std::runtime_error("model time limit");
    if (legacyMode) continuous.advance(plant, us);
    else {
        const bool active = single.active();
        single.advance(plant, double(us) / 1000);
        if (active && !single.active()) {
            ++singleCompletions;
            singleSaturations += single.saturated();
            singleMaxMagnitude = std::max(singleMaxMagnitude, std::abs(int(single.result())));
        }
    }
    elapsedUs += us;
    HAL::now = uint32_t(elapsedUs / 1000);
    pointPeakForce = std::max(pointPeakForce, plant.force());
}
void HAL::delayMilliseconds(uint32_t ms) { advanceUs(uint64_t(ms) * 1000); }

namespace Printer {
StrainGauge strainGauge;
struct {
    long position = 1280;
    long scanSteps() const { return position; }
} zMotion;
float stepsPerMm(int) { return calibration; }
}
#include "settings.inc"
ScanSettings settings(1.0f);
TwiTransfer* TwiTransfer::active_ = nullptr;
bool TwiTransfer::write(uint8_t addr, const uint8_t* b, uint8_t len, uint32_t) {
    assert(addr == I2C_ADDRESS_STRAIN_GAUGE && len == 1 && !active_);
    active_ = this;
    state_ = State::Done;
    if (b[0] == 0x9c) {
        assert(!single.active());
        single.start(plant, 125);
        checkedReady = false;
        ++singleStarts;
    } else assert(b[0] == 0x1c);
    return true;
}
bool TwiTransfer::read(uint8_t addr, uint8_t len, uint32_t) {
    assert(addr == I2C_ADDRESS_STRAIN_GAUGE && len == 3 && !active_);
    active_ = this;
    state_ = State::Done;
    ++singleReads;
    // Same conservative data/status race as the existing dynamic fixture.
    const bool ready = !single.active();
    const int16_t value = ready && checkedReady && single.ready() ? single.result() : int16_t(0x8000);
    const uint16_t bits = uint16_t(value);
    bytes_[0] = bits >> 8;
    bytes_[1] = bits & 255;
    bytes_[2] = ready ? 0x1c : 0x9c;
    checkedReady = ready;
    return true;
}
void TwiTransfer::service(uint32_t) { if (busy()) active_ = nullptr; }
#include "gauge.inc"
static uint32_t acceptedAt = 0, lastMoveAt = 0;
static bool moved = false;
static unsigned acceptedSamples = 0;
void updateDigitCompensation(int16_t) {
    StrainGauge::Sample sample;
    assert(Printer::strainGauge.latest(HAL::now, sample) == StrainGauge::Availability::Ready);
    acceptedAt = sample.startedAtMs;
    ++acceptedSamples;
}
static bool serviceAcquisition(bool consumePressure = true) {
    Printer::strainGauge.service(HAL::now, Calibration::scanPressure.conversionMode(HAL::now));
    return consumePressure && Calibration::scanPressure.service(HAL::now);
}
static void moveCommon(long& position, int32_t n, bool service) {
    assert(n);
    ++moves;
    if (n < 0) ++negativeMoves;
    const int sign = n > 0 ? 1 : -1;
    const uint32_t count = uint32_t(n > 0 ? n : -int64_t(n));
    for (uint32_t i = 0; i < count; ++i) {
        const uint32_t beforeMs = HAL::now;
        advanceUs(stepUs);
        motionUs += stepUs;
        ++stepsMoved;
        position += sign;
        plant.moveTo(toUm(position));
        pointPeakForce = std::max(pointPeakForce, plant.force());
        if (service && HAL::now != beforeMs) serviceAcquisition(false);
    }
}
namespace Calibration {
const ScanSettings& probeSettings() { return settings; }
bool moveZ(int32_t n, bool) {
    assert(n && !scanSession.aborting());
    if (n < 0) assert(!moved || int32_t(acceptedAt - lastMoveAt) > 0);
    moveCommon(Printer::zMotion.position, n, true);
    moved = true;
    lastMoveAt = HAL::now;
    return !scanSession.aborting();
}
}
#include "probe.inc"
using Progress = Calibration::ProbeProgress;
template<class F> static Progress runCurrent(F operation) {
    const uint64_t start = elapsedUs;
    uint32_t dispatchAt = HAL::now;
    while (elapsedUs - start < 180000000ULL) {
        const bool ready = serviceAcquisition();
        if (Calibration::scanSession.aborting()) return Progress::Failed;
        if (ready || int32_t(HAL::now - dispatchAt) >= 0) {
            dispatchAt = HAL::now + 10;
            const auto result = operation();
            if (result != Progress::Pending) return result;
        }
        advanceUs(1000);
    }
    timedOut = true;
    return Progress::Failed;
}

struct RegisterRead { uint64_t atUs; unsigned resultId; int value; };
static std::vector<RegisterRead> firstReads;
static std::set<unsigned> readResultIds;
static unsigned registerReads = 0, noResultReads = 0;
struct LegacyWire {
    void beginTransmission(uint8_t address) { assert(address == I2C_ADDRESS_STRAIN_GAUGE); }
    void write(uint8_t value) {
        assert(value == 0x8c && elapsedUs == 0);
        continuous.begin(plant);
    }
    void endTransmission() {}
    void requestFrom(uint8_t address, uint8_t size) {
        assert(address == I2C_ADDRESS_STRAIN_GAUGE && size == 3);
        const uint16_t bits = uint16_t(continuous.held);
        bytes[0] = bits >> 8; bytes[1] = bits & 255; bytes[2] = 0x8c;
        index = 0;
        ++registerReads;
        if (continuous.completed) readResultIds.insert(continuous.completed);
        else ++noResultReads;
        if (firstReads.size() < 64)
            firstReads.push_back({elapsedUs, continuous.completed, continuous.held});
    }
    int read() { assert(index < 3); return bytes[index++]; }
    uint8_t bytes[3] = {0, 0, 0};
    unsigned index = 0;
} Wire;
namespace Legacy {
namespace Printer {
float axisStepsPerMM[3] = {0, 0, calibration};
float axisMMPerSteps[3] = {0, 0, 1.0 / calibration};
}
enum { Processing };
namespace Commands { void checkForPeriodicalActions(int) {} }
float g_scanStartZLiftMM = HEAT_BED_SCAN_Z_START_MM;
char g_scanRetries = HEAT_BED_SCAN_RETRIES, g_retryZScan = 0, g_abortZScan = 0;
long g_nZScanZPosition = 1280, g_nLastZScanZPosition = 0;
short g_nMaxPressureContact, g_nMaxPressureRetry, g_nMaxPressureIdle;
short g_nMinPressureContact, g_nMinPressureRetry, g_nMinPressureIdle;
short g_nCurrentIdlePressure = 0, g_nLastDigits = 0;
short g_nScanHeatBedUpFastSteps = short(calibration * HEAT_BED_SCAN_UP_FAST_MM);
short g_nScanHeatBedUpSlowSteps = short(calibration * HEAT_BED_SCAN_UP_SLOW_MM);
short g_nScanHeatBedDownFastSteps = short(calibration * HEAT_BED_SCAN_DOWN_FAST_MM);
short g_nScanHeatBedDownSlowSteps = short(calibration * HEAT_BED_SCAN_DOWN_SLOW_MM);
short g_nScanZMaxCompensationSteps = short(calibration * Z_ENDSTOP_DRIVE_OVER);
unsigned short g_nScanFastStepDelay = HEAT_BED_SCAN_FAST_STEP_DELAY_MS;
unsigned short g_nScanSlowStepDelay = HEAT_BED_SCAN_SLOW_STEP_DELAY_MS;
unsigned short g_nScanContactPressureDelta = HEAT_BED_SCAN_CONTACT_PRESSURE_DELTA;
unsigned short g_nScanRetryPressureDelta = HEAT_BED_SCAN_RETRY_PRESSURE_DELTA;
unsigned short g_nScanIdlePressureDelta = HEAT_BED_SCAN_IDLE_PRESSURE_DELTA;
char g_nScanPressureReads = HEAT_BED_SCAN_PRESSURE_READS;
unsigned short g_nScanPressureReadDelay = HEAT_BED_SCAN_PRESSURE_READ_DELAY_MS;
short g_nScanPressureTolerance = HEAT_BED_SCAN_PRESSURE_TOLERANCE;
void moveZ(int n) { moveCommon(g_nZScanZPosition, n, false); }
short readAveragePressure(short*);
void moveZPlusDownSlow(uint8_t acuteness = 1);
void moveZMinusUpSlow(short*, uint8_t acuteness = 1);
#include "legacy.inc"
bool failed() { return g_abortZScan || g_retryZScan; }
}

static void adcSanity() {
    ScanDynamic::Config ramp;
    ramp.baselineDigits = 0; ramp.driftDigitsPerSecond = 1000;
    ScanDynamic::Plant p(ramp, 1000, 0);
    ContinuousAdc a; a.begin(p);
    a.advance(p, 124000); assert(a.completed == 0 && a.held == 0);
    a.advance(p, 1000); assert(a.completed == 1 && a.held == 63);
    a.advance(p, 15000); assert(a.completed == 1 && a.held == 63);
    a.advance(p, 110000); assert(a.completed == 2 && a.held == 188);
    a.advance(p, 125000); assert(a.completed == 3 && a.held == 313);
    ScanDynamic::Plant q(ramp, 1000, 0);
    ContinuousAdc b; b.begin(q); b.advance(q, 500000);
    assert(b.completed == 4 && b.starts == 5 && b.held == 438);
    assert(std::abs(q.timeMs() - 500) < 1e-10);
    // Keep the many-piece deadline control away from a half-LSB tie: tiny
    // double summation differences must not become a quantizer expectation.
    ramp.baselineDigits = .125;
    ScanDynamic::Plant r(ramp, 1000, 0);
    ContinuousAdc c; c.begin(r);
    for (unsigned i = 0; i < 100; ++i) c.advance(r, 200);
    c.advance(r, 105000);
    assert(c.completed == 1 && c.held == 63);
}

struct Point {
    unsigned index;
    uint64_t startUs, prepareUs = 0, measureUs = 0, retreatUs = 0;
    long startSteps, measuredSteps = 0;
    double freeGap = 0, force = 0, peakForce = 0;
    bool measured = false, completed = false;
    unsigned startConversions, endConversions = 0;
};
static unsigned conversions() { return legacyMode ? continuous.completed : singleCompletions; }
static long position() { return legacyMode ? Legacy::g_nZScanZPosition : Printer::zMotion.position; }
static void configureCurrent() {
    settings.fastApproachSteps = short(calibration * heatBedScanUpFastMm);
    settings.slowApproachSteps = short(calibration * heatBedScanUpSlowMm);
    settings.slowRetreatSteps = short(calibration * heatBedScanDownSlowMm);
    settings.fastRetreatSteps = short(calibration * HEAT_BED_SCAN_DOWN_FAST_MM);
    settings.maxTravelSteps = short(calibration * Z_ENDSTOP_DRIVE_OVER);
    settings.fastStepDelayMs = heatBedScanFastStepDelayMs;
    settings.slowStepDelayMs = heatBedScanSlowStepDelayMs;
    settings.idleDelayMs = heatBedScanIdleDelayMs;
    settings.contactPressureDelta = heatBedScanContactPressureDelta;
    settings.retryPressureDelta = heatBedScanRetryPressureDelta;
    settings.idlePressureDelta = heatBedScanIdlePressureDelta;
    settings.pressureReadCount = heatBedScanPressureReads;
    settings.pressureReadDelayMs = heatBedScanPressureReadDelayMs;
    settings.pressureTolerance = heatBedScanPressureTolerance;
    settings.idlePressureMin = heatBedScanIdlePressureMin;
    settings.idlePressureMax = heatBedScanIdlePressureMax;
}
int main(int argc, char** argv) {
    adcSanity();
    assert(argc == 6);
    legacyMode = std::string(argv[1]) == "community";
    assert(legacyMode || std::string(argv[1]) == "current");
    const std::string scenario = argv[2];
    config.stiffnessDigitsPerUm = std::atof(argv[3]);
    const unsigned count = std::strtoul(argv[4], nullptr, 10);
    const unsigned preludeMs = std::strtoul(argv[5], nullptr, 10);
    assert(count == 1 || count == 100);
    config.baselineDigits = 500;
    config.seed = 7;
    if (scenario == "relax73") { config.relaxedFraction = .5; config.tauMs = 73; }
    else if (scenario == "noise") { config.noiseAmplitude = 8; config.noiseBinMs = 73; }
    else if (scenario == "wave") { config.waveAmplitude = 12; config.wavePeriodMs = 1700; }
    else assert(scenario == "elastic");
    plant = ScanDynamic::Plant(config, 1000, truthUm);
    configureCurrent();
    if (legacyMode) Legacy::initStrainGauge();
    else { Printer::strainGauge.begin(HAL::now); Calibration::scanProbe.reset(); }
    for (unsigned i = 0; i < preludeMs; ++i) {
        if (!legacyMode) serviceAcquisition();
        advanceUs(1000);
    }
    const uint64_t kernelStartUs = elapsedUs;
    std::vector<Point> points;
    std::string failedPhase;
    bool retry = false;
    unsigned abortReason = 0, completed = 0;
    try {
        for (unsigned i = 0; i < count; ++i) {
            pointPeakForce = plant.force();
            Point p; p.index = i; p.startUs = elapsedUs; p.startSteps = position();
            p.startConversions = conversions();
            points.push_back(p);
            auto& out = points.back();
            bool okay;
            uint64_t phaseStart = elapsedUs;
            if (legacyMode) {
                Legacy::g_scanRetries = HEAT_BED_SCAN_RETRIES;
                HAL::delayMilliseconds(HEAT_BED_SCAN_IDLE_DELAY_MS);
                okay = Legacy::testIdlePressure() == 0;
                if (okay) Legacy::adjustPressureLimits(Legacy::g_nCurrentIdlePressure);
            } else {
                Calibration::scanSession.armRetries(Calibration::heatBedScanRetries);
                okay = runCurrent([] { return Calibration::scanProbe.preparePoint(
                    heatBedScanContactPressureDelta, heatBedScanRetryPressureDelta,
                    heatBedScanIdleDelayMs); }) == Progress::Done;
            }
            out.prepareUs = elapsedUs - phaseStart;
            if (!okay) { failedPhase = "prepare"; break; }
            phaseStart = elapsedUs;
            if (legacyMode) {
                short digits = 0;
                Legacy::moveZMinusUpFast();
                if (!Legacy::failed()) Legacy::moveZPlusDownSlow();
                if (!Legacy::failed()) Legacy::moveZMinusUpSlow(&digits);
                if (!Legacy::failed()) Legacy::moveZPlusDownSlow(8);
                okay = !Legacy::failed();
            } else okay = runCurrent([] { return Calibration::scanProbe.measurePoint(); }) == Progress::Done;
            out.measureUs = elapsedUs - phaseStart;
            if (!okay) { failedPhase = "measure"; break; }
            out.measured = true; out.measuredSteps = position();
            if (!legacyMode) assert(out.measuredSteps == Calibration::scanProbe.measuredZ());
            out.freeGap = plant.actualZ() - plant.freeSurface();
            out.force = plant.force();
            phaseStart = elapsedUs;
            if (legacyMode) okay = Legacy::moveZPlusDownFast() == 0 && !Legacy::failed();
            else okay = runCurrent([] { return Calibration::scanProbe.retreat(); }) == Progress::Done;
            out.retreatUs = elapsedUs - phaseStart;
            out.endConversions = conversions();
            out.peakForce = pointPeakForce;
            if (!okay) { failedPhase = "retreat"; break; }
            out.completed = true; ++completed;
        }
    } catch (const std::runtime_error&) { timedOut = true; failedPhase = "time-limit"; }
    if (!points.empty() && !points.back().completed) {
        points.back().endConversions = conversions();
        points.back().peakForce = pointPeakForce;
    }
    if (legacyMode) { retry = Legacy::g_retryZScan; abortReason = Legacy::g_abortZScan; }
    else { retry = Calibration::scanSession.takeRetryRequest(); abortReason = unsigned(Calibration::scanSession.takeAbort()); }
    std::printf("{\"arm\":\"%s\",\"scenario\":\"%s\",\"stiffness_digits_per_um\":%.9g,", argv[1], argv[2], config.stiffnessDigitsPerUm);
    std::printf("\"requested_points\":%u,\"completed_points\":%u,\"prelude_ms\":%u,\"elapsed_us\":%llu,\"kernel_elapsed_us\":%llu,",
        count, completed, preludeMs, (unsigned long long)elapsedUs, (unsigned long long)(elapsedUs-kernelStartUs));
    std::printf("\"motion_us\":%llu,\"moves\":%u,\"steps_moved\":%u,\"negative_moves\":%u,\"peak_force_digits\":%.12g,",
        (unsigned long long)motionUs, moves, stepsMoved, negativeMoves, plant.peakForce());
    std::printf("\"adc_starts\":%u,\"adc_completed\":%u,\"adc_saturations\":%u,\"adc_max_magnitude\":%d,",
        legacyMode?continuous.starts:singleStarts, conversions(), legacyMode?continuous.saturated:singleSaturations,
        legacyMode?continuous.maxMagnitude:singleMaxMagnitude);
    std::printf("\"register_reads\":%u,\"accepted_scan_samples\":%u,", legacyMode?registerReads:singleReads, acceptedSamples);
    if (legacyMode)
        std::printf("\"distinct_read_result_ids\":%zu,\"no_valid_result_reads\":%u,", readResultIds.size(), noResultReads);
    else std::printf("\"distinct_read_result_ids\":null,\"no_valid_result_reads\":null,");
    std::printf("\"failed_phase\":\"%s\",\"abort_reason\":%u,\"retry_requested\":%s,\"timed_out\":%s,\"points\":[",
        failedPhase.c_str(), abortReason, retry?"true":"false", timedOut?"true":"false");
    for (unsigned i = 0; i < points.size(); ++i) {
        const auto& p = points[i];
        if (i) std::printf(",");
        std::printf("{\"index\":%u,\"start_us\":%llu,\"start_steps\":%ld,\"prepare_us\":%llu,\"measure_us\":%llu,\"retreat_us\":%llu,",
            p.index, (unsigned long long)p.startUs, p.startSteps, (unsigned long long)p.prepareUs,
            (unsigned long long)p.measureUs, (unsigned long long)p.retreatUs);
        std::printf("\"measured\":%s,\"completed\":%s,\"measured_steps\":%ld,\"geometry_error_um\":%.12g,\"free_gap_um\":%.12g,\"release_force_digits\":%.12g,\"peak_force_digits\":%.12g,\"adc_completions\":%u}",
            p.measured?"true":"false", p.completed?"true":"false", p.measuredSteps,
            p.measured?toUm(p.measuredSteps)-truthUm:0, p.freeGap, p.force, p.peakForce, p.endConversions-p.startConversions);
    }
    std::printf("],\"first_register_reads\":[");
    for (unsigned i = 0; i < firstReads.size(); ++i) {
        if (i) std::printf(",");
        const auto& r = firstReads[i];
        std::printf("{\"at_us\":%llu,\"result_id\":%u,\"digits\":%d}", (unsigned long long)r.atUs, r.resultId, r.value);
    }
    std::printf("]}\n");
}
