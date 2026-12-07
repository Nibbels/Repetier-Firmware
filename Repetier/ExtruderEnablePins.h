#pragma once

#include <stdint.h>
#include "FastIO.h"

// Only board-defined stepper enable pins are supported. Both supported Mega
// enable pins are ordinary GPIO (not output-compare pins).
namespace ExtruderEnablePins {
inline void configure(uint8_t id) {
    (void)id;
#if EXT0_ENABLE_PIN > -1
    if (id == 0) {
        // Preload the inactive latch before driving the pin. Do not
        // inherit an active latch after a software restart.
        Gpio::Pin<EXT0_ENABLE_PIN>::write(!EXT0_ENABLE_ON);
        Gpio::Pin<EXT0_ENABLE_PIN>::setOutput();
    }
#endif
#if NUM_EXTRUDER > 1 && EXT1_ENABLE_PIN > -1
    if (id == 1) {
        // Preload the inactive latch before driving the pin. Do not
        // inherit an active latch after a software restart.
        Gpio::Pin<EXT1_ENABLE_PIN>::write(!EXT1_ENABLE_ON);
        Gpio::Pin<EXT1_ENABLE_PIN>::setOutput();
    }
#endif
}
inline void write(uint8_t id, bool enabled) {
    (void)id;
    (void)enabled;
#if EXT0_ENABLE_PIN > -1
    if (id == 0) Gpio::Pin<EXT0_ENABLE_PIN>::write(enabled == bool(EXT0_ENABLE_ON));
#endif
#if NUM_EXTRUDER > 1 && EXT1_ENABLE_PIN > -1
    if (id == 1) Gpio::Pin<EXT1_ENABLE_PIN>::write(enabled == bool(EXT1_ENABLE_ON));
#endif
}
}
