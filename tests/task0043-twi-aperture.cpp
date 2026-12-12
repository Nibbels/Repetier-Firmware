// Directed real-TwiTransfer/StrainGauge chronology. Reuse the existing
// register fixture; hardware status events are prescribed, not timed silicon.
#include "twi-register-fixture.inc"
#include <cstdio>
#include <initializer_list>
#include <vector>
#include <algorithm>
#include <cstdlib>
#include "RMathBounds.h"
#include "StrainGauge.h"
constexpr uint8_t I2C_ADDRESS_STRAIN_GAUGE=0x49;
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "task0043-observation-fence.inc"
unsigned oracleStarts=0,oraclePublications=0,oracleRetries=0;
static void task0043TriggerConfirmed();
#include "strain-gauge-firmware.inc"
#include "../research/task0043/PrimeAperture.h"
#include "../research/task0043/DemandApertureEvidence.h"

namespace {
using Event=StrainGauge::ServiceEvent;
uint32_t now;
bool tracking=false,triggerAccepted=false;
uint32_t submitted=0,accepted=0;
unsigned starts=0,published=0,failed=0,combined=0,physicalTriggers=0;
unsigned late=0,normal=0,maxAperture=0;
using SenseOffsetResearch::PrimeAperture;
using SenseOffsetResearch::TimedPulseSnapshot;
using Result=PrimeAperture::Result;
PrimeAperture apertureConsumer;
uint32_t origin;
uint16_t context=0;
bool contextBroken=false;
unsigned qualified=0,unqualified=0,apertureFaults=0;
const SenseOffsetResearch::RateBand band{900,1100,400.0f};

// Small positive-demand witness only. The older rate experiment below
// remains unchanged. Arm after real successful trigger-write completion
// AND the unmasked service-end fence, never merely at Started submission.
// Hardware ACK is an independent prescribed-register oracle; E marks and
// pin effects are supplied, not actual motion or a material-output model.
#include "ack-demand-bound.inc"
struct AckDemand {
    enum Place {BeforeAck,BeforeConfirmation,InConfirmation,AfterFence};
    const unsigned profile;
    bool open=false,acked=false,confirmed=false,armed=false,inService=false,dirty=false,callDirty=false;
    bool oracleFenced=false,startContextClean=true;
    unsigned breaks=0,callBreaks=0,startBreaks=0,confirmations=0,callConfirmations=0;
    DemandLowerBound count;
    int32_t pending=0,lead=0,startQ=0;
    int64_t base=0,pulses=0,startBase=0,startPulses=0;
    unsigned arms=0,closed=0,accepted=0,retries=0,preAck=0,preConfirm=0,inside=0,post=0;
    explicit AckDemand(unsigned p):profile(p){assert(p<7);}
    void reset(){
        assert(!inService);open=acked=confirmed=armed=dirty=oracleFenced=false;count.clear();
        pending=lead=startQ=0;base=pulses=startBase=startPulses=0;
    }
    void mark(Place place){
        assert(interruptsEnabled);
        if(!(profile==4||profile==unsigned(place)||(profile==5&&place==AfterFence)
             ||(profile==6&&place==BeforeConfirmation)))return;
        ++base;++pending;--pending;++pulses; // independent positive base and pin effects
        const auto prior=count.count();
        if(armed&&!inService)count.note(true);
        if(place!=AfterFence||!oracleFenced)assert(count.count()==prior);
        if(place==BeforeAck)++preAck;
        if(place==BeforeConfirmation)++preConfirm;
        if(place==InConfirmation)++inside;
        if(place==AfterFence)++post;
    }
    void beforeCall(){
        assert(interruptsEnabled&&!inService);
        if(open)mark(!acked?BeforeAck:!oracleFenced?BeforeConfirmation:AfterFence);
        InterruptProtectedBlock lock;inService=true;callDirty=false;callBreaks=breaks;callConfirmations=confirmations;
        if(contextBroken){dirty=true;armed=false;oracleFenced=false;count.clear();}
    }
    void hardwareAck(){assert(open&&!acked&&!inService);acked=true;}
    void startedReturn(uint8_t event){
        if(profile==6&&(event&Event::Started)){
            // Supplied ABA after real submission, before Started dispatch.
            // The new aperture must retain this call's sticky veto.
            InterruptProtectedBlock lock;assert(inService);++breaks;callDirty=true;
        }
    }
    void triggerConfirmed(){
        assert(interruptsEnabled&&inService&&open&&acked&&!confirmed&&!armed);
        confirmed=true;++confirmations;
        mark(InConfirmation);
        if(profile==5){
            // Supplied context ABA in the unmasked completion-to-return
            // enclosure. Equal endpoints cannot erase its sticky veto.
            InterruptProtectedBlock lock;++breaks;callDirty=true;
        }
    }
    void afterCall(uint8_t event,Result result){
        assert(interruptsEnabled&&inService);
        bool hadPublication=false,oldArmed=false,oldClean=false;
        DemandLowerBound completedCount;
        int32_t endPending=0,endLead=0;int64_t endBase=0,endPulses=0;
        {
            InterruptProtectedBlock lock;
            const bool clean=!callDirty&&!contextBroken;
            if(!clean){dirty=true;armed=false;oracleFenced=false;count.clear();}
            if(event&Event::Failed){open=armed=acked=confirmed=oracleFenced=false;dirty=true;count.clear();++retries;}
            if(event&Event::Published){
                assert(open);hadPublication=true;oldArmed=armed;oldClean=!dirty;
                completedCount=count;endPending=pending;endLead=lead;endBase=base;endPulses=pulses;
                open=armed=acked=oracleFenced=false;count.clear();++closed;
            }
            if(event&Event::Started){
                assert(!open);open=true;armed=acked=confirmed=oracleFenced=false;dirty=!clean;count.clear();
                startBreaks=callBreaks;startContextClean=!contextBroken;
            }
            assert(bool(event&Event::Confirmed)==confirmed);
            if(event&Event::Confirmed){
                assert(open&&acked&&!(event&(Event::Started|Event::Published|Event::Failed)));
                if(clean&&!dirty){
                    armed=true;startQ=int32_t(pending)-lead;startBase=base;startPulses=pulses;count.clear();++arms;
                }
                confirmed=false;
            }
            if(confirmations!=callConfirmations){
                // Independent monotonic break oracle spans the original
                // submission call through confirmation; no candidate
                // dirty bit participates in this expected result.
                const bool expected=breaks==startBreaks&&startContextClean&&!contextBroken;
                assert(armed==expected);oracleFenced=expected;
            }
            inService=false;
        }
        if(hadPublication){
            // All arithmetic follows the short paired scalar snapshot.
            const auto lower=completedCount.count();
            const int64_t b=endBase-startBase,n=endPulses-startPulses,debt=int64_t(endPending)-endLead-startQ;
            assert(!lower||oldArmed);
            if(oldArmed){assert(n==b-debt&&int64_t(lower)<=b);}
            const bool got=oldArmed&&oldClean&&result==Result::Qualified&&completedCount.positiveNet(debt,false);
            if(got){assert(b>0&&n>0);++accepted;}
            if(profile<3||profile>=5)assert(!got);
        }
    }
    void report()const{
        assert(closed==10&&retries==10&&confirmations==10);
        assert(arms==(profile>=5?0U:10U));
        assert(accepted==((profile==3||profile==4)?7U:0U));
        if(profile==0||profile==4)assert(preAck);
        if(profile==1||profile==4||profile==6)assert(preConfirm);
        if(profile==2||profile==4)assert(inside);
        if(profile==3||profile==4)assert(post);
        std::printf("Task0043 ACK demand: profile=%u confirmed=%u armed=%u published=%u failed=%u accepted=%u preAck=%u preConfirm=%u inside=%u post=%u PASS\n",
            profile,confirmations,arms,closed,retries,accepted,preAck,preConfirm,inside,post);
    }
};
AckDemand* ackDemand=nullptr;

// The same one-byte fence as the actual commit comparator, driven here
// by real gauge/TWI returned events. One conversion per diagnostic block;
// this is not yet a multi-sample force accumulator or a real ISR witness.
Fence handoff;
enum class Disposition { Commit, Discard, WaitFault, NoDecision };
unsigned handoffOpened=0,handoffPrepared=0,handoffBusyStarts=0;
unsigned handoffCommitted=0,handoffDiscarded=0,handoffFaultRejected=0,handoffInvalid=0,handoffUntracked=0;

void observeHandoff(uint8_t event,Result result) {
    InterruptProtectedBlock lock;
    if(contextBroken || (event&Event::Failed))handoff.revokeLocked();
    if(event&Event::Failed)return;
    if(event&Event::Published) {
        if(result==Result::Qualified) {
            if(handoff.prepareLocked())++handoffPrepared;
            else {
                // No armed block owns this publication. Retire rather
                // than resurrect an overlapping, skipped conversion.
                handoff.discardLocked();++handoffUntracked;
            }
        } else {
            assert(result==Result::Unqualified);
            handoff.discardLocked();
            ++handoffInvalid;
        }
    }
    // Never rearm a prepared or revoked outstanding block. A conversion
    // started while it is outstanding is intentionally not acquired.
    if(event&Event::Started) {
        if(handoff.beginLocked())++handoffOpened;
        else ++handoffBusyStarts;
    }
}


// Abstract motor effect stream for the signed-accounting experiment only.
// Real gauge/bus service above is unchanged; this is not Timer1/Timer0.
// One base step at 400 steps/s, periodic lead changes and signed pulses.
using SenseOffsetResearch::DemandObservation;
using SenseOffsetResearch::DemandRateEvidence;
struct DemandFixture {
    DemandObservation live;
    int16_t pending=0,lead=0;
    uint32_t at=0,phaseMs=0,base=0,forward=0,reverse=0;
    uint8_t credit=0;
    bool active=false;
    uint32_t startUs=0,base0=0,forward0=0,reverse0=0;
    int32_t low=0,high=0;
    unsigned both=0,rejected=0,faults=0,reverseWindows=0;

