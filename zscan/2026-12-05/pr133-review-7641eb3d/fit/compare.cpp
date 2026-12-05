#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>

#include "base.h"
#undef PRESSURE_MEASUREMENT_H
#define PressureMeasurement CandidatePressureMeasurement
#include "head.h"

struct Outcome {
    int status, steps, loaded, free, calls;
    std::array<uint32_t, 4> floatBits;

    bool operator==(const Outcome& other) const {
        return status == other.status && steps == other.steps && loaded == other.loaded &&
               free == other.free && calls == other.calls && floatBits == other.floatBits;
    }
};

uint32_t asBits(float value) {
    uint32_t bits;
    static_assert(sizeof(bits) == sizeof(value), "replay needs binary32");
    std::memcpy(&bits, &value, sizeof(bits));
    return bits;
}

using Samples = std::array<int, 24>;

template<class Pressure>
Outcome fit(const Samples& z, const Samples& digits, int count) {
    using Trace = typename Pressure::ProbeTrace;
    Trace trace{};
    const auto epoch = trace.begin(0);
    for (int i = 0; i < count; ++i) {
        const auto value = static_cast<int16_t>(digits[i]);
        if (!trace.append(epoch, z[i], {uint32_t(2*i+1), uint32_t(2*i+2), uint16_t(i+1), value, value, value}))
            std::abort();
    }
    auto status = trace.beginFit(epoch);
    typename Trace::Fit result{};
    int calls = 0;
    while (status == Trace::FitStatus::Pending && calls < 64) {
        ++calls;
        status = trace.advanceFit(epoch, result);
    }
    if (status == Trace::FitStatus::Pending)
        std::abort();
    return {int(status), result.zSteps, result.loadedCount, result.freeCount, calls,
            {asBits(result.zUnroundedSteps), asBits(result.slopeDigitsPerStep),
             asBits(result.baselineDigits), asBits(result.residualSse)}};
}

int main() {
    std::mt19937 generator(0x13357);
    auto pick = [&](int low, int high) { return std::uniform_int_distribution<int>(low, high)(generator); };
    constexpr int cases = 100000;
    std::array<int, 10> byStatus{};
    for (int c = 0; c < cases; ++c) {
        const int count = pick(5, 24);
        const int mode = c % 10;
        Samples z{}, digits{};
        z[0] = pick(-32768, -256);
        if (mode >= 7)
            z[0] = -32768;
        for (int i = 1; i < count; ++i) {
            const int maxGap = mode >= 7 ? 32768 : 124;
            z[i] = pick(z[i-1] + 1, std::min(z[i-1] + maxGap, 32767 - (count-1-i)));
        }
        if (mode >= 7)
            z[count-1] = 32767;
        const int knot = pick(z[1], z[count-3]);
        const int plateau = pick(-30000, 30000);
        const int numerator = pick(1, 1000);
        const double slope = double(numerator) / pick(1, 110);
        for (int i = 0; i < count; ++i) {
            int value = plateau;
            if (mode == 0 || mode == 7)
                value = pick(-32768, 32767);
            if (mode == 1 || mode == 4)
                value += int(slope * (z[i] - z[0]));
            if (mode == 2 || mode == 3 || mode == 6 || mode == 8 || mode == 9)
                value -= int(slope * std::max(knot - z[i], 0));
            if (mode == 3 || mode == 4 || mode == 6 || mode == 9)
                value += pick(-15, 15);
            digits[i] = std::clamp(value, -32768, 32767);
        }
        const Outcome base = fit<PressureMeasurement>(z, digits, count);
        const Outcome head = fit<CandidatePressureMeasurement>(z, digits, count);
        if (!(base == head)) {
            std::printf("mismatch at case %d\n", c);
            return 1;
        }
        ++byStatus.at(head.status);
    }
    std::printf("all %d matched, Ready=%d NoKink=%d Unsupported=%d Unstable=%d\n",
                cases, byStatus[1], byStatus[4], byStatus[5], byStatus[6]);
}
