#include "BedMeshProfile.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <limits>
#include <initializer_list>

using namespace BedMeshProfile;

int main() {
    // Existing scan heights are signed16. The admitted Z resolution is at
    // least 62/5 steps/mm, and strictly below 65536. Probe the full old
    // height range at representative endpoints and ordinary calibrations.
    unsigned roundTrips = 0;
    const float resolutions[] = {12.4f, 20.0f, 100.0f, 1000.0f, 1279.8f, 1280.0f,
                                 1280.2f, 8000.0f, 20000.0f, 50000.0f, 65535.996f};
    for (float resolution : resolutions) {
        for (int32_t steps = -32768; steps <= 32766; ++steps) {
            int32_t fine, back;
            assert(stepsToFine(steps, resolution, fine));
            assert(fineToSteps(fine, resolution, back) && back == steps);
            ++roundTrips;
        }
    }
    int32_t fine = 123;
    assert(!stepsToFine(1, 0.0f, fine) && fine == 123);
    assert(!stepsToFine(1, std::numeric_limits<float>::quiet_NaN(), fine));
    assert(!stepsToFine(INT32_MAX, 12.4f, fine));
    assert(stepsToFine(1, 1280.0f, fine) && fine == 100);

    // Repeated normalizations, either sign and live SenseOffset, must
    // preserve the same integer sum and the same final physical step.
    unsigned normalizations = 0;
    for (float resolution : resolutions) {
        for (int32_t initial : {-12345, -1, 0, 1, 12345}) {
            for (int32_t increment : {-5, 5}) {
                int32_t start;
                assert(stepsToFine(initial, resolution, start));
                Offset folded{start, 0}, unfolded{start, 0};
                for (int i = 0; i < 2000; ++i) {
                    folded.manualMicrometers += increment;
                    unfolded.manualMicrometers += increment;
                    int32_t before, after, control, sum1, sum2;
                    const int32_t sense = i % 251;
                    assert(folded.effectiveSteps(sense, resolution, before));
                    assert(folded.normalize());
                    assert(folded.effectiveSteps(sense, resolution, after));
                    assert(unfolded.effectiveSteps(sense, resolution, control));
                    assert(folded.combinedFine(sense, sum1) && unfolded.combinedFine(sense, sum2));
                    assert(before == after && after == control && sum1 == sum2);
                    ++normalizations;
                }
            }
        }
    }
    Offset o{0, 0};
    const int32_t expected[] = {6, 13, 19, 26, 32};
    for (int i = 0; i < 5; ++i) {
        int32_t steps;
        o.manualMicrometers = 5;
        assert(o.normalize() && o.effectiveSteps(0, 1280, steps) && steps == expected[i]);
    }
    o = {INT32_MAX, 5};
    assert(!o.normalize() && o.referenceFine == INT32_MAX && o.manualMicrometers == 5);
    o = {INT32_MIN, -5};
    assert(!o.normalize() && o.referenceFine == INT32_MIN && o.manualMicrometers == -5);
    o = {1000, 5};
    assert(o.learn(2000, 0) && o.referenceFine == 1000 && o.manualMicrometers == 5);
    assert(o.learn(2000, 50) && o.referenceFine == 1820 && !o.manualMicrometers);
    assert(o.learn(-1000, 100) && o.referenceFine == -1000 && !o.manualMicrometers);
    assert(!o.learn(0, 101));

    // Independent signed64 oracle covers both directions, ties, admission,
    // the full unsigned distance and nonzero manual correction.
    unsigned learningChecks = 0;
    auto checkLearning = [&](int32_t from, int32_t to, int32_t manual) {
        for (unsigned p = 0; p <= 101; ++p) {
            Offset candidate{from, manual};
            const int64_t current = int64_t(from) + int64_t(manual) * 128;
            const bool admitted = manual >= -10000 && manual <= 10000
                && current >= INT32_MIN && current <= INT32_MAX;
            const bool success = p <= 100 && (!p || admitted);
            assert(candidate.learn(to, uint8_t(p)) == success);
            if (!success || !p) {
                assert(candidate.referenceFine == from && candidate.manualMicrometers == manual);
            } else {
                const int64_t weighted = (int64_t(to) - current) * p;
                const int64_t expected = current + (weighted + (weighted >= 0 ? 50 : -50)) / 100;
                assert(candidate.referenceFine == expected && !candidate.manualMicrometers);
            }
            ++learningChecks;
        }
    };
    const int32_t endpoints[] = {INT32_MIN, INT32_MIN + 1, INT32_MIN + 1280000,
        -101, -100, -99, -51, -50, -49, -1, 0, 1, 49, 50, 51, 99, 100, 101,
        INT32_MAX - 1280000, INT32_MAX - 1, INT32_MAX};
    for (int32_t from : endpoints)
        for (int32_t to : endpoints)
            for (int32_t manual : {-10001, -10000, -5, 0, 5, 10000, 10001})
                checkLearning(from, to, manual);
    uint32_t rng = 0x7d09a123UL;
    auto randomSigned = [&]() {
        rng = rng * 1664525UL + 1013904223UL;
        return rng <= uint32_t(INT32_MAX) ? int32_t(rng) : -1 - int32_t(UINT32_MAX - rng);
    };
    for (unsigned i = 0; i < 10000; ++i) {
        const int32_t from = randomSigned();
        const int32_t to = randomSigned();
        checkLearning(from, to, int32_t(i % 20001) - 10000);
    }
    std::printf("%u learning oracle checks\n", learningChecks);

    // Explicit, portable byte encoding and CRC. Corruption in any header
    // or payload bit must fail, including a valid CRC belonging to a
    // different slot. CRC32 is detection, not a cryptographic guarantee.
    uint8_t payload[16] = {0, 0, 10, 0, 0, 0, 20, 0, 0, 0, 1, 0, 2, 0, 3, 0};
    const uint32_t payloadCrc = appendCrc(crcStart, payload, sizeof(payload));
    assert(payloadSize(2, 2) == sizeof(payload));
    Header h{1, 2, 2, {-512345, 5}}, decoded{};
    uint8_t bytes[headerSize];
    assert(encode(h, payloadCrc, bytes));
    assert(verify(bytes, 1, payloadCrc, decoded));
    assert(decoded.offset.referenceFine == h.offset.referenceFine && decoded.offset.manualMicrometers == 5);
    assert(!verify(bytes, 2, payloadCrc, decoded));
    for (unsigned i = 0; i < sizeof(bytes); ++i) {
        for (unsigned bit = 0; bit < 8; ++bit) {
            bytes[i] ^= 1U << bit;
            assert(!verify(bytes, 1, payloadCrc, decoded));
            bytes[i] ^= 1U << bit;
        }
    }
    for (unsigned i = 0; i < sizeof(payload); ++i) {
        for (unsigned bit = 0; bit < 8; ++bit) {
            payload[i] ^= 1U << bit;
            assert(!verify(bytes, 1, appendCrc(crcStart, payload, sizeof(payload)), decoded));
            payload[i] ^= 1U << bit;
        }
    }
    assert(h.offset.normalize());
    assert(encode(h, payloadCrc, bytes) && verify(bytes, 1, payloadCrc, decoded));
    assert(decoded.offset.manualMicrometers == 0 && decoded.offset.referenceFine == -511705);
    Header flat{0, 0, 0, {0, -50}};
    assert(encode(flat, crcStart, bytes) && verify(bytes, 0, crcStart, decoded));
    assert(!verify(bytes, 0, payloadCrc, decoded));
    flat.offset.referenceFine = 1;
    assert(!encode(flat, crcStart, bytes));
    std::printf("%u scan round trips; %u exact normalization checks; %u CRC single-bit checks\n",
                roundTrips, normalizations, unsigned(8 * (sizeof(bytes) + sizeof(payload))));
}
