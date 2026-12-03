#include "PressureMeasurement.h"
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <iomanip>
#include <string>

using Drift = PressureMeasurement::Drift;
using DS = Drift::DriftState;
using Trace = PressureMeasurement::ProbeTrace;
using FS = Trace::FitStatus;
static_assert(unsigned(FS::Incomplete) == 0 && unsigned(FS::Ready) == 1 &&
              unsigned(FS::Invalid) == 2 && unsigned(FS::Overflow) == 3 &&
              unsigned(FS::NoKink) == 4 && unsigned(FS::Unsupported) == 5 &&
              unsigned(FS::Unstable) == 6 && unsigned(FS::OutOfRange) == 7,
              "Internal fit diagnostic mapping changed");

static const char* statusName(FS status) {
    switch (status) {
    case FS::Incomplete: return "Incomplete";
    case FS::Ready: return "Ready";
    case FS::Invalid: return "Invalid";
    case FS::Overflow: return "Overflow";
    case FS::NoKink: return "NoKink";
    case FS::Unsupported: return "Unsupported";
    case FS::Unstable: return "Unstable";
    case FS::OutOfRange: return "OutOfRange";
    }
    assert(false);
    return "Unknown";
}

static PressureMeasurement::Window window(uint32_t t, uint16_t sequence, int16_t digits) {
    return {t, t + 125, sequence, digits, digits, digits};
}

template<class Signal>
static void feed(Drift& drift, uint32_t& now, uint16_t& sequence, unsigned count, Signal signal) {
    for (unsigned i = 0; i < count; ++i) {
        drift.record(now, now + 125, ++sequence, signal(i));
        now += 125;
    }
}

static void testWindows() {
    PressureMeasurement measurement;
    measurement.begin({2, 1, 5}, 0);
    assert(measurement.record(1, 10, 0, 1));
    assert(measurement.record(11, 20, 20, 2));
    assert(measurement.result() == PressureMeasurement::Result::Pending);
    assert(measurement.allMinimum() == 0 && measurement.allMaximum() == 20);
    assert(!measurement.record(21, 30, -30000, 3));
    assert(measurement.record(121, 130, 7, 4));
    assert(measurement.record(131, 140, 8, 5));
    assert(measurement.result() == PressureMeasurement::Result::Stable);
    const auto w = measurement.window();
    assert(w.firstStartedAtMs == 121 && w.lastReadAtMs == 140 && w.lastSequence == 5);
    assert(w.mean == 7 && w.minimum == 7 && w.maximum == 8);
    assert(measurement.allMinimum() == 0 && measurement.allMaximum() == 20);
    measurement.reset();
    assert(measurement.allMaximum() == 20);
    measurement.begin({1, 0, 1}, 150);
    assert(measurement.allMinimum() == INT16_MAX && measurement.allMaximum() == INT16_MIN);
    assert(measurement.record(151, 200, -2, 6));
    assert(measurement.average() == -2 && measurement.allMinimum() == -2);
}

static void testDrift() {
    Drift d;
    uint32_t now = 100;
    uint16_t sequence = 0;
    d.begin(now);
    feed(d, now, sequence, 72, [](unsigned i) { return int16_t(650 + int(i % 3) - 1); });
    assert(d.state(now) != DS::Stable);
    feed(d, now, sequence, 16, [](unsigned i) { return int16_t(650 + int(i % 3) - 1); });
    assert(d.state(now) == DS::Stable);
    assert(std::abs(d.mean() - 650) <= 1 && std::abs(d.slopeMilliDigitsPerSecond()) <= 500);
    const auto count = sequence;
    assert(d.record(now - 125, now, count, 649) == DS::Stable); // Exact duplicate.
    assert(d.state(now + 751) == DS::Collecting);
    d.record(now, now + 125, ++sequence, 900); // Revoke on the first new outlier.
    assert(d.state(now + 125) == DS::Drifting);

    for (int rate : {3, 5, -3, -5}) {
        now = 0; sequence = 0; d.begin(now);
        feed(d, now, sequence, 160, [rate](unsigned i) { return int16_t(-130 + rate * int(i) / 8); });
        assert(d.state(now) == DS::Drifting);
        assert(std::abs(d.slopeMilliDigitsPerSecond()) > 500);
    }
    // Many samples and equal endpoint/mean values do not hide oscillation.
    now = 0; sequence = 0; d.begin(now);
    feed(d, now, sequence, 160, [](unsigned i) {
        const int16_t values[] = {650, 658, 650, 642}; return values[i % 4];
    });
    assert(d.state(now) == DS::Drifting);

    // Owner-like exponential relaxation: no prediction, only recent evidence.
    now = 0; sequence = 0; d.begin(now);
    unsigned firstStable = 0;
    for (unsigned i = 0; i < 3200; ++i) {
        const int16_t value = int16_t(std::lround(650 - 780 * std::exp(-double(i) / 720)));
        d.record(now, now + 125, ++sequence, value);
        now += 125;
        if (d.state(now) == DS::Stable && !firstStable) firstStable = now;
        if (now < 200000) assert(d.state(now) != DS::Stable);
    }
    assert(firstStable >= 200000 && firstStable < 400000);

    // Sequence and uint32 clock wrap preserve a valid chronological interval.
    now = 0xfffff000U; sequence = 65500; d.begin(now);
    feed(d, now, sequence, 96, [](unsigned) { return int16_t(-500); });
    assert(d.state(now) == DS::Stable && d.mean() == -500);
    now += 1000;
    feed(d, now, sequence, 1, [](unsigned) { return int16_t(-500); });
    assert(d.state(now) == DS::Collecting);
    feed(d, now, sequence, 88, [](unsigned) { return int16_t(-500); });
    assert(d.state(now) == DS::Stable);
    sequence += 2;
    feed(d, now, sequence, 1, [](unsigned) { return int16_t(-500); });
    assert(d.state(now) == DS::Collecting);
    const uint32_t staleStart = now - 125, staleRead = now;
    assert(d.record(staleStart, staleRead, sequence, -499) == DS::Invalid);
    d.begin(now);
    assert(d.record(now, now - 1, ++sequence, 0) == DS::Invalid);
    d.begin(now);
    assert(d.record(now - 125, now, ++sequence, 0) == DS::Collecting);
}

