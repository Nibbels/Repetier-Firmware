// Host-only directional contact evidence, not a height estimator.
#ifndef SCAN_CONTACT_WITNESS_RULE_H
#define SCAN_CONTACT_WITNESS_RULE_H
#include <stdint.h>
#include <vector>

namespace ScanWitnessRule {

struct Sample {
    long z;
    int16_t raw, digits;
    uint16_t sequence;
    uint32_t started, read;
};

inline bool sameConversion(const Sample& a, const Sample& b) {
    return a.sequence == b.sequence && a.started == b.started && a.read == b.read;
}

// Times are interpreted within one bounded (<2^31 ms) attempt. Millisecond
// read timestamps are lower edges: add 1 ms for the conservative upper edge.
// No conversion-completion timestamp is assumed or fabricated.
inline bool positivePair(const Sample& a, const Sample& b) {
    if (sameConversion(a, b) || a.z == b.z)
        return false;
    const Sample& low = a.z < b.z ? a : b;
    const Sample& high = a.z < b.z ? b : a;
    const int64_t startB = int32_t(b.started - a.started);
    const int64_t readA = uint32_t(a.read - a.started);
    const int64_t readB = startB + uint32_t(b.read - b.started);
    if (readA >= 0x80000000LL || uint32_t(b.read - b.started) >= 0x80000000UL)
        return false;
    const int64_t first = startB < 0 ? startB : 0;
    const int64_t last = readA > readB ? readA : readB;
    const int64_t span = last + 1 - first;
    if (span <= 0 || span >= 0x80000000LL)
        return false;
    const int64_t difference = 1000LL * (int32_t(high.digits) - low.digits);
    return difference > 22000LL + 5LL * span;
}

class Evidence {
public:
    void reset(uint32_t now) {
        for (auto& leg : legs_) leg.clear();
        valid_ = true;
        offsetKnown_ = false;
        began_ = now;
        used_ = now;
        lastLeg_ = 0;
        sampleKnown_ = false;
    }

    void observe(unsigned leg, const Sample& sample, uint32_t now) {
        if (leg >= 4 || leg < lastLeg_ || uint32_t(now - used_) >= 0x80000000UL ||
            uint32_t(now - began_) >= 0x80000000UL ||
            uint32_t(now - sample.started) >= 0x80000000UL ||
            uint32_t(now - sample.read) >= 0x80000000UL ||
            uint32_t(sample.read - sample.started) >= 0x80000000UL) {
            valid_ = false;
            return;
        }
        for (const auto& priorLeg : legs_)
            for (const auto& prior : priorLeg)
                if (sameConversion(prior, sample) &&
                    (prior.z != sample.z || prior.raw != sample.raw || prior.digits != sample.digits))
                    valid_ = false;
        if (sampleKnown_ && (uint32_t(sample.started - lastSample_.started) >= 0x80000000UL ||
                             uint32_t(sample.read - lastSample_.read) >= 0x80000000UL))
            valid_ = false;
        if (!legs_[leg].empty()) {
            const long previous = legs_[leg].back().z;
            if ((leg % 2 == 0 && sample.z > previous) || (leg % 2 == 1 && sample.z < previous))
                valid_ = false;
        }
        const int32_t offset = int32_t(sample.digits) - sample.raw;
        if (offsetKnown_ && offset != offset_)
            valid_ = false;
        offsetKnown_ = true;
        offset_ = offset;
        used_ = now;
        lastLeg_ = leg;
        lastSample_ = sample;
        sampleKnown_ = true;
        // The vector is diagnostic host storage, not a firmware design.
        legs_[leg].push_back(sample);
    }

    unsigned mask() const {
        if (!valid_) return 0;
        unsigned result = 0;
        for (unsigned leg = 0; leg < 4; ++leg) {
            const auto& samples = legs_[leg];
            bool found = false;
            for (unsigned i = 0; i < samples.size() && !found; ++i)
                for (unsigned j = i + 1; j < samples.size(); ++j)
                    if (positivePair(samples[i], samples[j])) { found = true; break; }
            if (found) result |= 1U << leg;
        }
        return result;
    }

    bool valid() const { return valid_; }

    static bool permits(unsigned mode, unsigned legs) {
        const bool cIn = legs & 1, cOut = legs & 2, fIn = legs & 4, fOut = legs & 8;
        if (mode == 1) return (cIn || fIn) && (cOut || fOut);
        if (mode == 2) return (cIn || cOut) && fIn && fOut;
        return mode == 0;
    }

private:
    std::vector<Sample> legs_[4];
    uint32_t began_ = 0, used_ = 0;
    unsigned lastLeg_ = 0;
    Sample lastSample_{};
    int32_t offset_ = 0;
    bool valid_ = true, offsetKnown_ = false, sampleKnown_ = false;
};

} // namespace ScanWitnessRule
#endif
