#ifndef DRV8711_H
#define DRV8711_H

#include <stdint.h>

namespace Drv8711 {
// Five physical channels and EEPROM current slots, regardless of installed tools.
constexpr int channelCount = 5;

// Zero-based axis indices (X, Y, Z, E0, E1); foreground only.
uint8_t configuredCurrent(uint8_t axis);
uint8_t effectiveCurrent(uint8_t axis);
void setConfiguredCurrent(uint8_t axis, uint8_t level);
void setExtruderStandby(bool standby);
// Z always reports the fixed physical mode and cannot be reprogrammed here.
uint8_t microstepMode(uint8_t axis);
void setMicrostepMode(uint8_t axis, uint8_t mode);
} // namespace Drv8711

// Existing public initialization and mode conversion entry points.
extern unsigned short drv8711ModeValue_2_MicroSteps(uint8_t modeValue);

extern void drv8711Init(void);

#endif // DRV8711_H
