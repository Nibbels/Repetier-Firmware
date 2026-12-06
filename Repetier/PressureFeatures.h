#pragma once

#include <stdint.h>

// Foreground DMS compensation and protection service (PressureFeatures.cpp).
void updateDigitCompensation(int16_t digits);
void handleStrainGaugeFeatures(uint32_t now);