    void initialize(uint32_t t) {
        live.invalidate();active=false;pending=lead=0;
        at=t;phaseMs=base=forward=reverse=0;credit=0;
    }
    void include() {
        if(!active)return;
        const int32_t q=int32_t(pending)-lead;
        if(q<low)low=q;
        if(q>high)high=q;
    }
    void addition(int16_t delta) {
        pending+=delta;
        live.noteAddition(delta,pending,lead);
        include();
    }
    void advance(uint32_t t) {
        const uint32_t elapsed=t-at;assert(elapsed<1000);
        for(uint32_t i=0;i<elapsed;++i) {
            ++phaseMs;
            const int16_t target=(phaseMs/10)%2?3:0;
            if(target!=lead){const int16_t d=target-lead;lead=target;addition(d);}
            credit+=2;
            if(credit>=5){credit-=5;++base;addition(1);}
            // Effect-only drain: no claim about individual edge timing.
            while(pending) {
                if(pending>0){--pending;++forward;}
                else{++pending;++reverse;}
                include();
            }
        }
        at=t;
    }
    void observe(uint8_t event,Result strict) {
        const uint32_t us=uint32_t(now*1000UL);
        if(event&Event::Failed) {
            live.invalidate();active=false;++faults;
            assert(strict==Result::Fault);
            return;
        }
        const bool closed=event&Event::Published;
        // Coherent close/copy then open at the same owner boundary. This
        // fixture has no IRQs. Decode only the captured copy afterwards.
        auto old=live;
        const auto oldStart=startUs;
        const auto b=base-base0,f=forward-forward0,r=reverse-reverse0;
        const auto lo=low,hi=high;
        const bool continuous=active&&!contextBroken;
        if(closed){assert(active);live.invalidate();active=false;}
        if(event&Event::Started) {
            assert(!active&&live.begin(pending,lead));
            startUs=us;base0=base;forward0=forward;reverse0=reverse;
            low=high=int32_t(pending)-lead;active=true;
        }
        if(!closed)return;
        DemandRateEvidence result{};
        // Independent bound: synthetic 400 base steps/s, <=225ms fixture
        // elapsed, at most 91 admitted steps. Not a real linked bound.
        assert(b<=91);
        const bool described=SenseOffsetResearch::describeDemandWindow(old,pending,lead,
            91,continuous,oldStart,oldStart,us,us,band,result);
        assert(described==(strict==Result::Qualified));
        if(described) {
            assert(result.motion.baseSteps==b&&result.motion.signedPulses==int64_t(f)-r);
            assert(result.motion.maximumQ==hi&&result.motion.minimumQ<=lo
                &&lo-result.motion.minimumQ<=1);
            assert(result.baseInBand&&result.signedInBand&&r>0);
            assert(result.qSpan<=5);
            ++both;++reverseWindows;
        } else ++rejected;
        // The captured window is single-use, even on a failed time check.
        assert(!SenseOffsetResearch::describeDemandWindow(old,pending,lead,
            91,continuous,oldStart,oldStart,us,us,band,result));
    }
} demand;

void timeAndRateControls() {
    using namespace SenseOffsetResearch;
    // Exact independent short-bracket oracle with uint32 micros wrap.
    unsigned cases=0;
    for(uint32_t start:{0U,UINT32_MAX-40U,UINT32_MAX-150000U})
        for(uint32_t a:{0U,4U,100U,101U})
            for(uint32_t inner:{0U,4U,5U,1000U,125000U,199796U,199996U,200000U})
                for(uint32_t b:{0U,4U,100U,101U}) {
                    const uint64_t outer=uint64_t(a)+inner+b;
                    const bool expected=a<=100&&b<=100&&inner>4&&outer<=199996;
                    ApertureDuration duration{17,19};
                    const bool valid=enclosingDuration(start,start+a,start+a+inner,
                                                        start+a+inner+b,duration);
                    assert(valid==expected);
                    if(valid)assert(duration.minimumUs==inner-4&&duration.maximumUs==outer+4);
                    else assert(duration.minimumUs==17&&duration.maximumUs==19);
                    // Existing strict API must retain the same time result.
                    TimedPulseSnapshot first{start,start+a,{65535,true,false}};
                    TimedPulseSnapshot last{start+a+inner,start+a+inner+b,{0,true,false}};
                    PulseInterval pulse{};
                    assert(forwardPulseInterval(first,last,pulse)==expected);
                    if(expected)assert(pulse.pulses==1&&pulse.minimumUs==duration.minimumUs
                                       &&pulse.maximumUs==duration.maximumUs);
                    ++cases;
                }
    // A net-zero or negative-drive interval remains a described diagnostic,
    // never a positive in-band witness. Reject physically impossible net.
    DemandObservation o;DemandRateEvidence evidence{};
    assert(o.begin(0,0));
    assert(describeDemandWindow(o,0,0,0,true,0,0,125000,125000,band,evidence));
    assert(!evidence.baseInBand&&!evidence.signedInBand&&evidence.qSpan==0);
    assert(o.begin(-4,0));
    assert(describeDemandWindow(o,0,0,0,true,0,0,125000,125000,band,evidence));
    assert(evidence.motion.signedPulses==-4&&!evidence.signedInBand);
    assert(o.begin(32767,16383));
    assert(!describeDemandWindow(o,0,16383,0,true,0,0,5,5,band,evidence));
    // The failed description consumed the copied state.
    assert(!describeDemandWindow(o,0,0,0,true,0,0,125000,125000,band,evidence));
    std::printf("Task0043 common time bracket: %u boundary cases and signed controls PASS\n",cases);
}

uint8_t visit(StrainGauge& gauge) {
    demand.advance(now);
    if(ackDemand)ackDemand->beforeCall();
    const auto a=oracleStarts,p=oraclePublications,r=oracleRetries;
    const unsigned confirmationsBeforeService = oracleConfirmations;
    const auto event=gauge.service(now);
    if(ackDemand)ackDemand->startedReturn(event);
    const uint8_t expected=(oracleStarts!=a?Event::Started:0)
        |(oraclePublications!=p?Event::Published:0)
        |(oracleRetries!=r?Event::Failed:0)|(oracleConfirmations!=confirmationsBeforeService?StrainGauge::Confirmed:0);
    assert(event==expected);
    // Synthetic coherent, positive drive pulse snapshots at 1mm/s, 400
    // steps/mm. The bus chronology is actual-source; motion is a premise.
    // Both the millisecond clock and uint16 pulse count cross wrap.
    const uint32_t us=uint32_t(now*1000UL);
    const TimedPulseSnapshot snapshot{us,us,{uint16_t(65520UL+uint32_t(now-origin)*2/5),true,false}};
    const auto admission=apertureConsumer.observe(gauge,now,event,
        event&(Event::Started|Event::Published)?&snapshot:nullptr,context,true,band);
    Result want=Result::None;
    if(event&Event::Failed) want=Result::Fault;
    else if(event&Event::Published)
        want=(!contextBroken&&now-submitted<200)?Result::Qualified:Result::Unqualified;
    assert(admission==want);
    if(ackDemand)ackDemand->afterCall(event,admission);
    observeHandoff(event,admission);
    demand.observe(event,admission);
    qualified+=admission==Result::Qualified;
    unqualified+=admission==Result::Unqualified;
    apertureFaults+=admission==Result::Fault;
    // Close before opening: an immediate snapshot after the service
    // return still precedes address and data service for a new START.
    if(event&Event::Failed) {tracking=false;triggerAccepted=false;++failed;}
    if(event&Event::Published) {
        StrainGauge::Sample sample{};
        assert(tracking&&triggerAccepted&&gauge.latest(now,sample)==StrainGauge::Availability::Ready);
        assert(sample.startedAtMs==submitted&&sample.readAtMs==now&&sample.rawDigits==-1234);
        const uint32_t aperture=now-submitted;
        assert(accepted-submitted<=aperture);
        if(aperture>maxAperture)maxAperture=aperture;
        if(aperture>200)++late;else ++normal;
        tracking=false;triggerAccepted=false;++published;
    }
    if(event&Event::Started) {
        assert(!tracking&&(TWCR&_BV(TWSTA))&&!(TWCR&_BV(TWINT)));
        tracking=true;triggerAccepted=false;submitted=now;++starts;contextBroken=false;
        if(event&Event::Published)++combined;
    }
    return event;
}

struct BusEvent {uint8_t status,data;bool stop;};
void hardware(BusEvent e) {
    ++now;
    if(e.stop) {
        assert(TWCR&_BV(TWSTO));TWCR.value&=uint8_t(~_BV(TWSTO));return;
    }
    // Independent bus oracle: the trigger command was put in TWDR by
    // the preceding SLA+W ACK service, before this data ACK is observed.
    if(e.status==TW_MT_DATA_ACK&&TWDR==0x9c) {
        assert(tracking&&!triggerAccepted&&now-submitted>0);
        triggerAccepted=true;accepted=now;++physicalTriggers;
        if(ackDemand)ackDemand->hardwareAck();
    }
    TWCR.value=_BV(TWEN)|_BV(TWINT);TWDR=e.data;TWSR=e.status;
}
uint8_t deliver(StrainGauge& gauge,BusEvent e) {
    hardware(e);return visit(gauge);
}
std::vector<BusEvent> waiting;
size_t waitIndex=0;
void finishWith(std::initializer_list<BusEvent> events) {
    waiting.assign(events);waitIndex=0;
    const auto a=oracleStarts,p=oraclePublications,r=oracleRetries;
    TwiTransfer::finishActive();
    assert(waitIndex==waiting.size()&&oracleStarts==a&&oraclePublications==p&&oracleRetries==r);
    waiting.clear();
}

uint8_t writeFrame(StrainGauge& gauge,uint8_t command,unsigned ackDelay=0) {
    assert(TWCR&_BV(TWSTA));
    assert(!deliver(gauge,{TW_START,0,false})&&TWDR==0x92);
    assert(!deliver(gauge,{TW_MT_SLA_ACK,0,false})&&TWDR==command);
    now+=ackDelay;
    assert(!deliver(gauge,{TW_MT_DATA_ACK,0,false}));
    return deliver(gauge,{0,0,true});
}
uint8_t publishWithBorrowedBus(StrainGauge& gauge) {
    // The old DMS result frame is complete, but not yet published. A
    // different owner borrows a buffer before the next gauge service.
    TwiTransfer eeprom;
    uint8_t bytes[6]={0xa5,0,0,0,0,0x5a};
    assert(eeprom.readBuffer(0x50,bytes+1,4,now));
    const auto a=oracleStarts,p=oraclePublications,r=oracleRetries;
    ++now;
    const uint8_t event=visit(gauge);
    assert(event==Event::Published&&eeprom.busy());
    assert(oracleStarts==a&&oraclePublications==p+1&&oracleRetries==r);
    StrainGauge::Sample sample{};
    assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready&&sample.rawDigits==-1234);
    // Interleave the same immediate consumer with a competing borrowed
    // read, without any DMS trigger or repeat publication during the frame.
    const BusEvent events[]={{TW_START,0,false},{TW_MR_SLA_ACK,0,false},
        {TW_MR_DATA_ACK,0x11,false},{TW_MR_DATA_ACK,0x22,false},
        {TW_MR_DATA_ACK,0x33,false},{TW_MR_DATA_NACK,0x44,false}};
    for(const auto& b:events) {
        hardware(b);eeprom.service(now);assert(eeprom.busy());
        const uint8_t control=TWCR,data=TWDR;
        assert(!visit(gauge)&&eeprom.busy()&&uint8_t(TWCR)==control&&TWDR==data);
        StrainGauge::Sample held{};
        assert(gauge.latest(now,held)==StrainGauge::Availability::Ready
            &&held.startedAtMs==sample.startedAtMs&&held.readAtMs==sample.readAtMs
            &&held.sequence==sample.sequence&&held.rawDigits==sample.rawDigits);
    }
    hardware({0,0,true});eeprom.service(now);
    assert(eeprom.succeeded()&&!eeprom.busy());
    assert(bytes[0]==0xa5&&bytes[1]==0x11&&bytes[2]==0x22
        &&bytes[3]==0x33&&bytes[4]==0x44&&bytes[5]==0x5a);
    assert(visit(gauge)==Event::Started);
    assert(oracleStarts==a+1&&oraclePublications==p+1&&oracleRetries==r);
    return event;
}

