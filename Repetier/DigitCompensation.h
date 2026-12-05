#ifndef DIGIT_COMPENSATION_H
#define DIGIT_COMPENSATION_H

#include <stdint.h>

// Foreground DMS filter and Digit Flow regulation. The step timer consumes
// only the published interval scale.
class DigitCompensation {
public:
    // Reduction only. The zero scale is the neutral sentinel; nonzero
    // Q10 intervals are never shorter than the unregulated interval.
    static constexpr uint16_t minimumIntervalScale = 1024;
    static constexpr uint16_t maximumIntervalScale = 20480;
    static constexpr int8_t minimumExtrusionPercent = -70;
    static constexpr int8_t minimumSpeedPercent = -95;
    static constexpr int8_t maximumPercent = 0;

    // Nominal steady DMS-only E throughput >=5%. This config policy
    // does not modify queued E amounts or force acceleration during
    // pressure events, ramps, pauses or emergency stops.
    static int8_t speedMinimum(int8_t extrusionPercent) {
        const uint8_t amount = uint8_t(100 + extrusionPercent);
        return int8_t((500U + amount - 1) / amount) - 100;
    }

    struct FlowProfile {
        int16_t minDigits;
        int16_t maxDigits;
        int8_t extrusionPercent;
        int8_t speedPercent;
    };

    constexpr DigitCompensation(int16_t minDigits, int16_t maxDigits)
        : profile_{minDigits, maxDigits, 0, 0} {}
    DigitCompensation(const DigitCompensation&) = delete;
    DigitCompensation& operator=(const DigitCompensation&) = delete;

    FlowProfile flowProfile() const { return profile_; }
    void setFlowProfile(FlowProfile profile) {
        profile.extrusionPercent = boundedPercent(profile.extrusionPercent, minimumExtrusionPercent);
        profile.speedPercent = boundedPercent(profile.speedPercent, speedMinimum(profile.extrusionPercent));
        profile_ = profile;
    }

    bool digitZEnabled() const { return digitZEnabled_; }
    void setDigitZEnabled(bool enabled) { digitZEnabled_ = enabled; }

    int16_t filteredDigits() const { return filteredDigits_; }
    float extrusionFactor() const { return extrusionFactor_; }
    float feedrateFactor() const { return feedrateFactor_; }
    uint16_t intervalScale() const { return intervalScale_; }

    void resetFlow() {
        neutralizeFactors();
        publishIntervalScale(0);
    }

    // Check the motion phase only after the four-sample filter is primed.
    template <class FlowAllowed>
    void observe(int16_t digits, const volatile char& bedCompensation, FlowAllowed flowAllowed) {
        if (bedCompensation) {
            if (filter(digits))
                updateFlow(flowAllowed());
            else
                neutralizeFactors();
        }

        // Publish the flow correction only while Z compensation is eligible.
        publishIntervalScale(feedrateFactor_ == 1.0f || !bedCompensation
            ? 0 : uint16_t(1024.0f / feedrateFactor_));
    }

private:
    static int8_t boundedPercent(int8_t percent, int8_t minimum) {
        return percent < minimum ? minimum : percent > maximumPercent ? maximumPercent : percent;
    }

    bool filter(int16_t digits) {
        forceSum_ += digits;
        if (++sampleCount_ < 4) {
            filteredDigits_ = digits;
            return false;
        }

        // Retain three quarters and the division remainder for the next sample.
        filteredDigits_ = forceSum_ / 4;
        forceSum_ -= filteredDigits_;
        --sampleCount_;
        return true;
    }

    void updateFlow(bool allowed) {
        // Preserve the signed 16-bit magnitude used by the AVR thresholds.
        const int16_t magnitude = filteredDigits_ < 0 ? int16_t(-uint16_t(filteredDigits_)) : filteredDigits_;
        extrusionFactor_ = factorAt(magnitude, profile_.extrusionPercent, allowed);
        if (profile_.speedPercent) {
            const float goal = factorAt(magnitude, profile_.speedPercent, allowed);
            // Slew by at most one percentage point per sample, without
            // crossing the admitted goal. Both endpoints are bounded,
            // so the factor remains in range before reciprocal publication.
            if (goal > feedrateFactor_) {
                feedrateFactor_ += 0.010f;
                if (feedrateFactor_ > goal) feedrateFactor_ = goal;
            } else if (goal < feedrateFactor_) {
                feedrateFactor_ -= 0.010f;
                if (feedrateFactor_ < goal) feedrateFactor_ = goal;
            }
        } else {
            feedrateFactor_ = 1.0f;
        }
    }

    void neutralizeFactors() {
        extrusionFactor_ = 1.0f;
        feedrateFactor_ = 1.0f;
    }

    float factorAt(int16_t magnitude, int8_t percent, bool allowed) const {
        if (!allowed || !percent || magnitude <= profile_.minDigits)
            return 1.0f;
        // Form the positive integer percentage first: avoids cancellation
        // below .05/.30 at saturation. Interpolation is a convex blend.
        const float minimum = (100 + percent) / 100.0f;
        if (magnitude >= profile_.maxDigits)
            return minimum;
        const float goal = 1.0f + 0.01f * percent * (magnitude - profile_.minDigits)
            / (profile_.maxDigits - profile_.minDigits);
        return goal < minimum ? minimum : goal;
    }

    void publishIntervalScale(uint16_t scale) {
        // Caller publishes zero or a reciprocal of an admitted factor.
        // Also bound the uint16_t publication interface itself.
        if (scale && scale < minimumIntervalScale)
            scale = minimumIntervalScale;
        if (scale > maximumIntervalScale)
            scale = maximumIntervalScale;
        // AVR stores the two bytes separately. Mask interrupts only when the
        // foreground actually changes the value consumed by the step timer.
        if (intervalScale_ != scale) {
            InterruptProtectedBlock lock;
            intervalScale_ = scale;
        }
    }

    FlowProfile profile_;
    int32_t forceSum_ = 0;
    int16_t filteredDigits_ = 0;
    uint8_t sampleCount_ = 0;
    bool digitZEnabled_ = true;
    float extrusionFactor_ = 1.0f;
    float feedrateFactor_ = 1.0f;
    volatile uint16_t intervalScale_ = 0;
};

#endif
