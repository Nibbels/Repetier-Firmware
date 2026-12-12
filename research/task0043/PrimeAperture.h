#pragma once

// Task0043 combined research candidate; compiled against the generated
// event-return StrainGauge, not included in shipping firmware.
#include "StrainGauge.h"
#include "PulseObservation.h"

namespace SenseOffsetResearch {

// Cold binary32 calibration -> enclosing Q8 interval. A diagnostic may
// reject a calibration outside this numerical domain; motion limits stay
// with their existing owner. No rounding of the actual tool calibration.
struct RateBand {
    static constexpr uint32_t maximumStepsQ8 = 262142UL * 256UL;
    uint16_t minimumUmPerSecond, maximumUmPerSecond;
    uint32_t stepsFloorQ8 = 0, stepsCeilingQ8 = 0;

    RateBand(uint16_t minimum, uint16_t maximum, float stepsPerMm)
        : minimumUmPerSecond(minimum), maximumUmPerSecond(maximum) {
        if (!(stepsPerMm >= 1.0f / 256.0f && stepsPerMm <= 262142.0f))
            return;
        // Multiplication by a power of two is exact throughout this domain.
        const float scaled = stepsPerMm * 256.0f;
        stepsFloorQ8 = uint32_t(scaled);
        stepsCeilingQ8 = stepsFloorQ8 + (float(stepsFloorQ8) != scaled);
    }
};

// Whole time AND calibration interval must fit the permitted drive-rate
// band. Foreground-only integer comparison; no division. No claim of
// steady extrusion or deposited material. Maximum RHS < 2^60.
inline bool rateInBand(const PulseInterval& interval, const RateBand& band) {
    if (!band.minimumUmPerSecond || band.minimumUmPerSecond > band.maximumUmPerSecond
        || !band.stepsFloorQ8 || band.stepsFloorQ8 > band.stepsCeilingQ8
        || band.stepsCeilingQ8 > RateBand::maximumStepsQ8
        || band.stepsCeilingQ8 - band.stepsFloorQ8 > 1
        || !interval.minimumUs || interval.minimumUs > interval.maximumUs
        || interval.maximumUs > maximumIntervalUs || !interval.pulses)
        return false;
    const uint64_t scaled = uint64_t(interval.pulses) * UINT64_C(256000000000);
    return scaled >= uint64_t(band.minimumUmPerSecond) * band.stepsCeilingQ8 * interval.maximumUs
        && scaled <= uint64_t(band.maximumUmPerSecond) * band.stepsFloorQ8 * interval.minimumUs;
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
        if ((events & failed) || (events & uint8_t(~(started | published | failed | StrainGauge::Confirmed)))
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
