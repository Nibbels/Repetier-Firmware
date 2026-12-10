// Real gauge service and original numerical/application body; context
// and motion/IRQ events are supplied. No shipping algorithm or timing claim.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
static unsigned oracleStarts=0,oraclePublications=0,oracleRetries=0;
static void serviceRaceHook(unsigned site);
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
}
static bool raceInjected=false;
static void serviceRaceHook(unsigned site){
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

int main(int argc,char** argv){
    assert(argc==4);
    const bool ready=std::atoi(argv[1]);const bool clock=std::atoi(argv[2]);scenario=unsigned(std::atoi(argv[3]));
    assert(scenario<15);const bool race=scenario>=6,legacy=scenario>=13;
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
        }
        assert(interruptsEnabled);
        const uint8_t event=gauge.service(now,mode);
        if(event&StrainGauge::Started)serviceRaceHook(5);
        assert(event==((oracleStarts!=os?StrainGauge::Started:0)|(oraclePublications!=op?StrainGauge::Published:0)|(oracleRetries!=of?StrainGauge::Failed:0)));
        bool accept=false,reset=false;int16_t pressure=0;
        {
            InterruptProtectedBlock lock;
            const bool callClean=!callInterrupted&&endpointEligible;
            if(!legacy&&!callClean)aperture.revokeLocked();
            if(event&StrainGauge::Failed){
                aperture.discardLocked();windowInvalid=true;truthOpen=false;
            }
            if(event&StrainGauge::Published){
                StrainGauge::Sample s{};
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
            if(race)std::printf("service-race %s falseEnclosureAdmissions=%u ",legacy?"old":"bracket",falseAdmissions);
            std::printf("mode=%u clock=%u case=%u first=%u admitted=%u invalid=%u rejected=%u combined=%u PASS\n",
                        unsigned(ready),unsigned(clock),scenario,oraclePublications,admitted,invalid,rejectedCommits,combined);
            return 0;
        }
    }
    assert(false&&"no valid commit");
}
