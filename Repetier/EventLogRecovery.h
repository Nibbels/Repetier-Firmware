#pragma once
#include "EventLogPage.h"

namespace EventLogPage {
// Full streaming reference recovery. One read lease at a time through the
// transaction's existing 58-byte workspace. No second page or head array.
// All valid sequences must fit a 256-entry modular window; otherwise
// recovery fails closed. Region must be immutable for the scan lifetime.
class Recovery {
public:
    enum class Result : uint8_t { Scanning, Empty, Ready, Failed };
private:
    uint32_t anchor_=0, newest_=0, base_=0, count_=1;
    int16_t low_=0, high_=0;
    uint16_t cursor_=0; // 0..256; do not wrap at the last slot
    bool have_=false, waiting_=false;
    Result result_=Result::Scanning;

    bool consider(const Record& r) {
        if(!have_){have_=true;anchor_=newest_=r.seq;base_=r.base;return true;}
        const uint32_t d=r.seq-anchor_;
        int16_t relative;
        if(d<=255u)relative=int16_t(d);
        else if(d>=UINT32_MAX-254u)relative=-int16_t(uint32_t(0)-d);
        else return false;
        if(relative<low_)low_=relative;
        if(relative>high_){high_=relative;newest_=r.seq;base_=r.base;}
        return int32_t(high_)-low_<=255;
    }
public:
    Result result() const {return result_;}
    bool latest(uint32_t& seq, uint32_t& count) const {
        if(result_!=Result::Ready)return false;
        seq=newest_;count=count_;return true;
    }
    bool latestRecord(Record& out) const {
        if(result_!=Result::Ready)return false;
        out.seq=newest_;out.base=base_;out.count=count_;out.dest=0;
        return true;
    }
    bool next(uint32_t& seq) const {
        if(result_==Result::Ready){seq=newest_+1u;return true;}
        if(result_==Result::Empty){seq=1;return true;}
        return false;
    }
    // Caller visits after a media completion or while idle. At most one
    // read admission or one verified result consumption per visit; no I/O.
    void service(Transaction& media) {
        if(result_!=Result::Scanning)return;
        if(waiting_){
            if(media.status()==Status::Failed){result_=Result::Failed;return;}
            if(media.status()!=Status::ReadReady)return;
            Record r;const bool valid=cursor_==slots?media.readRecord(r):media.readBase(r);
            if(cursor_==slots){
                // Re-read the selected full page, including counter cells.
                // Reject a changed final identity; no guessed head/count.
                const bool ok=valid&&r.seq==newest_&&r.base==base_;
                if(ok)count_=r.count;
                media.releaseRead();waiting_=false;
                result_=ok?Result::Ready:Result::Failed;return;
            }
            const bool ok=!valid||consider(r);
            media.releaseRead();waiting_=false;
            if(!ok){result_=Result::Failed;return;}
            ++cursor_;
            if(cursor_==slots&&!have_)result_=Result::Empty;
            return;
        }
        if(media.status()==Status::Failed){result_=Result::Failed;return;}
        if(media.readPage(cursor_==slots?slotOf(newest_):uint8_t(cursor_),cursor_==slots?bytes:cellStart))waiting_=true;
    }
};
}
