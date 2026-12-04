#ifndef RF_BINARY_FRAME_H
#define RF_BINARY_FRAME_H

#include <stdint.h>

namespace BinaryFrame {
constexpr uint8_t textCapacity = 80; // V2 length byte plus payload

// Supply a primary flag word, the second word for V2 and a length byte for V2 text.
// Even all sixteen extension bits and clipped text total at most 185 bytes.
// Account for reserved extension fields as four bytes on the wire so a frame
// can be consumed and rejected without admitting a partial command.
inline uint8_t size(const uint8_t* bytes) {
    const uint16_t fields = uint16_t(bytes[0]) | (uint16_t(bytes[1]) << 8);
    const bool v2 = fields & 0x1000;
    uint8_t count = 4; // first flag word and Fletcher checksum
    if (fields & 1) count += 2; // N
    if (fields & 2) count += v2 ? 2 : 1; // M
    if (fields & 4) count += v2 ? 2 : 1; // G
    if (fields & 8) count += 4; // X
    if (fields & 16) count += 4; // Y
    if (fields & 32) count += 4; // Z
    if (fields & 64) count += 4; // E
    if (fields & 256) count += 4; // F
    if (fields & 512) ++count; // T
    if (fields & 1024) count += 4; // S
    if (fields & 2048) count += 4; // P
    if (v2) {
        count += 2;
        uint16_t extended = uint16_t(bytes[2]) | (uint16_t(bytes[3]) << 8);
        while (extended) {
            count += 4;
            extended &= extended - 1; // one float per set bit
        }
    }
    if (fields & 0x8000) {
        if (!v2) return count + 16;
        count += bytes[4] < textCapacity ? bytes[4] + 1 : textCapacity;
    }
    return count;
}
}

#endif
