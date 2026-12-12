#pragma once

#include <stdint.h>

// Shared by the selected runtime P, the factory record and stored validation.
// Pure domain policy: EEPROM validation does not depend on the IRQ/controller
// implementation. Compensation eligibility and pressure protection are separate.
namespace SenseOffsetSettings {
constexpr int16_t minimumThresholdDigits = 500;
constexpr int16_t standardThresholdDigits = 7500;
constexpr bool validSelectionDigits(int32_t value) {
    return value >= minimumThresholdDigits && value <= EMERGENCY_PAUSE_DIGITS_MAX;
}
constexpr bool validMaximumMicrometers(int32_t value) {
    return value >= 1 && value <= 300;
}
}
