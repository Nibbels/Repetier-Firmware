// Test-only adapter on the existing full StartLine producer fixture.
#include <vector>
#include "gauge-device.inc"
#include "../research/task0043/PrimeReference.h"
#include "../research/task0043/PrimePreset.h"
using namespace SenseOffsetResearch;
using State = PrimeReference::State;
static StrainGauge gauge;
static PrimeReference reference;
static uint32_t now = UINT32_MAX-900;
static constexpr PrimeReference::Settings acquisition{2500,350,250,3000,20000,30,40,1000};
enum class Profile {Normal,Negative,BadAnchor,Interrupted,Overload,LateOverload,BusFault,ZeroChange,ManualABA,LateManualABA,LateContext,LateTerminal,MissingHigh,Unsupported,NoHeadroom};
static Profile profile=Profile::Normal;
static bool recognition=false,producerOK=false,prepared=false;
static PresetProposal proposal{};
static unsigned stage=0,observedPublished=0,observedZero=0,queries=0;
static int16_t force(unsigned label){
    if(profile==Profile::Overload&&label==2)return 2800;
    if(profile==Profile::LateOverload&&label==0&&services>700)return 2800;
    const int16_t value=label==2?1000:label==3?(profile==Profile::BadAnchor?700:610):600;
    return profile==Profile::Negative?-value:value;
}
static void tick(int16_t digits){
    ++now;
    const auto triggers=adc.triggers.size();
    gauge.service(now);
    if(adc.triggers.size()!=triggers)adc.nextResult=digits;
}
static void beginRecognition(const GCode& c){
    assert(!interruptsEnabled);
    recognition=c.recognition;producerOK=true;prepared=false;stage=observedPublished=observedZero=queries=0;
    reference.reset();
}
static void rejectProducer(){producerOK=false;}
static void observeAdmission(QueueMoveResult result){
    if(result==QueueMoveResult::Rejected)rejectProducer();
    else if(result==QueueMoveResult::Published)++observedPublished;
    else ++observedZero;
}
static void observeDuringPrime(){
    assert(interruptsEnabled);
    if(!recognition){for(unsigned ms=0;ms<15;++ms)tick(600);return;}
    // Supplied admitted motion windows, not a reconstruction from producer
    // calls. Advance 15 virtual milliseconds per call. No physical timing claim.
    unsigned label=services<=400||services>700?0:(services-401)/100+1;
    if(profile==Profile::MissingHigh&&label==2)label=0;
    if(profile==Profile::Interrupted&&services==520)label=0;
    if(services==720){
        if(profile==Profile::BusFault)adc.disconnected=true;
        if(profile==Profile::ZeroChange)assert(gauge.setZeroFromAverage(15));
        if(profile==Profile::ManualABA){
            Printer::senseOffsetControl.setThresholdDigits(1600);
            Printer::senseOffsetControl.setThresholdDigits(1200);
            reference.invalidate(); // supplied manual-edit notification
        }
    }
    if(label!=stage&&label&&reference.state()!=State::Rejected){
        if(label==1&&stage==0&&reference.state()==State::Idle){
            if(reference.begin(gauge,now,1,acquisition))reference.startPlateau(now,750);
        }else if(reference.state()==State::Between&&label==stage+1){
            reference.startPlateau(now,label==2?1500:750);
        }else reference.invalidate();
    }
    stage=label;
    for(unsigned ms=0;ms<15;++ms){
        tick(force(label));
        // A sealed numerical reference remains conditional until prime exit.
        // The collector checks freshness/context but ignores force after Ready.
        if(reference.state()==State::Ready){
            StrainGauge::Sample sample{};
            if(gauge.latest(now,sample)!=StrainGauge::Availability::Ready||
               sample.rawDigits<=-27768||sample.rawDigits>=27767||
               gauge.correctedDigits(sample)>=acquisition.limitDigits||
               gauge.correctedDigits(sample)<=-int32_t(acquisition.limitDigits))reference.invalidate();
        }
        reference.poll(gauge,now,1,label!=0,true);
    }
}
static void prepareRecognition(bool settled){
    assert(interruptsEnabled);
    if(recognition&&producerOK&&settled&&!Printer::startLine.skipRequested()&&Printer::printJob.isPrinting()&&!Printer::printJob.commandsBlocked()){
        ++queries;
        PresetProposal p{};
        const uint16_t rate=profile==Profile::Unsupported?1501:1500;
        const uint16_t cap=profile==Profile::NoHeadroom?1000:10999;
        prepared=proposePresetAtRate(reference,rate,Allowance::AddDigits,500,cap,p);
        if(prepared)proposal=p;
    }
}
static void lateRecognitionEvent(){
    assert(interruptsEnabled);
    if(!recognition)return;
    if(profile==Profile::LateManualABA){
        Printer::senseOffsetControl.setThresholdDigits(1600);
        Printer::senseOffsetControl.setThresholdDigits(1200);
        reference.invalidate(); // supplied manual-edit notification
    }
    if(profile==Profile::LateContext)reference.invalidate();
    if(profile==Profile::LateTerminal)assert(Printer::printJob.beginMotionEmergency());
}
static void finishRecognition(bool settled,bool skipped){
    assert(!interruptsEnabled);
    if(recognition&&producerOK&&prepared&&reference.state()==State::Ready&&settled&&!skipped&&
       Printer::printJob.isPrinting()&&!Printer::printJob.commandsBlocked()){
        Printer::senseOffsetControl.setThresholdDigits(proposal.digits);++commits;
    }
    prepared=false;reference.reset();recognition=false;producerOK=false;
}
#include "prime.inc"

