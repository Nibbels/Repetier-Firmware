#pragma once

#include <string.h>
#include "BedMeshProfile.h"

// Single on-wire profile implementation. The production backend is the
// bounded external EEPROM page driver; the host backend can cut programming
// at any byte. No allocation, second mesh or raw C++ object serialization.
namespace BedMeshProfile {

enum class Result : uint8_t { Ok, Empty, Invalid, TransportFault };

struct Verified {
    Header header;
    uint32_t payloadCrc;
};

template<class IO> class Store {
    IO& io_;
    static constexpr uint8_t selectorSize = 8;

    template<unsigned N> bool writeVerified(uint16_t address, const uint8_t (&bytes)[N]) {
        uint8_t actual[N];
        return io_.writePage(address, bytes, N) && io_.read(address, actual, N)
            && !memcmp(bytes, actual, N);
    }

    static bool erased(const uint8_t* bytes, uint8_t size) {
        for (uint8_t i = 0; i < size; ++i)
            if (bytes[i] != 0xff) return false;
        return true;
    }

    static void encodeSelector(uint8_t slot, uint8_t (&bytes)[selectorSize]) {
        put16(bytes, formatVersion);
        bytes[2] = slot;
        bytes[3] = 0;
        put32(bytes + 4, appendCrc(crcStart, bytes, 4) ^ crcStart);
    }

    bool commit(const Header& header, uint32_t crc, Verified& result) {
        uint8_t bytes[headerSize];
        if (!encode(header, crc, bytes) || !writeVerified(slotAddress(header.slot), bytes))
            return false;
        result = {header, crc};
        return true;
    }

    static uint8_t chunkSize(uint16_t remaining) {
        return remaining > pageSize ? uint8_t(pageSize) : uint8_t(remaining);
    }

public:
    explicit Store(IO& io) : io_(io) {}

    Result readSelector(uint8_t& slot) {
        uint8_t bytes[selectorSize], expected[selectorSize];
        if (!io_.read(selectorAddress, bytes, sizeof(bytes)))
            return Result::TransportFault;
        if (erased(bytes, sizeof(bytes))) return Result::Empty;
        if (bytes[2] > maxSlots) return Result::Invalid;
        encodeSelector(bytes[2], expected);
        if (memcmp(bytes, expected, sizeof(bytes))) return Result::Invalid;
        slot = bytes[2];
        return Result::Ok;
    }

    bool select(uint8_t slot) {
        if (slot > maxSlots) return false;
        uint8_t old;
        const Result state = readSelector(old);
        if (state == Result::TransportFault) return false;
        if (state == Result::Ok && old == slot) return true;
        uint8_t bytes[selectorSize];
        encodeSelector(slot, bytes);
        return writeVerified(selectorAddress, bytes);
    }

    // Revocation is durable before payload changes or geometry admission.
    // Header and payload never share a physical page.
    bool invalidate(uint8_t slot) {
        if (slot > maxSlots) return false;
        uint8_t version[2];
        const uint16_t address = slotAddress(slot);
        if (!io_.read(address, version, sizeof(version))) return false;
        if (get16(version) != formatVersion) return true;
        const uint8_t invalid[2] = {0, 0};
        return writeVerified(address, invalid);
    }

    // Source is an already semantically validated, immutable word provider.
    // Words are X coordinates, Y coordinates, then x-major unsigned depths.
    // Every payload page is read back and compared with the source before
    // publishing the final CRC header. The old header is invalidated first.
    template<class Source> bool save(const Header& header, Source& source, Verified& result) {
        if (!header.valid() || !invalidate(header.slot)) return false;
        const uint16_t size = uint16_t(payloadSize(header.x, header.y));
        const uint16_t start = slotAddress(header.slot) + pageSize;
        uint32_t crc = crcStart;
        uint8_t buffer[pageSize];
        for (uint16_t pos = 0; pos < size;) {
            const uint8_t count = chunkSize(size - pos);
            for (uint8_t i = 0; i < count; i += 2)
                put16(buffer + i, source.word((pos + i) / 2));
            if (!io_.writePage(start + pos, buffer, count)
                || !io_.read(start + pos, buffer, count)) return false;
            for (uint8_t i = 0; i < count; i += 2)
                if (get16(buffer + i) != source.word((pos + i) / 2)) return false;
            crc = appendCrc(crc, buffer, count);
            pos += count;
        }
        return commit(header, crc, result);
    }

    // The sink may use the existing working grid as scratch but must NOT
    // publish it in begin()/word()/finish(). Only Result::Ok admits the
    // verified header, geometry and payload CRC as one active snapshot.
    template<class Sink> Result load(uint8_t slot, Sink& sink, Verified& result) {
        if (slot > maxSlots) return Result::Invalid;
        const uint16_t address = slotAddress(slot);
        uint8_t bytes[headerSize];
        if (!io_.read(address, bytes, sizeof(bytes))) return Result::TransportFault;
        if (!get16(bytes) || erased(bytes, sizeof(bytes))) return Result::Empty;
        Header candidate{};
        if (!decodeHeader(bytes, slot, candidate) || !sink.begin(candidate))
            return Result::Invalid;
        const uint16_t size = uint16_t(payloadSize(candidate.x, candidate.y));
        uint8_t buffer[pageSize];
        uint32_t crc = crcStart;
        for (uint16_t pos = 0; pos < size;) {
            const uint8_t count = chunkSize(size - pos);
            if (!io_.read(address + pageSize + pos, buffer, count))
                return Result::TransportFault;
            crc = appendCrc(crc, buffer, count);
            for (uint8_t i = 0; i < count; i += 2)
                if (!sink.word((pos + i) / 2, get16(buffer + i))) return Result::Invalid;
            pos += count;
        }
        if (!verify(bytes, slot, crc, candidate) || !sink.finish())
            return Result::Invalid;
        result = {candidate, crc};
        return Result::Ok;
    }

    // The caller must own a verified profile (no concurrent or recursive
    // storage mutation). The cached payload CRC covers the unchanged shape.
    // An interrupted header write may invalidate the profile, never revive
    // unchecked shape bytes. Do not mutate the active RAM state until OK.
    bool saveOffset(const Verified& before, const Offset& offset, Verified& result) {
        Header next = before.header;
        next.offset = offset;
        if (!next.valid()) return false;
        if (next.offset.referenceFine == before.header.offset.referenceFine
            && next.offset.manualMicrometers == before.header.offset.manualMicrometers) {
            result = before;
            return true;
        }
        return commit(next, before.payloadCrc, result);
    }
};

} // namespace BedMeshProfile
