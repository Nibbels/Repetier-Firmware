// Real gauge service and original numerical/application body; context
// and motion/IRQ events are supplied. No shipping algorithm or timing claim.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <algorithm>
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
static unsigned oracleStarts=0,oraclePublications=0,oracleRetries=0;
static void serviceRaceHook(unsigned site);
static void demandRaceHook(unsigned site);
static void demandInvalidate();
#include "adc-device.inc"
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
#include "ZOffset.h"
#include "task0043-observation-fence.inc"
constexpr uint8_t Z_AXIS=2;
struct PrintPause {struct SenseOffsetSample {bool wasPaused=false,resetWindow=false;};
    bool allowsSenseOffsetLearning()const{return true;} SenseOffsetSample beginSenseOffsetSample()const{return {};}};
struct Com {static constexpr int tSenseOffsetDisabled=0;static void printFLN(int){}};
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
ZOffset zOffset;
PrintPause pause;
struct Cmp {bool compensationEnabled()const{return true;}int32_t nominalSteps()const{return 256;}} zMotion;
struct Layer {int32_t fadeStartSteps()const{return 256;}} layers;
struct Prime {bool active()const{return false;}} startLine;
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return 1280;}
}
static Fence aperture;
// One sticky window invalidation survives gaps between ADC conversions
// AND the numerical/commit interval. Only foreground consumes it.
static volatile bool windowInvalid=true;
// One candidate sticky bit for the bounded call-to-dispatch interval.
// A break cannot be forgotten when the old aperture is Idle or consumed.
static volatile bool callInterrupted=false;
static bool endpointEligible=true;
static unsigned broken=0,rejectedCommits=0,lateCalls=0,scenario=0;
static void breakObservation(){
    InterruptProtectedBlock lock;
    ++broken;aperture.revokeLocked();windowInvalid=true;callInterrupted=true;
    demandInvalidate();
}
static bool raceInjected=false;
static void serviceRaceHook(unsigned site){
    demandRaceHook(site);
    if(scenario<6||raceInjected)return;
    const unsigned c=scenario==13?10:scenario==14?11:scenario;
    const bool hit=(c==6&&site==3&&oracleStarts==0)
        ||(c==7&&site==1&&oraclePublications==10)
        ||(c==8&&site==2&&oraclePublications==10)
        ||(c==9&&site==3&&oracleStarts==9)
        ||(c==10&&site==4&&oracleStarts==10)
        ||(c==11&&site==5&&oracleStarts==10)
        ||(c==12&&site==6&&oracleStarts==10&&oraclePublications==9);
    if(hit){assert(interruptsEnabled);raceInjected=true;breakObservation();}
}
static void beforeNumericCommit(){
    assert(interruptsEnabled);
    if((scenario==2||scenario==3)&&!lateCalls++){
        breakObservation();
        if(scenario==3)endpointEligible=false;
    }
}
#include "commit.inc"

