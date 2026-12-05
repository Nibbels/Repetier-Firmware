#pragma once

#include <stdint.h>

// Diagnostic freshness of a published ADC batch. Heater grants additionally
// require a live, single-use Timer3 reservation, checked separately by the HAL.
inline bool temperaturePublicationFresh(uint32_t now, uint32_t publishedAt) {
    return uint32_t(now - publishedAt) <= 100;
}
