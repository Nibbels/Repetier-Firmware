// Directed real-TwiTransfer/StrainGauge chronology. Reuse the existing
// register fixture; hardware status events are prescribed, not timed silicon.
#include "twi-register-fixture.inc"
#include <cstdio>
#include <initializer_list>
#include <vector>
#include "RMathBounds.h"
#include "StrainGauge.h"
constexpr uint8_t I2C_ADDRESS_STRAIN_GAUGE=0x49;
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
unsigned oracleStarts=0,oraclePublications=0,oracleRetries=0;
#include "strain-gauge-firmware.inc"
#include "../research/task0043/PrimeAperture.h"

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

uint8_t visit(StrainGauge& gauge) {
    const auto a=oracleStarts,p=oraclePublications,r=oracleRetries;
    const auto event=gauge.service(now);
    const uint8_t expected=(oracleStarts!=a?Event::Started:0)
        |(oraclePublications!=p?Event::Published:0)
        |(oracleRetries!=r?Event::Failed:0);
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

uint8_t writeFrame(StrainGauge& gauge,uint8_t command) {
    assert(TWCR&_BV(TWSTA));
    assert(!deliver(gauge,{TW_START,0,false})&&TWDR==0x92);
    assert(!deliver(gauge,{TW_MT_SLA_ACK,0,false})&&TWDR==command);
    assert(!deliver(gauge,{TW_MT_DATA_ACK,0,false}));
    return deliver(gauge,{0,0,true});
}
uint8_t readFrame(StrainGauge& gauge,uint8_t high,uint8_t low,uint8_t cfg,bool external=false) {
    assert(TWCR&_BV(TWSTA));
    if(external) {
        finishWith({{TW_START,0,false},{TW_MR_SLA_ACK,0,false},
                    {TW_MR_DATA_ACK,high,false},{TW_MR_DATA_ACK,low,false},
                    {TW_MR_DATA_NACK,cfg,false},{0,0,true}});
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

void scenario(bool finishTrigger,bool finishRead,unsigned delayedMs,bool transientContext=false) {
    const auto start0=starts,pub0=published,fail0=failed,phys0=physicalTriggers,late0=late;
    now=UINT32_MAX-100;origin=now;tracking=false;triggerAccepted=false;
    apertureConsumer.reset();context=0;contextBroken=false;
    TwiTransfer::beginBus();StrainGauge gauge;gauge.begin(now);
    assert(!visit(gauge));assert(!writeFrame(gauge,0x1c));
    // Initial status frame: deliberately different data from the actual
    // result. A ready status alone must not publish that data.
    assert(readFrame(gauge,0x7f,0xff,0x1c)==Event::Started);
    if(finishTrigger) {
        finishWith({{TW_START,0,false},{TW_MT_SLA_ACK,0,false},
                    {TW_MT_DATA_ACK,0,false},{0,0,true}});
        assert(tracking&&triggerAccepted);
        // Another foreground bus user may acquire the bus after
        // finishActive, while gauge.awaitingTransfer is still true.
        TwiTransfer eeprom;assert(eeprom.probe(0x50,now));
        finishWith({{TW_START,0,false},{TW_MT_SLA_ACK,0,false},{0,0,true}});
        assert(eeprom.succeeded());
        now+=delayedMs;assert(!visit(gauge));
    } else assert(!writeFrame(gauge,0x9c));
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
    const auto event=readFrame(gauge,0xfb,0x2e,0x1c,finishRead);
    assert(event==(Event::Published|Event::Started));
    assert(starts==start0+2&&published==pub0+1&&physicalTriggers==phys0+1);
    assert(late==late0+unsigned(delayedMs!=0));
    // The following trigger is submitted but stuck before START completes.
    // Existing TWI timeout and gauge retry must invalidate its observation.
    now+=3;assert(visit(gauge)==Event::Failed&&!tracking&&!triggerAccepted&&failed==fail0+1);
    StrainGauge::Sample old{};assert(gauge.history(0,old)&&old.rawDigits==-1234);
    assert(gauge.latest(now,old)==StrainGauge::Availability::Fault);
}
}

uint32_t millis() {
    assert(waitIndex<waiting.size());hardware(waiting[waitIndex++]);return now;
}

int main() {
    scenario(false,false,0);
    scenario(true,false,0);
    scenario(true,true,0);
    scenario(true,true,85);
    scenario(true,true,0,true);
    assert(starts==10&&published==5&&failed==5&&combined==5&&physicalTriggers==5);
    assert(normal==4&&late==1);
    assert(qualified==3&&unqualified==2&&apertureFaults==5);
    std::printf("Task0043 actual aperture consumer: qualified=%u unqualified=%u faults=%u PASS\n",
                qualified,unqualified,apertureFaults);
    std::printf("Task0043 actual TWI chronology: starts=%u accepted=%u published=%u failed=%u combined=%u within200ms=%u lateSuccess=%u maxSubmissionToPublishMs=%u PASS\n",
                starts,physicalTriggers,published,failed,combined,normal,late,maxAperture);
}
