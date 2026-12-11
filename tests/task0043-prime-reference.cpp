#include <cassert>
#include <cstdint>
#include <cstdio>
#include <vector>
#include "strain-gauge-device.h"
#include "PrintJob.h"
#include "../research/task0043/PrimeReference.h"

using SenseOffsetResearch::FreshCursor;
using SenseOffsetResearch::PrimeReference;
using State = PrimeReference::State;
using Delivery = FreshCursor::Result;
using Availability = StrainGauge::Availability;

namespace {
StrainGauge gauge;
uint32_t now = UINT32_MAX - 900;
constexpr uint16_t context = 11;
constexpr PrimeReference::Settings settings{2500, 350, 250, 3000, 20000, 30, 40, 1000};

void tick(int16_t value) {
    ++now;
    const auto triggers = adc.triggers.size();
    gauge.service(now);
    if (adc.triggers.size() != triggers)
        adc.nextResult = value;
}

void stable(int16_t value, unsigned ms = 500) {
    for (unsigned i = 0; i < ms; ++i)
        tick(value);
    StrainGauge::Sample sample{};
    assert(gauge.latest(now, sample) == Availability::Ready);
    assert(sample.rawDigits == value);
}

void pump(PrimeReference& ref, int16_t value, unsigned ms, uint16_t epoch = context,
          bool admitted = true) {
    for (unsigned i = 0; i < ms; ++i) {
        tick(value);
        ref.poll(gauge, now, epoch, admitted, true);
    }
}

void plateau(PrimeReference& ref, uint16_t rate, int16_t value,
             State expected = State::Between) {
    assert(ref.startPlateau(now, rate));
    // Drive the real acquisition state machine through completion.
    for (unsigned i = 0; i < 3100 && ref.state() == State::Measuring; ++i) {
        tick(value);
        ref.poll(gauge, now, context, true, true);
    }
    assert(ref.state() == expected);
}

void begin(PrimeReference& ref, int16_t value = 600) {
    stable(value);
    assert(ref.begin(gauge, now, context, settings));
}

void completeReference() {
    PrimeReference ref;
    begin(ref);
    int16_t estimate = -17;
    assert(!ref.estimate(500, estimate) && estimate == -17);
    assert(ref.startPlateau(now, 500));
    // No new ADC conversion: arbitrarily many foreground reads do not count.
    for (unsigned i = 0; i < 1000; ++i)
        assert(ref.poll(gauge, now, context, true, true) == State::Measuring);
    assert(ref.knotCount() == 0);
    pump(ref, 600, 1100);
    assert(ref.state() == State::Between && ref.knotCount() == 1);
    // Started before the next rate's settle boundary: must not enter its window.
    plateau(ref, 1000, 1000);
    plateau(ref, 1500, 1600);
    assert(!ref.estimate(1000, estimate));
    plateau(ref, 500, 610, State::Ready);
    assert(ref.knotCount() == 3);
    const uint16_t rates[]{500, 750, 1000, 1250, 1500};
    const int16_t expected[]{600, 800, 1000, 1300, 1600};
    for (unsigned i = 0; i < 5; ++i)
        assert(ref.estimate(rates[i], estimate) && estimate == expected[i]);
    assert(!ref.estimate(499, estimate) && !ref.estimate(1501, estimate));
    assert(ref.poll(gauge, now, context + 1, false, true) == State::Rejected);
    assert(!ref.estimate(1000, estimate) && ref.knotCount() == 0);
    // The initial clock was near UINT32_MAX and crossed it during this session.
    assert(now < 10000);
}

void rejectCases() {
    PrimeReference ref;
    begin(ref);
    assert(ref.startPlateau(now, 500));
    pump(ref, 600, 350, context, false);
    assert(ref.state() == State::Rejected);
    begin(ref);
    assert(ref.startPlateau(now, 500));
    pump(ref, 2600, 350);
    assert(ref.state() == State::Rejected); // high sample even before settling
    begin(ref);
    assert(ref.startPlateau(now, 500));
    assert(gauge.setZeroFromAverage(15));
    assert(ref.poll(gauge, now, context, true, true) == State::Rejected);
    gauge.clearZeroOffset();
    begin(ref);
    plateau(ref, 500, 800);
    plateau(ref, 1000, 600, State::Rejected); // decreasing force
    begin(ref);
    plateau(ref, 500, 600);
    assert(!ref.startPlateau(now, 2000)); // unsupported large interpolation interval
    begin(ref);
    plateau(ref, 500, 600);
    plateau(ref, 1000, 1000);
    plateau(ref, 500, 700, State::Rejected); // repeated anchor disagrees
    begin(ref);
    assert(ref.startPlateau(now, 500));
    // Do not turn a nonstationary plateau into a useful knot.
    for (unsigned i = 0; i < 3200 && ref.state() == State::Measuring; ++i) {
        tick((i / 125) % 2 ? 600 : 900);
        ref.poll(gauge, now, context, true, true);
    }
    assert(ref.state() == State::Rejected);
    begin(ref);
    assert(ref.startPlateau(now, 500));
    adc.disconnected = true;
    pump(ref, 600, 350);
    assert(ref.state() == State::Rejected);
    adc.disconnected = false;
    stable(600, 700);

    // Signed knots and interpolation: no accidental unsigned arithmetic.
    begin(ref, -600);
    plateau(ref, 500, -600);
    plateau(ref, 1000, -1000);
    plateau(ref, 500, -600, State::Ready);
    int16_t v = 0;
    assert(ref.estimate(750, v) && v == -800);
    ref.reset();
    assert(ref.state() == State::Idle && !ref.estimate(750, v));
}

void lossWitness() {
    PrimeReference ref;
    begin(ref);
    assert(ref.startPlateau(now, 500));
    StrainGauge::Sample first{}, latest{}, old{};
    assert(gauge.latest(now, first) == Availability::Ready);
    // Several publications during an unserviced consumer interval: an
    // over-ceiling sample can be followed by an ordinary one.
    stable(2800, 500);
    stable(600, 500);
    assert(gauge.latest(now, latest) == Availability::Ready);
    assert(uint16_t(latest.sequence - first.sequence) > 1);
    bool priorHigh = false;
    for (uint8_t age = 1; age < StrainGauge::historyCapacity && gauge.history(age, old); ++age)
        priorHigh = priorHigh || old.rawDigits == 2800;
    assert(priorHigh && latest.rawDigits == 600);
    assert(ref.poll(gauge, now, context, true, true) == State::Rejected);
    std::puts("latest-only loss: recovered high raw witness in ring; learning rejected");

    // A real bus fault can be followed by an adjacent published sequence.
    // This negative control deliberately uses a loose gap bound to show
    // that the raw ring and adjacent sequence alone are not a fault epoch.
    FreshCursor cursor;
    assert(cursor.arm(gauge, now));
    assert(gauge.latest(now, first) == Availability::Ready);
    adc.disconnected = true;
    bool fault = false;
    for (unsigned i = 0; i < 400; ++i) {
        tick(600);
        if (gauge.latest(now, latest) == Availability::Fault) {
            fault = true;
            break;
        }
    }
    assert(fault);
    adc.disconnected = false;
    bool recovered = false;
    for (unsigned i = 0; i < 700; ++i) {
        tick(600);
        if (gauge.latest(now, latest) == Availability::Ready) {
            recovered = true;
            break;
        }
    }
    assert(recovered && uint16_t(latest.sequence - first.sequence) == 1);
    assert(cursor.poll(gauge, now, 5000, old) == Delivery::Fresh);
    std::puts("negative control: an unobserved fault can retain adjacent sequences");
}

void observerDeadline() {
    stable(600);
    FreshCursor cursor;
    StrainGauge::Sample s{}, latest{};
    assert(cursor.arm(gauge, now));
    // Change to a slow acquisition rate while the consumer requires 8Hz-like
    // progress. The driver may still legitimately report Ready for old data.
    gauge.setSampleRateHz(1);
    // Let the already-started conversion finish first.
    Delivery d;
    do {
        tick(600);
        d = cursor.poll(gauge, now, 350, s);
    } while (d == Delivery::Repeat);
    assert(d == Delivery::Fresh);
    const uint32_t previousRead = s.readAtMs;
    for (unsigned i = 0; i < 351; ++i)
        tick(600);
    assert(now - previousRead == 351);
    assert(gauge.latest(now, latest) == Availability::Ready);
    assert(latest.sequence == s.sequence);
    assert(cursor.poll(gauge, now, 350, s) == Delivery::Gap);
    // A detected discontinuity is latched. New data is not authority.
    gauge.setSampleRateHz(8);
    stable(600, 700);
    assert(cursor.poll(gauge, now, 350, s) == Delivery::Unavailable);
    assert(cursor.arm(gauge, now));
    assert(cursor.poll(gauge, now, 350, s) == Delivery::Repeat);
    std::puts("observer deadline and explicit rearm PASS");
}

void wrapWitness() {
    StrainGauge::Sample s{};
    assert(gauge.latest(now, s) == Availability::Ready);
    // Use real uint16 publication counter wrap, not a synthetic Sample.
    while (s.sequence != 65534) {
        tick(600);
        assert(gauge.latest(now, s) == Availability::Ready);
    }
    FreshCursor cursor;
    assert(cursor.arm(gauge, now));
    for (uint16_t expected : {uint16_t(65535), uint16_t(0), uint16_t(1)}) {
        Delivery d;
        do {
            tick(600);
            d = cursor.poll(gauge, now, 350, s);
        } while (d == Delivery::Repeat);
        assert(d == Delivery::Fresh && s.sequence == expected);
        assert(cursor.poll(gauge, now, 350, s) == Delivery::Repeat);
    }
    std::puts("actual gauge uint32 time and uint16 sequence wrap PASS");
}

// A sealed numerical reference does not own job or command admission.
// Exercise actual PrintJob transitions with no intervening ADC service.
// The raw collector results are negative controls, not proposed behavior.
void referenceLifetime() {
    for (unsigned scenario = 0; scenario < 6; ++scenario) {
        PrintJob job;
        job.admitPrintMotion();
        assert(job.isPrinting() && !job.commandsBlocked());
        PrimeReference ref;
        begin(ref);
        plateau(ref, 500, 600);
        plateau(ref, 1000, 1000);
        plateau(ref, 500, 610, State::Ready);
        StrainGauge::Sample before{}, after{};
        assert(gauge.latest(now, before) == Availability::Ready);
        int16_t estimate = -17;
        assert(ref.estimate(750, estimate) && estimate == 800);
        // No service or epoch update between the lifecycle events and
        // the attempted consumer read. PrintJob owns the real phase/latch.
        switch (scenario) {
        case 0:
            assert(job.beginStop() && job.stopBraking());
            assert(job.finishStop(now));
            break;
        case 1:
            assert(job.beginMotionEmergency() && job.motionEmergencyPending());
            break;
        case 2:
            assert(job.beginMotionEmergency() && job.finishMotionEmergency());
            assert(!job.motionEmergencyPending() && job.emergencyLocked());
            break;
        case 3:
            assert(job.beginTransportEmergency() && job.transportEmergency());
            break;
        case 4:
            assert(job.beginThermalEmergency() && job.thermalEmergency());
            break;
        case 5:
            job.finishPrintMotion();
            assert(job.isIdle());
            job.admitPrintMotion();
            break;
        default: assert(false);
        }
        assert(job.isPrinting() == (scenario == 5));
        assert(job.commandsBlocked() == (scenario != 5));
        assert(gauge.latest(now, after) == Availability::Ready);
        assert(after.sequence == before.sequence && after.readAtMs == before.readAtMs);
        // The Ready state has no job identity. A false plateau-admission
        // flag is intentionally not an invalidation of an already sealed
        // curve. Neither calling poll nor checking only isPrinting can
        // stand in for the lifecycle owner.
        assert(ref.poll(gauge, now, context, false, false) == State::Ready);
        assert(ref.estimate(750, estimate) && estimate == 800);
        ref.invalidate(); // explicit owner notification, simulated here
        estimate = -17;
        assert(ref.state() == State::Rejected && ref.knotCount() == 0);
        assert(!ref.estimate(750, estimate) && estimate == -17);
        pump(ref, 600, 500);
        assert(ref.state() == State::Rejected);
        assert(!ref.estimate(750, estimate) && estimate == -17);
    }
    std::puts("Task0043 reference lifetime: 6 job-owner transitions, stale-ready negative controls, explicit revoke PASS");
}

#include "task0043-completion-lifetime.inc"
void completionReferenceLifetime() {
    unsigned retained=0,revoked=0;
    for(unsigned scenario=0;scenario<7;++scenario) {
        PrintJob job;job.admitPrintMotion();
        PrimeReference ref;
        begin(ref);
        plateau(ref,500,600);
        plateau(ref,1000,1000);
        plateau(ref,500,610,State::Ready);
        StrainGauge::Sample before{},after{};
        assert(gauge.latest(now,before)==Availability::Ready);
        task0043CompletionTransition(job,scenario);
        assert(gauge.latest(now,after)==Availability::Ready);
        assert(after.sequence==before.sequence&&after.startedAtMs==before.startedAtMs
            &&after.readAtMs==before.readAtMs&&after.rawDigits==before.rawDigits);
        int16_t estimate=-17;
        // Numerical readiness alone cannot witness the job transition.
        assert(ref.poll(gauge,now,context,false,false)==State::Ready);
        assert(ref.estimate(750,estimate)&&estimate==800);
        // Supplied owner notification, not a shipping hook. Preserve
        // the sealed curve for the admitted tail or failed completion
        // only; motion/aperture admission remains a separate requirement.
        const bool keep=scenario<2;
        if(!keep)ref.invalidate();
        estimate=-17;
        assert(ref.estimate(750,estimate)==keep);
        assert(estimate==(keep?800:-17));
        assert(ref.knotCount()==(keep?2:0));
        pump(ref,600,500);
        estimate=-17;
        assert(ref.estimate(750,estimate)==keep);
        assert(estimate==(keep?800:-17));
        retained+=keep;revoked+=!keep;
    }
    assert(retained==2&&revoked==5);
    std::puts("Task0043 CU051 completion reference: 7 owner transitions, retained tail=2 revoked=5 PASS");
}
} // namespace

int main() {
    // The fixture uses signed wrap-safe readyAt comparisons. Initialize
    // its pre-existing conversion at the same epoch as our near-wrap clock.
    adc.readyAt = now;
    gauge.begin(now);
    adc.conversionMs = 125;
    completeReference();
    rejectCases();
    lossWitness();
    observerDeadline();
    wrapWitness();
    std::printf("Task0043 FWS1 actual StrainGauge and PressureMeasurement PASS; host sizes cursor=%zu reference=%zu\n",
                sizeof(FreshCursor), sizeof(PrimeReference));
    referenceLifetime();
    completionReferenceLifetime();
}
