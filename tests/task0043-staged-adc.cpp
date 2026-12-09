// Task0043: real ADC state machine on the captured ideal motion chronology.
// A/Q records are completed E-owner effects, S is a coherent foreground
// boundary after all preceding effects. Stage 0 is an inadmissible interval.
#include <cassert>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <vector>

static unsigned oracleStarts=0,oraclePublications=0,oracleRetries=0;
#include "strain-gauge-device.h"
#include "../research/task0043/DemandApertureEvidence.h"
#include "../research/task0043/PrimeReference.h"
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
#include "task0043-staged-exit.h"

namespace {
using namespace SenseOffsetResearch;
constexpr uint64_t ticksPerMs=16000;
constexpr uint32_t originMs=UINT32_MAX-100,originUs=UINT32_MAX-100000;
struct Snapshot {
    uint64_t ticks;
    unsigned stage;
    int16_t pending,lead;
    uint32_t base,baseReverse,forward,reverse,owner;
};
struct Counts {
    unsigned whole=0,settled=0,both=0,streak=0,longest=0,withReverse=0,maxSpan=0;
    unsigned requiredStarts=0,firstFourGood=0;
    uint32_t firstRequiredUs=0;
};
#include "task0043-staged-reference.inc"

class Replay {
    StrainGauge gauge;
    StagedReference collector;
    DemandObservation observation;
    Snapshot previous{},start{};
    uint64_t originTicks=0,stageSince=0;
    uint32_t startedMs=0,startedUs=0,slots=0;
    unsigned stage=0;
    int32_t low=0,high=0;
    bool initialized=false,gaugeBegun=false,opened=false,continuous=false,settled=false;
    const unsigned initialDelayMs;
public:
    explicit Replay(unsigned phaseMs=0,StagedReference::Profile profile=StagedReference::Profile::Off)
        :collector(profile),initialDelayMs(phaseMs) {}
    Counts counts[4]{};
    unsigned visits=0,starts=0,published=0,faults=0,combined=0,described=0,rejected=0,crossed=0;
    void q(int16_t pending,int16_t lead) {
        if(!opened)return;
        const int32_t value=int32_t(pending)-lead;
        low=std::min(low,value);high=std::max(high,value);
    }
    void addition(int16_t delta,int16_t pending,int16_t lead) {
        observation.noteAddition(delta,pending,lead);
        q(pending,lead);
    }
    void visit(const Snapshot& s) {
        assert(s.stage<=3);
        if(!initialized) {
            assert(!s.stage);
            originTicks=stageSince=s.ticks;
            previous=s;initialized=true;
        }
        assert(s.ticks>=previous.ticks && s.base>=previous.base && s.baseReverse>=previous.baseReverse
            && s.forward>=previous.forward && s.reverse>=previous.reverse);
        // A revocation or zero-time interval cannot acquire a valid label,
        // even if the current coordinates have returned to their origin.
        const unsigned label=s.ticks>previous.ticks && s.owner==previous.owner?s.stage:0;
        if(label!=stage)stageSince=previous.ticks;
        stage=label;
        if(opened) {
            ++slots;q(s.pending,s.lead);
            continuous=continuous&&label==start.stage&&s.owner==start.owner&&s.baseReverse==start.baseReverse;
        }
        const uint32_t now=originMs+uint32_t((s.ticks-originTicks)/ticksPerMs);
        const uint32_t us=originUs+uint32_t((s.ticks-originTicks)/64*4);
        // Shift only initial gauge activation on the same captured trace.
        // Subsequent trigger cadence remains the actual driver's.
        if(!gaugeBegun && now-originMs>=initialDelayMs) {
            adc.readyAt=now;gauge.begin(now);gaugeBegun=true;
        }
        const auto os=oracleStarts,op=oraclePublications,of=oracleRetries;
        const uint8_t event=gauge.service(now);
        const uint8_t expected=(oracleStarts!=os?StrainGauge::Started:0)
            |(oraclePublications!=op?StrainGauge::Published:0)|(oracleRetries!=of?StrainGauge::Failed:0);
        assert(event==expected);
        ++visits;
        if(event&StrainGauge::Failed) {
            ++faults;observation.invalidate();opened=false;
            for(auto& c:counts)c.streak=0;
        }
        StrainGauge::Sample sample{};
        unsigned apertureStage=0;
        if(event&StrainGauge::Published) {
            assert(opened);++published;
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready
                &&sample.startedAtMs==startedMs&&sample.readAtMs==now);
            const bool scope=continuous&&start.stage&&slots<=8192;
            const uint32_t duration=us-startedUs;
            const bool timed=duration>4&&duration<=199996;
            const uint16_t bound=slots<=8192?uint16_t(2U*slots):uint16_t(16385);
            const bool highStage=start.stage==2;
            const RateBand band{uint16_t(highStage?1350:675),uint16_t(highStage?1650:825),280};
            DemandRateEvidence result{};
            const bool valid=describeDemandWindow(observation,s.pending,s.lead,bound,scope,
                startedUs,startedUs,us,us,band,result);
            assert(valid==(scope&&timed));
            unsigned good=0;
            if(valid) {
                ++described;
                const uint32_t b=s.base-start.base,f=s.forward-start.forward,r=s.reverse-start.reverse;
                assert(b<=bound&&result.motion.baseSteps==b&&result.motion.signedPulses==int64_t(f)-r);
                assert(result.motion.maximumQ==high&&result.motion.minimumQ<=low
                    &&low-result.motion.minimumQ<=1);
                // Independent integer oracle on actual counts and this
                // fixture's exact time bracket; no candidate RateBand math.
                const uint64_t lower=(highStage?1350ULL:675ULL)*280;
                const uint64_t upper=(highStage?1650ULL:825ULL)*280;
                const auto inBand=[&](uint64_t n) {
                    const uint64_t scaled=n*1000000000ULL;
                    return n&&scaled>=lower*(duration+4)&&scaled<=upper*(duration-4);
                };
                assert(result.baseInBand==inBand(b));
                assert(result.signedInBand==(f>r&&inBand(uint64_t(f)-r)));
                if(result.baseInBand&&result.signedInBand)apertureStage=start.stage;
                auto& c=counts[start.stage];++c.whole;
                if(settled) {
                    ++c.settled;
                    if(result.baseInBand&&result.signedInBand) {
                        good=start.stage;++c.both;++c.streak;c.longest=std::max(c.longest,c.streak);
                        if(c.requiredStarts<=4 && c.streak==c.requiredStarts)++c.firstFourGood;
                        c.withReverse+=r!=0;c.maxSpan=std::max(c.maxSpan,unsigned(result.qSpan));
                    }
                }
            } else {
                ++rejected;crossed+=start.stage&&!continuous;
            }
            for(unsigned i=1;i<=3;++i)if(i!=good)counts[i].streak=0;
            opened=false;
        }
        collector.visit(gauge,now,label,s.owner,event,sample,apertureStage);
        if(event&StrainGauge::Started) {
            if(collector.enabled())adc.nextResult=collector.digits(label);
            assert(!opened);++starts;combined+=bool(event&StrainGauge::Published);
            assert(!adc.triggers.empty()&&adc.triggers.back()==now);
            start=s;start.stage=label;startedMs=now;startedUs=us;slots=0;
            continuous=label!=0;settled=continuous&&s.ticks-stageSince>=250*ticksPerMs;
            if(settled) {
                auto& c=counts[label];
                if(!c.requiredStarts++)c.firstRequiredUs=us-originUs;
            }
            low=high=int32_t(s.pending)-s.lead;
            if(continuous)assert(observation.begin(s.pending,s.lead));
            opened=true;
        }
        previous=s;
    }
    void report(bool verbose=true) const {
        assert(visits&&starts&&published&&published==described+rejected);
        assert(starts==oracleStarts&&published==oraclePublications&&faults==oracleRetries);
        for(unsigned i=1;i<=3;++i) {
            const auto& c=counts[i];
            assert(c.both<=c.settled&&c.settled<=c.whole&&c.longest<=c.both);
            assert(c.firstFourGood<=4&&c.firstFourGood<=c.longest&&c.settled<=c.requiredStarts);
            if(verbose)std::printf("Task0043 staged ADC: stage=%u whole=%u settled=%u both=%u longest=%u reverse=%u maxQSpan=%u PASS\n",
                        i,c.whole,c.settled,c.both,c.longest,c.withReverse,c.maxSpan);
        }
        if(verbose)std::printf("Task0043 staged ADC chronology: visits=%u starts=%u published=%u combined=%u faults=%u described=%u rejected=%u crossed=%u PASS\n",
                    visits,starts,published,combined,faults,described,rejected,crossed);
    }
    void reportCollector(const PrimeTraceExit& exit) {
        collector.report(initialDelayMs);
        collector.reportPreset(gauge,exit,originTicks,previous.ticks,originMs);
    }
    void reportPhase() const {
        std::printf("Task0043 staged ADC phase: delayMs=%u first=%u,%u,%u longest=%u,%u,%u firstUs=%lu,%lu,%lu faults=%u PASS\n",
            initialDelayMs,counts[1].firstFourGood,counts[2].firstFourGood,counts[3].firstFourGood,
            counts[1].longest,counts[2].longest,counts[3].longest,
            static_cast<unsigned long>(counts[1].firstRequiredUs),static_cast<unsigned long>(counts[2].firstRequiredUs),
            static_cast<unsigned long>(counts[3].firstRequiredUs),faults);
    }
};