// Diagnostic only. Demand is counted strictly BETWEEN service calls;
// coherent Q endpoints enclose the entire first-start/last-read calls.
// Omitted additions remain nonnegative, so the count is a lower bound
// even when adjacent call enclosures overlap. This is NOT a physical
// ADC acknowledgement/acquisition-time proof: the supplied bus triggers
// immediately, whereas the real TWI transfer proceeds asynchronously.
namespace DemandCuts {
#include "demand-cut-block.inc"
#include "demand-cut-bound.inc"
struct Snapshot {int32_t pending,lead;int64_t base,pulses;uint64_t outside;};
class Replay {
    FreshBlock policy;
    DemandLowerBound apertureCount,blockCount;
    bool open=false,inService=false,dirty=true,seen=false;
    Snapshot callStart{},apertureStart{},blockStart{};
    uint64_t apertureOutside=0,blockOutside=0;
    uint32_t lastRead=0;
    uint16_t lastSequence=0;
    unsigned profile;
    Snapshot ledger{};
    static int64_t q(const Snapshot& s){return int64_t(s.pending)-s.lead;}
    Snapshot snapshot()const{assert(!interruptsEnabled);return ledger;}
    void resetBlock(){policy.revoke();blockCount.clear();seen=false;}
    void effect(bool positive,bool pulse,bool outside){
        // Independent supplied base and signed pin effects, including
        // old debt and positive demand with no output. Lead moves both
        // ledger coordinates equally and must not change Q.
        if(positive){++ledger.pending;++ledger.base;if(outside)++ledger.outside;}
        if(pulse){--ledger.pending;++ledger.pulses;}
        if(positive&&open&&!inService)apertureCount.note(true);
    }
public:
    unsigned publications=0,blocks=0,positive=0,exact=0,excluded=0,resets=0;
    unsigned firstPositive=0,emptyAfterPositive=0;
    explicit Replay(unsigned p):profile(p){assert(p<6);if(p==4)ledger.pending=30000;}
    void outside(){
        assert(interruptsEnabled&&!inService);
        const bool base=profile==0||profile==3||(profile==2&&!oracleStarts)||(profile==5&&oraclePublications<4);
        effect(base,profile==4||(base&&profile!=3),true);
    }
    void beginCall(){assert(!interruptsEnabled&&!inService);callStart=snapshot();inService=true;}
    void hook(unsigned site){
        assert(interruptsEnabled&&inService&&site>=1&&site<=6);
        // Vary pending and lead at real unmasked service effect sites.
        // The independent ledger Q stays constant through this change.
        const int32_t change=ledger.lead? -7:7;
        ledger.pending+=change;ledger.lead+=change;
        if(profile==1){effect(true,true,false);++excluded;}
    }
    void invalidate(){assert(!interruptsEnabled);dirty=true;resetBlock();++resets;}
    void finishCall(uint8_t event,const StrainGauge::Sample& s,bool accepted){
        assert(interruptsEnabled&&inService);
        Snapshot end,completedStart;uint64_t completedOutside;
        DemandLowerBound completedCount;bool completedOpen;
        {
            InterruptProtectedBlock lock;
            end=snapshot();completedStart=apertureStart;completedOutside=apertureOutside;
            completedCount=apertureCount;completedOpen=open;
            if(event&(StrainGauge::Failed|StrainGauge::Published))open=false;
            if(event&StrainGauge::Started){
                assert(!open);open=true;apertureStart=callStart;
                apertureOutside=ledger.outside;apertureCount.clear();
            }
            inService=false;
        }
        // Full-ledger oracle and numerical block work stay unmasked.
        if(event&StrainGauge::Failed){dirty=true;resetBlock();++resets;}
        if(event&StrainGauge::Published){
            assert(completedOpen);++publications;
            // Separate cumulative background-effect oracle: no candidate
            // open/service flag is used to calculate the expected count.
            const auto inner=end.outside-completedOutside;
            assert(completedCount.count()==std::min(uint64_t(255),inner));
            const int64_t b=end.base-completedStart.base,n=end.pulses-completedStart.pulses;
            assert(n==b-(q(end)-q(completedStart))&&int64_t(completedCount.count())<=b);
            if(!accepted){dirty=true;resetBlock();++resets;}
            else {
                const uint32_t dt=s.readAtMs-s.startedAtMs;
                if(dirty||(seen&&(uint16_t(s.sequence-lastSequence)!=1||s.startedAtMs!=lastRead))){resetBlock();++resets;}
                dirty=false;
                if(!dt||dt>200){resetBlock();++resets;}
                else {
                    if(!policy.weight){blockStart=completedStart;blockOutside=completedOutside;}
                    blockCount.merge(completedCount);
                    seen=true;lastSequence=s.sequence;lastRead=s.readAtMs;
                    const auto prior=policy.decisions;
                    const int request=policy.visit({s.sequence,s.startedAtMs,s.readAtMs,3000,0,true,false},false);
                    if(policy.decisions!=prior){
                        assert(request==4);
                        const int64_t total=end.base-blockStart.base,net=end.pulses-blockStart.pulses;
                        const int64_t debt=q(end)-q(blockStart);
                        assert(net==total-debt);
                        assert(blockCount.count()==std::min(uint64_t(255),end.outside-blockOutside));
                        assert(int64_t(blockCount.count())<=total);
                        const bool truth=total>0&&net>0,got=blockCount.positiveNet(debt,false);
                        assert(!got||truth);
                        ++blocks;exact+=truth;positive+=got;
                        if(got&&!firstPositive)firstPositive=blocks;
                        if(!total&&firstPositive){assert(!got);++emptyAfterPositive;}
                        if(profile==1||profile==2||profile==3||profile==4)assert(!got);
                        resetBlock();
                    }else assert(!request);
                }
            }
        }
    }
    void report(bool ready,unsigned scenario)const{
        assert(!inService&&publications==oraclePublications);
        if(ready)assert(!blocks); // Actual Ready mode leaves a timestamp gap.
        else if(scenario==0){
            assert(blocks==2);
            if(profile==0)assert(positive==2);
            if(profile==5)assert(positive==1&&emptyAfterPositive==1);
        }
        if(profile==1)assert(excluded&&positive==0);
        std::printf("demand-cuts mode=%u case=%u profile=%u published=%u blocks=%u positive=%u exact=%u excluded=%u resets=%u PASS\n",
            unsigned(ready),scenario,profile,publications,blocks,positive,exact,excluded,resets);
    }
};
static Replay* active=nullptr;
static void negativeCuts(){
    // Both endpoints are Q=0 and the interval contains no new base. A
    // stale before-open OR after-close mark would falsely accept it.
    DemandLowerBound empty,stale;stale.note(true);
    assert(!empty.positiveNet(0,false)&&stale.positiveNet(0,false));
    // One new base step with no pulse leaves Q=1. A lead update from
    // (pending,lead)=(1,0) to (8,7) preserves Q; mixing old pending with
    // new lead invents -6 and wrongly declares positive signed output.
    DemandLowerBound one;one.note(true);
    assert(!one.positiveNet(int64_t(8)-7,false));
    assert(one.positiveNet(int64_t(1)-7,false));
}
}
static void demandRaceHook(unsigned site){if(DemandCuts::active)DemandCuts::active->hook(site);}
static void demandInvalidate(){if(DemandCuts::active)DemandCuts::active->invalidate();}

