// Actual StartLine::run/runPrepared drive begin/end of the existing latch.
// This experiment witnesses delivery ownership only; it never sets P.
#include <vector>
static unsigned oracleVisits=0,oracleStarts=0,oraclePublications=0,oracleRetries=0;
#include "gauge-device.inc"
using millis_t=uint32_t;
namespace Printer {StrainGauge strainGauge;}
namespace Calibration {
struct ScanPressure {StrainGauge::TriggerMode conversionMode(uint32_t now){assert(now==clockMs);return StrainGauge::TriggerMode::Free;}} scanPressure;
}
static bool active=false,recognitionRequested=false,producerOK=false;
static unsigned beforeVisits=0,beforeStarts=0,beforePublications=0,beforeRetries=0;
static unsigned beforeConfirmations=0;
static unsigned begins=0,ends=0,observedPublished=0,observedZero=0,deliveries=0;
#include "session-core.inc"
static void deliver(uint32_t now,uint8_t events){
    assert(interruptsEnabled&&Printer::startLine.active()&&recognitionRequested&&active);
    ++deliveries;SessionDelivery::observe(now,events);
}
#include "delivery.inc"
static void pump(){
    assert(interruptsEnabled);
    const auto previous=clockMs;++clockMs;
    SessionDelivery::timeWrapSeen|=clockMs<previous;
    beforeVisits=oracleVisits;beforeStarts=oracleStarts;beforePublications=oraclePublications;beforeRetries=oracleRetries;
    beforeConfirmations=oracleConfirmations;
    const auto n=deliveries;
    const bool admitted=!Printer::printJob.emergencyLocked();
    Commands::serviceStrainGauge();
    assert(oracleVisits==beforeVisits+unsigned(admitted));
    assert(deliveries-n==unsigned(admitted&&Printer::startLine.active()&&recognitionRequested));
}
#include "task0043-prime-terminal-retirement.inc"
static void nextStart(){const auto n=oracleStarts;for(unsigned i=0;n==oracleStarts;++i){assert(i<4000);pump();}}
static void nextPublication(){const auto n=oraclePublications;for(unsigned i=0;n==oraclePublications;++i){assert(i<4000);pump();}}

enum class Profile {Normal,Reject,NoMotion,SkipEarly,SkipLate,StopWait,StopService,
    ScanBefore,ScanAfterWait,NoHeater,NoBed,NoHome,NoCmp,EntryDenied,EntryTerminal,
    ExitAbort,SkipAtExit,LateTerminal,Retry,Reentry};
static Profile profile=Profile::Normal;
static bool waitForPrime(){
    if(!Printer::startLine.active()){
        // A real conversion has just started during the entry wait, at
        // exactly the same fixture tick as the subsequent Running boundary.
        nextStart();
        if(profile==Profile::ScanAfterWait)scan=true;
        if(profile==Profile::EntryDenied)return false;
        return true;
    }
    if(Printer::printJob.commandsBlocked())return false;
    if(profile==Profile::ExitAbort){assert(Printer::printJob.beginStop());return false;}
    nextStart(); // leave an actual conversion in flight at final retirement
    if(profile==Profile::SkipAtExit)assert(Printer::startLine.requestSkip());
    return true;
}
static void servicePrime(){
    assert(Printer::startLine.active());
    if(services==40&&profile==Profile::Reentry){
        GCode c(!recognitionRequested);const auto b=begins,e=ends;
        Printer::startLine.run(c);assert(begins==b&&ends==e);
    }
    if(services==500&&profile==Profile::Retry){
        nextStart();adc.continuous=true;
        const auto n=oracleRetries;
        for(unsigned i=0;n==oracleRetries;++i){assert(i<4000);pump();}
        nextPublication();nextPublication();
        if(recognitionRequested)assert(SessionDelivery::phase==SessionDelivery::Phase::Revoked);
    }
    pump();
}
static void beginRecognition(const GCode& c){
    assert(!interruptsEnabled&&Printer::startLine.active()&&!active&&!recognitionRequested);
    ++begins;recognitionRequested=c.recognition;producerOK=true;
    if(recognitionRequested)SessionDelivery::begin();
}
static void rejectProducer(){producerOK=false;}
static void observeAdmission(QueueMoveResult result){
    if(result==QueueMoveResult::Rejected)rejectProducer();
    else if(result==QueueMoveResult::Published)++observedPublished;
    else ++observedZero;
}
static void lateSessionEvent(){
    assert(interruptsEnabled&&Printer::startLine.active());
    if(profile==Profile::LateTerminal)assert(Printer::printJob.beginMotionEmergency());
}
static void finishRecognition(bool settled,bool skipped){
    assert(!interruptsEnabled&&Printer::startLine.active()&&active==recognitionRequested);
    ++ends;
    // Delivery-only success count, not numerical readiness or a setter.
    if(active&&producerOK&&settled&&!skipped&&Printer::printJob.isPrinting()&&
       !Printer::printJob.commandsBlocked()&&SessionDelivery::phase!=SessionDelivery::Phase::Revoked&&
       SessionDelivery::sessionAccepts>=2){
        assert(SessionDelivery::phase==SessionDelivery::Phase::Open);++eligibleExits;
    }
    if(active)SessionDelivery::end();
    recognitionRequested=false;producerOK=false;
}
#include "prime.inc"

