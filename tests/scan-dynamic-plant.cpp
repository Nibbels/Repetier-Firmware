// Independent analytic/properties checks for the research plant and ADC.
#include "scan-dynamic-plant.h"
#include <cstdio>

using ScanDynamic::Aperture;
using ScanDynamic::Config;
using ScanDynamic::Plant;

static void near(double got, double expected, double tolerance = 1e-9) {
    if (std::abs(got - expected) > tolerance * (1.0 + std::abs(expected))) {
        std::fprintf(stderr, "got %.17g expected %.17g\n", got, expected);
        assert(false);
    }
}

static void apertureChecks() {
    Config c;
    c.noContact = true;
    c.baselineDigits = -17.4;
    Plant constant(c, 10, 0);
    Aperture adc;
    adc.start(constant, 125);
    adc.advance(constant, 124);
    assert(adc.active() && !adc.ready());
    adc.advance(constant, 1);
    assert(!adc.active() && adc.ready() && adc.result() == -17 && !adc.saturated());
    near(adc.unquantized(), -17.4);

    c.baselineDigits = 0;
    c.driftDigitsPerSecond = 1000;
    Plant ramp(c, 0, 0), snapRamp(c, 0, 0);
    Aperture average, snapshot;
    average.start(ramp, 125);
    snapshot.start(snapRamp, 125, true);
    average.advance(ramp, 50);
    average.advance(ramp, 100); // Conversion ends at 125; plant goes to 150.
    snapshot.advance(snapRamp, 150);
    near(average.unquantized(), 62.5);
    near(snapshot.unquantized(), 0);
    assert(average.result() == 63 && snapshot.result() == 0);
    near(ramp.timeMs(), 150);
    near(ramp.signal(), 150);
    average.advance(ramp, 500); // Late reads cannot include later input.
    near(average.unquantized(), 62.5);
    assert(average.result() == 63 && average.ready());
    near(ramp.timeMs(), 650);

    c.driftDigitsPerSecond = 0;
    c.pulseAmplitude = 100;
    c.pulseStartMs = 25;
    c.pulseDurationMs = 50;
    Plant pulse(c, 0, 0), snapPulse(c, 0, 0);
    average.start(pulse, 125);
    snapshot.start(snapPulse, 125, true);
    average.advance(pulse, 125);
    snapshot.advance(snapPulse, 125);
    near(average.unquantized(), 40);
    assert(average.result() == 40 && snapshot.result() == 0);
    Plant pulseEdges(c, 0, 0);
    near(pulseEdges.elapse(25), 0);
    near(pulseEdges.signal(), 100);
    near(pulseEdges.elapse(50), 5000);
    near(pulseEdges.signal(), 0);

    c.pulseAmplitude = 0;
    c.waveAmplitude = 20;
    c.wavePeriodMs = 400;
    Plant wave(c, 0, 0);
    average.start(wave, 100);
    average.advance(wave, 100);
    near(average.unquantized(), 40 / std::acos(-1.0));
    near(wave.signal(), 20);
    average.start(wave, 400);
    average.advance(wave, 400);
    near(average.unquantized(), 0);

    c.waveAmplitude = 0;
    for (double value : {70000.0, -70000.0, 32767.4, 32767.5, 32767.6, -32768.4, -32768.5, -32768.6}) {
        c.baselineDigits = value;
        Plant rail(c, 0, 0);
        average.start(rail, 125);
        average.advance(rail, 125);
        near(average.unquantized(), value);
        const bool clips = value >= 32767.5 || value <= -32768.5;
        assert(average.saturated() == clips);
        if (value > 0)
            assert(average.result() == 32767);
        else
            assert(average.result() == -32768);
    }
}

static void noiseChecks() {
    Config c;
    c.noContact = true;
    c.noiseAmplitude = 13;
    c.noiseBinMs = 17.5;
    c.seed = 123456;
    Plant whole(c, 0, 0), parts(c, 0, 0);
    const double area = whole.elapse(333.25);
    double partitioned = 0;
    for (double span : {17.5, 0.25, 82.25, 100.0, 133.25})
        partitioned += parts.elapse(span);
    near(partitioned, area);
    near(parts.signal(), whole.signal());
    for (int i = 0; i < 100; ++i) {
        assert(std::abs(parts.signal()) <= c.noiseAmplitude);
        parts.elapse(7.5);
    }
    ++c.seed;
    Plant anotherSeed(c, 0, 0);
    assert(std::abs(anotherSeed.elapse(333.25) - area) > 1e-6);

    // Same physical waveform regardless of how many ADC requests consume it.
    Plant one(c, 0, 0), two(c, 0, 0);
    Aperture a, b;
    a.start(one, 250);
    a.advance(one, 250);
    b.start(two, 125);
    b.advance(two, 125);
    const double first = b.unquantized();
    b.start(two, 125);
    b.advance(two, 125);
    near(a.unquantized(), (first + b.unquantized()) * 0.5);
}

