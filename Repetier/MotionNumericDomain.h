#ifndef MOTION_NUMERIC_DOMAIN_H
#define MOTION_NUMERIC_DOMAIN_H
#include <stdint.h>
#include <math.h>
#include <float.h>
#include <string.h>

namespace MotionNumericDomain {
// Representation boundaries, not travel or calibration limits.
// The AVR and the host reference both use IEEE binary32. Inspect the
// representation without aliasing UB, avoiding two soft-float compares.
static_assert(sizeof(float)==sizeof(uint32_t) && FLT_RADIX==2 &&
              FLT_MANT_DIG==24 && FLT_MAX_EXP==128, "binary32 required");
inline uint32_t bits(float v) {
    uint32_t raw;
    memcpy(&raw, &v, sizeof(raw));
    return raw;
}
inline bool finite(float v) { return (bits(v)&0x7fffffffUL)<0x7f800000UL; }
inline bool positive(float v) {
    const uint32_t raw=bits(v);
    return raw && raw<0x7f800000UL;
}
// Limit the already rounded binary32 step rate before conversion.
// A non-finite or negative intermediate is not permission to move faster.
inline uint16_t profileRate(float rate, uint16_t maximum) {
    if (!positive(rate)) return 0;
    return rate >= maximum ? maximum : uint16_t(rate);
}
// Split the excess at half width so even arbitrary uint32_t input
// counts cannot overflow. The valid prepared domain is narrower, but
// the generic refit also has a full-width arithmetic contract.
inline void fitRamps(uint32_t& accel, uint32_t& decel, uint32_t remaining) {
    if (accel <= remaining && decel <= remaining - accel) return;
    const uint32_t half = (accel >> 1) + (decel >> 1) - (remaining >> 1);
    const int8_t parity = int8_t(accel & 1) + int8_t(decel & 1) - int8_t(remaining & 1);
    uint32_t removeAccel = half + (parity > 0);
    uint32_t removeDecel = half + (parity == 2) - (parity < 0);
    if (removeAccel > accel) {
        removeDecel += removeAccel - accel;
        removeAccel = accel;
    } else if (removeDecel > decel) {
        removeAccel += removeDecel - decel;
        removeDecel = decel;
    }
    accel -= removeAccel;
    decel -= removeDecel;
}
inline bool timerTicks(float v, int32_t& result) {
    // Preserve truncation, including legitimate sub-tick requests.
    const uint32_t raw=bits(v);
    if (raw>=0x4f000000UL && raw!=0x80000000UL) return false;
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
    if ((bits(v)&0x7fffffffUL)>=0x4f000000UL) return false;
    result = int32_t(lroundf(v));
    return true;
}
inline bool delta(int32_t origin, int32_t target, int32_t& result) {
    // Ordering decides the sign; unsigned subtraction then gives the
    // exact magnitude modulo 2^32, even across opposite signed endpoints.
    const bool negative=target<origin;
    const uint32_t magnitude=negative ? uint32_t(origin)-uint32_t(target)
                                      : uint32_t(target)-uint32_t(origin);
    if (magnitude>uint32_t(INT32_MAX)) return false;
    result=negative ? -int32_t(magnitude) : int32_t(magnitude);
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
