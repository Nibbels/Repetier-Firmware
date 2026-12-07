#pragma once

#include <stdint.h>

namespace Drv8711 {
// Five physical channels and EEPROM current slots, regardless of installed tools.
constexpr int channelCount = 5;

// Register MODE is 0..8 (1..256 microsteps). The inverse retains the
// historical floor-log2 mapping, including zero and non-power-of-two input;
// callers that admit settings still validate the supported domain.
constexpr uint8_t maximumMode = 8;
constexpr uint8_t clampedMode(uint8_t mode) { return mode > maximumMode ? maximumMode : mode; }
constexpr uint8_t modeFromMicrosteps(unsigned microsteps) {
    return microsteps < 2 ? 0 : 1 + modeFromMicrosteps(microsteps >> 1);
}
constexpr unsigned short microstepsFromMode(uint8_t mode) {
    return 1U << clampedMode(mode);
}

void initialize();

// Zero-based axis indices (X, Y, Z, E0, E1); foreground only.
uint8_t configuredCurrent(uint8_t axis);
uint8_t effectiveCurrent(uint8_t axis);
void setConfiguredCurrent(uint8_t axis, uint8_t level);
void setExtruderStandby(bool standby);
// Z always reports the fixed physical mode and cannot be reprogrammed here.
uint8_t microstepMode(uint8_t axis);
void setMicrostepMode(uint8_t axis, uint8_t mode);
} // namespace Drv8711

