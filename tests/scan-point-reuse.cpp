// Repeated point probing with the real acquisition and probe state machines.
// The TWI peripheral and mechanical plant are deterministic host fixtures.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <string>
using millis_t = uint32_t;
#include "ScanProbe.h"
#define PSTR(x) x
#define I2C_ADDRESS_STRAIN_GAUGE 0x49
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
namespace Com {
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
}
namespace RMath { using std::max; using std::min; }
#define constrain(x,a,b) std::max(int(a),std::min(int(b),int(x)))
namespace HAL {
uint32_t now = UINT32_MAX - 200;
uint32_t timeInMilliseconds() { return now; }
}
namespace Printer {
StrainGauge strainGauge;
struct {
    long position = 0;
    long scanSteps() const { return position; }
} zMotion;
float stepsPerMm(int) { return 1280; }
}
constexpr int Z_AXIS = 2;
ScanSettings settings(1.0f);
static int idle = 0, target = -1600, duration = 125, slope = 131072, polarity = -1;
static int driftPerSecond = 0;
static uint32_t driftStartedAt = 0;
static int phase8 = 0, noiseAmplitude = 0;
static long peakPlantLoad = 0;
static uint32_t noiseRng = 1;
static bool disconnected = false, stuckBusy = false, noisy = false;
static bool failNextTransfer = false;
static unsigned conversions = 0, waiting = 0, moves = 0;
static uint32_t acceptedAt = 0, lastMoveAt = 0, noiseUntil = 0;
static bool moved = false;
static int32_t lastMoveDelta = 0;
static int16_t input = 0;
static uint32_t readyAt = 0;
static bool checkedReady = false;
// Optional diagnostic disturbances used only by the fractional-point runner.
static std::string disturbance;
static long deepestZ = 0;
static bool withdrawing = false;
static uint32_t firstWithdrawAt = 0;

TwiTransfer* TwiTransfer::active_ = nullptr;
bool TwiTransfer::write(uint8_t addr, const uint8_t* b, uint8_t len, uint32_t now) {
    assert(addr == I2C_ADDRESS_STRAIN_GAUGE && len == 1 && !active_);
    active_ = this;
    const bool fault = disconnected || failNextTransfer;
    failNextTransfer = false;
    state_ = fault ? State::Error : State::Done;
    if (fault)
        return true;
    if (b[0] == 0x9c) {
        ++conversions;
        readyAt = now + duration;
        if (disturbance == "jitter") readyAt += conversions % 3 * 12;
        if (disturbance == "lost" && withdrawing) readyAt += 300;
        long physicalZ = Printer::zMotion.position;
        if (disturbance == "backlash" && withdrawing)
            physicalZ = std::max(deepestZ, physicalZ - 3);
        const bool freePulse = disturbance == "free-force-pulse";
        if (disturbance == "no-contact" || disturbance == "free-force-step" || freePulse)
            physicalZ = target + 2;
        checkedReady = false;
        const long load = (std::max(0L, 8 * (long(target) - physicalZ) + phase8) * slope + 10239) / 10240;
        peakPlantLoad = std::max(peakPlantLoad, load);
        assert(load <= 8000);
        noiseRng = noiseRng * 1664525u + 1013904223u;
        int boundedNoise = int((noiseRng >> 16) % unsigned(2 * noiseAmplitude + 1)) - noiseAmplitude;
        if (disturbance == "correlated")
            boundedNoise = (conversions / 4) % 2 ? noiseAmplitude : -noiseAmplitude;
        // Deliberate out-of-envelope nuisance: a sustained electrical
        // offset beginning on the first move in completely free space.
        int offset = (disturbance == "free-force-step" || (freePulse && !withdrawing)) && moves ? -50 : 0;
        if (withdrawing) {
            if (disturbance == "jump") offset = 40;
            if (disturbance == "relax") offset = int(50 * std::exp(-double(uint32_t(now - firstWithdrawAt)) / 500));
            if (disturbance == "adhesion" && physicalZ >= target + 1 && physicalZ <= target + 3)
                offset = 60;
        }
        const int noise = boundedNoise + (noisy && int32_t(noiseUntil - now) > 0 ? (conversions % 2 ? 100 : -100) : 0);
        input = idle + polarity * load + offset + noise + int32_t(now - driftStartedAt) * driftPerSecond / 1000;
        assert(std::abs(int(input)) < 10000);
    } else {
        assert(b[0] == 0x1c);
    }
    return true;
}
bool TwiTransfer::read(uint8_t addr, uint8_t len, uint32_t now) {
    assert(addr == I2C_ADDRESS_STRAIN_GAUGE && len == 3 && !active_);
    active_ = this;
    const bool fault = disconnected || failNextTransfer;
    failNextTransfer = false;
    state_ = fault ? State::Error : State::Done;
    if (fault)
        return true;
    const bool ready = !stuckBusy && int32_t(now - readyAt) >= 0;
    const uint16_t val = ready && checkedReady ? uint16_t(input) : uint16_t(0x8000);
    bytes_[0] = val >> 8;
    bytes_[1] = val & 255;
    bytes_[2] = ready ? 0x1c : 0x9c;
    checkedReady = ready;
    return true;
}
void TwiTransfer::service(uint32_t) {
    if (busy())
        active_ = nullptr;
}
#include "gauge.inc"

