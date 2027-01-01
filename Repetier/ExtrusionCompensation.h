#pragma once

#include <stdint.h>
#include <math.h>

// Geometric extrusion compensation (ECMP) at queued step execution.
// Foreground callers hold the step interrupt lock when writing or saving state.
// The published ratio and the normalized remainder lie on the exact binary32
// 2^-23 grid. Store the integer units directly: the timer performs no floating
// point work and the priming snapshot needs no conversion under its lock.
class ExtrusionCompensation {
public:
    using Units = int32_t;
    static constexpr Units unitsPerStep = INT32_C(8388608);

    static Units prepareRatio(float ratio) {
        if (!(ratio > 0.0f))
            return 0;
        if (ratio >= 1.0f)
            return unitsPerStep;
        return lroundf(ratio * float(unitsPerStep));
    }

    // Only the foreground LCD reader needs a floating ratio.
    float ratio() const { return float(ratio_) * (1.0f / float(unitsPerStep)); }
    void publishRatio(Units preparedRatio) { ratio_ = preparedRatio; }
    Units remainderUnits() const { return remainder_; }
    void restoreRemainderUnits(Units remainder) { remainder_ = remainder; }

    void reset() {
        ratio_ = 0;
        remainder_ = 0;
    }

    // The executor reserves both pulses before admitting the base step.
    // 0 <= remainder < unitsPerStep and 0 <= ratio <= unitsPerStep,
    // so one subtraction suffices and the sum fits in int32_t.
    bool addDepositionStep() {
        const Units ratio = ratio_;
        if (!ratio)
            return false;
        const Units sum = remainder_ + ratio;
        const bool extra = sum >= unitsPerStep;
        remainder_ = extra ? sum - unitsPerStep : sum;
        return extra;
    }

private:
    volatile Units ratio_ = 0;
    volatile Units remainder_ = 0;
};

