// Reuse the existing session core in the numerical collector-to-exit replay.
// This attaches only session ownership; the admitted stages and aperture
// inputs are still explicit fixture premises, not actual motion proof.
using millis_t=uint32_t;
namespace Calibration {
struct ScanPressure {
    StrainGauge::TriggerMode conversionMode(uint32_t t){assert(t==clockMs);return StrainGauge::TriggerMode::Free;}
} scanPressure;
}
static bool active=false,latestOwned=false;
static unsigned beforeVisits=0,beforeStarts=0,beforePublications=0,beforeRetries=0;
static unsigned beforeConfirmations=0;
static unsigned deliveries=0,referenceBegins=0,deniedBaselines=0;
#include "session-core.inc"
static bool sessionValid(){return active&&SessionDelivery::phase!=SessionDelivery::Phase::Revoked;}
static void deliver(uint32_t t,uint8_t events){
    assert(interruptsEnabled&&Printer::startLine.active()&&recognition&&active);
    ++deliveries;
    const bool owned=SessionDelivery::observe(t,events);
    if(events&StrainGauge::Published)latestOwned=owned;
    if(events&StrainGauge::Failed)latestOwned=false;
    if(!sessionValid()||!latestOwned){reference.invalidate();return;}
    // The shared entry consumes the publication before returning to any
    // caller. Repeated visits still check staleness and context. Retain the
    // old post-seal force guard; Ready alone is not safe to commit.
    if(reference.state()==State::Ready){
        StrainGauge::Sample sample{};
        if(gauge.latest(t,sample)!=StrainGauge::Availability::Ready||
           sample.rawDigits<=-27768||sample.rawDigits>=27767||
           gauge.correctedDigits(sample)>=acquisition.limitDigits||
           gauge.correctedDigits(sample)<=-int32_t(acquisition.limitDigits))reference.invalidate();
    }
    reference.poll(gauge,t,1,stage!=0,!(profile==Profile::WrongAperture&&stage==2));
}
#include "delivery.inc"
static void tick(int16_t digits){
    assert(interruptsEnabled);
    const auto previous=clockMs;++clockMs;
    SessionDelivery::timeWrapSeen|=clockMs<previous;
    beforeVisits=oracleVisits;beforeStarts=oracleStarts;beforePublications=oraclePublications;beforeRetries=oracleRetries;
    beforeConfirmations=oracleConfirmations;
    const auto d=deliveries;
    const bool admitted=!Printer::printJob.emergencyLocked();
    Commands::serviceStrainGauge();
    assert(oracleVisits==beforeVisits+unsigned(admitted));
    assert(deliveries-d==unsigned(admitted&&Printer::startLine.active()&&recognition));
    if(oracleStarts!=beforeStarts)adc.nextResult=digits;
}
#include "task0043-prime-terminal-retirement.inc"
static void nextTrigger(){const auto n=oracleStarts;for(unsigned i=0;n==oracleStarts;++i){assert(i<4000);tick(600);}}
static void nextPublication(){const auto n=oraclePublications;for(unsigned i=0;n==oraclePublications;++i){assert(i<4000);tick(600);}}
static bool beginOwnedReference(){
    if(!sessionValid()||!latestOwned){++deniedBaselines;return false;}
    ++referenceBegins;
    return reference.begin(gauge,now,1,acquisition);
}
static void failAndRecover(){
    adc.disconnected=true;
    const auto n=oracleRetries;
    for(unsigned i=0;n==oracleRetries;++i){assert(i<4000);tick(600);}
    adc.disconnected=false;
    nextPublication();nextPublication();
    if(recognition){assert(SessionDelivery::phase==SessionDelivery::Phase::Revoked);assert(!latestOwned);}
}