void updateDigitCompensation(int16_t) {
    StrainGauge::Sample s;
    assert(Printer::strainGauge.latest(HAL::now, s) == StrainGauge::Availability::Ready);
    acceptedAt = s.startedAtMs;
}
namespace Calibration {
const ScanSettings& probeSettings() { return settings; }
bool moveZ(int32_t n, bool) {
    if (n < 0) {
        assert(!scanSession.aborting());
        assert(!moved || int32_t(acceptedAt - lastMoveAt) > 0);
    }
    if (n > 0 && Printer::zMotion.position < target)
        assert(int32_t(acceptedAt - lastMoveAt) > settings.slowStepDelayMs);
    if (!disturbance.empty() && n > 0 && !withdrawing) {
        withdrawing = true;
        deepestZ = Printer::zMotion.position;
        firstWithdrawAt = HAL::now;
    }
    Printer::zMotion.position += n;
    lastMoveDelta = n;
    lastMoveAt = HAL::now;
    moved = true;
    ++moves;
    return true;
}
}
#include "probe.inc"
using P = Calibration::ProbeProgress;
using A = StrainGauge::Availability;

static bool tick() {
    auto& gauge = Printer::strainGauge;
    gauge.service(HAL::now, Calibration::scanPressure.conversionMode(HAL::now));
    StrainGauge::Sample s{};
    if (gauge.latest(HAL::now, s) == A::Fault && gauge.latestForScan(HAL::now, s) == A::Waiting)
        ++waiting;
    return Calibration::scanPressure.service(HAL::now);
}
template<class F> P run(F f, unsigned limit = 60000) {
    for (unsigned i = 0; i < limit; ++i) {
        const bool ready = tick();
        if (Calibration::scanSession.aborting())
            return P::Failed;
        if (ready || i % 10 == 0) {
            const P result = f();
            if (result != P::Pending)
                return result;
        }
        ++HAL::now;
    }
    assert(false);
    return P::Failed;
}
#ifdef RFX_AMBIGUOUS_STOP_REPLAY
#include "scan-ambiguous-stop.h"
#endif

