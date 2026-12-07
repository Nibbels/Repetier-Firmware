#pragma once
#include <stdint.h>

namespace EventLog {
// Diagnostic-only wire format; never used for heater or motion admission.
// Storage owns a disjoint EEPROM region and serializes access with settings.
// ready() must be false while a write is in flight OR another owner holds it.
// read(offset) is nonblocking after ready(); startWrite(offset,value) either
// launches ONE byte and returns true, or makes no change and returns false.
// All methods run in one non-reentrant foreground context, never in an ISR.
// Version-1 byte geometry. The payload is relative to HeaderBytes; the
// record reader derives absolute positions rather than repeating them.
namespace Format {
constexpr uint8_t Marker=0, VersionOffset=Marker+1, Sequence=VersionOffset+1;
constexpr uint8_t SequenceBytes=4, HeaderBytes=Sequence+SequenceBytes;
constexpr uint8_t TimeBytes=4, ValueBytes=2, ValueCount=4, RawBytes=2;
constexpr uint8_t ContextCount=5, ValidBytes=2;
constexpr uint8_t Uptime=0, Window=Uptime+TimeBytes, Values=Window+TimeBytes;
constexpr uint8_t Raw=Values+ValueCount*ValueBytes, Context=Raw+RawBytes;
constexpr uint8_t Valid=Context+ContextCount, Id=Valid+ValidBytes, PayloadBytes=Id+1;
constexpr uint8_t recordOffset(uint8_t payloadOffset) {return HeaderBytes+payloadOffset;}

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
constexpr uint8_t EntryBytes=Format::HeaderBytes+Format::PayloadBytes, Committed=0xA7, Version=1;
static_assert(Format::HeaderBytes==6 && Format::PayloadBytes==26 && EntryBytes==32,
              "EventLog version 1 byte layout");
// Thermal codes 1..11 and scan codes 12..31 retain their wire meanings.
constexpr uint8_t sharedThermalFaultReason=32;
enum class Channel : uint8_t { E0, E1, Bed, System };
constexpr uint8_t eventId(Channel ch,uint8_t reason) {
    return reason>0 && reason<64 ? uint8_t((uint8_t(ch)<<6)|reason) : 0;
}
inline bool validId(uint8_t id) { return (id&63)!=0; }
inline bool newer(uint32_t a,uint32_t b) {
    const uint32_t distance=a-b;
    return distance!=0 && distance<0x80000000UL;
}
inline uint8_t byteOf(uint32_t value,uint8_t offset) {
    return uint8_t(value>>(8*offset));
}
// Common payload layout, explicit little-endian, no C++ ABI dependence.
// Evidence fields are defined by event family. Units and validity are part
// of that family's decoder, not a basis for live safety decisions.
struct Payload {
    uint32_t uptime=0, window=0;
    int16_t values[Format::ValueCount]{};
    uint16_t raw=0;
    uint8_t context[Format::ContextCount]{};
    uint16_t valid=0;
    uint8_t id=0;
    uint8_t byte(uint8_t offset) const {
        if(offset<Format::Window)return byteOf(uptime,offset-Format::Uptime);
        if(offset<Format::Values)return byteOf(window,offset-Format::Window);
        if(offset<Format::Raw)return byteOf(uint16_t(values[(offset-Format::Values)/Format::ValueBytes]),
                                            (offset-Format::Values)%Format::ValueBytes);
        if(offset<Format::Context)return byteOf(raw,offset-Format::Raw);
        if(offset<Format::Valid)return context[offset-Format::Context];
        if(offset<Format::Id)return byteOf(valid,offset-Format::Valid);
        return offset==Format::Id?id:0;
    }
};
enum class Progress : uint8_t { Idle, Busy, Advanced, CommittedEntry, Failed };

// Source is immutable from begin() until commit/failure and supplies
// byte(0..Format::PayloadBytes-1). The writer retains NO copy or permanent staging buffer.
// A caller can use existing first-fault evidence directly. Do not pass an
// ephemeral stack object and do not replace the source mid-append.
template<uint8_t Slots> class Ring {
    static_assert(Slots>=2 && Slots<=64,"bounded EEPROM diagnostic ring");
    uint32_t latest_=0;
    // Slots is an impossible physical slot and represents an empty log.
    uint8_t latestSlot_=Slots;
    // Scan and append are disjoint lifetimes; reuse the same bounded cursor.
    uint8_t offset_=0;
    enum class WriteState : uint8_t { Scanning, Idle, Ready, Waiting, Failed };
    WriteState writeState_=WriteState::Scanning;

    static constexpr uint16_t address(uint8_t slot,uint8_t offset) {
        return uint16_t(slot)*EntryBytes+offset;
    }
    template<class Store> static uint32_t sequence(Store& s,uint8_t slot) {
        uint32_t result=0;
        for(uint8_t i=0;i<Format::SequenceBytes;++i)
            result|=uint32_t(s.read(address(slot,Format::Sequence+i)))<<(8*i);
        return result;
    }
    template<class Source> uint8_t expected(const Source& source) const {
        if(offset_==Format::Marker)return 0;
        if(offset_==EntryBytes)return Committed;
        if(offset_==Format::VersionOffset)return Version;
        if(offset_<Format::HeaderBytes)return byteOf(latest_+uint32_t(1),offset_-Format::Sequence);
        return source.byte(offset_-Format::HeaderBytes);
    }
    uint8_t physicalOffset() const { return offset_==EntryBytes?Format::Marker:offset_; }
    // The last committed slot cannot change while an append is active.
    // Derive the next slot rather than retaining a second cursor.
    uint8_t nextSlot() const { return hasEntries()?uint8_t((latestSlot_+1)%Slots):0; }
    Progress advance() {
        writeState_=WriteState::Ready;
        if(offset_++!=EntryBytes)return Progress::Advanced;
        ++latest_;
        latestSlot_=nextSlot();
        writeState_=WriteState::Idle;
        return Progress::CommittedEntry;
    }
public:
    static constexpr uint16_t Bytes=uint16_t(Slots)*EntryBytes;
    bool initialized() const {return writeState_!=WriteState::Scanning;}
    bool pending() const {return writeState_==WriteState::Ready || writeState_==WriteState::Waiting;}
    bool failed() const {return writeState_==WriteState::Failed;}
    bool hasEntries() const {return latestSlot_<Slots;}
    uint32_t latestSequence() const {return latest_;}
    uint8_t latestSlot() const {return hasEntries()?latestSlot_:0;}

    // One bounded slot-header inspection per foreground visit. Ignore
    // unknown versions/invalid IDs. Corruption may still look plausible:
    // this is an intentionally checksum-free, best-effort log.
    template<class Store> static bool header(Store& s,uint8_t slot,uint32_t& seq) {
        if(slot>=Slots || !s.ready())return false;
        if(s.read(address(slot,Format::Marker))!=Committed ||
           s.read(address(slot,Format::VersionOffset))!=Version ||
           !validId(s.read(address(slot,Format::recordOffset(Format::Id)))))return false;
        seq=sequence(s,slot);
        return true;
    }
    template<class Store> Progress scanStep(Store& s) {
        if(initialized())return Progress::Idle;
        if(!s.ready())return Progress::Busy;
        uint32_t seq=0;
        if(header(s,offset_,seq)&&(!hasEntries()||newer(seq,latest_))) {
            latest_=seq;latestSlot_=offset_;
        }
        if(++offset_==Slots)writeState_=WriteState::Idle;
        return Progress::Advanced;
    }
    template<class Source> bool begin(const Source& source) {
        if(!initialized()||writeState_!=WriteState::Idle||!validId(source.byte(Format::Id)))return false;
        offset_=Format::Marker;writeState_=WriteState::Ready;
        return true;
    }
    template<class Store,class Source> Progress step(Store& s,const Source& source) {
        if(failed())return Progress::Failed;
        if(!pending())return Progress::Idle;
        if(!s.ready())return Progress::Busy;
        const uint16_t addr=address(nextSlot(),physicalOffset());
        const uint8_t value=expected(source);
        if(writeState_==WriteState::Waiting) {
            if(s.read(addr)!=value) {
                writeState_=WriteState::Failed;
                return Progress::Failed;
            }
            return advance();
        }
        // Skip equal bytes, including already invalid virgin slots.
        // Old committed record is invalidated before any body write.
        if(s.read(addr)==value)return advance();
        if(!s.startWrite(addr,value))return Progress::Busy;
        writeState_=WriteState::Waiting;
        return Progress::Advanced;
    }
    // A read cursor may call this when idle; never read partial records.
    // Read one complete entry in a foreground visit. The caller must not
    // release shared EEPROM ownership or yield during these bounded reads.
    template<class Store> bool readEntry(Store& s,uint8_t slot,uint8_t (&bytes)[EntryBytes]) const {
        if(pending()||!initialized()||!s.ready())return false;
        uint32_t seq;
        if(!header(s,slot,seq))return false;
        bytes[Format::Marker]=Committed;bytes[Format::VersionOffset]=Version;
        for(uint8_t i=0;i<Format::SequenceBytes;++i)bytes[Format::Sequence+i]=byteOf(seq,i);
        for(uint8_t i=Format::HeaderBytes;i<EntryBytes;++i)bytes[i]=s.read(address(slot,i));
        return true;
    }

    // Caller controls bounded output and host backpressure. No full mirror.
    template<class Store> bool readByte(Store& s,uint8_t slot,uint8_t offset,uint8_t& value) const {
        if(pending()||!initialized()||slot>=Slots||offset>=EntryBytes||!s.ready())return false;
        uint32_t seq;
        if(!header(s,slot,seq))return false;
        value=s.read(address(slot,offset));
        return true;
    }
};
}
