#ifndef MOTION_NUMERIC_DOMAIN_H
#define MOTION_NUMERIC_DOMAIN_H
#include <stdint.h>
#include <math.h>
#include <float.h>

namespace MotionNumericDomain {
// Representation boundaries, not travel or calibration limits.
inline bool finite(float v) { return v >= -FLT_MAX && v <= FLT_MAX; }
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
    const float steps = unitsPerSecond2 * stepsPerMM;
    if (!(steps >= 1.0f && steps < 2147483648.0f)) return false;
    const uint32_t integral = uint32_t(steps);
    const float scaled = 262144.0f * float(integral) / 16000000.0f;
    return scaled >= 1.0f && scaled < 16777216.0f;
}
} // namespace MotionNumericDomain
#endif