int main(int argc, char** argv) {
    assert(argc == 2 || argc == 7 || argc == 8 || argc == 10 || argc == 11);
    const bool driftExperiment = argc == 7 || argc >= 10;
    const bool profile = argc == 8;
    const int retreatSteps = profile ? std::atoi(argv[2]) : 256;
    const int slope1 = profile ? std::atoi(argv[3]) : 65536;
    const int slope2 = profile ? std::atoi(argv[4]) : 131072;
    polarity = profile ? std::atoi(argv[5]) : -1;
    const int offset = profile ? std::atoi(argv[6]) : 0;
    const int settle = profile ? std::atoi(argv[7]) : 100;
    const bool mesh = std::atoi(argv[driftExperiment ? 4 : 1]) == 1;
    const int contact = mesh ? 10 : 33, release = mesh ? 5 : 30;
    settings.fastApproachSteps = -25;
    settings.slowRetreatSteps = 5;
    settings.fastRetreatSteps = retreatSteps;
    settings.maxTravelSteps = profile ? (retreatSteps == 256 ? 1024 : 1664) : 7680;
    settings.fastStepDelayMs = 1;
    settings.slowStepDelayMs = settle;
    settings.idleDelayMs = 250;
    settings.pressureReadCount = 3;
    settings.pressureReadDelayMs = 15;
    settings.pressureTolerance = 15;
    settings.idlePressureMin = -7500;
    settings.idlePressureMax = 7500;
    readyAt = HAL::now;
    Printer::strainGauge.begin(HAL::now);
    Calibration::scanProbe.reset();
    if (profile)
        Printer::zMotion.position = 1280;

    if (driftExperiment) {
        // Diagnostic only: a continuously changing unloaded reference,
        // starting before preparation. Actual ADC and probe code, not a
        // new motion algorithm or an expected failure contract.
        driftPerSecond = std::atoi(argv[1]);
        slope = std::atoi(argv[2]);
        duration = std::atoi(argv[3]);
        polarity = std::atoi(argv[5]);
        target = -640;
        idle = 500;
        settings.maxTravelSteps = 1664;
        Printer::zMotion.position = target + std::atoi(argv[6]);
        if (argc == 11) disturbance = argv[10];
        if (argc >= 10) {
            phase8 = std::atoi(argv[7]);
            noiseAmplitude = std::atoi(argv[8]);
            noiseRng = std::atoi(argv[9]);
        }
        driftStartedAt = HAL::now;
        Calibration::scanSession.armRetries(5);
#ifdef RFX_AMBIGUOUS_STOP_REPLAY
        return investigateStop(contact, release);
#endif
        const auto prepared = run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); });
        const auto result = prepared == P::Done ? run([]{ return Calibration::scanProbe.measurePoint(); }) : P::Failed;
        const auto error = result == P::Done ? Calibration::scanProbe.measuredZ() - target : 0L;
        const auto reason = Calibration::scanSession.takeAbort();
        const bool retry = Calibration::scanSession.takeRetryRequest();
        std::printf("%d,%d,%ld,%d,%d,%u,%u\n", int(prepared), int(result), error, int(reason),
                    int(retry), HAL::now - driftStartedAt, conversions);
        return 0;
    }

    // A caller cannot descend without a fresh local zero.
    assert(Calibration::scanProbe.measurePoint() == P::Failed);
    assert(!moves);
    assert(Calibration::scanSession.takeAbort() == ScanAbort::IdlePressure);
    const uint32_t start = HAL::now;
    unsigned retryPoints = 0;
    for (int i = 0; i < 100; ++i) {
        idle = -4500 + 90 * i;
        target = (profile ? -640 : -1600) + offset + (i % 10 - 5) * 8 + (i / 10 - 5) * 6;
        duration = i % 3 == 0 ? 190 : i % 3 == 1 ? 154 : 125;
        slope = i % 2 ? slope1 : slope2;
        noisy = i == 23 || i == 74;
        noiseUntil = HAL::now + 4000;
        Calibration::scanSession.armRetries(5);
        if (i == 37)
            failNextTransfer = true;
        const unsigned before = moves;
        assert(run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); }) == P::Done);
        assert(moves == before);
        if (Calibration::scanSession.retriesRemaining() < 5)
            ++retryPoints;
        const auto result = run([]{ return Calibration::scanProbe.measurePoint(); });
        if (result != P::Done) {
            std::fprintf(stderr, "point=%d result=%u idle=%d slope=%d target=%d actual=%ld retries=%u elapsed_ms=%u\n",
                i, unsigned(result), idle, slope, target, Printer::zMotion.position,
                unsigned(Calibration::scanSession.retriesRemaining()), HAL::now - start);
        }
        assert(result == P::Done);
        assert(std::abs(Calibration::scanProbe.measuredZ() - target) <= 1);
        if (profile)
            std::printf("%ld,", Calibration::scanProbe.measuredZ());
        // A successful beta point is already cleared and fitted. Caller
        // retreat is idempotent and may not turn the fitted mark into Z.
        const auto clearedZ = Printer::zMotion.position;
        const auto priorMoves = moves;
        assert(clearedZ >= Calibration::scanProbe.measuredZ() + settings.fastRetreatSteps);
        assert(clearedZ != Calibration::scanProbe.measuredZ());
        assert(run([]{ return Calibration::scanProbe.retreat(); }) == P::Done);
        assert(moves == priorMoves && Printer::zMotion.position == clearedZ);
    }
    assert(retryPoints == 3 && waiting > 0);
    if (profile)
        std::puts("");
    std::printf("points=100 retry_points=%u moves=%u conversions=%u elapsed_ms=%u expired_wait_ticks=%u\n",
                retryPoints, moves, conversions, HAL::now - start, waiting);

    if (profile)
        return 0;

    // Disturb only the final cleared endpoint. The beta must leave the
    // previous accepted mark untouched, request finite recovery, and never
    // repeat motion merely to finish the failed averaging window.
    idle = 500;
    target = -1600;
    slope = 65536;
    duration = 125;
    noisy = false;
    Calibration::scanProbe.reset();
    Calibration::scanProbe.forgetPreviousPoint();
    Calibration::scanSession.armRetries(5);
    assert(run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); }) == P::Done);
    const auto previousMark = Calibration::scanProbe.measuredZ();
    const auto beforeClearanceNoise = moves;
    unsigned movesWhenNoisy = 0;
    const auto noisyResult = run([&]{
        if (!movesWhenNoisy && moves > beforeClearanceNoise && lastMoveDelta > 0 &&
            Printer::zMotion.position >= target + settings.fastRetreatSteps) {
            movesWhenNoisy = moves;
            noisy = true;
            noiseUntil = HAL::now + 4000;
        }
        return Calibration::scanProbe.measurePoint();
    });
    assert(noisyResult == P::Failed && movesWhenNoisy && moves == movesWhenNoisy);
    assert(Calibration::scanProbe.measuredZ() == previousMark);
    assert(!Calibration::scanSession.aborting() && Calibration::scanSession.takeRetryRequest());
    assert(Calibration::scanSession.consumeRetry());
    noisy = false;
    Calibration::scanProbe.reset();
    assert(run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); }) == P::Done);
    assert(run([]{ return Calibration::scanProbe.measurePoint(); }) == P::Done);
    assert(std::abs(Calibration::scanProbe.measuredZ() - target) <= 1);
    assert(Calibration::scanSession.retriesRemaining() == 4);
    const auto clearedMoves = moves;
    assert(Calibration::scanProbe.retreat() == P::Done && moves == clearedMoves);
    std::puts("Noisy clearance: no early mark, no repeated lift, one bounded recovery passed");

    // No new movement occurred since the accepted baseline. Check the
    // inclusive handoff deadline at the real acquisition interface.
    idle = 500;
    duration = 125;
    noisy = false;
    for (unsigned delay : {20u, 21u}) {
        Calibration::scanSession.armRetries(5);
        assert(run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); }) == P::Done);
        const auto before = moves;
        HAL::now += delay;
        assert(Calibration::scanProbe.measurePoint() == P::Pending);
        assert(moves == before + (delay == 20));
        assert(run([]{ return Calibration::scanProbe.measurePoint(); }) == P::Done);
        assert(run([]{ return Calibration::scanProbe.retreat(); }) == P::Done);
    }
    // Delay consumption of a completed baseline while its publication
    // remains inside the generic acquisition age limit. Consuming that
    // old result must not renew the 20-ms shortcut.
    Calibration::scanSession.armRetries(5);
    assert(Calibration::scanProbe.preparePoint(contact, release, 250) == P::Pending);
    bool baselineReady = false;
    for (unsigned i = 0; i < 5000 && !baselineReady; ++i) {
        ++HAL::now;
        baselineReady = tick();
    }
    assert(baselineReady && !Calibration::scanSession.aborting());
    const auto beforeDelayed = moves;
    HAL::now += 21;
    StrainGauge::Sample delayed{};
    assert(Printer::strainGauge.latest(HAL::now, delayed) == A::Ready);
    assert(HAL::now - delayed.readAtMs > 20);
    assert(Calibration::scanProbe.preparePoint(contact, release, 250) == P::Done);
    assert(Calibration::scanProbe.measurePoint() == P::Pending);
    assert(moves == beforeDelayed);
    assert(run([]{ return Calibration::scanProbe.measurePoint(); }) == P::Done);
    assert(run([]{ return Calibration::scanProbe.retreat(); }) == P::Done);

    // A truly expired sample must not authorize movement, even when the
    // preceding baseline was stable.
    Calibration::scanSession.armRetries(5);
    assert(run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); }) == P::Done);
    const auto beforeExpired = moves;
    HAL::now += 400;
    assert(Calibration::scanProbe.measurePoint() == P::Pending);
    assert(moves == beforeExpired);
    assert(Calibration::scanPressure.service(HAL::now));
    assert(Calibration::scanSession.takeAbort() == ScanAbort::DmsUnavailable);
    Calibration::scanProbe.reset();

    // Persistent invalid zero consumes only the finite retry budget, no motion.
    idle = 7600;
    duration = 125;
    noisy = false;
    Calibration::scanSession.armRetries(2);
    const auto prior = moves;
    assert(run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); }) == P::Failed);
    assert(Calibration::scanSession.takeAbort() == ScanAbort::IdlePressure && moves == prior);

    // A genuine sensor failure is not silently treated as unstable idle.
    Calibration::scanProbe.reset();
    Calibration::scanSession.armRetries(5);
    disconnected = true;
    const uint32_t faultStart = HAL::now;
    assert(run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); }) == P::Failed);
    assert(HAL::now - faultStart <= 1000);
    assert(Calibration::scanSession.takeAbort() == ScanAbort::DmsUnavailable && moves == prior);
    // A real fault during approach must never use the unloaded recovery
    // policy. Recover the test fixture, then inject one failure immediately
    // after a negative move. No further movement is admitted by the probe.
    disconnected = false;
    idle = 500;
    Calibration::scanProbe.reset();
    Calibration::scanSession.armRetries(5);
    assert(run([&]{ return Calibration::scanProbe.preparePoint(contact, release, 250); }) == P::Done);
    const auto beforeApproach = moves;
    bool injected = false;
    assert(run([&]{
        if (moves > beforeApproach && !injected) {
            failNextTransfer = true;
            injected = true;
        }
        return Calibration::scanProbe.measurePoint();
    }) == P::Failed);
    assert(injected && moves == beforeApproach + 1);
    assert(Calibration::scanSession.takeAbort() == ScanAbort::DmsUnavailable);
    std::puts("Missing zero, 100 points, finite idle retries and genuine sensor failure checks passed");
}
