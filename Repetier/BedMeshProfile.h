#pragma once

#include <stdint.h>
#include <math.h>
#include "EepromZoneIntegrity.h"

// A persistent calibration profile separates measured shape, absolute
// reference and the operator's adjustment. SenseOffset is never serialized.
namespace BedMeshProfile {

// 1/128 um: a stock 1280-step/mm motor step is exactly 100 units and
// every integer-um operator edit is exact. Use one quantization after
// combining reference, manual and live correction, not per button press.
constexpr int32_t finePerMicrometer = 128;
constexpr float finePerMillimeter = 128000.0f;
constexpr int32_t manualLimitMicrometers = 10000;

inline bool add(int32_t a, int32_t b, int32_t& result) {
    if ((b > 0 && a > INT32_MAX - b) || (b < 0 && a < INT32_MIN - b))
        return false;
    result = a + b;
    return true;
}

inline bool micrometersToFine(int32_t value, int32_t& result) {
    if (value < INT32_MIN / finePerMicrometer || value > INT32_MAX / finePerMicrometer)
        return false;
    result = value * finePerMicrometer;
    return true;
}

inline bool nearestInteger(float value, int32_t& result) {
    const float rounded = roundf(value);
    if (!(rounded >= -2147483648.0f && rounded < 2147483648.0f))
        return false;
    result = static_cast<int32_t>(rounded);
    return true;
}

inline bool validResolution(float stepsPerMm) {
    return stepsPerMm >= 1.0f && stepsPerMm < 65536.0f;
}

inline bool fineToSteps(int32_t fine, float stepsPerMm, int32_t& result) {
    return validResolution(stepsPerMm)
        && nearestInteger(float(fine) * stepsPerMm / finePerMillimeter, result);
}

// Calibration is a cold path. Do not silently accept a reference for which
// the current resolution cannot reproduce the measured whole-step position.
inline bool stepsToFine(int32_t steps, float stepsPerMm, int32_t& result) {
    int32_t candidate, back;
    if (!validResolution(stepsPerMm)
        || !nearestInteger(float(steps) * finePerMillimeter / stepsPerMm, candidate)
        || !fineToSteps(candidate, stepsPerMm, back) || back != steps)
        return false;
    result = candidate;
    return true;
}

struct Offset {
    int32_t referenceFine;
    int32_t manualMicrometers;

    bool valid() const {
        return manualMicrometers >= -manualLimitMicrometers
            && manualMicrometers <= manualLimitMicrometers;
    }

    bool combinedFine(int32_t senseMicrometers, int32_t& result) const {
        int32_t correction, fine;
        return valid() && add(manualMicrometers, senseMicrometers, correction)
            && micrometersToFine(correction, fine) && add(referenceFine, fine, result);
    }

    bool effectiveSteps(int32_t senseMicrometers, float stepsPerMm, int32_t& result) const {
        int32_t fine;
        return combinedFine(senseMicrometers, fine) && fineToSteps(fine, stepsPerMm, result);
    }

    // Exact integer transfer: no step rounding and no mesh rewrite.
    bool normalize() {
        int32_t normalized;
        if (!combinedFine(0, normalized))
            return false;
        referenceFine = normalized;
        manualMicrometers = 0;
        return true;
    }

    // Recalibrate the absolute reference, not the user correction or mesh
    // relief. Zero percent is a genuine no-op; 100% replaces the reference.
    bool learn(int32_t measuredReferenceFine, uint8_t percent) {
        if (percent > 100)
            return false;
        if (!percent)
            return true;
        int32_t current;
        if (!combinedFine(0, current))
            return false;
        // Unsigned distance spans the entire signed32 endpoint domain.
        // Split before multiplying: q*p <= distance, r*p+50 <= 9950.
        const bool increasing = measuredReferenceFine >= current;
        const uint32_t from = uint32_t(current), to = uint32_t(measuredReferenceFine);
        const uint32_t distance = increasing ? to - from : from - to;
        const uint32_t q = distance / 100U;
        const uint32_t r = distance % 100U;
        const uint32_t advance = q * percent + (r * percent + 50U) / 100U;
        // The rounded result stays between the admitted endpoints.
        const uint32_t next = increasing ? from + advance : from - advance;
        referenceFine = next <= uint32_t(INT32_MAX) ? int32_t(next)
            : -1 - int32_t(UINT32_MAX - next);
        manualMicrometers = 0;
        return true;
    }
};

// Candidate format 10 in the unused upper half of the 32 KiB device.
// A page-aligned header is independent of every mesh-payload page. The
// selector occupies its own page, outside the ten calibration profiles.
// Slot 0 is the public flat/off profile; positive slots are measured.
constexpr uint16_t formatVersion = 10;
constexpr uint16_t pageSize = 64;
constexpr uint16_t sectorSize = 1536;
constexpr uint16_t firstAddress = 16384;
constexpr uint8_t maxSlots = 9;
constexpr uint16_t selectorAddress = firstAddress + (maxSlots + 1) * sectorSize;
constexpr uint16_t payloadCapacity = sectorSize - pageSize;
constexpr uint8_t headerSize = 18;
constexpr uint8_t crcOffset = 14;
static_assert(firstAddress >= 10 * 1536 && firstAddress % pageSize == 0
              && sectorSize % pageSize == 0 && selectorAddress + pageSize <= 32768,
              "profile layout must preserve legacy area and page boundaries");

inline uint16_t slotAddress(uint8_t slot) { return firstAddress + uint16_t(slot) * sectorSize; }
inline uint32_t payloadSize(uint8_t x, uint8_t y) { return 2UL * (uint32_t(x) + y + uint32_t(x) * y); }

struct Header {
    uint8_t slot, x, y;
    Offset offset;

