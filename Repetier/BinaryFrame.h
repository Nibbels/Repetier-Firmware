#pragma once

#include "GCodeFields.h"

namespace BinaryFrame {
constexpr uint8_t textCapacity = 80; // V2 length byte plus payload

// 256 == 1 mod 255. Folding two bytes yields at most 510, but
// our largest input is 64493, so one subtraction suffices.
inline uint8_t reduce255(uint16_t sum) {
    const uint16_t folded = uint8_t(sum) + (sum >> 8);
    return folded >= 255 ? folded - 255 : folded;
}

inline bool validChecksum(const uint8_t* buffer, uint8_t length) {
    // At block entry both residues are <= 254. For 21 bytes of 0xff,
    // first <= 5609 and second <= 254 + 21*254 + 231*255 = 64493.
    uint16_t first = 0, second = 0;
    uint8_t remaining = length - 2;
    while (remaining) {
        uint8_t count = remaining > 21 ? 21 : remaining;
        remaining -= count;
        do {
            first += *buffer++;
            second += first;
        } while (--count);
        first = reduce255(first);
        second = reduce255(second);
    }
    return first == buffer[0] && second == buffer[1];
}

// Supply a primary flag word, the second word for V2 and a length byte for V2 text.
// Even all sixteen extension bits and clipped text total at most 185 bytes.
// Account for reserved extension fields as four bytes on the wire so a frame
// can be consumed and rejected without admitting a partial command.
inline uint8_t size(const uint8_t* bytes) {
    const uint16_t fields = uint16_t(bytes[0]) | (uint16_t(bytes[1]) << 8);
    const bool v2 = fields & GCodeFields::version2;
    uint8_t count = 4; // first flag word and Fletcher checksum
    if (fields & GCodeFields::NField) count += 2; // N
    if (fields & GCodeFields::MField) count += v2 ? 2 : 1; // M
    if (fields & GCodeFields::GField) count += v2 ? 2 : 1; // G
    if (fields & GCodeFields::XField) count += 4; // X
    if (fields & GCodeFields::YField) count += 4; // Y
    if (fields & GCodeFields::ZField) count += 4; // Z
    if (fields & GCodeFields::EField) count += 4; // E
    if (fields & GCodeFields::FField) count += 4; // F
    if (fields & GCodeFields::TField) ++count; // T
    if (fields & GCodeFields::SField) count += 4; // S
    if (fields & GCodeFields::PField) count += 4; // P
    if (v2) {
        count += 2;
        uint16_t extended = uint16_t(bytes[2]) | (uint16_t(bytes[3]) << 8);
        while (extended) {
            count += 4;
            extended &= extended - 1; // one float per set bit
        }
    }
    if (fields & GCodeFields::textField) {
        if (!v2) return count + 16;
        count += bytes[4] < textCapacity ? bytes[4] + 1 : textCapacity;
    }
    return count;
}
}