static unsigned cases=0,startedCases=0,goodCases=0;
static void run(Profile p,bool enabled){
    using namespace Printer;
    assert(!startLine.active()&&!active&&!recognitionRequested);
    printJob=PrintJob{}; // independent simulated boot after any prior terminal case
    strainGauge.begin(clockMs); // Off -> Configure only; preserve fixture serial oracle
    moveTarget=MoveTarget{};setEPositionMM(10,0.25f);
    extrusionPlanner.restoreStepRemainder(0.125f);extrusionCompensation.rem=77;gcodeModes.relative=true;
    senseOffsetControl.publishStoredLimits(1000,90);senseOffsetControl.setThresholdDigits(1200);
    assert(zOffset.setPersistentOffset({0,-10},50,1280));
    activities=waits=published=zeroMoves=services=attempted=eligibleExits=begins=ends=observedPublished=observedZero=0;
    profile=p;fault=Fault::None;faultAt=1;
    if(p==Profile::Reject){fault=Fault::Reject;faultAt=400;}
    if(p==Profile::NoMotion){fault=Fault::NoMotion;faultAt=400;}
    if(p==Profile::SkipEarly)fault=Fault::SkipWait;
    if(p==Profile::SkipLate){fault=Fault::SkipWait;faultAt=700;}
    if(p==Profile::StopWait)fault=Fault::StopWait;
    if(p==Profile::StopService){fault=Fault::StopService;faultAt=700;}
    scan=p==Profile::ScanBefore;calibrated=p!=Profile::NoHeater;
    bedReady=p!=Profile::NoBed;homed=p!=Profile::NoHome;cmp=p!=Profile::NoCmp;
    if(p==Profile::EntryTerminal)assert(printJob.beginMotionEmergency());
    const auto n=deliveries,old=SessionDelivery::old,equal=SessionDelivery::equalTimeOld;
    const auto ignored=SessionDelivery::revoked,owned=SessionDelivery::accepted;
    GCode c(enabled);startLine.run(c);
    const bool started=!(p==Profile::ScanBefore||p==Profile::ScanAfterWait||p==Profile::NoHeater||
                         p==Profile::NoBed||p==Profile::NoHome||p==Profile::NoCmp||p==Profile::EntryDenied||p==Profile::EntryTerminal);
    const bool complete=p==Profile::Normal||p==Profile::NoMotion||p==Profile::Reentry;
    assert(begins==unsigned(started)&&ends==begins);
    assert(eligibleExits==unsigned(enabled&&complete));
    assert(!startLine.active()&&!active&&!recognitionRequested&&interruptsEnabled&&gcodeModes.relativeEOverride());
    assert(SessionDelivery::phase==SessionDelivery::Phase::Idle);
    assert(observedPublished==published&&observedZero==zeroMoves&&activities==published+zeroMoves);
    if(!started||!enabled){assert(deliveries==n&&SessionDelivery::accepted==owned&&SessionDelivery::old==old);}
    if(!started)assert(!attempted&&!services);
    if(complete){
        assert(waits==803&&attempted==803&&services==800);
        assert(moveTarget.machineMM(E_AXIS)==10&&moveTarget.remainderMM(E_AXIS)==0.25f);
        assert(extrusionPlanner.stepRemainder()==0.125f&&extrusionCompensation.rem==77);
        if(enabled){assert(SessionDelivery::old==old+1&&SessionDelivery::equalTimeOld==equal+1);assert(SessionDelivery::accepted>=owned+2);}
    }
    if(p==Profile::Retry&&enabled)assert(SessionDelivery::revoked>=ignored+2);
    const auto limits=senseOffsetControl.limits(),saved=senseOffsetControl.storedLimits();
    assert(limits.thresholdDigits==1200&&limits.maxMicrometers==90&&saved.thresholdDigits==1000&&saved.maxMicrometers==90);
    assert(zOffset.senseMicrometers()==50&&zOffset.manualMicrometers()==-10);
    assert(digitCompensation.flowProfile().maxDigits==6100);
    // Even an open ADC conversion at exit is never delivered after Idle.
    const auto delivered=deliveries;
    if(printJob.emergencyLocked()) {
        verifyTerminalRetirement([]{pump();});
    } else nextPublication();
    assert(deliveries==delivered);
    ++cases;startedCases+=started;goodCases+=eligibleExits;
}
int main(){
    adc.readyAt=clockMs+39;Printer::strainGauge.begin(clockMs);
    for(bool enabled:{true,false})for(auto p:{Profile::Normal,Profile::Reject,Profile::NoMotion,Profile::SkipEarly,Profile::SkipLate,
        Profile::StopWait,Profile::StopService,Profile::ScanBefore,Profile::ScanAfterWait,Profile::NoHeater,Profile::NoBed,Profile::NoHome,
        Profile::NoCmp,Profile::EntryDenied,Profile::EntryTerminal,Profile::ExitAbort,Profile::SkipAtExit,Profile::LateTerminal,Profile::Retry,Profile::Reentry})run(p,enabled);
    assert(cases==40&&startedCases==24&&goodCases==3&&SessionDelivery::sequenceWrapSeen&&SessionDelivery::timeWrapSeen);
    assert(terminalRetirements==4); // entry and late terminal, recognition on/off
    std::printf("Task0043 actual prime ADC lifetime: tools=%d cases=%u entered=%u delivery-only success=%u old=%u equal-time=%u revoked=%u PASS\n",
        NUM_EXTRUDER,cases,startedCases,goodCases,SessionDelivery::old,SessionDelivery::equalTimeOld,SessionDelivery::revoked);
    std::printf("Task0043 prime lifetime terminal retirement: tools=%d cases=%u PASS\n",NUM_EXTRUDER,terminalRetirements);
}
