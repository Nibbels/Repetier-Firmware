#pragma once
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
// The same binary32 operations are used by lookahead and profile
// publication. Keep the intermediate factor rounded before multiplying.
__attribute__((noinline)) inline uint16_t quantizedProfileRate(float speed,float inverseFullSpeed,uint16_t maximum) {
    const float factor=speed*inverseFullSpeed;
    // A nearly full projection can be truncated exactly without a
    // second soft-float multiply. For 1 <= m <= 65535 and
    // 1 - 2^-16 <= factor < 1, m - 1 < m*factor <= m - m*2^-24.
    // The upper end is strictly below the midpoint to m's predecessor
    // (also at powers of two, where the lower spacing halves). Thus
    // binary32 rounds into [m-1,m). From 1 to 2 the clamp returns m.
    const uint32_t f=bits(factor);
    if (f>=0x3f7fff00UL && f<0x40000000UL && maximum)
        return maximum - (f<0x3f800000UL);
    return profileRate(maximum*factor,maximum);
}
inline float floatFromBits(uint32_t raw) {
    float v;
    memcpy(&v,&raw,sizeof(v));
    return v;
}
// The planner's energy is strictly below 2^31. On AVR reuse the
// existing rounded integer root with an exact square correction. Host
// fixtures use an independent double-precision integer-floor reference.
#ifdef __AVR__
uint16_t floorEnergyRoot(uint32_t energy);
#else
inline uint16_t floorEnergyRoot(uint32_t energy) {
    return uint16_t(sqrt(double(energy)));
}
#endif
// Greatest representable speed <= requested reachable from rest, with
// its exact quantized rate. All prepared junction callers have anchor 0,
// steps 1..INT32_MAX and acceleration < 1024000000. The unsigned product
// 2*a*steps is < 2^62; only narrow after proving it is below rate^2.
// Retain the two binary32 products, exact root and plateau search.
inline __attribute__((noinline)) float limitRestProfileSpeed(float requested,float inverse,
                    uint16_t maximum,uint32_t acceleration,uint32_t steps,uint16_t& rate) {
    rate=quantizedProfileRate(requested,inverse,maximum);
    const uint32_t gap=uint32_t(rate)*rate;
    const uint32_t drop=acceleration<<1;
    if(drop>=gap) return requested;
    const uint64_t wide=uint64_t(drop)*steps;
    if(wide>=gap) return requested;
    const uint32_t energy=uint32_t(wide);
    const uint16_t root=floorEnergyRoot(energy);
    // energy < rate^2, so root+1 fits even a 16-bit unsigned int.
    const float firstRejectedRate=float(root+1U);
    const float scale=maximum;
    uint32_t lo=0,hi=bits(requested);
    uint32_t probe=bits(firstRejectedRate/(scale*inverse));
    // Try nearby floats first. An unusable estimate (including zero
    // after overflow of scale*inverse) goes straight to bisection.
    uint8_t neighbors=4;
    while(hi-lo>1) {
        if(neighbors && lo<probe && probe<hi) {
            --neighbors;
        } else {
            neighbors=0;
            probe=lo+(hi-lo)/2;
        }
        // Positive probes and inverse preserve unsigned ordering down
        // to +0. Keep both roundings identical to profile publication.
        const float factor=floatFromBits(probe)*inverse;
        if(bits(scale*factor)<bits(firstRejectedRate)) {
            lo=probe;
            ++probe;
        } else {
            hi=probe;
            --probe;
        }
    }
    const float result=floatFromBits(lo);
    // Adjacent normal lo,hi bracket the threshold T=root+1<=65535.
    // The projected products Q straddle T so both factor products
    // are normal (T/maximum >= 1/65535). With e=2^-23 and the two
    // binary32 roundings, Q(hi)/Q(lo) <= (1+e)^3/(1-e)^2 < 1+6e.
    // Hence T-Q(lo) < 6e*T < 1, so truncation gives root exactly.
    // Retain the general projection for subnormal speed spacing.
    rate=lo>=0x00800000UL ? root : quantizedProfileRate(result,inverse,maximum);
    return result;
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
// Preserve the admitted integer acceleration domain of the retired Q18
// conversion without computing or storing its unused coefficient.
// The old upper boundary rounds to 1024000000 in binary32 at the
// midpoint 1023999968 (ties to even); 61 was below one Q18 unit.
inline bool primaryAccelerationFits(uint32_t steps) {
    return steps >= UINT32_C(62) && steps < UINT32_C(1023999968);
}
// Both truncation and rounding are representable in this binary32
// domain; INT32_MIN is excluded because motion takes the magnitude.
inline bool signedStepFits(float v) {
    return (bits(v)&0x7fffffffUL)<0x4f000000UL;
}
inline bool roundStep(float v, int32_t& result) {
    if (!signedStepFits(v)) return false;
    result = int32_t(lroundf(v));
    return true;
}
// Clamp *after* defined truncation wherever possible. A binary32
// conversion of an integer limit can round to a different step count,
// including 2^31, so comparing against float(limit) is not sufficient.
inline bool clampTruncated(float value, int32_t lo, int32_t hi, int32_t& result) {
    const uint32_t raw=bits(value);
    const uint32_t magnitude=raw&0x7fffffffUL;
    if (magnitude>=0x7f800000UL || lo>hi) return false;
    if (magnitude>=0x4f000000UL) result=raw&0x80000000UL?lo:hi;
    else {
        const int32_t n=int32_t(value);
        result=n<lo?lo:n>hi?hi:n;
    }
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
// Require normal positive calibration (its reciprocal must be finite).
inline bool normalPositive(float v) {
    const uint32_t raw=bits(v);
    return raw>=0x00800000UL && raw<0x7f800000UL;
}
// Independent XY representation domain. Reserve 2^29 nominal
// travel steps and 2^27 steps per absolute tool offset. Homing's
// worst sum before doubling is travel+3*offset <= 7*2^27,
// leaving 2^27 steps for binary32 rounding. The same envelope
// bounds the difference of any two tool offsets and home+delta.
// Offset in mm must work at the largest independently admitted
// Cartesian resolution, which is strictly below 1024000000/maxAccel.
constexpr float xyTravelStepsLimit=536870912.0f;
constexpr float xyOffsetStepsLimit=134217728.0f;
constexpr float accelerationStepsLimit=1024000000.0f;
constexpr float xyOffsetMmLimit(float maximumAcceleration) {
    return (xyOffsetStepsLimit/accelerationStepsLimit)*maximumAcceleration;
}
inline bool xyToolOffset(float offset,float maximumAcceleration) {
    return fabsf(offset)<=xyOffsetMmLimit(maximumAcceleration);
}
inline __attribute__((noinline)) bool cartesianGeometry(float steps,float length,float zOvertravelMM) {
    if(!normalPositive(steps) || !normalPositive(length)) return false;
    const float maximum=steps*length;
    if(zOvertravelMM>0) {
        const float over=steps*zOvertravelMM;
        return steps>=1.0f && steps<65536.0f && over>=1.0f && over<65536.0f &&
            maximum>=1.0f && maximum+2.0f*over<2147483648.0f;
    }
    // Retain the qualified schema-4 XY resolution interval (binary32).
    const float scaledResolution=steps*0.1f;
    return scaledResolution>=0.5f && scaledResolution<65535.5f && maximum>=1.0f && maximum<=xyTravelStepsLimit;
}

// Exact binary32 preflight of the *derived* step acceleration before any
// settings publication. The Q18 numerator is 2^18 and F_CPU is 16 MHz.
// After truncation to integer steps/s^2 the minimum is 62 (61 produces
// gain zero); the exclusive maximum is 1024000000 (scaled=2^24).
// The neighboring binary32 values at the upper boundary are 64 apart;
// 1023999936 scales to <2^24 even after rounding, so no extra conversion
// or software floating division is needed for this preflight.
inline bool acceleration(float unitsPerSecond2, float stepsPerMM) {
    if (!normalPositive(unitsPerSecond2) || !normalPositive(stepsPerMM)) return false;
    const float steps = unitsPerSecond2 * stepsPerMM;
    return steps >= 62.0f && steps < 1024000000.0f;
}
// Admit a Cartesian resolution only if *every* existing acceleration
// selection in [lo,hi] fits the retained acceleration domain.
// Positive binary32 multiplication is monotone. This removes a cross-
// block dependency and allows normal menu/G-code changes without
// multiplying the calibration again merely to validate it.
inline bool axisResolution(float steps,float lo,float hi) {
    return normalPositive(steps) && steps*lo>=62.0f && steps*hi<accelerationStepsLimit;
}
inline bool clampedAcceleration(float request, float lo, float hi, float stepsPerMM) {
    if (!finite(request)) return false;
    return acceleration(request<lo?lo:request>hi?hi:request, stepsPerMM);
}
// Extruder calibration is coupled: the persisted pair must produce a
// usable 16-bit manual jog, a representable park displacement and a
// valid scaled acceleration. Do not invent a steps/mm ceiling.
inline bool toolCalibration(float steps, float accel, float jogMM, float retractMM) {
    if (!acceleration(accel, steps)) return false;
    const float jog=steps*jogMM;
    const float retract=steps*retractMM;
    return jog>=0.5f && jog<65535.5f && retract>=0.0f && retract<2147483648.0f;
}
} // namespace MotionNumericDomain
