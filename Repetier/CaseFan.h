#pragma once

#include <stdint.h>

namespace CaseFan {

// Existing EEPROM encoding: zero remains the automatic factory default.
enum class Mode : uint8_t { Auto = 0, Off = 1, On = 2 };
Mode mode();
void setMode(Mode mode);
// Restore validated settings without writing an uninitialized GPIO.
void restoreMode(Mode mode);
void initialize();
void cutForReset();
// Foreground temperature tick, after all controller readings are updated.
void service();

}