static void testTrace() {
    Trace trace;
    for (int offset : {-30000, 0, 30000}) {
        for (int baseline : {-4000, 650}) {
            uint16_t epoch = trace.begin(0);
            uint16_t seq = 65530;
            for (int i = 0; i < 7; ++i) {
                const int z = -300 + 50 * i;
                const int value = baseline - int(std::fmax(0, -123.25 - z) * 16);
                assert(trace.append(epoch, z + offset, window(250U * i, ++seq, value)));
            }
            Trace::Fit fit{};
            assert(trace.fit(epoch, fit) == FS::Ready);
            assert(std::fabs(fit.zUnroundedSteps - (-123.25 + offset)) < 0.01f);
            assert(fit.zSteps == -123 + offset);
            assert(std::fabs(fit.slopeDigitsPerStep - 16) < 0.001f);
            assert(std::fabs(fit.baselineDigits - baseline) < 0.001f);
            assert(fit.freeCount == 3 && fit.loadedCount == 4);
            assert(fit.residualSse < 0.0001f);
        }
    }
    uint16_t epoch = trace.begin(0);
    Trace::Fit fit{};
    for (int i = 0; i < 6; ++i)
        assert(trace.append(epoch, i, window(i * 250, i, int16_t(100 + i * 10))));
    assert(trace.fit(epoch, fit) == FS::NoKink); // Fully loaded affine data.
    epoch = trace.begin(0);
    for (int i = 0; i < 6; ++i)
        assert(trace.append(epoch, i, window(i * 250, i, 650)));
    assert(trace.fit(epoch, fit) == FS::NoKink);
    epoch = trace.begin(0);
    for (int i = 0; i < 6; ++i)
        assert(trace.append(epoch, i, window(i * 250, i, int16_t(i < 3 ? 100 - i * 10 : 80))));
    assert(trace.fit(epoch, fit) == FS::NoKink); // Tensile wrong orientation.
    const uint16_t oldEpoch = epoch;
    epoch = trace.begin(0);
    assert(trace.fit(oldEpoch, fit) == FS::Invalid);
    assert(trace.fit(epoch, fit) == FS::Incomplete);
    assert(!trace.append(oldEpoch, 0, window(0, 1, 0)));
    assert(trace.status() == FS::Invalid);
    epoch = trace.begin(0);
    assert(trace.append(epoch, 0, window(0, 1, 0)));
    assert(!trace.append(epoch, 0, window(250, 2, 0)));
    epoch = trace.begin(0);
    assert(trace.append(epoch, 0, window(0, 1, 0)));
    assert(!trace.append(epoch, 1, window(250, 1, 0)));
    epoch = trace.begin(0);
    assert(!trace.append(epoch, 32768, window(0, 1, 0)));
    assert(trace.status() == FS::OutOfRange);
    epoch = trace.begin(0);
    assert(!trace.append(epoch, 0, window(60000, 1, 0)));
    epoch = trace.begin(0xfffff000U);
    for (unsigned i = 0; i < Trace::capacity; ++i)
        assert(trace.append(epoch, i, window(0xfffff000U + i * 250, 65530 + i, 0)));
    assert(trace.count() == Trace::capacity);
    assert(!trace.append(epoch, Trace::capacity, window(0xfffff000U + Trace::capacity * 250, 20, 0)));
    assert(trace.status() == FS::Overflow && trace.count() == Trace::capacity);
}

int main(int argc, char** argv) {
    if (argc > 1 && std::string(argv[1]) == "fit") {
        unsigned count;
        while (std::cin >> count) {
            Trace trace;
            const auto epoch = trace.begin(0);
            for (unsigned i = 0; i < count; ++i) {
                int z, value; std::cin >> z >> value;
                assert(trace.append(epoch, z, window(i * 250, i, value)));
            }
            Trace::Fit fit{};
            const auto status = trace.fit(epoch, fit);
            std::cout << statusName(status) << ' ' << std::setprecision(10)
                << fit.zUnroundedSteps << ' ' << fit.baselineDigits << ' '
                << fit.slopeDigitsPerStep << ' ' << fit.residualSse << '\n';
        }
        return 0;
    }
    testWindows(); testDrift(); testTrace();
    std::cout << "pressure analysis: windows, drift, chronology, curve and finite capacity passed\n"
              << "host sizes: window=" << sizeof(PressureMeasurement) << " drift=" << sizeof(Drift)
              << " trace=" << sizeof(Trace) << '\n';
}
