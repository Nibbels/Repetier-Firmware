// Public physical address/type whitelist for the new schema.
// Caller includes the resolved BoardConfiguration first. Labels are shared
// by M205 and M206, but only the exact field starts are accepted.
#pragma once
#include "EepromZonePatch.h"
#include <math.h>
namespace EepromZones {
enum class HostAccess : uint8_t { Unknown, ReadOnly, Writable };
// Ten address bits, two wire-type bits, and a separate write-permission
// bit. Only exact address/type pairs from the public inventory are accepted.
constexpr uint16_t hostFieldKey(uint16_t pos,uint8_t wire) {
    return uint16_t((pos-Base) | (uint16_t(wire)<<10));
}
// Repetier wire type is not just the byte width: both binary32 and a
// 32-bit integer have width four. Integer wire interpretation (signed
// 16/32-bit) remains the existing host protocol, not the raw storage type.
template<class T> struct HostWireType;
template<> struct HostWireType<uint8_t> { static constexpr uint8_t value=0; };
template<> struct HostWireType<uint16_t> { static constexpr uint8_t value=1; };
template<> struct HostWireType<uint32_t> { static constexpr uint8_t value=2; };
template<> struct HostWireType<float> { static constexpr uint8_t value=3; };
template<uint16_t Pos>
constexpr uint8_t hostWireType() {
    return HostWireType<StoredType<static_cast<Field>(motorCurrentChannel(Pos)
        ? address(Field::F_RF_MOTOR_CURRENT) : Pos)>>::value;
}
// The ordered report inventory still carries its explicit type until the
// GPIO owners finish. Check it at compile time, including the actual E1
// addresses, and generate the access key from the physical schema.
template<uint16_t Pos,uint8_t Declared>
constexpr uint16_t checkedHostFieldKey() {
    static_assert(Declared==hostWireType<Pos>(),"host wire type disagrees with EEPROM schema");
    return hostFieldKey(Pos,hostWireType<Pos>());
}
inline HostAccess hostAccess(int32_t pos,uint8_t wire) {
    // Check the signed value before any narrowing.
    if(pos<address(1)+PayloadOffset || pos>=End || wire>3)
        return HostAccess::Unknown;
    static constexpr uint16_t fields[]
#ifdef __AVR__
        PROGMEM
#endif
        = {
#define RF_ZONE_FIELD_END ,
#define RF_ZONE_FIELD(type,start,label,digits,writable) \
        uint16_t(checkedHostFieldKey<start,type>() | ((writable)?0x1000:0))
#include "EepromZoneHostFields.h"
#undef RF_ZONE_FIELD
#undef RF_ZONE_FIELD_END
    };
    const uint16_t key=hostFieldKey(uint16_t(pos),wire);
    for(const auto& field:fields) {
#ifdef __AVR__
        const uint16_t entry=pgm_read_word(&field);
#else
        const uint16_t entry=field;
#endif
        if((entry&0x0FFF)==key)
            return (entry&0x1000)?HostAccess::Writable:HostAccess::ReadOnly;
    }
    return HostAccess::Unknown;
}
// Canonical wire decoding after syntax validation in GCodeInput. The
// signed full-size P/T/S values must be checked before narrowing.
inline bool decodeHostEdit(int32_t pos,int32_t wire,int32_t value,float real,Patch& patch,HostAccess& access) {
    if(wire<0 || wire>3) return false;
    access=hostAccess(pos,uint8_t(wire));
    if(access==HostAccess::Unknown) return false;
    if((wire==0 && (value<0 || value>255)) ||
       (wire==1 && (value<-32768L || value>32767L)) ||
       (wire==3 && !isfinite(real))) return false;
    const auto f=static_cast<Field>(pos);
    switch(wire) {
    case 0:patch=Patch::byte(f,uint8_t(value));break;
    case 1:patch=Patch::word(f,uint16_t(value));break;
    case 2:patch=Patch::dword(f,uint32_t(value));break;
    case 3:patch=Patch::real(f,real);break;
    default:return false;
    }
    return true;
}
// Only gains, sensor identity and the power cap revoke calibration;
// DMIN/DMAX and hotend cooler speed are separate adjustments.
inline bool calibrationRevocation(const Patch& edit,Patch& revoke) {
    const uint8_t id=blockOf(edit.pos);
    if(id!=BedPid && (id<Hotend0 || id>=Hotend0+NUM_EXTRUDER)) return false;
    const uint16_t start=address(id)+PayloadOffset;
    const uint8_t offset=edit.pos-start;
    if(offset!=0 && offset!=4 && offset!=8 && offset!=14 && offset!=15) return false;
    revoke=Patch::identity(static_cast<Field>(start+16),0,0,0);
    return true;
}
}