uint8_t readFrame(StrainGauge& gauge,uint8_t high,uint8_t low,uint8_t cfg,bool external=false,
                  bool borrowedAtResult=false) {
    assert(TWCR&_BV(TWSTA));assert(!borrowedAtResult||external);
    if(external) {
        finishWith({{TW_START,0,false},{TW_MR_SLA_ACK,0,false},
                    {TW_MR_DATA_ACK,high,false},{TW_MR_DATA_ACK,low,false},
                    {TW_MR_DATA_NACK,cfg,false},{0,0,true}});
        if(borrowedAtResult)return publishWithBorrowedBus(gauge);
        // The bus owner is complete; only the next gauge service can
        // publish the result, regardless of who finished the transfer.
        ++now;return visit(gauge);
    }
    assert(!deliver(gauge,{TW_START,0,false})&&TWDR==0x93);
    assert(!deliver(gauge,{TW_MR_SLA_ACK,0,false})&&(TWCR&_BV(TWEA)));
    assert(!deliver(gauge,{TW_MR_DATA_ACK,high,false})&&(TWCR&_BV(TWEA)));
    assert(!deliver(gauge,{TW_MR_DATA_ACK,low,false})&&!(TWCR&_BV(TWEA)));
    assert(!deliver(gauge,{TW_MR_DATA_NACK,cfg,false}));
    return deliver(gauge,{0,0,true});
}

