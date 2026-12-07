#pragma once

// Task0043 combined research candidate; compiled against the generated
// event-return StrainGauge, not included in shipping firmware.
#include "StrainGauge.h"
#include "PulseObservation.h"

namespace SenseOffsetResearch {

struct RateBand {
    uint16_t minimumUmPerSecond, maximumUmPerSecond;
    uint32_t stepsPerMm; // integer-calibrated fixture only; real calibration proof open
};

// Whole interval must fit the permitted drive-rate band. Foreground-only
// integer comparison, no division. No claim of steady or delivered material.
inline bool rateInBand(const PulseInterval& interval, const RateBand& band) {
    if (!band.minimumUmPerSecond || band.minimumUmPerSecond > band.maximumUmPerSecond
        || !band.stepsPerMm || band.stepsPerMm > 262142
        || !interval.minimumUs || interval.minimumUs > interval.maximumUs
        || interval.maximumUs > maximumIntervalUs || !interval.pulses)
        return false;
    const uint64_t scaled = uint64_t(interval.pulses) * UINT64_C(1000000000);
    return scaled >= uint64_t(band.minimumUmPerSecond) * band.stepsPerMm * interval.maximumUs
        && scaled <= uint64_t(band.maximumUmPerSecond) * band.stepsPerMm * interval.minimumUs;
}

class PrimeAperture {
public:
    enum class Result : uint8_t { None, Unqualified, Qualified, Fault };

    void reset() { pending_ = false; }

    // One immediate visit per ADC service call, before other foreground work.
    // The single pulse-snapshot reader consumes sticky invalidation only on
    // Started/Published. The externally witnessed context epoch changes for
    // ANY rate-band, tool, calibration, phase or other material context change.
    // admitted is continuous eligibility, not just endpoint activeMove().
    Result observe(const StrainGauge& gauge, uint32_t now, uint8_t events,
                   const TimedPulseSnapshot* snapshot, uint16_t context,
                   bool admitted, const RateBand& band) {
        constexpr uint8_t started = StrainGauge::Started;
        constexpr uint8_t published = StrainGauge::Published;
        constexpr uint8_t failed = StrainGauge::Failed;
        if ((events & failed) || (events & uint8_t(~(started | published | failed)))
            || ((events & (started | published)) && !snapshot)
            || ((events & started) && !(events & published) && pending_)) {
            reset();
            return Result::Fault;
        }

        if (pending_ && (!admitted || context != context_))
            eligible_ = false;

        Result result = Result::None;
        if (events & published) {
            StrainGauge::Sample sample{};
            if (gauge.latest(now, sample) != StrainGauge::Availability::Ready
                || sample.readAtMs != now) {
                reset();
                return Result::Fault;
            }
            PulseInterval interval{};
            result = Result::Unqualified;
            if (pending_) {
                if (sample.startedAtMs != startedAtMs_) {
                    reset();
                    return Result::Fault;
                }
                if (eligible_ && admitted
                    && forwardPulseInterval(start_, *snapshot, interval)
                    && rateInBand(interval, band))
                    result = Result::Qualified;
            }
            // A publication for an untracked initial conversion is not
            // evidence. An eligible measurement window will reject it.
            pending_ = false;
        }
        // In a combined event close the old interval BEFORE arming the new.
        // A start invalidation belongs to the previous observation interval.
        if (events & started) {
            start_ = *snapshot;
            startedAtMs_ = now;
            context_ = context;
            eligible_ = admitted && snapshot->pulse.eligible;
            pending_ = true;
        }
        return result;
    }

private:
    TimedPulseSnapshot start_{};
    uint32_t startedAtMs_ = 0;
    uint16_t context_ = 0;
    bool pending_ = false, eligible_ = false;
};

} // namespace SenseOffsetResearch
