#pragma once
#include <stdint.h>

namespace TemperatureAdcDomain {
constexpr uint8_t SamplesPerBatch = 32;
constexpr uint8_t SumShift = 3;
constexpr uint16_t SampleMax = (1u << 10) - 1;
constexpr uint32_t SumMax = uint32_t(SamplesPerBatch) * SampleMax;
static_assert(SumMax <= UINT16_MAX, "ADC sum must fit its accumulator");
constexpr uint16_t scale(uint16_t sum) { return sum >> SumShift; }
static_assert(scale(SumMax) <= INT16_MAX, "ADC raw must fit signed diagnostics");
// Deliberately signed int: preserve AVR RAW subtraction and overload.
constexpr int RailMax = scale(SumMax);
constexpr bool isInterior(uint16_t raw) {
    return raw > 0 && raw < uint16_t(RailMax);
}
}
