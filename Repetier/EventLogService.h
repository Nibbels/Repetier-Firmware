#pragma once
#include "EventLogWriter.h"
#include "EventLogText.h"
#ifdef __AVR__
#include <avr/pgmspace.h>
#define EVENT_SERVICE_TEXT(s) PSTR(s)
#else
#define EVENT_SERVICE_TEXT(s) (s)
#endif

namespace EventLog {
// Single logical service. The actual foreground adapter must drive media()
// to completion and own dispatch exclusion; this class does not touch TWI,
// advance time, wait on a host, or take authority over machine safety.
template<uint8_t HeaterCount,class Line,class Cause,class Sink>
class Service {
    using Ledger=ThermalEmergency::Ledger<HeaterCount>;
    using W=Writer<HeaterCount>;
    using Status=EventLogPage::Status;
    EventLogPage::Transaction media_;
    W writer_;
    Reader reader_;
    TextSink<Line,Cause,Sink> text_;
    enum class Query : uint8_t { Idle, Begin, Lost, Read, End, Changed, Error };
    Query query_=Query::Idle;

    bool notice(const char* msg) {
        Line line;line.text(msg);
        return line.finish()&&text_.sink().tryWriteSpan(line.data(),line.size());
    }
    bool noticeLost() {
        Line line;line.text(EVENT_SERVICE_TEXT("LOG DROPPED (THIS BOOT): "));
        line.number(writer_.lostCount());
        if(writer_.lostCount()==UINT32_MAX)line.character('+');
        return line.finish()&&text_.sink().tryWriteSpan(line.data(),line.size());
    }
    bool opened()const{return query_==Query::Lost||query_==Query::Read||query_==Query::End;}
public:
    explicit Service(Sink& sink):text_(sink){}
    EventLogPage::Transaction& media(){return media_;}
    const W& writer()const{return writer_;}
    void requestHistory(){if(query_==Query::Idle)query_=Query::Begin;}
    bool historyPending()const{return query_!=Query::Idle;}
    bool scanPending()const{return writer_.pendingScanCount()!=0;}
    bool logFailed()const{return writer_.fault()!=W::Fault::None;}
    bool submitScan(const Ledger& ledger,ScanAbort reason,ScanContext operation,uint32_t now){
        return writer_.submitScan(ledger,reason,operation,now);
    }
    void service(const Ledger& ledger) {
        writer_.observe(ledger);
        // A failed reader unit is also a media fault. No further I/O even
        // for M3950. Integrity failures remain distinct in writer_.fault().
        if(media_.status()==Status::Failed&&query_==Query::Read){reader_.cancel(media_);query_=Query::Error;}
        if(!logFailed()&&(media_.status()==Status::Failed||writer_.pending(ledger)||
              (historyPending()&&!writer_.ready())||(!writer_.idle()&&writer_.ready()))){
            if(opened()){
                if(query_==Query::Read&&!reader_.cancel(media_))return;
                text_.reset();query_=Query::Changed;
            }
            writer_.service(media_,ledger);
            if(logFailed()&&query_==Query::Changed)query_=Query::Error;
            return;
        }
        if(query_==Query::Idle)return;
        if(query_==Query::Begin){
            if(!logFailed()&&!writer_.idle())return;
            if(!notice(writer_.writeFailed()?EVENT_SERVICE_TEXT("LOG BEGIN (WRITE FAILED)"):EVENT_SERVICE_TEXT("LOG BEGIN")))return;
            if(logFailed()){query_=Query::Error;return;}
            text_.reset();EventLogPage::Record r;
            const bool have=writer_.latest(r);reader_.begin(have,r.seq);
            query_=writer_.lostCount()?Query::Lost:Query::Read;
            return;
        }
        if(query_==Query::Lost){if(noticeLost())query_=Query::Read;return;}
        if(query_==Query::Read){
            const auto p=reader_.step(media_,text_);
            if(text_.failed()||p==ReadProgress::Error){reader_.cancel(media_);query_=Query::Error;}
            else if(p==ReadProgress::Done)query_=Query::End;
            return;
        }
        const char* message=query_==Query::End?EVENT_SERVICE_TEXT("LOG END"):
            query_==Query::Changed?EVENT_SERVICE_TEXT("LOG CHANGED; RETRY"):
            EVENT_SERVICE_TEXT("LOG OUTPUT ERROR");
        if(notice(message))query_=Query::Idle;
    }
};
}
#undef EVENT_SERVICE_TEXT
