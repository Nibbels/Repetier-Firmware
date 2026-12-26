#pragma once
#include <stdint.h>
namespace Lighting {
// RGB888, independent linear 8-bit intensities, no alpha.
// Black is off. Only X43 is owned by this service.
struct Color { uint8_t r,g,b; };
constexpr Color Black{0,0,0}, White{255,255,255};
bool available();
void initialize();
void cutForReset();
void set(Color color);
// Terminal heater fault, foreground only, after thermal service.
void serviceAlarm(uint32_t now);
}
