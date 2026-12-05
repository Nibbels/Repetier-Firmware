#pragma once

#include <stdint.h>

namespace HotendCoolers {
void initialize();
uint8_t speed(uint8_t tool);
void restoreSpeed(uint8_t tool, uint8_t value);

// Foreground owns the request. The PWM interrupt samples it once per frame.
void refresh(uint8_t autotuneController);
void forceFull();
void holdPinsHighForReset();
void beginPwmFrame();
void applyOffEdges(uint8_t phase);
}
