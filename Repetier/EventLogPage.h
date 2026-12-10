#pragma once

#include "EepromZoneIntegrity.h"
#include <stdint.h>
#include <string.h>

// External diagnostic page codec and transaction protocol.
// This is a page codec and transaction protocol, not a transport or ring
// admission owner. No EEPROM/TWI access, wait, clock, ISR or global object.
namespace EventLogPage {
constexpr uint16_t slots = 256, regionBytes = 0x4000;
constexpr uint8_t pageBytes = 64, payloadBytes = 26, bytes = 56;
constexpr uint8_t markerBytes = 4, payloadOffset = 10, baseCrcOffset = 36;
constexpr uint8_t cellStart = 40, cellBytes = 8;
constexpr uint32_t marker = 0x966958a7UL; // explicit little-endian wire bytes
constexpr uint8_t magic = 0xd6, version = 3; // provisional format, not a released ID
static_assert(uint32_t(slots) * pageBytes == regionBytes, "diagnostic region");
static_assert(payloadOffset + payloadBytes == baseCrcOffset &&
              baseCrcOffset + 4 == cellStart && cellStart + 2 * cellBytes == bytes &&
              bytes <= pageBytes, "diagnostic page geometry");

inline uint8_t octet(uint32_t v, uint8_t i) { return uint8_t(v >> (8 * i)); }
inline uint32_t le(const uint8_t* p) {
    uint32_t v = 0;
    for (uint8_t i = 0; i < 4; ++i) v |= uint32_t(p[i]) << (8 * i);
    return v;
}
inline uint8_t slotOf(uint32_t seq) { return uint8_t(seq - uint32_t(1)); }
inline uint32_t satAdd(uint32_t a, uint32_t b) { return b > UINT32_MAX - a ? UINT32_MAX : a + b; }
using EepromZones::crc32Byte;
inline uint32_t crcWord(uint32_t crc, uint32_t v) {
    for (uint8_t i = 0; i < 4; ++i) crc = crc32Byte(crc, octet(v, i));
    return crc;
}
inline uint32_t baseCrc(uint8_t slot, uint32_t seq, const uint8_t* payload) {
    uint32_t c = crc32Byte(crc32Byte(UINT32_MAX, slot), 0);
    c = crc32Byte(crc32Byte(c, magic), version);
    c = crcWord(c, seq);
    for (uint8_t i = 0; i < payloadBytes; ++i) c = crc32Byte(c, payload[i]);
    return c ^ UINT32_MAX;
}
inline uint32_t cellCrc(uint8_t slot, uint32_t seq, uint32_t base, uint8_t cell, uint32_t count) {
    uint32_t c = crc32Byte(UINT32_MAX, 0xc6);
    c = crcWord(crcWord(c, seq), base);
    c = crc32Byte(crc32Byte(c, slot), cell);
    return crcWord(c, count) ^ UINT32_MAX;
}
struct Record {
    uint32_t seq = 0, base = 0, count = 1;
    uint8_t dest = 0;
};
// CRC detects corruption, not all arbitrary interrupted/collateral writes.
// Counter recovery assumes the base and the other cell survive an addressed
// cell write. Decode never grants a transport lease or machine admission.
// Full and base-only decode share the same record integrity rules. The
// short read intentionally does not inspect any stale count-cell bytes.
inline bool decodePage(uint8_t slot, const uint8_t* p, uint8_t length, Record& out) {
    if (!p || (length != bytes && length != cellStart)) return false;
    if (le(p) != marker || p[4] != magic || p[5] != version || !(p[35] & 63)) return false;
    const uint32_t seq = le(p + 6), base = le(p + baseCrcOffset);
    if (slotOf(seq) != slot || baseCrc(slot, seq, p + payloadOffset) != base) return false;
    if (length == cellStart) {
        out.seq = seq; out.base = base; out.count = 1; out.dest = 0;
        return true; // base-only caller must not publish the real count yet
    }
    uint32_t counts[2] = {0, 0};
    for (uint8_t i = 0; i < 2; ++i) {
        const auto* q = p + cellStart + cellBytes * i;
        const uint32_t n = le(q);
        if (n >= 2 && le(q + 4) == cellCrc(slot, seq, base, i, n)) counts[i] = n;
    }
    out.seq = seq;
    out.base = base;
    out.dest = counts[0] <= counts[1] ? 0 : 1;
    out.count = counts[1 - out.dest] ? counts[1 - out.dest] : 1;
    return true;
}

inline bool decode(uint8_t slot, const uint8_t (&p)[bytes], Record& out) {
    return decodePage(slot, p, bytes, out);
}

enum class Operation : uint8_t { Write = 1, Read = 2 };
struct Unit {
    Operation operation;
    uint16_t address;
    uint8_t length;
    uint8_t* data;
};
enum class Status : uint8_t { Idle, Active, Committed, Failed, ReadReady };
enum class Repeat : uint8_t { Rejected, Started, Unchanged };

// One staging buffer, one non-reentrant foreground owner. A successful
// request leases data until exactly one complete() after actual device
// completion (including readiness for writes) or confirmed abort/unwind.
// Caller may defer the unit while waiting for transport admission, but must
// not substitute another unit, mutate write data or release/move the owner.
// A false request leaves the output untouched. complete(false) is sticky;
// it does not mean temporary busy. No retry/reset API for uncertain writes.
// Reconstruct only after releasing all leases and re-recovering the medium.
class Transaction {
    enum class Phase : uint8_t {
        Idle, Invalidate, CheckInvalid, Body, CheckBody, Commit, CheckFull,
        Count, CheckCount, Done, Failed, ReadPage, ReadReady
    };
    Phase phase_ = Phase::Idle;
    bool outstanding_ = false;
    const uint8_t* source_ = nullptr;
    uint32_t seq_ = 0, base_ = 0, target_ = 0, cellCrc_ = 0;
    uint8_t slot_ = 0, cell_ = 0;
    uint8_t readLength_ = 0;
    // One contiguous array; the first two bytes are the wire address prefix.
    // Unit.data always points to element 2 of this array, never a subobject.
    uint8_t frame_[bytes + 2];
    uint8_t* buffer() { return frame_ + 2; }
    const uint8_t* buffer() const { return frame_ + 2; }