    bool valid() const {
        int32_t combined;
        if (slot > maxSlots || !offset.combinedFine(0, combined))
            return false;
        if (slot == 0)
            return !x && !y && !offset.referenceFine;
        return x >= 2 && y >= 2 && payloadSize(x, y) <= payloadCapacity;
    }
};

inline void put16(uint8_t* bytes, uint16_t v) {
    bytes[0] = uint8_t(v); bytes[1] = uint8_t(v >> 8);
}
inline void put32(uint8_t* bytes, uint32_t v) {
    for (uint8_t i = 0; i < 4; ++i) bytes[i] = uint8_t(v >> (8 * i));
}
inline uint16_t get16(const uint8_t* bytes) { return uint16_t(bytes[0]) | (uint16_t(bytes[1]) << 8); }
inline uint32_t get32(const uint8_t* bytes) {
    uint32_t v = 0;
    for (uint8_t i = 0; i < 4; ++i) v |= uint32_t(bytes[i]) << (8 * i);
    return v;
}
inline int32_t getSigned32(const uint8_t* bytes) {
    const uint32_t v = get32(bytes);
    return v <= uint32_t(INT32_MAX) ? int32_t(v) : -1 - int32_t(UINT32_MAX - v);
}

constexpr uint32_t crcStart = 0xffffffffUL;
inline uint32_t appendCrc(uint32_t state, const uint8_t* bytes, uint8_t size) {
    for (uint8_t i = 0; i < size; ++i) state = EepromZones::crc32Byte(state, bytes[i]);
    return state;
}

// Payload first, header second: a cached, verified payload CRC state can be
// reused for every header-only update. No raw struct padding or host ABI.
inline bool encode(const Header& h, uint32_t payloadCrc, uint8_t (&bytes)[headerSize]) {
    if (!h.valid() || (!h.slot && payloadCrc != crcStart))
        return false;
    put16(bytes, formatVersion);
    bytes[2] = h.slot;
    bytes[3] = h.x;
    bytes[4] = h.y;
    bytes[5] = 0; // reserved, included in CRC
    put32(bytes + 6, uint32_t(h.offset.referenceFine));
    put32(bytes + 10, uint32_t(h.offset.manualMicrometers));
    put32(bytes + crcOffset, appendCrc(payloadCrc, bytes, crcOffset) ^ crcStart);
    return true;
}

// Parse only for bounded payload-length admission; do not publish anything
// to the active profile before verify() and geometric validation succeed.
inline bool decodeHeader(const uint8_t (&bytes)[headerSize], uint8_t expectedSlot, Header& result) {
    if (get16(bytes) != formatVersion || bytes[2] != expectedSlot || bytes[5])
        return false;
    const Header h{bytes[2], bytes[3], bytes[4], {getSigned32(bytes + 6), getSigned32(bytes + 10)}};
    if (!h.valid())
        return false;
    result = h;
    return true;
}

inline bool verify(const uint8_t (&bytes)[headerSize], uint8_t expectedSlot, uint32_t payloadCrc, Header& result) {
    Header h{};
    if (!decodeHeader(bytes, expectedSlot, h) || (!h.slot && payloadCrc != crcStart)
        || get32(bytes + crcOffset) != (appendCrc(payloadCrc, bytes, crcOffset) ^ crcStart))
        return false;
    result = h;
    return true;
}

} // namespace BedMeshProfile
