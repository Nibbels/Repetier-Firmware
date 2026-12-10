#include "EventLogRun.h"
#include <assert.h>
#include <stdio.h>
#include <array>
#include <vector>
#include <algorithm>
#include <string.h>
using namespace EventLog;
using ThermalEmergency::Cause;
using ThermalEmergency::Evidence;
using ThermalEmergency::Ledger;

// Independent bounded admission oracle: a vector of individual accepted
// event occurrences and a cut between known runs. No reuse of candidate key,
// count arithmetic or state machine for the expected state.
struct Oracle {
    struct Event {unsigned type;uint32_t time;};
    std::vector<Event> accepted;
    Event first{};
    unsigned lease=0,lost=0;
    bool cut=false,after=false,dead=false;
    bool submit(unsigned type,uint32_t time){
        if(dead||type==0)return false;
        if(accepted.empty()){first={type,time};accepted.push_back(first);return true;}
        if(after||type!=first.type){++lost;after=true;return false;}
        accepted.push_back({type,time});return true;
    }
    void gap(){if(accepted.empty())cut=true;else after=true;}
    bool take(unsigned n){if(dead||lease||!n||n>accepted.size())return false;lease=n;return true;}
    bool finish(bool ok){if(!lease)return false;if(!ok){dead=true;lease=0;return true;}
        accepted.erase(accepted.begin(),accepted.begin()+lease);lease=0;cut=false;
        if(accepted.empty()){cut=after;after=false;}return true;}
};
static ScanAbort reason(unsigned i){return i==0?ScanAbort::Canceled:i==3?ScanAbort::Drift:ScanAbort::DmsUnavailable;}
static ScanContext context(unsigned i){return i==2?ScanContext::ZOffset:ScanContext::HeatBed;}
static void compare(const ScanRun& s,const Oracle& o){
    assert(s.pending()==!o.accepted.empty() && s.pendingCount()==o.accepted.size());
    assert(s.leasedCount()==o.lease && s.lostCount()==o.lost && s.forceNew()==o.cut && s.failed()==o.dead);
    if(s.pending()){
        assert(s.source().uptime==o.first.time);
        assert(s.source().id==uint8_t(192+(o.first.type==3?31:26)));
        assert(s.source().context==(o.first.type==2?2:1));
    }
}
static unsigned traces(){
    unsigned steps=0;const unsigned alphabet=10,n=6;
    unsigned total=1;for(unsigned i=0;i<n;++i)total*=alphabet;
    for(unsigned t=0;t<total;++t){
        ScanRun s;Oracle o;unsigned v=t;
        for(unsigned i=0;i<n;++i){const unsigned a=v%alphabet;v/=alphabet;const uint32_t now=0xfffffffdu+i;
            if(a<=3)assert(s.submit(reason(a),context(a),now)==o.submit(a,now));
            else if(a==4||a==5||a==6){const unsigned amount=a==4?1:a==5?unsigned(o.accepted.size()):unsigned(o.accepted.size()+1);assert(s.lease(amount)==o.take(amount));}
            else if(a==7||a==8)assert(s.complete(a==7)==o.finish(a==7));
            else {s.breakSequence();o.gap();}
            compare(s,o);++steps;
        }
    }
    return steps;
}
static unsigned identities(){
    unsigned cases=0;
    // All byte IDs and all discrete qualifiers. Independent explicit rules
    // based on the actual stable catalogue. Unknown contexts never match.
    for(unsigned id=0;id<256;++id)for(unsigned op=0;op<4;++op)for(unsigned mask=0;mask<16;++mask){
        const unsigned r=id%64,ch=id/64;
        const bool scan=ch==3&&r>=12&&r<=31&&(op==1||op==2);
        const bool shared=ch==3&&r==32&&(mask==3||mask==5||mask==6||mask==7);
        const bool known=(r>=1&&r<=11)||scan||shared;
        auto k=runKey(id,op,mask);
        assert(bool(k.id)==known);
        if(known)assert(k.id==id&&k.qualifier==(scan?op:shared?mask:0));
        assert(k.matches(k)==known);
        uint8_t payload[26]={};payload[25]=id;payload[18]=op;payload[24]=uint8_t(mask<<4);
        const auto w=payloadKey(payload);assert(k.id==w.id&&k.qualifier==w.qualifier);
        ++cases;
    }
    return cases;
}
static Evidence evidence(uint32_t n){Evidence e{};e.uptimeMs=n;e.windowMs=98765;e.measuredC=-12.3f;e.targetC=210.0f;e.deltaC=1.5f;e.threshold=-4.5f;e.rawAdc=4091;e.requestedDuty=127;e.admittedDuty=31;e.sensorType=4;e.powerLimit=190;e.profile=3;e.valid=0xfff;return e;}
static uint32_t u32(const uint8_t* p){return uint32_t(p[0])+256u*p[1]+65536u*p[2]+16777216u*p[3];}
static void expectEvidence(const uint8_t* p,unsigned channel,unsigned cause,uint32_t time){
    assert(u32(p)==time&&u32(p+4)==98765&&p[8]==0x85&&p[9]==0xff&&p[10]==0x34&&p[11]==0x08);
    assert(p[12]==15&&p[13]==0&&p[14]==0xd3&&p[15]==0xff&&p[16]==0xfb&&p[17]==0xf);
    assert(p[18]==127&&p[19]==31&&p[20]==4&&p[21]==190&&p[22]==3&&p[23]==0xff&&p[24]==0xf);
    assert(p[25]==channel*64+cause);
}
template<unsigned N> static unsigned thermal(){
    unsigned cases=0;
    for(unsigned channel=0;channel<=N;++channel)for(unsigned first=1;first<=11;++first)
      for(unsigned fire: {4u,6u,7u})for(unsigned moment=0;moment<3;++moment)for(bool fail:{false,true}){
        Ledger<N> ledger;ThermalRun<N> run;uint8_t p[26]={};assert(!run.lease(ledger,p));
        assert(ledger.record(channel,Cause(first),evidence(77)));
        bool firstFire=first==4||first==6||first==7;
        if(moment==0)ledger.record(N,Cause(fire),evidence(88));
        assert(run.pending(ledger)&&run.lease(ledger,p)&&run.leased());
        unsigned wireChannel=channel==N?3:channel==N-1?2:channel;
        expectEvidence(p,wireChannel,first,77);
        std::array<uint8_t,26> old;std::copy(p,p+26,old.begin());
        if(moment==1)ledger.record(N,Cause(fire),evidence(88));
        // repeated observation and repeated lease cannot replace the payload
        assert(!ledger.record(channel,Cause(first),evidence(999))&&!run.lease(ledger,p));
        assert(std::equal(old.begin(),old.end(),p));
        assert(run.complete(ledger,!fail)&&!run.complete(ledger,true));
        if(moment==2)ledger.record(N,Cause(fire),evidence(88));
        if(fail){assert(run.failed()&&!run.pending(ledger)&&!run.lease(ledger,p));}
        else if(firstFire){assert(!run.pending(ledger)&&!run.lease(ledger,p));}
        else {assert(run.pending(ledger)&&run.lease(ledger,p));expectEvidence(p,3,fire,88);assert(run.complete(ledger,true)&&!run.pending(ledger));}
        ++cases;
    }
    return cases;
}
// Drive actual page transaction through an independent byte-addressed medium.
static void finish(EventLogPage::Transaction& t,std::array<uint8_t,16384>& memory){
    EventLogPage::Unit u{};unsigned n=0;
    while(t.status()==EventLogPage::Status::Active){assert(++n<=6&&t.request(u));assert(unsigned(u.address)+u.length<=memory.size());
        if(u.operation==EventLogPage::Operation::Write)memcpy(memory.data()+u.address,u.data,u.length);
        else memcpy(u.data,memory.data()+u.address,u.length);
        assert(t.complete(true));}
    assert(!t.outstanding());
}
static unsigned actualCounts(){
    unsigned checks=0;
    for(unsigned i=0;i<256;++i){
        ScanRun s;EventLogPage::Transaction t;std::array<uint8_t,16384> mem;mem.fill(255);
        const uint32_t seq=0xffffff80u+i;const auto slot=EventLogPage::slotOf(seq);
        assert(s.submit(ScanAbort::DmsUnavailable,ScanContext::HeatBed,100));
        uint8_t p[26];copyEvidence(s.source(),p);assert(s.lease(1)&&t.append(seq,p));
        // A later same occurrence does not change frozen append evidence.
        for(unsigned k=0;k<4;++k)assert(s.submit(ScanAbort::DmsUnavailable,ScanContext::HeatBed,101+k));
        finish(t,mem);assert(t.status()==EventLogPage::Status::Committed&&s.complete(true)&&s.pendingCount()==4);
        assert(t.readPage(slot,56));finish(t,mem);EventLogPage::Record r;assert(t.readRecord(r)&&r.seq==seq&&r.count==1);
        assert(payloadKey(t.readData()+10).matches(sourceKey(s.source())));
        assert(s.lease(4)&&t.repeatRead(4)==EventLogPage::Repeat::Started);
        // Arriving occurrences during a count checkpoint are for the next update.
        assert(s.submit(ScanAbort::DmsUnavailable,ScanContext::HeatBed,200));
        assert(!s.submit(ScanAbort::Drift,ScanContext::HeatBed,201));
        assert(!s.submit(ScanAbort::DmsUnavailable,ScanContext::HeatBed,202));
        finish(t,mem);assert(s.complete(true)&&s.pendingCount()==1&&s.lostCount()==2);
        assert(t.readPage(slot,56));finish(t,mem);assert(t.readRecord(r)&&r.count==5);
        assert(s.lease(1)&&t.repeatRead(1)==EventLogPage::Repeat::Started);finish(t,mem);assert(s.complete(true)&&!s.pending());
        assert(t.readPage(slot,56));finish(t,mem);assert(t.readRecord(r)&&r.count==6&&u32(t.readData()+10)==100);assert(t.releaseRead());
        assert(s.submit(ScanAbort::DmsUnavailable,ScanContext::HeatBed,300)&&s.forceNew());
        copyEvidence(s.source(),p);assert(s.lease(1)&&t.append(seq+1,p));finish(t,mem);assert(s.complete(true)&&!s.forceNew());
        assert(t.readPage(EventLogPage::slotOf(seq+1),56));finish(t,mem);assert(t.readRecord(r)&&r.seq==seq+1&&r.count==1&&u32(t.readData()+10)==300);
        assert(t.releaseRead());++checks;
    }
    return checks;
}
int main(){const auto n=traces(),keys=identities(),a=thermal<2>(),b=thermal<3>(),runs=actualCounts();
    printf("admission_actions=%u identity_cases=%u thermal_2=%u thermal_3=%u actual_page_runs=%u\nPASS: bounded counted runs, immutable thermal evidence, known-gap separation\n",n,keys,a,b,runs);
}
