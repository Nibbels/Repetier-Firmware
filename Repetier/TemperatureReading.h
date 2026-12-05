#pragma once

#include <stdint.h>

// All ages start at the publication of the ADC batch actually converted.
constexpr uint8_t temperatureControlMaxAgeMs = 100;
// 100.096 ms control tick + up to 33 ms ADC rotation + one 16 ms input tick.
constexpr uint8_t temperatureDisplayMaxAgeMs = 150;

// Diagnostic freshness of a published ADC batch. Heater grants additionally
// require a live, single-use Timer3 reservation, checked separately by the HAL.
inline bool temperaturePublicationFresh(uint32_t now, uint32_t publishedAt) {
    return uint32_t(now - publishedAt) <= temperatureControlMaxAgeMs;
}