    bool available() const { return phase_ == Phase::Idle || phase_ == Phase::Done; }
    uint8_t baseByte(uint8_t i) const {
        if (i < markerBytes) return octet(marker, i);
        if (i == 4) return magic;
        if (i == 5) return version;
        if (i < payloadOffset) return octet(seq_, i - 6);
        if (i < baseCrcOffset) return source_[i - payloadOffset];
        if (i < cellStart) return octet(base_, i - baseCrcOffset);
        return 0; // clear both stale count cells before marker commit
    }
    uint8_t countByte(uint8_t i) const { return i < 4 ? octet(target_, i) : octet(cellCrc_, i - 4); }
    bool check(uint8_t offset, uint8_t n) const {
        for (uint8_t i = 0; i < n; ++i) if (buffer()[i] != baseByte(offset + i)) return false;
        return true;
    }
    void finish(bool ok) {
        source_ = nullptr;
        phase_ = ok ? Phase::Done : Phase::Failed;
    }
public:
    Transaction() = default;
    Transaction(const Transaction&) = delete;
    Transaction& operator=(const Transaction&) = delete;

    Status status() const {
        return phase_ == Phase::Idle ? Status::Idle : phase_ == Phase::Done ? Status::Committed :
               phase_ == Phase::Failed ? Status::Failed :
               phase_ == Phase::ReadReady ? Status::ReadReady : Status::Active;
    }
    bool outstanding() const { return outstanding_; }