int main(int argc,char** argv){
    assert(argc==4||argc==5);
    const bool ready=std::atoi(argv[1]);const bool clock=std::atoi(argv[2]);scenario=unsigned(std::atoi(argv[3]));
    assert(scenario<15);const bool race=scenario>=6,legacy=scenario>=13;
    DemandCuts::Replay demand(argc==5?unsigned(std::atoi(argv[4])):0);
    if(argc==5){assert(!legacy);DemandCuts::active=&demand;DemandCuts::negativeCuts();}
    const auto mode=ready?StrainGauge::TriggerMode::Ready:StrainGauge::TriggerMode::Free;
    const uint32_t origin=clock?UINT32_MAX-400:1000;
    adc.readyAt=origin;StrainGauge gauge;gauge.begin(origin);
    Printer::senseOffsetControl.setThresholdDigits(1000);
    unsigned admitted=0,combined=0,invalid=0,falseAdmissions=0;
    unsigned pubAt9=0;
    bool breakDone=false,truthOpen=false,truthAck=false,truthEligible=false;
    unsigned startBroken=0;
    uint32_t start=0;
    uint16_t lastSequence=0;bool seen=false;
    for(unsigned ms=0;ms<8000;++ms){
        if(DemandCuts::active)demand.outside();
        endpointEligible=true;
        if(scenario==1&&pubAt9&&ms==pubAt9+20)breakObservation();
        adc.disconnected=scenario==4&&pubAt9&&ms>pubAt9&&ms<=pubAt9+250;
        const uint32_t now=origin+ms;
        const unsigned os=oracleStarts,op=oraclePublications,of=oracleRetries;
        const auto triggerCount=adc.triggers.size();
        // The independent oracle uses a monotonically counted supplied
        // break event, not the candidate sticky bit or ADC millisecond time.
        unsigned callStartBroken;
        {
            InterruptProtectedBlock lock;callStartBroken=broken;callInterrupted=false;
            if(DemandCuts::active)demand.beginCall();
        }
        assert(interruptsEnabled);
        const uint8_t event=gauge.service(now,mode);
        if(event&StrainGauge::Started)serviceRaceHook(5);
        assert(event==((oracleStarts!=os?StrainGauge::Started:0)|(oraclePublications!=op?StrainGauge::Published:0)|(oracleRetries!=of?StrainGauge::Failed:0)));
        bool accept=false,reset=false;int16_t pressure=0;StrainGauge::Sample s{};
        {
            InterruptProtectedBlock lock;
            const bool callClean=!callInterrupted&&endpointEligible;
            if(!legacy&&!callClean)aperture.revokeLocked();
            if(event&StrainGauge::Failed){
                aperture.discardLocked();windowInvalid=true;truthOpen=false;
            }
            if(event&StrainGauge::Published){
                assert(truthOpen&&truthAck&&gauge.latest(now,s)==StrainGauge::Availability::Ready);
                assert(s.startedAtMs==start&&s.readAtMs==now&&now-start>=125);
                assert(!seen||uint16_t(s.sequence-lastSequence)==1);seen=true;lastSequence=s.sequence;
                const bool truth=truthEligible&&endpointEligible&&startBroken==broken;
                if(!endpointEligible)aperture.revokeLocked();
                aperture.prepareLocked();accept=aperture.takeLocked();
                // For the two old-protocol comparisons a break after the
                // actual trigger can be lost when Started is handled late.
                if(accept&&!truth)++falseAdmissions;
                else assert(accept==truth);
                assert(legacy||!falseAdmissions);
                truthOpen=false;
                if(accept){reset=windowInvalid;windowInvalid=false;pressure=gauge.correctedDigits(s);assert(pressure==3000);++admitted;}
                else{windowInvalid=true;++invalid;}
                combined+=bool(event&StrainGauge::Started);
                if(oraclePublications==9)pubAt9=ms;
            }
            if(event&StrainGauge::Started){
                // The old aperture is closed before the new submission is
                // recorded. It must remain open during old numerical work.
                assert(!truthOpen&&aperture.beginLocked());
                truthOpen=true;truthAck=!adc.disconnected;truthEligible=endpointEligible;
                assert(adc.triggers.size()==triggerCount+unsigned(truthAck));
                start=now;startBroken=callStartBroken;
                if(truthAck){assert(adc.triggers.back()==now);adc.nextResult=3000;}
                if(!endpointEligible||(!legacy&&!callClean))aperture.revokeLocked();
            }
        }
        if(DemandCuts::active)demand.finishCall(event,s,accept);
        if(accept){
            if(reset)Printer::senseOffsetControl.resetWindow();
            serviceSenseOffset(true,pressure,Printer::pause.beginSenseOffsetSample());
        }
        if(scenario==5&&oraclePublications==9&&!breakDone){breakDone=true;breakObservation();}
        if(Printer::zOffset.senseMicrometers()){
            const unsigned expected=scenario==0?10:scenario==1?20:scenario==4?19:scenario==5?(ready?19:20):
                scenario<6?(ready?20:21):scenario==6?11:scenario<=8?(ready?20:21):scenario<=12?20:19;
            assert(!race||raceInjected);
            assert(falseAdmissions==unsigned(legacy));
            assert(oraclePublications==expected);
            assert(Printer::zOffset.senseMicrometers()==25&&Printer::zOffset.effectiveSteps()==32);
            assert(Printer::senseOffsetControl.limits().thresholdDigits==1000);
            assert(rejectedCommits==unsigned(scenario==2||scenario==3));
            assert((oracleRetries>0)==(scenario==4));
            assert(ready?!combined:combined>0);
            assert(interruptsEnabled);
            if(DemandCuts::active){demand.report(ready,scenario);return 0;}
            if(race)std::printf("service-race %s falseEnclosureAdmissions=%u ",legacy?"old":"bracket",falseAdmissions);
            std::printf("mode=%u clock=%u case=%u first=%u admitted=%u invalid=%u rejected=%u combined=%u PASS\n",
                        unsigned(ready),unsigned(clock),scenario,oraclePublications,admitted,invalid,rejectedCommits,combined);
            return 0;
        }
    }
    assert(false&&"no valid commit");
}

