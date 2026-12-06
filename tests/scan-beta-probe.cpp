// Actual beta probe/service, deterministic stationary-position ADC fixture.
// Host contract tests; no physical noise distribution or AVR timing claim.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>
using millis_t = uint32_t;
#include "ScanProbe.h"
#define PSTR(x) x
namespace Com {
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
}
namespace RMath { using std::max; using std::min; }
template<class T> T constrain(T x, T a, T b) { return std::max(a, std::min(b, x)); }
namespace HAL { uint32_t now; uint32_t timeInMilliseconds() { return now; } }
int16_t pressureInput();
struct Gauge {
    using Mode = StrainGauge::TriggerMode;
    StrainGauge::Sample published{};
    uint32_t startedAt = 0;
    int16_t input = 0;
    bool started = false, fault = false;
    unsigned conversions = 0;
    void service(uint32_t now, Mode mode) {
        if (started && now - startedAt < 125) return;
        if (started) {
            published = {startedAt, now, uint16_t(published.sequence + 1), input};
            started = false;
            if (mode != Mode::Free) return;
        }
        if (published.sequence && mode == Mode::Hold && now - published.readAtMs < 20) return;
        if (conversions && now - startedAt < 125) return;
        startedAt = now;
        input = pressureInput();
        started = true;
        ++conversions;
    }
    StrainGauge::Availability latest(uint32_t now, StrainGauge::Sample& s) const {
        if (fault) return StrainGauge::Availability::Fault;
        if (!published.sequence) return StrainGauge::Availability::Waiting;
        s = published;
        return now - s.startedAtMs <= 325 ? StrainGauge::Availability::Ready : StrainGauge::Availability::Fault;
    }
    StrainGauge::Availability latestForScan(uint32_t now, StrainGauge::Sample& s) const {
        const auto status = latest(now, s);
        if (!fault && status == StrainGauge::Availability::Fault && started && now - startedAt < 200)
            return StrainGauge::Availability::Waiting;
        return status;
    }
    int16_t correctedDigits(const StrainGauge::Sample& s) const { return s.rawDigits; }
};
constexpr int Z_AXIS = 2;
namespace Printer {
Gauge strainGauge;
struct { long position = 0; long scanSteps() const { return position; } } zMotion;
float stepsPerMm(int) { return 1280; }
}
ScanSettings settings(1.0f);
std::string scenario;
std::vector<int32_t> moves;
uint32_t beganAt = 0, lastMoveAt = 0, acceptedAt = 0;
double trueZ = -640.25, stiffness = 65536.0;
int idle = 1500;
int maximumCompression = 0, maximumAbsolute = 0;
bool injected = false, withdrawn = false;
unsigned positiveMoves = 0;
void updateDigitCompensation(int16_t) { acceptedAt = Printer::strainGauge.published.startedAtMs; }
int16_t pressureInput() {
    const uint32_t elapsed = HAL::now - beganAt;
    if (scenario == "drift-settles")
        return int16_t(-130 + std::min(630U, elapsed * 3 / 1000));
    if (scenario == "drift-timeout")
        return int16_t(-130 + elapsed * 3 / 1000);
    if (scenario == "drift-step" && elapsed > 11000)
        return 600;
    if (scenario == "no-contact") return idle;
    const double compression = std::max(0.0, trueZ - Printer::zMotion.position);
    int value = idle - int(std::lround(compression * stiffness / 1280.0));
    if (scenario == "wrong-sign") value = idle + (idle - value);
    if (!moves.empty() && !injected && HAL::now - lastMoveAt > settings.fastStepDelayMs) {
        if (scenario == "relative-negative") { value = idle - 8001; injected = true; }
        if (scenario == "relative-positive") { value = idle + 8001; injected = true; }
        if (scenario == "absolute-negative") { value = -10000; injected = true; }
        if (scenario == "absolute-positive") { value = 10000; injected = true; }
        if (scenario == "discarded-headroom") { value = idle - 6000; injected = true; }
    }
    if (scenario == "plateau-shift" && withdrawn && Printer::zMotion.position > trueZ + 80)
        value += 25;
    maximumCompression = std::max(maximumCompression, idle - value);
    maximumAbsolute = std::max(maximumAbsolute, std::abs(value));
    return int16_t(value);
}
namespace Calibration {
const ScanSettings& probeSettings() { return settings; }
bool moveZ(int32_t n, bool) {
    if (!moves.empty()) assert(int32_t(acceptedAt - lastMoveAt) > 0);
    if (n > 0) {
        withdrawn = true;
        ++positiveMoves;
        if (scenario == "clearance-fault" && n >= 64) {
            scanSession.requestAbort(ScanAbort::EndstopProtection);
            return false;
        }
    } else {
        // A single approach, followed only by withdrawal and clearance.
        assert(!withdrawn);
    }
    moves.push_back(n);
    lastMoveAt = HAL::now;
    Printer::zMotion.position += n;
    return true;
}
}
#include "probe.inc"