static void mechanicalChecks() {
    Config c;
    c.stiffnessDigitsPerUm = 100;
    c.polarity = 1;
    c.tauMs = 100;
    for (double fraction : {0.25, 0.5, 1.0}) {
        c.relaxedFraction = fraction;
        Plant p(c, 20, 0);
        p.moveTo(-4);
        near(p.force(), 400); // Equal instantaneous stiffness across controls.
    }
    c.relaxedFraction = 0.25;
    Plant p(c, 20, 0);
    p.moveTo(-4);
    near(p.peakForce(), 400);
    near(p.elapse(100), 10000 + 30000 * (1 - std::exp(-1.0)));
    near(p.force(), 100 + 300 * std::exp(-1.0));
    near(p.freeSurface(), -3 * (1 - std::exp(-1.0)));
    near(p.peakForce(), 400);

    // Free recovery keeps memory and uses 400 ms here, not the 100-ms
    // fixed-strain relaxation time. No tensile force after separation.
    p.moveTo(20);
    const double freeBefore = p.freeSurface();
    assert(freeBefore < 0 && p.force() == 0);
    near(p.elapse(100), 0);
    near(p.freeSurface(), freeBefore * std::exp(-0.25));
    assert(p.force() == 0);

    // At a held partial withdrawal the free surface can recover into contact.
    Plant recontact(c, 20, 0);
    recontact.moveTo(-4);
    recontact.elapse(100);
    const double freeDeformation = -recontact.freeSurface();
    recontact.moveTo(-1.5);
    assert(recontact.force() == 0);
    const double crossing = 400 * std::log(freeDeformation / 1.5);
    near(recontact.elapse(crossing - 0.1), 0);
    assert(recontact.force() == 0);
    assert(recontact.elapse(0.2) > 0 && recontact.force() > 0);
    recontact.elapse(10000);
    near(recontact.force(), 37.5);

    // Integration is invariant to ADC/foreground subdivision, including a
    // zero-force recovery/recontact event inside the exposure.
    Plant once(c, 20, 0), many(c, 20, 0);
    once.moveTo(-4);
    many.moveTo(-4);
    once.elapse(100);
    many.elapse(100);
    once.moveTo(-1.5);
    many.moveTo(-1.5);
    const double oneArea = once.elapse(300);
    double manyArea = 0;
    for (int i = 0; i < 600; ++i)
        manyArea += many.elapse(0.5);
    near(manyArea, oneArea);
    near(many.force(), once.force());
    near(many.freeSurface(), once.freeSurface());
    near(many.peakForce(), once.peakForce());

    // History-free elastic control, fractional truth and signed digit output.
    c.relaxedFraction = 1;
    c.polarity = -1;
    Plant elastic(c, 10, 0.125);
    elastic.moveTo(0);
    near(elastic.force(), 12.5);
    near(elastic.elapse(125), -1562.5);
    near(elastic.freeSurface(), 0.125);
    elastic.moveTo(1);
    near(elastic.force(), 0);
    near(elastic.signal(), 0);
    near(elastic.peakForce(), 12.5);

    c.noContact = true;
    Plant noContact(c, -100, 0);
    near(noContact.force(), 0);
    near(noContact.elapse(100), 0);
    near(noContact.peakForce(), 0);
}

static void backlashChecks() {
    Config c;
    c.backlashUm = 10;
    Plant p(c, 0, -100), subdivided(c, 0, -100);
    near(p.actualZ(), 0); // Explicit mid-play initial state.
    p.moveTo(20);
    for (double command : {2.0, 7.0, 13.0, 20.0})
        subdivided.moveTo(command);
    near(p.actualZ(), 15);
    near(subdivided.actualZ(), p.actualZ());
    for (int repeat = 0; repeat < 5; ++repeat) {
        p.moveTo(18);
        p.moveTo(20);
        near(p.actualZ(), 15); // No repeated artificial loss per reversal.
    }
    p.moveTo(10);
    near(p.actualZ(), 15);
    p.moveTo(9);
    near(p.actualZ(), 14);
    p.moveTo(10);
    near(p.actualZ(), 14);
    p.moveTo(19);
    near(p.actualZ(), 14);
    p.moveTo(20);
    near(p.actualZ(), 15);
    p.moveTo(-20);
    for (double command : {15.0, 0.0, -5.0, -20.0})
        subdivided.moveTo(command);
    near(subdivided.actualZ(), p.actualZ());
    near(p.actualZ(), -15);
}

int main() {
    apertureChecks();
    noiseChecks();
    mechanicalChecks();
    backlashChecks();
    std::puts("Dynamic plant: aperture, unilateral SLS, recovery, play, time-noise and rail checks passed");
}
