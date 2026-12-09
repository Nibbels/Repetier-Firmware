#pragma once

#include <stdint.h>

namespace Drv8711 {
// Five physical channels and EEPROM current slots, regardless of installed tools.
constexpr int channelCount = 5;

// Two adjustable groups. Stored codes 4..6 identify the three supported
// resolutions; Z is fixed and is not an adjustable group.
enum class MicrostepGroup : uint8_t { XY, E };
enum class MicrostepMode : uint8_t { Steps16 = 4, Steps32 = 5, Steps64 = 6 };
constexpr bool validMicrostepMode(uint8_t mode) { return mode >= 4 && mode <= 6; }
constexpr uint8_t modeValue(MicrostepMode mode) { return static_cast<uint8_t>(mode); }
constexpr MicrostepMode modeFromMicrosteps(unsigned steps) {
    return steps == 16 ? MicrostepMode::Steps16 : steps == 32 ? MicrostepMode::Steps32 :
           steps == 64 ? MicrostepMode::Steps64 : static_cast<MicrostepMode>(0);
}
constexpr unsigned short microstepsFromMode(MicrostepMode mode) {
    return validMicrostepMode(modeValue(mode)) ? (1U << modeValue(mode)) : 0U;
}

void initialize();

// Zero-based axis indices (X, Y, Z, E0, E1); foreground only.
uint8_t configuredCurrent(uint8_t axis);
uint8_t effectiveCurrent(uint8_t axis);
void setConfiguredCurrent(uint8_t axis, uint8_t level);
void setExtruderStandby(bool standby);
// Foreground only, with the entire group disabled and motion drained.
MicrostepMode microstepMode(MicrostepGroup group);
void setMicrostepMode(MicrostepGroup group, MicrostepMode mode);
} // namespace Drv8711