    // Caller has recovered/owns the correct next slot and immutable evidence.
    // Payload is borrowed until terminal status; no I/O at admission.
    bool append(uint32_t seq, const uint8_t (&payload)[payloadBytes]) {
        if (!available() || !(payload[payloadBytes - 1] & 63)) return false;
        source_ = payload;
        seq_ = seq;
        slot_ = slotOf(seq);
        base_ = baseCrc(slot_, seq, source_);
        phase_ = Phase::Invalidate;
        return true;
    }
    // Read into the same owned workspace. No other request may reuse it
    // until the transport has completed and the consumer releases the read.
    bool readPage(uint8_t slot, uint8_t length) {
        if (!available() || (length != cellStart && length != bytes)) return false;
        slot_ = slot;
        readLength_ = length;
        phase_ = Phase::ReadPage;
        return true;
    }
    const uint8_t* readData() const { return phase_ == Phase::ReadReady ? buffer() : nullptr; }
    bool readBase(Record& out) const {
        return phase_ == Phase::ReadReady && readLength_ == cellStart &&
               decodePage(slot_, buffer(), cellStart, out);
    }
    bool readRecord(Record& out) const {
        return phase_ == Phase::ReadReady && readLength_ == bytes &&
               decodePage(slot_, buffer(), bytes, out);
    }
    bool releaseRead() {
        if (phase_ != Phase::ReadReady) return false;
        phase_ = Phase::Idle;
        return true;
    }
    // Caller has established latest-page identity. A successful repeat
    // consumes the full read lease directly, without copying 56 bytes.
    Repeat repeatRead(uint32_t delta) {
        if (phase_ != Phase::ReadReady || readLength_ != bytes) return Repeat::Rejected;
        Record r;
        if (!decodePage(slot_, buffer(), bytes, r)) return Repeat::Rejected;
        return beginRepeat(slot_, r, delta);
    }
    // Caller supplies the complete, current, exclusively owned newest page.
    // Read/validate synchronously in RAM; never retain the page reference.
    // A count-only update does not allocate or advance a logical sequence.
    Repeat repeat(uint8_t slot, const uint8_t (&page)[bytes], uint32_t delta) {
        if (!available()) return Repeat::Rejected;
        Record r;
        if (!decode(slot, page, r)) return Repeat::Rejected;
        return beginRepeat(slot, r, delta);
    }
private:
    Repeat beginRepeat(uint8_t slot, const Record& r, uint32_t delta) {
        target_ = satAdd(r.count, delta);
        if (target_ == r.count) { finish(true); return Repeat::Unchanged; }
        slot_ = slot;
        seq_ = r.seq;
        base_ = r.base;
        cell_ = r.dest;
        cellCrc_ = cellCrc(slot_, seq_, base_, cell_, target_);
        phase_ = Phase::Count;
        return Repeat::Started;
    }
public:
    bool request(Unit& unit) {
        if (outstanding_) return false;
        uint8_t off = 0, n;
        Operation op = Operation::Read;
        switch (phase_) {
        case Phase::Invalidate:
            n = markerBytes; memset(buffer(), 0, n); op = Operation::Write; break;
        case Phase::CheckInvalid:
            n = markerBytes; break;
        case Phase::Body:
            off = markerBytes; n = bytes - markerBytes;
            for (uint8_t i = 0; i < n; ++i) buffer()[i] = baseByte(off + i);
            op = Operation::Write; break;
        case Phase::CheckBody:
            off = markerBytes; n = bytes - markerBytes; break;
        case Phase::Commit:
            n = markerBytes;
            for (uint8_t i = 0; i < n; ++i) buffer()[i] = octet(marker, i);
            op = Operation::Write; break;
        case Phase::CheckFull:
            n = bytes; break;
        case Phase::Count:
            off = cellStart + cellBytes * cell_; n = cellBytes;
            for (uint8_t i = 0; i < n; ++i) buffer()[i] = countByte(i);
            op = Operation::Write; break;
        case Phase::CheckCount:
            off = cellStart + cellBytes * cell_; n = cellBytes; break;
        case Phase::ReadPage:
            n = readLength_; break;
        default: return false;
        }
        unit = Unit{op, uint16_t(uint16_t(slot_) * pageBytes + off), n, buffer()};
        outstanding_ = true;
        return true;
    }
    bool complete(bool ok) {
        if (!outstanding_) return false;
        outstanding_ = false;
        if (!ok) { finish(false); return true; }
        switch (phase_) {
        case Phase::Invalidate: phase_ = Phase::CheckInvalid; break;
        case Phase::CheckInvalid:
            if (le(buffer()) == 0) phase_ = Phase::Body; else finish(false);
            break;
        case Phase::Body: phase_ = Phase::CheckBody; break;
        case Phase::CheckBody:
            // Exact readback alone is insufficient if a borrowed source
            // was changed since admission. Check the actual readback CRC
            // before publishing the marker (still require immutable source).
            if (check(markerBytes, bytes - markerBytes) &&
                baseCrc(slot_, seq_, buffer() + payloadOffset - markerBytes) == base_)
                phase_ = Phase::Commit;
            else finish(false);
            break;
        case Phase::Commit: phase_ = Phase::CheckFull; break;
        case Phase::CheckFull: finish(check(0, bytes)); break;
        case Phase::Count: phase_ = Phase::CheckCount; break;
        case Phase::ReadPage: phase_ = Phase::ReadReady; break;
        case Phase::CheckCount:
            for (uint8_t i = 0; i < cellBytes; ++i) {
                if (buffer()[i] != countByte(i)) { finish(false); return true; }
            }
            finish(true); break;
        default: finish(false); break;
        }
        return true;
    }
};
} // namespace EventLogPage
