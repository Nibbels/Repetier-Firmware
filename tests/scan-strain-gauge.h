#ifndef TEST_SCAN_STRAIN_GAUGE_H
#define TEST_SCAN_STRAIN_GAUGE_H

#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstring>

#include "StrainGauge.h"

class ScanStrainGauge {
public:
    void service(uint32_t now, int16_t digits, StrainGauge::TriggerMode mode = StrainGauge::TriggerMode::Free) {
        if (started_ && now - startedAt_ < 125)
            return;
        if (started_) {
            published_ = {startedAt_, now, static_cast<uint16_t>(published_.sequence + 1), input_};
            started_ = false;
            if(mode != StrainGauge::TriggerMode::Free) return;
        }
        if (published_.sequence && mode == StrainGauge::TriggerMode::Hold && now-published_.readAtMs<20)
            return;
        startedAt_ = now;
        input_ = digits;
        started_ = true;
    }

    StrainGauge::Availability latest(uint32_t, StrainGauge::Sample& sample) const {
        if (disconnected)
            return StrainGauge::Availability::Fault;
        if (!published_.sequence)
            return StrainGauge::Availability::Waiting;
        sample = published_;
        return StrainGauge::Availability::Ready;
    }

    StrainGauge::Availability latestForScan(uint32_t now, StrainGauge::Sample& sample) const {
        return latest(now, sample);
    }
    int16_t correctedDigits(const StrainGauge::Sample& sample) const { return sample.rawDigits; }
    uint32_t latestStart() const { return published_.startedAtMs; }
    unsigned conversionsStarted() const { return published_.sequence + (started_ ? 1 : 0); }

    bool disconnected = false;

private:
    StrainGauge::Sample published_{};
    uint32_t startedAt_ = 0;
    int16_t input_ = 0;
    bool started_ = false;
};

// Synthetic unloaded relaxation used by both complete scan callers. The
// finite 300-s curve starts at 4.8 digits/s and converges from -130 to +590;
// it is an injected stress profile, not a fit to hardware measurements.
struct ScanDriftPlant {
    enum class Mode { None, Relaxes, Sustained, Cancel, RawSpike };
    Mode mode = Mode::None;
    uint32_t startedAt = 0, firstApproachAt = 0;
    unsigned relaxMessages = 0, checkingMessages = 0, preflightEpochs = 0;
    bool showingPreflight = false;
    bool approached = false, waitingObserved = false, cancelIssued = false;

    void configure(const char* scenario, uint32_t now) {
        startedAt = now;
        if (!std::strcmp(scenario, "drift-relaxes")) mode = Mode::Relaxes;
        if (!std::strcmp(scenario, "drift-timeout")) mode = Mode::Sustained;
        if (!std::strcmp(scenario, "drift-cancel")) mode = Mode::Cancel;
        if (!std::strcmp(scenario, "drift-raw-spike")) mode = Mode::RawSpike;
    }
    bool enabled() const { return mode != Mode::None; }
    uint32_t elapsed(uint32_t now) const { return now - startedAt; }
    int16_t baseline(uint32_t now) const {
        const uint32_t t = elapsed(now);
        if (mode == Mode::Relaxes) {
            const double u = std::min(1.0, t / 300000.0);
            return int16_t(std::lround(-130 + 720 * (2 * u - u * u)));
        }
        if (mode == Mode::Sustained || mode == Mode::Cancel)
            return int16_t(-130 + t / 250); // 4 digits/s, safely in raw range.
        if (mode == Mode::RawSpike && t >= 5000 && t < 5150)
            return 10000; // One short raw violation; no averaged exemption.
        return 500;
    }
    void status(const char* text) {
        const bool relaxing = std::strcmp(text, "Relax or wait") == 0;
        const bool checking = std::strcmp(text, "Checking DMS") == 0;
        relaxMessages += relaxing;
        checkingMessages += checking;
        if ((relaxing || checking) && !showingPreflight) ++preflightEpochs;
        showingPreflight = relaxing || checking;
    }
    void approach(uint32_t now) {
        if (!enabled()) return;
        assert(mode == Mode::Relaxes);
        if (!approached) {
            firstApproachAt = elapsed(now);
            assert(firstApproachAt >= 270000 && firstApproachAt < 330000);
            approached = true;
        }
    }
    bool cancelDue(uint32_t now) {
        if (mode != Mode::Cancel || cancelIssued || elapsed(now) < 20000) return false;
        cancelIssued = true;
        return true;
    }
};

#endif
