#pragma once

#include <stdint.h>

// Foreground DMS compensation and protection service (PressureFeatures.cpp).
void updateDigitCompensation(int16_t digits);
void handleStrainGaugeFeatures(uint32_t now);

// Every actual driver visit freezes demand before the unmasked TWI work.
// The count snapshot excludes steps admitted inside that service call; the
// signed debt endpoint is captured after return so reverse output is visible.
struct SenseOffsetService {
    uint8_t positiveSteps;
    bool eligible;
};
SenseOffsetService beginSenseOffsetService(uint32_t now);
void finishSenseOffsetService(const SenseOffsetService& before, uint32_t now, uint8_t events);
