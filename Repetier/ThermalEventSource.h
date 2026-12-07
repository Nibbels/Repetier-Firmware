#pragma once
#include "EventLog.h"
#include "ThermalFaultCatalog.h"

namespace EventLog {
// Stable wire reason IDs, independent of production enum order. 1..11
// are the original thermal events; shared fault count has its own later ID.
template<class Cause> uint8_t thermalReason(Cause c) {
    // Use an arithmetic identity only if every named wire assignment agrees.
    // Retain the explicit switch for other enum layouts; unknowns stay zero.
#define THERMAL_WIRE_IDENTITY(name, ordinal, level, wire, host, panel) \
    && (Cause::name==Cause::SharedFaultCount || \
        ((wire)>=1 && (wire)<=11 && Cause::name==static_cast<Cause>(wire)))
    constexpr bool identity = true THERMAL_FAULTS(THERMAL_WIRE_IDENTITY);
#undef THERMAL_WIRE_IDENTITY
    if(identity) {
        if(c==Cause::SharedFaultCount)return sharedThermalFaultReason;
        return c>=Cause::SensorInvalid && c<=Cause::InterruptedHeating ? uint8_t(c) : 0;
    }
    switch(c) {
#define THERMAL_WIRE_CASE(name, ordinal, level, wire, host, panel) \
    case Cause::name:return wire;
    THERMAL_FAULTS(THERMAL_WIRE_CASE)
#undef THERMAL_WIRE_CASE
    default:return 0;
    }
}
inline bool deciC(float v,int16_t& out) {
    if(!(v>=-3276.8f&&v<=3276.7f)){out=0;return false;}
    const float scaled=v*10.f;
    const int32_t rounded=int32_t(scaled+(scaled<0?-0.5f:0.5f));
    if(rounded<-32768L||rounded>32767L){out=0;return false;}
    out=int16_t(rounded);return true;
}
// Adapter for the immutable ThermalEmergency::Record. No extra permanent
// payload. Conversion is solely for log display. Source remains alive and
// unchanged until Ring::step reports commit/failure. Does not read sensors.
template<class Record,uint8_t HeaterCount> class ThermalSource {
    static_assert(HeaterCount==2||HeaterCount==3,"RF heater count");
    const Record& r_;
    using E=decltype(r_.evidence);
    // Version 1 copies the evidence mask, not a live safety decision.
    // Reject a changed evidence-bit assignment rather than silently
    // changing the stored diagnostic format.
    static_assert(uint16_t(E::Measured)==Format::MeasuredValid &&
                  uint16_t(E::Target)==Format::TargetValid &&
                  uint16_t(E::Delta)==Format::DeltaValid &&
                  uint16_t(E::Threshold)==Format::ThresholdValid &&
                  uint16_t(E::Raw)==Format::RawValid &&
                  uint16_t(E::Requested)==Format::RequestedValid &&
                  uint16_t(E::Admitted)==Format::AdmittedValid &&
                  uint16_t(E::Profile)==Format::ProfileValid &&
                  uint16_t(E::Uptime)==Format::UptimeValid &&
                  uint16_t(E::Window)==Format::WindowValid &&
                  uint16_t(E::SensorType)==Format::SensorTypeValid &&
                  uint16_t(E::PowerLimit)==Format::PowerLimitValid,
                  "Thermal evidence must match the EventLog v1 validity bits");
    uint8_t id() const {
        if(r_.channel>HeaterCount)return 0;
        const auto channel=r_.channel==HeaterCount?Channel::System:
            r_.channel==HeaterCount-1?Channel::Bed:
            r_.channel==0?Channel::E0:Channel::E1;
        return eventId(channel,thermalReason(r_.cause));
    }
    bool value(uint8_t k,int16_t& out) const {
        const auto& e=r_.evidence;
        out=0;
        switch(k){
        case Format::Measured:return (e.valid&E::Measured)&&deciC(e.measuredC,out);
        case Format::Target:return (e.valid&E::Target)&&deciC(e.targetC,out);
        case Format::Delta:return (e.valid&E::Delta)&&deciC(e.deltaC,out);
        case Format::Threshold:return (e.valid&E::Threshold)&&deciC(e.threshold,out);
        default:return false;
        }
    }
    uint16_t validity() const {
        uint16_t mask=r_.evidence.valid&Format::ValidMask;
        int16_t v;
        if(!value(Format::Measured,v))mask&=uint16_t(~E::Measured);
        if(!value(Format::Target,v))mask&=uint16_t(~E::Target);
        if(!value(Format::Delta,v))mask&=uint16_t(~E::Delta);
        if(!value(Format::Threshold,v))mask&=uint16_t(~E::Threshold);
        return mask;
    }
public:
    explicit ThermalSource(const Record& r):r_(r){}
    uint8_t byte(uint8_t offset) const {
        const auto& e=r_.evidence;
        if(offset<Format::Window)return e.valid&E::Uptime?byteOf(e.uptimeMs,offset-Format::Uptime):0;
        if(offset<Format::Values)return e.valid&E::Window?byteOf(e.windowMs,offset-Format::Window):0;
        if(offset<Format::Raw){
            int16_t v=0;value((offset-Format::Values)/Format::ValueBytes,v);
            return byteOf(uint16_t(v),(offset-Format::Values)%Format::ValueBytes);
        }
        if(offset<Format::Context)return e.valid&E::Raw?byteOf(e.rawAdc,offset-Format::Raw):0;
        switch(offset){
        case Format::Context+Format::Requested:return e.valid&E::Requested?e.requestedDuty:0;
        case Format::Context+Format::Admitted:return e.valid&E::Admitted?e.admittedDuty:0;
        case Format::Context+Format::SensorType:return e.valid&E::SensorType?e.sensorType:0;
        case Format::Context+Format::PowerLimit:return e.valid&E::PowerLimit?e.powerLimit:0;
        case Format::Context+Format::Profile:return e.valid&E::Profile?e.profile:0;
        case Format::Valid:case Format::Valid+1:return byteOf(validity(),offset-Format::Valid);
        case Format::Id:return id();
        default:return 0;
        }
    }
};

// First and first-fire records are immutable in the existing ledger.
// Consume them in order even if escalation arrives during an EEPROM write.
// Reconstruct the tiny reference adapter on each visit; no 32-byte buffer.
// A fault present from the start as firstFire is written once, not twice.
enum class Capture : uint8_t { First, Fire, Done };
template<uint8_t HeaterCount> class ThermalCapture {
    Capture phase_=Capture::First;
public:
    template<uint8_t Slots,class Store,class Ledger>
    Progress service(Ring<Slots>& ring,Store& store,const Ledger& ledger) {
        if(!ledger.active()||phase_==Capture::Done)return Progress::Idle;
        if(ring.failed())return Progress::Failed;
        if(!ring.initialized())return ring.scanStep(store);
        const auto& first=ledger.first();
        const auto& fire=ledger.firstFire();
        // Deduce the unqualified record type from const references.
        return serviceRecord(ring,store,ledger,first,fire);
    }
private:
    template<uint8_t Slots,class Store,class Ledger,class Record>
    Progress serviceRecord(Ring<Slots>& ring,Store& store,const Ledger& ledger,
                           const Record& first,const Record& fire) {
        (void)ledger;
        if(phase_==Capture::Fire && thermalReason(fire.cause)==0)return Progress::Idle;
        ThermalSource<Record,HeaterCount> source(phase_==Capture::First?first:fire);
        if(!ring.pending()&&!ring.begin(source))return Progress::Failed;
        const auto result=ring.step(store,source);
        if(result==Progress::CommittedEntry){
            if(phase_==Capture::Fire ||
               (first.channel==fire.channel&&first.cause==fire.cause))
                phase_=Capture::Done;
            else phase_=Capture::Fire;
        }
        return result;
    }
};
}