void scenario(Disposition disposition,bool finishTrigger,bool finishRead,unsigned delayedMs,bool transientContext=false,
              bool borrowedAtResult=false,bool successAfterBusy=false,unsigned ackDelay=0) {
    {InterruptProtectedBlock lock;handoff.discardLocked();}
    const auto start0=starts,pub0=published,fail0=failed,phys0=physicalTriggers,late0=late;
    now=UINT32_MAX-100;origin=now;tracking=false;triggerAccepted=false;
    apertureConsumer.reset();context=0;contextBroken=false;demand.initialize(now);
    if(ackDemand)ackDemand->reset();
    TwiTransfer::beginBus();StrainGauge gauge;gauge.begin(now);
    assert(!visit(gauge));assert(!writeFrame(gauge,0x1c));
    // Initial status frame: deliberately different data from the actual
    // result. A ready status alone must not publish that data.
    assert(readFrame(gauge,0x7f,0xff,0x1c)==Event::Started);
    if(finishTrigger) {
        assert(!ackDelay);
        finishWith({{TW_START,0,false},{TW_MT_SLA_ACK,0,false},
                    {TW_MT_DATA_ACK,0,false},{0,0,true}});
        assert(tracking&&triggerAccepted);
        // Another foreground bus user may acquire the bus after
        // finishActive, while gauge.awaitingTransfer is still true.
        TwiTransfer eeprom;assert(eeprom.probe(0x50,now));
        finishWith({{TW_START,0,false},{TW_MT_SLA_ACK,0,false},{0,0,true}});
        assert(eeprom.succeeded());
        now+=delayedMs;assert(visit(gauge)==Event::Confirmed);
    } else assert(writeFrame(gauge,0x9c,ackDelay)==Event::Confirmed);
    if(transientContext) {
        // An independently observed change and restoration is not a
        // license to admit the old conversion at equal endpoints.
        ++context;contextBroken=true;assert(!visit(gauge));--context;
    }
    now+=119;assert(!visit(gauge)&&!(TWCR&_BV(TWSTA)));
    ++now;assert(!visit(gauge)&&(TWCR&_BV(TWSTA)));
    assert(!readFrame(gauge,0x7f,0xff,0x1c));
    // Actual gauge requires a distinct result frame after ready status.
    assert(published==pub0);
    const auto event=readFrame(gauge,0xfb,0x2e,0x1c,finishRead,borrowedAtResult);
    if(borrowedAtResult)assert(event==Event::Published);
    else assert(event==(Event::Published|Event::Started));
    assert(starts==start0+2&&published==pub0+1&&physicalTriggers==phys0+1);
    assert(late==late0+unsigned(delayedMs!=0||ackDelay!=0));
    const bool expectQualified=!delayedMs&&!ackDelay&&!transientContext;
    assert(expectQualified==(disposition!=Disposition::NoDecision));
    {
        InterruptProtectedBlock lock;
        if(disposition==Disposition::Commit) {
            assert(handoff.takeLocked());++handoffCommitted;
            assert(!handoff.takeLocked());
        } else if(disposition==Disposition::Discard) {
            handoff.discardLocked();++handoffDiscarded;
            assert(!handoff.takeLocked());
        } else if(disposition==Disposition::WaitFault) {
            assert(!handoff.beginLocked()); // old prepared block remains
        }
    }
    if(successAfterBusy) {
        assert(disposition==Disposition::Commit&&!borrowedAtResult);
        const auto opened0=handoffOpened,prepared0=handoffPrepared,busy0=handoffBusyStarts,untracked0=handoffUntracked;
        for(unsigned i=0;i<2;++i) {
            assert(writeFrame(gauge,0x9c)==Event::Confirmed);
            now+=119;assert(!visit(gauge)&&!(TWCR&_BV(TWSTA)));
            ++now;assert(!visit(gauge)&&(TWCR&_BV(TWSTA)));
            assert(!readFrame(gauge,0x7f,0xff,0x1c));
            assert(readFrame(gauge,0xfb,0x2e,0x1c)==(Event::Published|Event::Started));
            assert(handoffUntracked==untracked0+1&&handoffOpened==opened0+1);
            assert(handoffPrepared==prepared0+i&&handoffBusyStarts==busy0+i);
        }
        InterruptProtectedBlock lock;
        assert(handoff.takeLocked());++handoffCommitted;
    }
    // The following trigger is submitted but stuck before START completes.
    // Existing TWI timeout and gauge retry must invalidate its observation.
    now+=3;assert(visit(gauge)==Event::Failed&&!tracking&&!triggerAccepted&&failed==fail0+1);
    StrainGauge::Sample old{};assert(gauge.history(0,old)&&old.rawDigits==-1234);
    assert(gauge.latest(now,old)==StrainGauge::Availability::Fault);
    {
        InterruptProtectedBlock lock;
        assert(!handoff.takeLocked()); // never commit after real retry
        if(disposition==Disposition::WaitFault)++handoffFaultRejected;
    }
}

