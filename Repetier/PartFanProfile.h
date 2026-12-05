#ifndef RF_PART_FAN_PROFILE_H
#define RF_PART_FAN_PROFILE_H

#include <stdint.h>

namespace PartFanControl {
enum class Carrier : uint8_t { Pdm, Pwm1, Pwm2, Pwm3, Pwm4, Pwm5, Pwm6, Pwm7 };

// X24's established adjustable raw domain excludes continuous HIGH (255).
// All eight waveforms were supported before this change. This is a firmware
// envelope, NOT a measured electrical limit for an arbitrary fitted load.
// A specific board/retrofit may supply narrower, independently justified limits.
constexpr uint8_t PreviewCeiling = 254;
inline bool validRange(uint8_t minimum, uint8_t maximum, uint8_t ceiling) {
    return minimum != 0 && minimum < maximum && maximum <= ceiling;
}

// Preserve the exact four-byte zone and its addresses. Modes 0/1 retain
// historical S255 and kick behaviour until an operator learns a new profile.
// 2/3 are learned PWM/PDM, with no kick and S255 mapped to maximum.
struct StoredProfile {
    uint8_t mode, divisor, minimum, maximum;
    bool learned() const { return (mode & 2) != 0; }
    Carrier carrier() const { return (mode & 1) ? Carrier::Pdm : Carrier(divisor); }
    bool valid() const {
        return mode <= 3 && divisor >= 1 && divisor <= 7
            && validRange(minimum, maximum, PreviewCeiling)
            && (learned() || maximum - minimum >= 16);
    }
    uint8_t duty(uint8_t speed) const {
        if (!speed) return 0;
        if (!learned() && speed == 255) return 255;
        const uint16_t span = uint16_t(maximum - minimum);
        // Both products fit unsigned 16-bit. No 32-bit division required.
        return minimum + (learned() ? uint16_t(speed - 1) * span / 254
                                    : uint16_t(speed) * span / 255);
    }
};
}
#endif
