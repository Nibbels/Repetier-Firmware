#ifndef EXTRUDER_ENABLE_PINS_H
#define EXTRUDER_ENABLE_PINS_H

#include <stdint.h>
#include "fastio.h"

// Only board-defined stepper enable pins are supported. Both supported Mega
// enable pins are ordinary GPIO (not output-compare pins).
namespace ExtruderEnablePins {
inline void configure(uint8_t id) {
    (void)id;
#if EXT0_ENABLE_PIN > -1
    if (id == 0) {
        SET_OUTPUT(EXT0_ENABLE_PIN);
        if (!EXT0_ENABLE_ON) WRITE(EXT0_ENABLE_PIN, true);
    }
#endif
#if NUM_EXTRUDER > 1 && EXT1_ENABLE_PIN > -1
    if (id == 1) {
        SET_OUTPUT(EXT1_ENABLE_PIN);
        if (!EXT1_ENABLE_ON) WRITE(EXT1_ENABLE_PIN, true);
    }
#endif
}
inline void write(uint8_t id, bool enabled) {
    (void)id;
    (void)enabled;
#if EXT0_ENABLE_PIN > -1
    if (id == 0) WRITE(EXT0_ENABLE_PIN, enabled == bool(EXT0_ENABLE_ON));
#endif
#if NUM_EXTRUDER > 1 && EXT1_ENABLE_PIN > -1
    if (id == 1) WRITE(EXT1_ENABLE_PIN, enabled == bool(EXT1_ENABLE_ON));
#endif
}
}
#endif