void rejectedTrigger(bool dataNack){
    {InterruptProtectedBlock lock;handoff.discardLocked();}
    now=UINT32_MAX-100;origin=now;tracking=false;triggerAccepted=false;
    apertureConsumer.reset();context=0;contextBroken=false;demand.initialize(now);
    assert(ackDemand);ackDemand->reset();
    const auto confirms=ackDemand->confirmations,arms=ackDemand->arms;
    TwiTransfer::beginBus();StrainGauge gauge;gauge.begin(now);
    assert(!visit(gauge));assert(!writeFrame(gauge,0x1c));
    assert(readFrame(gauge,0x7f,0xff,0x1c)==Event::Started);
    assert(!deliver(gauge,{TW_START,0,false})&&TWDR==0x92);
    if(dataNack){
        assert(!deliver(gauge,{TW_MT_SLA_ACK,0,false})&&TWDR==0x9c);
        assert(!deliver(gauge,{TW_MT_DATA_NACK,0,false}));
    }else assert(!deliver(gauge,{TW_MT_SLA_NACK,0,false}));
    assert(deliver(gauge,{0,0,true})==Event::Failed);
    assert(!tracking&&!triggerAccepted&&!ackDemand->open&&!ackDemand->armed&&!ackDemand->count.count());
    assert(ackDemand->confirmations==confirms&&ackDemand->arms==arms);
}
}

