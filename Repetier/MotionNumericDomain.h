#ifndef MOTION_NUMERIC_DOMAIN_H
#define MOTION_NUMERIC_DOMAIN_H
#include <stdint.h>
#include <math.h>
#include <float.h>

namespace MotionNumericDomain {
// Representation boundaries, not travel or calibration limits.
inline bool finite(float v) { return v >= -FLT_MAX && v <= FLT_MAX; }
inline bool positive(float v) { return v > 0.0f && v <= FLT_MAX; }
inline bool timerTicks(float v, int32_t& result) {
    // Preserve truncation, including legitimate sub-tick requests.
    if (!(v >= 0.0f && v < 2147483648.0f)) return false;
    result = int32_t(v);
    return true;
}
inline bool scaleFeedrate(float input, int multiplier, float current, float& result) {
    if (!finite(input) || multiplier <= 0) return false;
    const float next = input <= 0.0f ? current : input * float(multiplier) * 0.00016666666f;
    if (!positive(next)) return false;
    result = next;
    return true;
}
inline bool scaledAcceleration(uint32_t steps, uint32_t& result) {
    if (!steps || steps > uint32_t(INT32_MAX)) return false;
    const float scaled = 262144.0f * float(steps) / 16000000.0f;
    if (!(scaled >= 1.0f && scaled < 16777216.0f)) return false;
    result = uint32_t(scaled);
    return true;
}
inline bool roundStep(float v, int32_t& result) {
    // INT32_MIN is deliberately excluded: PrintLine takes the magnitude.
    // Binary32 has no representable value between 2147483520 and 2^31.
    if (!(v > -2147483648.0f && v < 2147483648.0f)) return false;
    result = int32_t(lroundf(v));
    return true;
}
inline bool delta(int32_t origin, int32_t target, int32_t& result) {
    const int64_t d = int64_t(target) - origin;
    if (d < -int64_t(INT32_MAX) || d > INT32_MAX) return false;
    result = int32_t(d);
    return true;
}
// Check the *derived* step acceleration before publishing any raw setting.
// The existing ramp requires a positive denominator and a 24-bit ComputeV
// operand. This does not yet bound the accumulated timer/product.
inline bool acceleration(float unitsPerSecond2, float stepsPerMM) {
    if (!positive(unitsPerSecond2) || !positive(stepsPerMM)) return false;
    const float steps = unitsPerSecond2 * stepsPerMM;
    if (!(steps >= 1.0f && steps < 2147483648.0f)) return false;
    uint32_t scaled;
    return scaledAcceleration(uint32_t(steps), scaled);
}
} // namespace MotionNumericDomain
#endif
