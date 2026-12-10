#pragma once
#include <stdint.h>

namespace EventLog {
// Diagnostic-only payload, explicit little-endian, no C++ ABI dependence.
// Evidence fields, units and validity are defined by each event family.
// The external page codec owns the record envelope; neither is a safety input.
namespace Format {
constexpr uint8_t TimeBytes=4, ValueBytes=2, ValueCount=4, RawBytes=2;
constexpr uint8_t ContextCount=5, ValidBytes=2;
constexpr uint8_t Uptime=0, Window=Uptime+TimeBytes, Values=Window+TimeBytes;
constexpr uint8_t Raw=Values+ValueCount*ValueBytes, Context=Raw+RawBytes;
constexpr uint8_t Valid=Context+ContextCount, Id=Valid+ValidBytes, PayloadBytes=Id+1;

// Wire validity bits; the thermal adapter verifies the live evidence
// mapping at compile time. The scan source uses only UptimeValid.
enum : uint16_t {
    MeasuredValid=1, TargetValid=2, DeltaValid=4, ThresholdValid=8,
    RawValid=16, RequestedValid=32, AdmittedValid=64, ProfileValid=128,
    UptimeValid=256, WindowValid=512, SensorTypeValid=1024, PowerLimitValid=2048
};
constexpr uint8_t ContributorShift=12;
constexpr uint16_t ValidMask=0x7fff;
constexpr uint8_t Measured=0, Target=1, Delta=2, Threshold=3;
constexpr uint8_t Requested=0, Admitted=1, SensorType=2, PowerLimit=3, Profile=4;
constexpr uint8_t ScanOperation=0;
}
static_assert(Format::PayloadBytes==26, "diagnostic payload width");
// Thermal codes 1..11 and scan codes 12..31 retain their wire meanings.
constexpr uint8_t sharedThermalFaultReason=32;
enum class Channel : uint8_t { E0, E1, Bed, System };
constexpr uint8_t eventId(Channel ch,uint8_t reason) {
    return reason>0 && reason<64 ? uint8_t((uint8_t(ch)<<6)|reason) : 0;
}
inline bool validId(uint8_t id) { return (id&63)!=0; }
inline uint8_t byteOf(uint32_t value,uint8_t offset) {
    return uint8_t(value>>(8*offset));
}
}
