// RFx000 internal EEPROM schema. No legacy migration. Header/feature slots
// occupy exactly the first KiB of the upper EEPROM bank. The remaining KiB
// is not owned by this service. Do not assign new IDs by reordering existing ones.
#pragma once
#include <stdint.h>
#ifdef __AVR__
#include <avr/pgmspace.h>
#endif

namespace EepromZones {
constexpr uint16_t Base = 0x0800;
constexpr uint16_t End = 0x0C00; // exclusive
constexpr uint8_t SlotSize = 32;
constexpr uint8_t PayloadOffset = 3;
constexpr uint8_t MaxPayload = 29;
constexpr uint16_t Schema = 6; // Each block also requires its exact payload length.
static_assert(NUM_EXTRUDER == 1 || NUM_EXTRUDER == 2, "explicit fitted-tool profile");
constexpr uint8_t CalibrationStride = 8;
enum Block : uint8_t {
    Admin = 0,
    Geometry = 1,
    Feedrates = 2,
    Jerk = 3,
    Acceleration = 4,
    MotorCurrent = 5,
    ECalibration = 6,
    Wobble = 7,
    Hotend0 = 8,
    Hotend1 = 9,
    BedPid = 10,
    BedSafety = 11,
    Preheat = 12,
    ZOffset = 13,
    SenseOffset = 14,
    Pressure = 15,
    Scan = 16,
    Extruder0Motion = 17,
    Extruder1Motion = 18,
    Ports = 19,
    PartFan = 20,
    System = 21,
    Last = System
};
constexpr uint32_t blockBit(uint8_t id) { return id < 32 ? (uint32_t(1) << id) : 0; }
constexpr uint32_t Active = (blockBit(Last+1) - 1) & ~uint32_t(1);
constexpr uint32_t AllAlerts = Active | blockBit(Admin);
// Keep the logical alert/transaction bit independent of the physical slot.
// Slot 19 (former lighting settings) and slot 22 stay outside the active map.
constexpr uint8_t PortsSlot = 23;
constexpr uint16_t address(uint8_t id) {
    return Base + (uint16_t(id == Ports ? PortsSlot : id) << 5);
}
constexpr uint8_t logicalBlock(uint8_t slot) {
    return slot == PortsSlot ? uint8_t(Ports) : slot == Ports ? 255 : slot;
}
constexpr uint8_t blockOf(uint16_t pos) {
    return pos >= Base && pos < End ? logicalBlock(uint8_t((pos-Base)>>5)) : 255;
}
static_assert(PortsSlot > Last && PortsSlot < 32 && address(Ports) == 0x0AE0, "dedicated port slot");
static_assert(blockOf(0x0A60) > Last && blockOf(0x0AC0) > Last, "retired slots");

inline uint8_t length(uint8_t id) {
    static const uint8_t lengths[]
#ifdef __AVR__
        PROGMEM
#endif
        = {0,21,24,8,26,5,1+CalibrationStride*NUM_EXTRUDER,7,20,20,19,1,8,4,7,12,6,20,20,5,3,2};
#ifdef __AVR__
    return id <= Last ? pgm_read_byte(lengths + id) : 0;
#else
    return id <= Last ? lengths[id] : 0;
#endif
}

// Physical addresses, not public M206 IDs until host compatibility is tested.
// Grouped arrays (motor currents, PID identity) start at their first byte.
// A PID identity is one indivisible three-byte internal patch, not a host field.
struct PidIdentityBytes { uint8_t bytes[3]; };
static_assert(sizeof(PidIdentityBytes)==3, "PID identity storage width");
static_assert(sizeof(float)==4, "settings float is binary32");

enum class Field : uint16_t {
#define EEPROM_SCHEMA_FIELD(name, pos, type) name = pos,
#define EEPROM_SCHEMA_SPECIAL(name, pos, type) EEPROM_SCHEMA_FIELD(name, pos, type)
#include "EepromZoneFieldDefinitions.h"
#undef EEPROM_SCHEMA_SPECIAL
#undef EEPROM_SCHEMA_FIELD
};

// Compile-time type only: no runtime descriptor, pointer, or RAM mirror.
template<Field F> struct FieldStorage;
#define EEPROM_SCHEMA_FIELD(name, pos, type) \
    template<> struct FieldStorage<Field::name> { using Type = type; };
#define EEPROM_SCHEMA_SPECIAL(name, pos, type) EEPROM_SCHEMA_FIELD(name, pos, type)
#include "EepromZoneFieldDefinitions.h"
#undef EEPROM_SCHEMA_SPECIAL
#undef EEPROM_SCHEMA_FIELD
template<Field F> using StoredType = typename FieldStorage<F>::Type;
constexpr uint16_t address(Field f) { return static_cast<uint16_t>(f); }


// Exact internal field boundaries. Array-valued groups are not arbitrary
// byte ranges: motor-current patches address one channel at a time;
// PID identity is written as a single three-byte value by its owner.
// Store exact immutable field starts and widths in Flash, rather than a
// compiler-generated dense switch table in SRAM. Each entry packs a
// ten-bit settings-bank offset and the width (1..4). This cold-path lookup
// performs at most seven table reads for the current inventory.
constexpr uint16_t widthEntry(Field field,uint8_t width) {
    return uint16_t((address(field)-Base) | (uint16_t(width)<<10));
}
constexpr uint16_t widthEntryOffset(uint16_t entry) {return entry & 0x03FF;}
constexpr bool widthEntriesSorted(const uint16_t* entries,uint8_t n) {
    return n<2 || (widthEntryOffset(entries[0])<widthEntryOffset(entries[1])
        && widthEntriesSorted(entries+1,uint8_t(n-1)));
}
// The motor-current group is the sole address range with independent
// same-width byte fields rather than one declared start per field.
constexpr bool motorCurrentChannel(uint16_t pos) {
    return pos>=address(Field::F_RF_MOTOR_CURRENT) && pos<address(Field::F_RF_MOTOR_CURRENT)+5;
}
inline uint8_t fieldWidth(uint16_t pos) {
    if(motorCurrentChannel(pos))
        return sizeof(StoredType<Field::F_RF_MOTOR_CURRENT>);
    if(pos<Base || pos>=End)return 0;
    static constexpr uint16_t entries[]
#ifdef __AVR__
        PROGMEM
#endif
        = {
#define EEPROM_SCHEMA_FIELD(name, pos, type) widthEntry(Field::name, sizeof(StoredType<Field::name>)),
#define EEPROM_SCHEMA_SPECIAL(name, pos, type)
#include "EepromZoneFieldDefinitions.h"
#undef EEPROM_SCHEMA_SPECIAL
#undef EEPROM_SCHEMA_FIELD
    };
    constexpr unsigned count=sizeof(entries)/sizeof(entries[0]);
    static_assert(count<=127,"field width search budget");
    static_assert(widthEntriesSorted(entries,uint8_t(count)),"field starts must be sorted and unique");
    const uint16_t offset=pos-Base;
    uint8_t first=0,last=uint8_t(count);
    while(first<last) {
        const uint8_t mid=first+(last-first)/2;
#ifdef __AVR__
        const uint16_t entry=pgm_read_word(entries+mid);
#else
        const uint16_t entry=entries[mid];
#endif
        const uint16_t candidate=widthEntryOffset(entry);
        if(offset==candidate)return uint8_t(entry>>10);
        if(offset<candidate)last=mid;
        else first=mid+1;
    }
    return 0;
}

namespace Header {
constexpr uint16_t Magic = Base;
constexpr uint16_t Version = Base+4;
constexpr uint16_t Profile = Base+6;
constexpr uint16_t Crc = Base+8;
constexpr uint16_t Master = Base+10;
constexpr uint16_t Intent = Base+14;
constexpr uint16_t IntentInverse = Base+18;
constexpr uint16_t State = Base+22;
constexpr uint16_t Alerts = Base+23;
constexpr uint16_t AlertsInverse = Base+27;
constexpr uint16_t StateInverse = Base+31;
constexpr uint32_t Signature = 0xB7584652UL; // LE bytes 'R','F','X',0xB7
constexpr uint8_t Clean = 0xA5;
constexpr uint8_t Preparing = 0x3C;
constexpr uint8_t Writing = 0x5A;
}
static_assert(address(32) == End, "settings bank boundary");
static_assert(address(Last) + SlotSize <= End, "feature slots fit");
static_assert(Header::StateInverse+1 == Base+SlotSize, "metadata confined to slot 00");
}
