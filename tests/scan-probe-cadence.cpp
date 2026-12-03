// Focused diagnostic: actual point probe, simplified single-shot ADC.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cmath>
using millis_t = uint32_t;
#include "ScanProbe.h"
#define PSTR(x) x
namespace Com {
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
}
namespace RMath { using std::max; using std::min; }
template<class T> T constrain(T x, T a, T b) { return std::max(a, std::min(b, x)); }
namespace HAL {
uint32_t now;
uint32_t timeInMilliseconds() { return now; }
}
struct Gauge {
    using Mode = StrainGauge::TriggerMode;
    StrainGauge::Sample published{};
    uint32_t startedAt = 0;
    int16_t input = 0;
    bool started = false;
    unsigned conversions = 0;
    unsigned duration = 125;

    void service(uint32_t now, int16_t digits, Mode mode) {
        if (started && now - startedAt < duration)
            return;
        if (started) {
            published = {startedAt, now, uint16_t(published.sequence + 1), input};
            started = false;
            if (mode != Mode::Free)
                return;
        }
        if (published.sequence && mode == Mode::Hold && now - published.readAtMs < 20)
            return;
        if (conversions && now - startedAt < 125)
            return;
        startedAt = now;
        input = digits;
        started = true;
        ++conversions;
    }

    StrainGauge::Availability latest(uint32_t now, StrainGauge::Sample& s) const {
        if (!published.sequence)
            return StrainGauge::Availability::Waiting;
        s = published;
        return now - s.startedAtMs <= 325 ? StrainGauge::Availability::Ready : StrainGauge::Availability::Fault;
    }
    StrainGauge::Availability latestForScan(uint32_t now, StrainGauge::Sample& s) const {
        const auto status = latest(now, s);
        if (status == StrainGauge::Availability::Fault && started && now - startedAt < 200)
            return StrainGauge::Availability::Waiting;
        return status;
    }
    int16_t correctedDigits(const StrainGauge::Sample& s) const { return s.rawDigits; }
};
constexpr int Z_AXIS = 2;
namespace Printer {
Gauge strainGauge;
struct {
    long position = 0;
    long scanSteps() const { return position; }
} zMotion;
float stepsPerMm(int) { return 1280; }
}
ScanSettings settings(1.0f);
unsigned loadedRelease = 0, moves = 0;
uint32_t acceptedAt = 0, lastMoveAt = 0;
void updateDigitCompensation(int16_t) { acceptedAt = Printer::strainGauge.published.startedAtMs; }
namespace Calibration {
const ScanSettings& probeSettings() { return settings; }
bool moveZ(int32_t n, bool) {
    if (moves)
        assert(int32_t(acceptedAt - lastMoveAt) > 0);
    if (n > 0 && Printer::zMotion.position < -1600) {
        ++loadedRelease;
        assert(int32_t(acceptedAt - lastMoveAt) > settings.slowStepDelayMs);
    }
    ++moves;
    lastMoveAt = HAL::now;
    Printer::zMotion.position += n;
    return true;
}
}
#include "probe.inc"
int main(int argc, char** argv) {
    assert(argc == 6);
    settings.fastApproachSteps = -25;
    settings.slowApproachSteps = -5;
    settings.slowRetreatSteps = 5;
    settings.fastRetreatSteps = 256;
    settings.maxTravelSteps = 7680;
    settings.fastStepDelayMs = 1;
    settings.slowStepDelayMs = std::atoi(argv[3]);
    const int slope = std::atoi(argv[1]);
    const int idle = std::atoi(argv[2]);
    Printer::strainGauge.duration = std::atoi(argv[4]);
    const unsigned quantum = std::atoi(argv[5]);
    HAL::now = UINT32_MAX - 200;
    using P = Calibration::ProbeProgress;
    settings.pressureReadCount = 3;
    settings.pressureReadDelayMs = 15;
    settings.pressureTolerance = 15;
    settings.idlePressureMin = -7500;
    settings.idlePressureMax = 7500;
    P result;
    do {
        Printer::strainGauge.service(HAL::now, idle, Calibration::scanPressure.conversionMode(HAL::now));
        Calibration::scanPressure.service(HAL::now);
        result = Calibration::scanProbe.preparePoint(33, 30);
        HAL::now += quantum;
        if (Calibration::scanSession.aborting()) {
            const auto reason = Calibration::scanSession.takeAbort();
            assert(reason == ScanAbort::DmsUnavailable);
            std::printf("abort ticks=0 reason=%d\n", int(reason));
            return 1;
        }
    } while (result == P::Pending);
    assert(result == P::Done);
    unsigned ticks = 0;
    do {
        const long load = (std::max(0L, -1600L - Printer::zMotion.position) * slope + 1279) / 1280;
        assert(load <= 8000);
        Printer::strainGauge.service(HAL::now, idle - load, Calibration::scanPressure.conversionMode(HAL::now));
        Calibration::scanPressure.service(HAL::now);
        result = Calibration::scanProbe.measurePoint();
        HAL::now += quantum;
        assert(++ticks < 100000);
        if (Calibration::scanSession.aborting())
            break;
    } while (result == P::Pending);
    if (result != P::Done || Calibration::scanSession.aborting()) {
        const auto reason = Calibration::scanSession.takeAbort();
        assert(reason == ScanAbort::DmsUnavailable);
        std::printf("abort ticks=%u reason=%d\n", ticks, int(reason));
        return 1;
    }
    assert(Calibration::scanProbe.measuredZ() == -1600);
    // Done now includes the full physical clearance; the fitted mark never
    // replaces the executed coordinate. The caller's retreat is idempotent.
    assert(Printer::zMotion.position >= -1600 + settings.fastRetreatSteps);
    const unsigned beforeRetreat = moves;
    assert(Calibration::scanProbe.retreat() == P::Done);
    assert(moves == beforeRetreat);
    std::printf("ticks=%u ms=%u conversions=%u release=%u moves=%u\n", ticks, ticks * quantum,
                Printer::strainGauge.conversions, loadedRelease, moves);
}
