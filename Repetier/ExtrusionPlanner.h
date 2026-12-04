#ifndef EXTRUSION_PLANNER_H
#define EXTRUSION_PLANNER_H

#include <math.h>
#include <stdint.h>
#include "MotionNumericDomain.h"

// Foreground state for logical E and quantization of base extrusion steps.
class ExtrusionPlanner {
public:
    struct LogicalPosition {
        float mm;
        float remainderMM;
    };

    struct Prepared {
        LogicalPosition target;
        int32_t steps;
        float remainder;
        float requestedSteps;
    };

    // Preview the exact historical quantization including its fractional
    // motor-step carry. The caller publishes this result only together
    // with an admitted geometry/profile, or a valid zero-step command.
    __attribute__((noinline)) bool prepareSteps(LogicalPosition target, float flow, float stepsPerMm,
                      Prepared& result) const {
        using namespace MotionNumericDomain;
        if (!finite(target.mm) || !finite(target.remainderMM) ||
            !positive(flow) || !positive(stepsPerMm) ||
            !(stepRemainder_ >= -0.5f && stepRemainder_ < 0.5f))
            return false;
        const float requestedMM = (target.mm - queued_.mm) + (target.remainderMM - queued_.remainderMM);
        const float requestedSteps = requestedMM * flow * stepsPerMm;
        int32_t steps;
        if (!roundStep(requestedSteps, steps)) return false;
        float remainder = (requestedSteps - steps) + stepRemainder_;
        if (remainder >= 0.5f) {
            if (steps == INT32_MAX) return false;
            ++steps;
            remainder -= 1.0f;
        } else if (remainder < -0.5f) {
            if (steps == -INT32_MAX) return false;
            --steps;
            remainder += 1.0f;
        }
        if (!(remainder >= -0.5f && remainder < 0.5f)) return false;
        result = {target, steps, remainder, requestedSteps};
        return true;
    }

    void commitPrepared(const Prepared& prepared) {
        stepRemainder_ = prepared.remainder;
        queued_ = prepared.target;
    }

    int32_t planSteps(LogicalPosition target, float flow, float stepsPerMm) {
        const float requestedMM = (target.mm - queued_.mm) + (target.remainderMM - queued_.remainderMM);
        const float requestedSteps = requestedMM * flow * stepsPerMm;
        int32_t steps = lroundf(requestedSteps);
        // Keep the fractional motor step in [-0.5, 0.5).
        float remainder = (requestedSteps - steps) + stepRemainder_;
        if (remainder >= 0.5f) {
            ++steps;
            remainder -= 1.0f;
        } else if (remainder < -0.5f) {
            --steps;
            remainder += 1.0f;
        }
        stepRemainder_ = remainder;
        queued_ = target;
        return steps;
    }

    void setLogicalPosition(LogicalPosition position) { queued_ = position; }
    float stepRemainder() const { return stepRemainder_; }
    void restoreStepRemainder(float remainder) { stepRemainder_ = remainder; }

private:
    LogicalPosition queued_{0.0f, 0.0f};
    float stepRemainder_ = 0.0f;
};

#endif