void tick() {
    Printer::strainGauge.service(HAL::now, Calibration::scanPressure.conversionMode(HAL::now));
    Calibration::scanPressure.service(HAL::now);
}
template<class Action> Calibration::ProbeProgress run(Action action) {
    using P = Calibration::ProbeProgress;
    for (unsigned i = 0; i != 20000; ++i) {
        tick();
        const P result = action();
        HAL::now += 10;
        if (result != P::Pending || Calibration::scanSession.aborting()) return result;
    }
    assert(false && "point did not terminate");
    return P::Failed;
}

int main(int argc, char** argv) {
    assert(argc == 2 || argc == 5);
    scenario = argv[1];
    settings.fastApproachSteps = -25;
    settings.slowRetreatSteps = 5;
    settings.fastRetreatSteps = 256;
    settings.maxTravelSteps = 2048;
    settings.fastStepDelayMs = 1;
    settings.slowStepDelayMs = 100;
    settings.pressureReadCount = 3;
    settings.pressureReadDelayMs = 15;
    settings.pressureTolerance = 15;
    settings.idlePressureMin = -7500;
    settings.idlePressureMax = 7500;
    HAL::now = UINT32_MAX - 200;
    beganAt = HAL::now;
    Calibration::scanSession.reset();
    Calibration::scanSession.armRetries(5);
    Calibration::scanProbe.reset();
    using P = Calibration::ProbeProgress;
    using R = Calibration::PressureResult;

    if (scenario == "storage-reuse") {
        auto& pressure = Calibration::scanPressure;
        auto& probe = Calibration::scanProbe;
        auto& session = Calibration::scanSession;
        using Trace = PressureMeasurement::ProbeTrace;
        // Interrupt an actual populated drift history, then restart in the
        // same object. Neither the old stability result nor trace may leak.
        short digits = 0;
        assert(pressure.waitForStability(digits) == R::Pending);
        for (unsigned i = 0; i != 200; ++i) {
            tick();
            HAL::now += 10;
        }
        session.requestAbort(ScanAbort::Canceled);
        assert(pressure.waitForStability(digits) == R::ReadError);
        probe.reset();
        assert(session.takeAbort() == ScanAbort::Canceled);
        session.reset();
        session.armRetries(5);

        auto stabilize = [&] {
            const size_t before = moves.size();
            const uint32_t started = HAL::now;
            assert(pressure.waitForStability(digits) == R::Pending);
            Trace::Fit stale{};
            stale.zSteps = 12345;
            assert(!pressure.recordTrace(0));
            assert(pressure.beginTraceFit() == Trace::FitStatus::Invalid);
            assert(pressure.fitTrace(stale) == Trace::FitStatus::Invalid);
            assert(stale.zSteps == 12345);
            assert(run([&] {
                const auto result = pressure.waitForStability(digits);
                return result == R::Pending ? P::Pending :
                    result == R::Stable ? P::Done : P::Failed;
            }) == P::Done);
            assert(digits == idle && moves.size() == before);
            assert(HAL::now - started >= PressureMeasurement::Drift::minimumSpanMs);
            assert(session.retriesRemaining() == 5 && !session.aborting());
        };
        auto contact = [&] {
            assert(run([&] { return probe.preparePoint(10, 5, 250); }) == P::Done);
            assert(run([&] { return probe.measurePoint(); }) == P::Done);
            assert(std::abs(probe.measuredZ() - trueZ) <= 0.75);
            const auto before = moves.size();
            assert(probe.retreat() == P::Done && moves.size() == before);
            assert(!session.aborting() && session.retriesRemaining() == 5);
        };
        stabilize();
        contact();
        // Production retry/scan entry always has established clearance.
        // Re-enter drift with a completed trace still in the workspace.
        withdrawn = false; // allow a new approach in the physical fixture
        stabilize();
        contact();
        assert(maximumCompression >= 1024 && maximumCompression < 8000 && maximumAbsolute < 10000);
        std::puts("storage-reuse: interrupted drift, two drift/contact cycles, stale fit rejected");
        return 0;
    }

    if (scenario.rfind("drift-", 0) == 0) {
        Calibration::scanPressure.resetStability();
        short digits = 0;
        R result = R::Pending;
        bool sawDrifting = false;
        for (unsigned i = 0; i != 62000; ++i) {
            tick();
            result = Calibration::scanPressure.waitForStability(digits);
            sawDrifting |= Calibration::scanPressure.driftWaiting();
            HAL::now += 10;
            if (result != R::Pending || Calibration::scanSession.aborting()) break;
        }
        assert(moves.empty());
        if (scenario == "drift-timeout") {
            assert(result == R::Unstable);
            assert(Calibration::scanSession.takeAbort() == ScanAbort::Drift);
            assert(HAL::now - beganAt >= 600000);
        } else {
            assert(result == R::Stable && !Calibration::scanSession.aborting());
            if (scenario == "drift-settles") {
                assert(sawDrifting && digits == 500 && HAL::now - beganAt > 210000);
            } else {
                assert(digits == idle || digits == 600);
            }
            assert(Calibration::scanSession.retriesRemaining() == 5);
        }
        std::printf("%s elapsed_ms=%u result=%u\n", argv[1], HAL::now - beganAt, unsigned(result));
        return 0;
    }

    if (scenario == "shallow-landing") trueZ = -72.7;
    if (scenario == "insufficient") { trueZ = -71.3; stiffness = 1000000; }
    if (scenario == "capacity") { trueZ = -584.1; stiffness = 1024; }
    if (scenario == "stiff") stiffness = 131072;
    if (scenario == "negative-idle") idle = -1500;
    if (argc == 5) {
        stiffness = std::stod(argv[2]);
        idle = std::stoi(argv[3]);
        trueZ = std::stod(argv[4]);
    }
    assert(run([] { return Calibration::scanProbe.preparePoint(10, 5, 250); }) == P::Done);
    unsigned fitSlices = 0;
    size_t interruptedMoves = 0;
    long interruptedZ = 0;
    const auto result = run([&] {
        const auto result = Calibration::scanProbe.measurePoint();
        // The sealed fit releases synchronized ADC triggering after physical
        // clearance. Interrupt it after several yields, using public behavior
        // rather than changing the production class's private phase layout.
        if (scenario.rfind("fit-", 0) == 0 && result == P::Pending &&
            Printer::zMotion.position >= trueZ + settings.fastRetreatSteps &&
            Calibration::scanPressure.conversionMode(HAL::now) == StrainGauge::TriggerMode::Free &&
            ++fitSlices == 3) {
            assert(!injected && Calibration::scanProbe.measuredZ() == 0);
            injected = true;
            interruptedMoves = moves.size();
            interruptedZ = Printer::zMotion.position;
            if (scenario == "fit-cancel") Calibration::scanSession.requestAbort(ScanAbort::Canceled);
            else if (scenario == "fit-sensor-fault") Printer::strainGauge.fault = true;
            else if (scenario == "fit-overload") Printer::strainGauge.published.rawDigits = -10000;
            else if (scenario == "fit-reset") Calibration::scanProbe.reset();
        }
        return result;
    });
    const bool success = scenario == "normal" || scenario == "stiff" || scenario == "negative-idle" || scenario == "shallow-landing" ||
                         scenario == "discarded-headroom";
    if (success) {
        assert(result == P::Done && !Calibration::scanSession.aborting());
        assert(std::abs(Calibration::scanProbe.measuredZ() - trueZ) <= 0.75);
        assert(maximumCompression >= 1024 && maximumCompression < 8000 && maximumAbsolute < 10000);
        assert(Printer::zMotion.position >= trueZ + settings.fastRetreatSteps);
        const unsigned n = moves.size();
        const long actual = Printer::zMotion.position;
        assert(Calibration::scanProbe.retreat() == P::Done);
        assert(Calibration::scanProbe.retreat() == P::Done);
        assert(moves.size() == n && Printer::zMotion.position == actual);
        if (scenario == "discarded-headroom") {
            assert(injected && moves.size() >= 2 && moves[0] == -73);
            assert(moves[1] >= -14 && moves[1] < 0);
        }
    } else {
        assert(result != P::Done);
        if (scenario.rfind("fit-", 0) == 0) {
            assert(injected && fitSlices >= 3);
            assert(moves.size() == interruptedMoves && Printer::zMotion.position == interruptedZ);
            assert(Calibration::scanProbe.measuredZ() == 0);
            const auto reason = Calibration::scanSession.takeAbort();
            assert(reason == (scenario == "fit-cancel" ? ScanAbort::Canceled :
                scenario == "fit-sensor-fault" ? ScanAbort::DmsUnavailable :
                scenario == "fit-overload" ? ScanAbort::DmsOverload : ScanAbort::IdlePressure));
        } else if (scenario.rfind("relative-", 0) == 0 || scenario.rfind("absolute-", 0) == 0) {
            assert(injected && Calibration::scanSession.takeAbort() == ScanAbort::DmsOverload);
            assert(moves.size() == 1); // No decision mean can hide the raw fault.
        } else if (scenario == "clearance-fault") {
            assert(Calibration::scanSession.takeAbort() == ScanAbort::EndstopProtection);
        } else {
            assert(!Calibration::scanSession.aborting());
            assert(Calibration::scanSession.takeRetryRequest());
            assert(Calibration::scanSession.retriesRemaining() == 5);
        }
    }
    std::printf("%s result=%u moves=%zu z=%ld mark=%ld peak=%d elapsed_ms=%u\n", argv[1], unsigned(result),
                moves.size(), Printer::zMotion.position, Calibration::scanProbe.measuredZ(), maximumCompression, HAL::now - beganAt);
}