static void task0043TriggerConfirmed(){if(ackDemand)ackDemand->triggerConfirmed();}

uint32_t millis() {
    assert(waitIndex<waiting.size());hardware(waiting[waitIndex++]);return now;
}

int main(int argc,char** argv) {
    assert(argc==1||argc==2);AckDemand witness(argc==2?unsigned(std::atoi(argv[1])):0);
    if(argc==2)ackDemand=&witness;
    timeAndRateControls();
    scenario(Disposition::Commit,false,false,0);
    scenario(Disposition::Discard,true,false,0);
    scenario(Disposition::WaitFault,true,true,0);
    scenario(Disposition::NoDecision,true,true,85);
    scenario(Disposition::NoDecision,true,true,0,true);
    assert(starts==10&&published==5&&failed==5&&combined==5&&physicalTriggers==5);
    assert(normal==4&&late==1);
    assert(qualified==3&&unqualified==2&&apertureFaults==5);
    assert(demand.both==3&&demand.rejected==2&&demand.faults==5&&demand.reverseWindows==3);
    std::printf("Task0043 actual bus with synthetic signed demand: both=%u rejected=%u faults=%u reverseWindows=%u PASS\n",
                demand.both,demand.rejected,demand.faults,demand.reverseWindows);
    std::printf("Task0043 actual aperture consumer: qualified=%u unqualified=%u faults=%u PASS\n",
                qualified,unqualified,apertureFaults);
    std::printf("Task0043 actual TWI chronology: starts=%u accepted=%u published=%u failed=%u combined=%u within200ms=%u lateSuccess=%u maxSubmissionToPublishMs=%u PASS\n",
                starts,physicalTriggers,published,failed,combined,normal,late,maxAperture);
    // Preserve all five original directed scenarios and output. A sixth
    // tests separate publication/start while a mesh-style buffer is owned.
    scenario(Disposition::WaitFault,true,true,0,false,true);
    assert(starts==12&&published==6&&failed==6&&combined==5&&physicalTriggers==6);
    assert(normal==5&&late==1);
    assert(qualified==4&&unqualified==2&&apertureFaults==6);
    assert(demand.both==4&&demand.rejected==2&&demand.faults==6&&demand.reverseWindows==4);
    std::puts("Task0043 borrowed TWI: split publication/start, 6 interleaved visits, exact buffer and fault retention PASS");
    assert(handoffOpened==8&&handoffPrepared==4&&handoffBusyStarts==4);
    assert(handoffCommitted==1&&handoffDiscarded==1&&handoffFaultRejected==2&&handoffInvalid==2);
    std::printf("Task0043 actual TWI handoff: opened=%u prepared=%u busyStarts=%u committed=%u discarded=%u faultRejected=%u invalid=%u PASS\n",
        handoffOpened,handoffPrepared,handoffBusyStarts,handoffCommitted,handoffDiscarded,handoffFaultRejected,handoffInvalid);
    scenario(Disposition::Commit,false,false,0,false,false,true);
    assert(starts==16&&published==9&&failed==7&&combined==8&&physicalTriggers==9);
    assert(normal==8&&late==1&&qualified==7&&unqualified==2&&apertureFaults==7);
    assert(demand.both==7&&demand.rejected==2&&demand.faults==7&&demand.reverseWindows==7);
    assert(handoffOpened==10&&handoffPrepared==6&&handoffBusyStarts==6);
    assert(handoffCommitted==3&&handoffDiscarded==1&&handoffFaultRejected==2&&handoffInvalid==2&&handoffUntracked==1);
    std::puts("Task0043 actual TWI handoff: skipped successful conversion, next fresh admission and single-use commit PASS");
    if(ackDemand){
        // Signalled real hardware progress wins over elapsed service time;
        // delayed ACK is distinct from delayed foreground confirmation.
        scenario(Disposition::NoDecision,false,false,0,false,false,false,85);
        rejectedTrigger(false);rejectedTrigger(true);ackDemand->report();
    }
}

