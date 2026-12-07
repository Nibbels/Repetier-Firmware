#pragma once

#include <stdint.h>

namespace TemperatureSensors {

// Persistent EEPROM/host IDs, not array positions. IDs 5–7 were retired.
enum Type : uint8_t {
    Disabled = 0,
    EpcosB57560G0107F000 = 1,
    Ntc200k = 2,
    EpcosG550 = 3,
    Ntc10k = 4,
    Semitec104GT2 = 8,
    Honeywell135104LAGJ01 = 9,
    VishayNTCS0603E3104FXT = 10,
    GeAL03006 = 11,
    Rs198961 = 12,
    Ntc3950Conrad = 13,
    Ntc3950Other = 14,
    Pt100E3d = 53,
    Ad8495 = 60,
    Ad595 = 100
};

enum class Conversion : uint8_t { Unsupported, Disabled, Curve, Ad8495, Ad595 };

struct Definition {
    Conversion conversion;
    uint8_t curveIndex; // meaningful only for Conversion::Curve
};

constexpr uint8_t firstNtcCount = Type::Ntc10k - Type::EpcosB57560G0107F000 + 1;
constexpr uint8_t pt100Index = firstNtcCount + Type::Ntc3950Other - Type::Semitec104GT2 + 1;
constexpr uint8_t curveCount = pt100Index + 1;

// One ID-to-conversion mapping for ADC admission, conversion and EEPROM.
// Compact curve indices deliberately skip the three retired EEPROM IDs.
constexpr Definition describe(uint8_t type) {
    return type >= Type::EpcosB57560G0107F000 && type <= Type::Ntc10k
        ? Definition{Conversion::Curve, uint8_t(type - Type::EpcosB57560G0107F000)}
        : type >= Type::Semitec104GT2 && type <= Type::Ntc3950Other
        ? Definition{Conversion::Curve, uint8_t(firstNtcCount + type - Type::Semitec104GT2)}
        : type == Type::Pt100E3d ? Definition{Conversion::Curve, pt100Index}
        : type == Type::Ad8495 ? Definition{Conversion::Ad8495, 0}
        : type == Type::Ad595 ? Definition{Conversion::Ad595, 0}
        : type == Type::Disabled ? Definition{Conversion::Disabled, 0}
        : Definition{Conversion::Unsupported, 0};
}

constexpr bool isSupported(uint8_t type) {
    return describe(type).conversion != Conversion::Unsupported;
}

// Panel choices are intentionally a subset of the supported EEPROM IDs.
// Preserve direction, order and the established fallback for other IDs.
inline uint8_t nextPanelType(uint8_t current, bool bed, int8_t increment) {
    if (bed)
        return current == Type::EpcosG550 ? Type::Ntc10k : Type::EpcosG550;
    const bool forward = increment > 0;
    switch (current) {
    case Type::EpcosG550: return forward ? Type::Semitec104GT2 : Type::EpcosB57560G0107F000;
    case Type::Semitec104GT2: return forward ? Type::Ntc3950Conrad : Type::EpcosG550;
    case Type::Ntc3950Conrad: return forward ? Type::EpcosB57560G0107F000 : Type::Semitec104GT2;
    case Type::EpcosB57560G0107F000: return forward ? Type::EpcosG550 : Type::Ntc3950Conrad;
    default: return Type::EpcosG550;
    }
}

}
