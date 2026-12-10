#pragma once
#include "EventLog.h"
#include "EventLogPage.h"

namespace EventLog {
inline uint32_t le(const uint8_t* p,uint8_t count) {
    uint32_t value=0;
    for(uint8_t i=0;i<count;++i)value|=uint32_t(p[i])<<(8*i);
    return value;
}
// Borrowed only for one formatting call; page validity and ownership are
// established by the reader. No second stored representation of the payload.
struct EntryView {
    const uint8_t* payload;
    uint32_t seq,repeats;
    uint32_t sequence() const{return seq;}
    uint32_t count() const{return repeats;}
    uint32_t uptime() const{return le(payload+Format::Uptime,Format::TimeBytes);}
    uint32_t window() const{return le(payload+Format::Window,Format::TimeBytes);}
    int16_t value(uint8_t k) const {
        if(k>=Format::ValueCount)return 0;
        const uint16_t u=uint16_t(le(payload+Format::Values+Format::ValueBytes*k,Format::ValueBytes));
        return int16_t(u<0x8000u?int32_t(u):int32_t(u)-65536L);
    }
    uint16_t raw() const{return uint16_t(le(payload+Format::Raw,Format::RawBytes));}
    uint8_t context(uint8_t k) const{return k<Format::ContextCount?payload[Format::Context+k]:0;}
    uint16_t valid() const{return uint16_t(le(payload+Format::Valid,Format::ValidBytes));}
    Channel channel() const{return Channel(payload[Format::Id]>>6);}
    uint8_t reason() const{return payload[Format::Id]&63;}
};
enum class ReadProgress : uint8_t { Busy, Skipped, Sent, Done, Error };
// One verified page held across bounded output rows, not a held bus frame.
// A writer can invalidate a query after any outstanding media unit settles.
class Reader {
    uint32_t newest_=0,count_=1;
    uint16_t remaining_=0;
    uint8_t slot_=0;
    bool waiting_=false,validated_=false;
    using Tx=EventLogPage::Transaction;
    using Status=EventLogPage::Status;
public:
    void begin(bool have,uint32_t seq) {
        newest_=seq;slot_=EventLogPage::slotOf(seq);
        remaining_=have?EventLogPage::slots:0;waiting_=validated_=false;
    }
    bool cancel(Tx& media) {
        if(waiting_&&media.status()==Status::Active)return false;
        if(waiting_&&media.status()==Status::ReadReady)media.releaseRead();
        waiting_=validated_=false;remaining_=0;return true;
    }
    template<class Sink> ReadProgress step(Tx& media,Sink& sink) {
        if(!remaining_)return ReadProgress::Done;
        if(media.status()==Status::Failed)return ReadProgress::Error;
        if(!waiting_){waiting_=media.readPage(slot_,EventLogPage::bytes);return ReadProgress::Busy;}
        if(media.status()!=Status::ReadReady)return ReadProgress::Busy;
        // The read lease is immutable until releaseRead; verify CRC once,
        // even if a full host TX queue delays one or more output rows.
        if(!validated_){
            EventLogPage::Record r;
            if(!media.readRecord(r)||uint32_t(newest_-r.seq)>=EventLogPage::slots){
                media.releaseRead();waiting_=false;--slot_;--remaining_;return ReadProgress::Skipped;
            }
            count_=r.count;validated_=true;
        }
        const auto* p=media.readData();
        EntryView view{p+EventLogPage::payloadOffset,EventLogPage::le(p+6),count_};
        if(!sink.tryEntry(view))return ReadProgress::Busy;
        media.releaseRead();waiting_=validated_=false;--slot_;--remaining_;
        return ReadProgress::Sent;
    }
};
}
