#pragma once
#include "EventLogRun.h"
#include "EventLogRecovery.h"

namespace EventLog {
// Detached foreground writer. Caller owns the single Transaction and drives
// each requested unit to real completion. No transport, safety or UI work here.
template<uint8_t HeaterCount> class Writer {
public:
    enum class Fault : uint8_t { None, Media, Integrity, Contract };
private:
    using Ledger = ThermalEmergency::Ledger<HeaterCount>;
    using Tx = EventLogPage::Transaction;
    using Record = EventLogPage::Record;
    using Status = EventLogPage::Status;
    using Repeat = EventLogPage::Repeat;
    enum class Phase : uint8_t { Recover, Idle, Compare, Commit, Failed };
    enum class Source : uint8_t { None, Scan, Thermal };
    EventLogPage::Recovery recovery_;
    ScanRun scan_;
    ThermalRun<HeaterCount> thermal_;
    Phase phase_ = Phase::Recover;
    Source source_ = Source::None;
    Fault fault_ = Fault::None;
    Record head_;
    bool have_ = false, scanActive_ = false, append_ = false;
    bool firstSeen_ = false, fireSeen_ = false, thermalBreak_ = false, writeFailed_ = false;
    uint32_t target_ = 0;
    // Exactly one immutable payload while the codec borrows it. No page mirror.
    uint8_t payload_[Format::PayloadBytes];

    void fail(const Ledger& ledger, Fault fault) {
        if(scan_.leasedCount())scan_.complete(false);
        if(thermal_.leased())thermal_.complete(ledger,false);
        writeFailed_=phase_==Phase::Commit;fault_=fault;phase_=Phase::Failed;
    }
    void append(Tx& media,const Ledger& ledger) {
        if(source_==Source::Scan&&!scan_.lease(1)){fail(ledger,Fault::Contract);return;}
        append_=true;target_=have_?head_.seq+uint32_t(1):1;
        if(!media.append(target_,payload_)){fail(ledger,Fault::Contract);return;}
        phase_=Phase::Commit;
    }
    void finish(const Ledger& ledger) {
        // Publish only after verified completion (or already saturated count).
        if(append_){head_.seq=target_;head_.base=EventLogPage::baseCrc(EventLogPage::slotOf(target_),target_,payload_);head_.count=1;have_=true;}
        else head_.count=target_;
        const bool ok=source_==Source::Scan?scan_.complete(true):thermal_.complete(ledger,true);
        if(!ok){fail(ledger,Fault::Contract);return;}
        if(source_==Source::Thermal)thermalBreak_=false;
        if(!scan_.pending())scanActive_=false;
        source_=Source::None;phase_=Phase::Idle;
    }
public:
    void observe(const Ledger& ledger) {
        // Only retained first/firstFire events are recorded, not ledger polls
        // or additional reason-mask bits. A new retained event closes adjacency.
        if(ledger.active()&&!firstSeen_){firstSeen_=true;thermalBreak_=scan_.pending();scan_.breakSequence();}
        if(thermalReason(ledger.firstFire().cause)&&!fireSeen_){fireSeen_=true;scan_.breakSequence();}
    }
    bool submitScan(const Ledger& ledger,ScanAbort reason,ScanContext operation,uint32_t now) {
        if(fault_!=Fault::None)return false;
        observe(ledger);return scan_.submit(reason,operation,now);
    }
    bool pending(const Ledger& ledger) const {return scan_.pending()||thermal_.pending(ledger);}
    bool ready() const {return phase_!=Phase::Recover&&phase_!=Phase::Failed;}
    bool idle() const {return phase_==Phase::Idle;}
    Fault fault() const {return fault_;}
    bool writeFailed() const {return writeFailed_;}
    uint32_t lostCount() const {return scan_.lostCount();}
    uint32_t pendingScanCount() const {return scan_.pendingCount();}
    bool latest(Record& r) const {if(!have_)return false;r=head_;return true;}

    // Invoke only while this writer owns the workspace, never over a reader
    // lease. Once a scan run is selected, drain its accepted occurrences;
    // newly retained thermal evidence closes that run so it cannot starve fire.
    // Otherwise retained thermal evidence precedes an unstarted scan run.
    void service(Tx& media,const Ledger& ledger) {
        if(phase_==Phase::Failed)return;
        observe(ledger);
        if(media.status()==Status::Failed){fail(ledger,Fault::Media);return;}
        switch(phase_){
        case Phase::Recover:
            recovery_.service(media);
            if(recovery_.result()==EventLogPage::Recovery::Result::Failed){fail(ledger,Fault::Integrity);return;}
            if(recovery_.result()!=EventLogPage::Recovery::Result::Scanning){have_=recovery_.latestRecord(head_);phase_=Phase::Idle;}
            return;
        case Phase::Idle:
            if(!pending(ledger))return;
            if((scanActive_&&scan_.pending())||!thermal_.pending(ledger)){
                source_=Source::Scan;scanActive_=true;copyEvidence(scan_.source(),payload_);
            }else{
                source_=Source::Thermal;
                if(!thermal_.lease(ledger,payload_)){fail(ledger,Fault::Contract);return;}
            }
            if(!have_||(source_==Source::Scan?scan_.forceNew():thermalBreak_)){append(media,ledger);return;}
            if(!media.readPage(EventLogPage::slotOf(head_.seq),EventLogPage::bytes)){fail(ledger,Fault::Contract);return;}
            phase_=Phase::Compare;return;
        case Phase::Compare: {
            if(media.status()!=Status::ReadReady)return;
            Record r;
            if(!media.readRecord(r)||r.seq!=head_.seq||r.base!=head_.base||r.count!=head_.count){media.releaseRead();fail(ledger,Fault::Integrity);return;}
            if(!payloadKey(payload_).matches(payloadKey(media.readData()+EventLogPage::payloadOffset))){media.releaseRead();append(media,ledger);return;}
            const uint32_t delta=source_==Source::Scan?scan_.pendingCount():1;
            if(source_==Source::Scan&&!scan_.lease(delta)){media.releaseRead();fail(ledger,Fault::Contract);return;}
            append_=false;target_=EventLogPage::satAdd(r.count,delta);
            if(media.repeatRead(delta)==Repeat::Rejected){media.releaseRead();fail(ledger,Fault::Contract);return;}
            phase_=Phase::Commit;return;
        }
        case Phase::Commit:
            if(media.status()==Status::Committed)finish(ledger);
            return;
        case Phase::Failed:return;
        }
    }
};
}
