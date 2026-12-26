#pragma once

#include <stdint.h>

namespace CaseFan {

// Shared by X19, X42, X44 and X45. A zeroed accessory is off.
enum class Mode : uint8_t { Off = 0, On = 1, Auto = 2 };
constexpr Mode next(Mode value) {
    return value == Mode::Off ? Mode::Auto : value == Mode::Auto ? Mode::On : Mode::Off;
}
bool coolingRequested();
Mode mode();
void setMode(Mode mode);
// Restore validated settings without writing an uninitialized GPIO.
void restoreMode(Mode mode);
void initialize();
void cutForReset();
// Foreground temperature tick, after all controller readings are updated.
void service();

}
