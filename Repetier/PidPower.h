#pragma once

#include <stdint.h>

namespace PidPower {
// A stored zero cap leaves the heater disabled. A usable tune needs at
// least this much PWM range for the relay experiment.
constexpr uint8_t MinimumActive = 40;
constexpr bool usable(uint8_t cap) { return cap >= MinimumActive; }
constexpr bool validSetting(uint8_t cap) { return cap == 0 || usable(cap); }
}
