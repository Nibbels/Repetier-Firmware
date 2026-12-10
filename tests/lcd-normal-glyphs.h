#pragma once

#include <cstdint>

// Independent normal CGRAM oracle from the established LCD contract.
// Do not derive these expected pixels from the current firmware arrays.
// Slots 1..7 remain addressable by M117. Slot0 is the approved selection triangle.
static constexpr uint8_t expectedNormalGlyphs[7][8] = {
    {4,14,21,4,28,0,0,0},
    {4,10,4,0,0,0,0,0},
    {0,31,31,31,31,31,0,0},
    {0,31,17,17,17,31,0,0},
    {4,10,10,10,14,31,31,14},
    {0,24,24,28,30,31,31,7},
    {17,10,4,17,4,10,17,17}
};

static constexpr uint8_t expectedSelectorGlyph[8] = {16,24,28,30,28,24,16,0};
// Independent Move-bank glyphs in the order up/down/left/right.
static constexpr uint8_t expectedMoveArrowGlyphs[4][8] = {
    {4,14,31,4,4,4,4,0},
    {4,4,4,4,31,14,4,0},
    {4,8,16,31,16,8,4,0},
    {4,2,1,31,1,2,4,0}
};
