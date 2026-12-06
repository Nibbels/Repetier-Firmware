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
// The same binary32 operations are used by lookahead and profile
// publication. Keep the intermediate factor rounded before multiplying.
__attribute__((noinline)) inline uint16_t quantizedProfileRate(float speed,float inverseFullSpeed,uint16_t maximum) {
    const float factor=speed*inverseFullSpeed;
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
// Greatest representable speed <= requested whose quantized rate is
// reachable from anchor over the segment. Prepared positive operands:
// acceleration < 1024000000, steps >= 1, maximum != 0, finite speeds.
// No wide product: only multiply after proving drop*steps < rate gap.
// The sqrt is an estimate, never the admissibility criterion.
inline __attribute__((noinline)) float limitProfileSpeed(float anchor,float requested,float inverse,
                                                          uint16_t maximum,uint32_t acceleration,uint32_t steps) {
    if(requested<=anchor)return requested;
    const uint16_t base=quantizedProfileRate(anchor,inverse,maximum);
    const uint16_t target=quantizedProfileRate(requested,inverse,maximum);
    if(target<=base)return requested;
    const uint32_t base2=uint32_t(base)*base;
    const uint32_t gap=uint32_t(target)*target-base2;
    const uint32_t drop=acceleration<<1;
    if(drop>=gap || steps>(gap-1)/drop)return requested;
    const uint32_t energy=base2+drop*steps;

    // Positive finite binary32 bit patterns are ordered by value. Keep
    // an admitted lower endpoint and a rejected upper endpoint; find
    // the exact last admissible float, including quantization plateaus.
    uint32_t lo=bits(anchor),hi=bits(requested);
    const uint16_t root=floorEnergyRoot(energy);
    const float firstRejectedRate=float(root)+1.0f;
    const uint32_t guess=bits(firstRejectedRate/(maximum*inverse));
    const auto admitted=[&](uint32_t raw) {
        // Here root < target <= maximum. The truncated rate is <= root
        // exactly when the rounded binary32 product is below root+1.
        // Preserve the two roundings shared with profile publication.
        const float factor=floatFromBits(raw)*inverse;
        return maximum*factor<firstRejectedRate;
    };
    // The rounded estimate is usually adjacent to the first rejection.
    // Probe nearby floats, then bisect any interval still unclassified.
    uint32_t probe=guess;
    for (uint8_t i=0; i<4 && lo<probe && probe<hi; ++i) {
        if (admitted(probe)) {
            lo=probe;
            ++probe;
        } else {
            hi=probe;
            --probe;
        }
    }
    while(hi-lo>1) {
        const uint32_t mid=lo+(hi-lo)/2;
        if(admitted(mid))lo=mid;
        else hi=mid;
    }
    return floatFromBits(lo);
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
// selection in [lo,hi] has a nonzero, representable Q18 coefficient.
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
#endif