static unsigned cases=0,accepted=0;
static void run(Profile p,Fault f,unsigned at,bool enabled){
    using namespace Printer;
    assert(!startLine.active());printJob=PrintJob{};moveTarget=MoveTarget{};
    setEPositionMM(10,0.25f);extrusionPlanner.r=0.125f;extrusionCompensation.rem=77;
    gcodeModes.relative=true;senseOffsetControl.publishStoredLimits(1000,180);
    senseOffsetControl.setThresholdDigits(1200);senseOffsetControl.setMaxMicrometers(90);
    assert(zOffset.setPersistentOffset({0,-10},50,1280));
    activities=waits=published=zeroMoves=services=attempted=commits=0;fault=f;faultAt=at;profile=p;
    adc.disconnected=false;gauge.clearZeroOffset();
    for(unsigned i=0;i<700;++i)tick(600); // recover fresh baseline after prior case
    const auto starts=adc.triggers.size();
    GCode c(enabled);startLine.run(c);
    const bool goodProfile=p==Profile::Normal||p==Profile::Negative;
    const bool goodProducer=f==Fault::None||f==Fault::NoMotion;
    const bool expected=enabled&&goodProfile&&goodProducer;
    assert(!startLine.active()&&interruptsEnabled&&gcodeModes.relativeEOverride());
    assert(commits==unsigned(expected)&&queries==unsigned(enabled&&goodProducer));
    const auto active=senseOffsetControl.limits(),saved=senseOffsetControl.storedLimits();
    assert(active.thresholdDigits==(expected?1500:1200)&&active.maxMicrometers==90);
    assert(saved.thresholdDigits==1000&&saved.maxMicrometers==180);
    assert(zOffset.senseMicrometers()==50&&zOffset.manualMicrometers()==-10);
    assert(observedPublished==published&&observedZero==zeroMoves&&activities==published+zeroMoves);
    assert(digitCompensation.flowProfile().maxDigits==6100);
    assert(reference.state()==State::Idle);
    if(!enabled&&goodProducer)assert(adc.triggers.size()>starts);
    if(f==Fault::None||f==Fault::Reject||f==Fault::NoMotion)assert(waits==803&&attempted==803&&services==800);
    ++cases;accepted+=commits;
}
int main(){
    adc.readyAt=now;gauge.begin(now);
    for(bool enabled:{false,true}){
        for(auto p:{Profile::Normal,Profile::Negative,Profile::BadAnchor,Profile::Interrupted,Profile::Overload,Profile::LateOverload,Profile::BusFault,Profile::ZeroChange,Profile::ManualABA,Profile::LateManualABA,Profile::LateContext,Profile::LateTerminal,Profile::MissingHigh,Profile::Unsupported,Profile::NoHeadroom})run(p,Fault::None,0,enabled);
        for(auto f:{Fault::Reject,Fault::NoMotion,Fault::SkipWait,Fault::StopWait})
            for(unsigned at:{1U,450U,750U,803U})run(Profile::Normal,f,at,enabled);
        run(Profile::Normal,Fault::StopService,750,enabled);
    }
    assert(cases==64&&accepted==6);
    std::printf("Task0043 collector-to-exit: tools=%d cases=%u accepted=%u; actual gauge, supported reference, producer failure and manual selection PASS\n",NUM_EXTRUDER,cases,accepted);
}