// Abstract positive/negative controls exercise the consumer before using a
// real-motion capture. This does not model actual Timer0 pulse spacing.
void selfTest(bool qualityMiss=false) {
    Replay replay;Snapshot s{};replay.visit(s);
    unsigned credit=0;
    for(unsigned ms=1;ms<=7200;++ms) {
        s.ticks+=ticksPerMs;s.stage=(ms-1)/2400+1;
        if(ms==3500)++s.owner; // hidden revoke at unchanged stage
        const int16_t lead=(ms/20)%2;
        if(lead!=s.lead) {
            const int16_t delta=lead-s.lead;s.lead=lead;s.pending+=delta;
            replay.addition(delta,s.pending,s.lead);
        }
        credit+=s.stage==2?420:qualityMiss&&ms>=400&&ms<850?100:210;
        if(credit>=1000){credit-=1000;++s.base;++s.pending;replay.addition(1,s.pending,s.lead);}
        while(s.pending) {
            if(s.pending>0){--s.pending;++s.forward;}else{++s.pending;++s.reverse;}
            replay.q(s.pending,s.lead);
        }
        replay.visit(s);
    }
    for(unsigned i=1;i<=3;++i)assert(replay.counts[i].longest>=4&&replay.counts[i].withReverse);
    assert(replay.crossed>=3&&replay.faults==0);
    replay.report();
    if(qualityMiss) {
        assert(replay.counts[1].firstFourGood<4 && replay.counts[1].longest>=4);
        assert(replay.counts[2].firstFourGood==4 && replay.counts[3].firstFourGood==4);
        replay.reportPhase();
    }
}
}
int main(int argc,char** argv) {
    assert(argc>=2&&argc<=4);
    if(argc==2&&!std::strcmp(argv[1],"--self-test")){selfTest();return 0;}
    if(argc==2&&!std::strcmp(argv[1],"--first-group-control")){selfTest(true);return 0;}
    unsigned phase=0;
    if(argc>=3) {
        char* end=nullptr;
        const unsigned long value=std::strtoul(argv[2],&end,10);
        assert(end!=argv[2]&&!*end&&value<125);
        phase=unsigned(value);
    }
    using Profile=StagedReference::Profile;
    Profile profile=Profile::Off;
    if(argc==4) {
        if(!std::strcmp(argv[3],"--collect"))profile=Profile::Normal;
        else if(!std::strcmp(argv[3],"--collect-anchor-miss"))profile=Profile::BadAnchor;
        else if(!std::strcmp(argv[3],"--collect-overload"))profile=Profile::Overload;
        else if(!std::strcmp(argv[3],"--collect-revoked"))profile=Profile::RevokeAfterSeal;
        else assert(false);
    }
    std::ifstream input(argv[1]);assert(input);
    Replay replay(phase,profile);char kind;
    PrimeTraceExit exit{};
    while(input>>kind) {
        assert(!exit.captured); // no owner effect or ADC visit after actual exit
        if(kind=='X') {
            unsigned settled,skipped,printing,blocked,homed,compensating;
            assert(input>>exit.ticks>>exit.owner>>exit.published
                >>settled>>skipped>>printing>>blocked>>homed>>compensating);
            assert(settled<=1&&skipped<=1&&printing<=1&&blocked<=1&&homed<=1&&compensating<=1);
            exit.captured=true;exit.settled=settled;exit.skipped=skipped;
            exit.printing=printing;exit.blocked=blocked;exit.homed=homed;exit.compensating=compensating;
        } else if(kind=='S') {
            Snapshot s{};
            assert(input>>s.ticks>>s.stage>>s.pending>>s.lead>>s.base>>s.baseReverse>>s.forward>>s.reverse>>s.owner);
            replay.visit(s);
        } else if(kind=='A') {
            int16_t delta,pending,lead;assert(input>>delta>>pending>>lead);replay.addition(delta,pending,lead);
        } else {
            assert(kind=='Q');int16_t pending,lead;assert(input>>pending>>lead);replay.q(pending,lead);
        }
    }
    assert(input.eof());replay.report(argc==2);
    if(argc>=3)replay.reportPhase();
    replay.reportCollector(exit);
}
