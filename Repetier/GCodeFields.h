#pragma once

#include <stdint.h>

// Repetier Binary V1/V2 wire layout, also used by decoded ASCII commands.
// Do not renumber: these bit positions are part of the host protocol.
namespace GCodeFields {
// Whole receive frame: ASCII delimiter or binary checksum included.
constexpr uint8_t maxReceiveFrameBytes = 96;

enum Primary : uint16_t {
    NField = 1u << 0, // uint16_t
    MField = 1u << 1, // V1 uint8_t, V2 uint16_t
    GField = 1u << 2, // V1 uint8_t, V2 uint16_t
    XField = 1u << 3, // float
    YField = 1u << 4, // float
    ZField = 1u << 5, // float
    EField = 1u << 6, // float
    binaryMarker = 1u << 7,
    FField = 1u << 8, // float
    TField = 1u << 9, // uint8_t
    SField = 1u << 10, // int32_t
    PField = 1u << 11, // int32_t
    version2 = 1u << 12,
    futureExtension = 1u << 13, // reserved, not supported
    internalFlag = 1u << 14, // historical wire flag, not supported
    textField = 1u << 15 // V1 fixed 16 bytes, V2 length byte and text
};

constexpr uint16_t reservedPrimaryFields = futureExtension | internalFlag;
constexpr uint16_t commandFields = MField | GField | FField | TField;
constexpr uint16_t mMetadataFields = NField | MField | binaryMarker | version2;

// V2 second word: one float per set bit, in this order.
enum ExtensionIndex : uint8_t {
    IIndex, JIndex, RIndex, DIndex, CIndex, HIndex,
    AIndex, BIndex, KIndex, LIndex, OIndex, extensionCount
};

enum Extension : uint16_t {
    IField = 1u << IIndex,
    JField = 1u << JIndex,
    RField = 1u << RIndex,
    DField = 1u << DIndex,
    CField = 1u << CIndex,
    HField = 1u << HIndex,
    AField = 1u << AIndex,
    BField = 1u << BIndex,
    KField = 1u << KIndex,
    LField = 1u << LIndex,
    OField = 1u << OIndex,
    formatError = 1u << 15 // decoded-command status only; reserved on the wire
};

constexpr uint16_t extensionFields = (1u << extensionCount) - 1;
constexpr uint16_t reservedExtensionFields = uint16_t(~extensionFields);

// Byte-wise framing and preview need not load a whole 16-bit word.
constexpr uint8_t lowByteMask(uint16_t fields) { return uint8_t(fields); }
constexpr uint8_t highByteMask(uint16_t fields) { return uint8_t(fields >> 8); }
} // namespace GCodeFields
