#include <cassert>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <cmath>
#include <vector>

// Independent publication/trigger/retry effect oracle, existing gauge fixture.
static unsigned oracleStarts = 0, oraclePublications = 0, oracleRetries = 0;
#include "strain-gauge-device.h"
#include "task0043-e-device.h"
#include "../research/task0043/PrimeAperture.h"
#include "../research/task0043/PrimeReference.h"

using SenseOffsetResearch::PrimeAperture;
using SenseOffsetResearch::PrimeReference;
using SenseOffsetResearch::RateBand;
using SenseOffsetResearch::rateInBand;
using State = PrimeReference::State;
using Result = PrimeAperture::Result;

namespace {
StrainGauge gauge;
PrimeReference reference;
PrimeAperture aperture;
constexpr PrimeReference::Settings settings{2500, 350, 250, 3000, 20000, 30, 40, 1000};
uint32_t now = UINT32_MAX - 900;
uint64_t timeUs = uint64_t(now) * 1000;
uint32_t credit = 0;
uint16_t epoch = 0, session = 0;
RateBand band{420, 580, 400};
uint16_t driveRate = 500;
int16_t pressure = 600;
bool motionAdmitted = true;
unsigned qualified = 0, unqualified = 0, combined = 0, faults = 0, skippedEvents = 0;
uint8_t lastEvents = 0;
Result lastResult = Result::None;

// Scheduled demand fixture: 400 integer steps/mm, a 4us Timer0 tick.
// Fire the actual owner only on compare equality. No Timer1/XY physics,
// melt, interrupt latency or delivered material modeled here.
void advanceDriveMs() {
    for (unsigned i = 0; i < 250; ++i) {
        timeUs += 4;
        TCNT0 = uint8_t(timeUs / 4);
        if (armed() && TCNT0 == EXTRUDER_OCR)
            fire();
        // driveRate [um/s] * 400 steps/mm * 4us -> steps / 1e9.
        credit += uint32_t(driveRate) * 1600;
        if (credit >= UINT32_C(1000000000)) {
            credit -= UINT32_C(1000000000);
            assert(output.canAcceptBaseSteps(true, 1));
            output.addSteps(1);
        }
    }
}

void tick(bool suppressEvent = false) {
    advanceDriveMs();
    ++now;
    const auto oldStarts = oracleStarts;
    const auto oldPublications = oraclePublications;
    const auto oldRetries = oracleRetries;
    const auto oldConfirmations = oracleConfirmations;
    lastEvents = gauge.service(now);
    const uint8_t expected =
        (oldStarts != oracleStarts ? StrainGauge::Started : 0) |
        (oldPublications != oraclePublications ? StrainGauge::Published : 0) |
        (oldRetries != oracleRetries ? StrainGauge::Failed : 0) |
        (oldConfirmations != oracleConfirmations ? StrainGauge::Confirmed : 0);
    assert(lastEvents == expected);
    if (lastEvents & StrainGauge::Started)
        adc.nextResult = pressure;
    if (lastEvents == (StrainGauge::Published | StrainGauge::Started))
        ++combined;

    TimedPulseSnapshot snapshot{};
    const TimedPulseSnapshot* observation = nullptr;
    if (lastEvents & (StrainGauge::Started | StrainGauge::Published)) {
        // No simulated timer tick during the service/snapshot transaction.
        snapshot = {uint32_t(timeUs), uint32_t(timeUs), snap()};
        observation = &snapshot;
    }
    const uint8_t delivered = suppressEvent ? uint8_t(0) : lastEvents;
    if (suppressEvent && lastEvents) ++skippedEvents;
    lastResult = aperture.observe(gauge, now, delivered, observation, epoch,
                                  motionAdmitted, band);
    if (lastResult == Result::Fault) {
        ++faults;
        reference.invalidate();
    }
    if (lastResult == Result::Qualified) ++qualified;
    if (lastResult == Result::Unqualified) ++unqualified;
    reference.poll(gauge, now, session, motionAdmitted, lastResult == Result::Qualified);
}

void pump(unsigned ms) {
    for (unsigned i = 0; i < ms; ++i) tick();
}

void setBand(uint16_t rate, int16_t digits) {
    ++epoch;
    band = {uint16_t(rate - 80), uint16_t(rate + 80), 400};
    driveRate = rate;
    pressure = digits;
}

void begin() {
    reference.reset();
    aperture.reset();
    ++session;
    motionAdmitted = true;
    setBand(500, 600);
    pump(700);
    assert(reference.begin(gauge, now, session, settings));
}

void plateau(uint16_t rate, int16_t digits, State expected = State::Between) {
    setBand(rate, digits);
    assert(reference.startPlateau(now, rate));
    for (unsigned i = 0; i < 3100 && reference.state() == State::Measuring; ++i)
        tick();
    assert(reference.state() == expected);
}

void untilSettledStart() {
    const uint32_t start = now;
    for (unsigned i = 0; i < 1400; ++i) {
        tick();
        if (now - start > settings.settleMs && (lastEvents & StrainGauge::Started))
            return;
    }
    assert(false && "no eligible start event");
}

void untilRejected() {
    for (unsigned i = 0; i < 1800 && reference.state() != State::Rejected; ++i)
        tick();
    assert(reference.state() == State::Rejected && reference.knotCount() == 0);
    int16_t estimate = -17;
    assert(!reference.estimate(500, estimate) && estimate == -17);
}

void completeReference() {
    begin();
    const auto before = qualified;
    plateau(500, 600);
    plateau(1000, 1000);
    plateau(1500, 1600);
    plateau(500, 610, State::Ready);
    assert(reference.knotCount() == 3 && qualified >= before + 16);
    int16_t estimate{};
    assert(reference.estimate(1250, estimate) && estimate == 1300);
    assert(!reference.estimate(1501, estimate));
    assert(now < 10000); // real gauge millis and observer micros wrap
    std::puts("combined prime: three knots and repeated low-rate anchor PASS");

    // A real ADC failure revokes a sealed reference even when no further
    // measurement window is open.
    adc.disconnected = true;
    untilRejected();
    adc.disconnected = false;
}

void rejectCases() {
    begin();
    setBand(500, 600);
    assert(reference.startPlateau(now, 500));
    driveRate = 1000; // requested band unchanged; actual drive output differs
    untilRejected();

    begin();
    setBand(500, 600);
    assert(reference.startPlateau(now, 500));
    untilSettledStart();
    output.inhibit(ExtrusionOutput::Inhibit::Pressure);
    output.allow(ExtrusionOutput::Inhibit::Pressure);
    untilRejected(); // sticky invalidation, even with same end direction

    begin();
    setBand(500, 600);
    assert(reference.startPlateau(now, 500));
    untilSettledStart();
    ++epoch; tick(); --epoch; // deliberate transient epoch witness
    untilRejected();

    begin();
    setBand(500, 600);
    assert(reference.startPlateau(now, 500));
    untilSettledStart();
    motionAdmitted = false;
    tick();
    assert(reference.state() == State::Rejected);
    motionAdmitted = true;

    begin();
    setBand(500, 600);
    assert(reference.startPlateau(now, 500));
    untilSettledStart();
    assert(gauge.setZeroFromAverage(15));
    tick();
    assert(reference.state() == State::Rejected);
    gauge.clearZeroOffset();

    begin();
    setBand(500, 600);
    assert(reference.startPlateau(now, 500));
    untilSettledStart();
    const auto missing = skippedEvents;
    // Suppress events until the next publication. The gauge cache still
    // advances; an unqualified eligible sample must never become a knot.
    for (unsigned i = 0; i < 250 && reference.state() == State::Measuring; ++i)
        tick(true);
    assert(skippedEvents > missing && reference.state() == State::Rejected);

    begin();
    setBand(500, 600);
    assert(reference.startPlateau(now, 500));
    untilSettledStart();
    adc.stuckBusy = true; // accepted trigger, no illegal busy-at-idle fixture
    untilRejected();
    adc.stuckBusy = false;

    begin();
    setBand(500, 600);
    assert(reference.startPlateau(now, 500));
    pressure = 2800; // force ceiling checked even before settle
    untilRejected();
    std::puts("combined prime: rate/context/inhibit/zero/event/fault/ceiling rejects PASS");
}

void rateBoundaries() {
    const RateBand b{490, 510, 400};
    assert(rateInBand({25, 125000, 125000}, b));
    assert(!rateInBand({24, 125000, 125000}, b));
    assert(!rateInBand({26, 125000, 125000}, b));
    assert(!rateInBand({25, 120000, 130000}, b)); // uncertainty too wide
    assert(!rateInBand({25, 0, 125000}, b));
    assert(!rateInBand({25, 125000, 200001}, b));
    assert(!rateInBand({25, 125000, 125000}, {490, 510, 0}));
    unsigned arithmetic = 0;
    for (uint32_t s : {2u, 400u, 280u, 262142u})
        for (uint16_t n : {uint16_t(0), uint16_t(1), uint16_t(25), uint16_t(65535)})
            for (uint32_t lo : {1u, 125000u, 199900u, 200000u})
                for (uint32_t hi : {1u, 125000u, 199900u, 200000u})
                    for (uint16_t r : {uint16_t(1), uint16_t(420), uint16_t(580), uint16_t(65535)}) {
                        const RateBand bound{r, uint16_t(r + unsigned(r < 65535)), float(s)};
                        const PulseInterval interval{n, lo, hi};
                        const __uint128_t scaled = __uint128_t(n) * 1000000000;
                        const bool expected = n && lo <= hi
                            && scaled >= __uint128_t(bound.minimumUmPerSecond) * s * hi
                            && scaled <= __uint128_t(bound.maximumUmPerSecond) * s * lo;
                        assert(rateInBand(interval, bound) == expected);
                        ++arithmetic;
                    }
    std::printf("rate band integer bounds: %u exact wide-integer comparisons PASS\n", arithmetic);

    // Fractional calibration: rounding the configured steps/mm to an
    // integer can accept an out-of-band rate. The Q8 envelope must not.
    assert(!rateInBand({25,125000,125000}, {500,510,400.5f}));
    assert(rateInBand({25,125000,125000}, {499,500,400.5f}));
    assert(!rateInBand({25,125000,125000}, {500,510,400.001f}));
    assert(!rateInBand({25,125000,125000}, {490,500,399.999f}));
    assert(!rateInBand({25,125000,125000}, {490,510,-1}));
    assert(!rateInBand({25,125000,125000}, {490,510,262143}));
    assert(!rateInBand({25,125000,125000}, {490,510,std::numeric_limits<float>::quiet_NaN()}));
    assert(!rateInBand({25,125000,125000}, {490,510,std::numeric_limits<float>::infinity()}));
    unsigned fractional = 0, admitted = 0, conservative = 0;
    static_assert(std::numeric_limits<long double>::digits >= 64,
                  "independent exact binary32 product oracle requires 64-bit significand");
    for (float s : {0.00390625f,0.004f,0.01f,3.333f,5.25f,255.999f,256.0f,
                    279.999f,280.0f,280.123f,399.999f,400.0f,400.001f,400.5f,262141.75f,262142.0f})
        for (uint16_t n : {uint16_t(1),uint16_t(2),uint16_t(10),uint16_t(25),uint16_t(65535)})
            for (uint32_t lo : {1u,125000u,199900u,200000u})
                for (uint32_t hi : {1u,125000u,199900u,200000u})
                    for (uint16_t r : {uint16_t(1),uint16_t(499),uint16_t(500),uint16_t(1500),uint16_t(65535)}) {
                        if (lo > hi) continue;
                        const RateBand bound{r,uint16_t(r+unsigned(r<65535)),s};
                        assert(static_cast<long double>(bound.stepsFloorQ8) <= static_cast<long double>(s)*256);
                        assert(static_cast<long double>(bound.stepsCeilingQ8) >= static_cast<long double>(s)*256);
                        const long double scaled = static_cast<long double>(n)*1000000000;
                        const bool exact = scaled >= static_cast<long double>(r)*s*hi
                            && scaled <= static_cast<long double>(bound.maximumUmPerSecond)*s*lo;
                        const bool accepted = rateInBand({n,lo,hi},bound);
                        assert(!accepted || exact);
                        if (bound.stepsFloorQ8 == bound.stepsCeilingQ8) assert(accepted == exact);
                        admitted += accepted;
                        conservative += exact && !accepted;
                        ++fractional;
                    }
    assert(admitted && conservative);
    std::printf("fractional E calibration: %u exact-oracle cases, admitted=%u conservative-reject=%u PASS\n",
                fractional,admitted,conservative);

    // Equal average count can hide a burst or stop. This check is not a
    // stationarity proof; external continuous motion admission is mandatory.
    assert(rateInBand({25, 125000, 125000}, b));
}
} // namespace

int main() {
    rateBoundaries();
    adc.readyAt = now;
    gauge.begin(now);
    TCNT0 = uint8_t(timeUs / 4);
    output.setStepInterval(12);
    output.setAdvanceEnabled(false);
    output.resetDirection();
    completeReference();
    rejectCases();
    assert(combined && qualified && unqualified && faults);
    std::printf("Task0043 combined observation: qualified=%u unqualified=%u combined=%u faults=%u suppressed=%u edges=%lu PASS\n",
                qualified, unqualified, combined, faults, skippedEvents,
                static_cast<unsigned long>(edges));
}
