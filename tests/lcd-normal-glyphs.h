#pragma once

#include <cstdint>

// Independent normal CGRAM oracle from the established LCD contract.
// Do not derive these expected pixels from the current firmware arrays.
// Slot 0 has no defined normal glyph; slots 1..7 can be addressed by M117.
static constexpr uint8_t expectedNormalGlyphs[7][8] = {
    {4,14,21,4,28,0,0,0},
    {4,10,4,0,0,0,0,0},
    {0,31,31,31,31,31,0,0},
    {0,31,17,17,17,31,0,0},
    {4,10,10,10,14,31,31,14},
    {0,24,24,28,30,31,31,7},
    {17,10,4,17,4,10,17,17}
};
