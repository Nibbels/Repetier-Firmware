#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
#define INLINE inline
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "PrintJob.h"
#include "StartLine.h"
#include "PrintLayers.h"
#include "ZOffset.h"
#include "MoveTarget.h"
#include "ExtrusionPlanner.h"
#include "../research/task0043/PrimePreset.h"
using namespace SenseOffsetResearch;

// Supplied experiment inputs; no recognition G-code field or firmware
// ownership selected. Actual StartLine::runPrepared body is extracted.
struct GCode {bool recognition,ready,producerOK,settles,skip;};
constexpr uint8_t E_AXIS=3,Z_AXIS=2;
struct Com {static void printFLN(const char*){}};
struct ExtrusionCompensation {using Units=int32_t;Units rem=77;Units remainderUnits() const{return rem;}void restoreRemainderUnits(Units v){rem=v;}};
struct ExtrusionState {float position,positionRemainder,stepRemainder;ExtrusionCompensation::Units ecmpRemainder;};
struct Flow {int p;};
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
StartLine startLine;
PrintLayers layers{1280};
ZOffset zOffset;
struct {Flow profile{17};Flow flowProfile()const{return profile;}void setFlowProfile(Flow f){profile=f;}void resetFlow(){}} digitCompensation;
struct {bool relative=true;bool relativeEOverride()const{return relative;}void setRelativeEOverride(bool v){relative=v;}} gcodeModes;
MoveTarget moveTarget;
ExtrusionPlanner extrusionPlanner;
ExtrusionCompensation extrusionCompensation;
float stepsPerMm(uint8_t){return 1280;}
#include "e-position.inc"
bool blockAll=false;
}
using namespace Printer;
namespace Commands {
enum class MotionWait {QueueAndZ};enum class PauseWait {Resume};
static bool result=true;
bool waitForMotion(MotionWait,PauseWait){return result;}
}
static PresetProposal prepared{};
static unsigned applications=0,producers=0;
static bool producerOK=false,cmp=true;
static GCode input{};
enum class Event {None,Manual,ManualABA,MinimumP,MaxEdit,DefaultEdit,Context,NewSelection,Stop,Terminal,Presentation,CmpLoss};
static Event event=Event::None;
static bool late=false;
static void invalidate(){InterruptProtectedBlock lock;senseOffsetControl.revokeObservationLocked();}
static void intervene(Event e){
    switch(e){
    case Event::None:return;
    case Event::Manual:assert(senseOffsetControl.setThresholdDigits(1600));break;
    case Event::ManualABA:assert(senseOffsetControl.setThresholdDigits(1600)&&senseOffsetControl.setThresholdDigits(1000));break;
    case Event::MinimumP:assert(senseOffsetControl.setThresholdDigits(500));break;
    case Event::MaxEdit:assert(senseOffsetControl.publishStoredLimits(1000,90));break;
    case Event::DefaultEdit:assert(senseOffsetControl.publishStoredLimits(2400,200));break;
    case Event::Context:invalidate();break;
    case Event::NewSelection:senseOffsetControl.beginSelection();break;
    case Event::Stop:assert(printJob.beginStop());break;
    case Event::Terminal:assert(printJob.beginMotionEmergency());blockAll=true;break;
    case Event::Presentation:assert(printJob.beginCompletion()&&printJob.beginPresentation());break;
    case Event::CmpLoss:cmp=false;break;
    }
}
struct Settings {Flow flow;};
Settings readSettings(GCode& c){input=c;return {{42}};}
void queueLines(const Settings&){
    assert(startLine.active());++producers;producerOK=input.producerOK;
    ExtrusionPlanner::Prepared probe{};
    assert(extrusionPlanner.prepareSteps({0,0},1.0f,1280.0f,probe));
    assert(!probe.steps&&!probe.requestedSteps&&probe.remainder==0.125f);
    if(input.skip)assert(startLine.requestSkip());
    if(!late)intervene(event);
    Commands::result=input.settles;
}
static void beginPreset(const GCode& c){
    assert(!interruptsEnabled && startLine.active());
    if(c.recognition)assert(senseOffsetControl.beginObservationLocked());
}
static void preparePreset(const GCode& c){
    assert(interruptsEnabled);
    // Numerical validity is supplied here; actual collector tested separately.
    if(!c.recognition||!c.ready||!producerOK)return;
    PresetProposal p{};
    assert(proposePreset(1000,Allowance::AddDigits,500,10999,p));
    InterruptProtectedBlock lock;
    if(senseOffsetControl.prepareObservationLocked())prepared=p;
}
static void lateEvent(){if(late)intervene(event);}
static void commitPreset(bool settled,bool skipped){
    assert(!interruptsEnabled && startLine.active());
    // Consume on all exits, even if the physical or job premise is false.
    const bool ready=senseOffsetControl.takeObservationLocked();
    if(ready&&settled&&!skipped&&printJob.isPrinting()&&!printJob.commandsBlocked()&&!blockAll&&cmp){
        assert(senseOffsetControl.setThresholdDigits(prepared.digits));++applications;
    }
    assert(!senseOffsetControl.takeObservationLocked()); // same proposal cannot be consumed twice
}
#include "exit.inc"
// Actual admission and all generated motion are qualified separately. This
// fixture calls the admitted production frame via its public entry stub.
void StartLine::run(GCode& command){assert(printJob.isPrinting());runPrepared(command);}
static void reset(){
    assert(interruptsEnabled&&!startLine.active());
    printJob=PrintJob{};printJob.admitPrintMotion();
    {InterruptProtectedBlock lock;senseOffsetControl.discardObservationLocked();}
    assert(senseOffsetControl.publishStoredLimits(1000,180)&&senseOffsetControl.setThresholdDigits(1000));
    assert(zOffset.setPersistentOffset({0,-10},50,1280));
    applications=producers=0;producerOK=false;blockAll=false;cmp=true;
    setEPositionMM(10,0.25f);extrusionPlanner.restoreStepRemainder(0.125f);gcodeModes.relative=true;
}
static void check(unsigned expected,int16_t threshold,int16_t max,int16_t storedP,int16_t storedS){
    assert(interruptsEnabled&&!startLine.active()&&applications==expected);
    const auto a=senseOffsetControl.limits(),s=senseOffsetControl.storedLimits();
    assert(a.thresholdDigits==threshold&&a.maxMicrometers==max&&s.thresholdDigits==storedP&&s.maxMicrometers==storedS);
    assert(zOffset.senseMicrometers()==50&&zOffset.manualMicrometers()==-10);
    assert(digitCompensation.flowProfile().p==17&&gcodeModes.relativeEOverride());
    // Retained actual deposition-owner oracle: neither settled restoration
    // nor an unsettled exit may leave a hidden logical-E displacement.
    ExtrusionPlanner::Prepared probe{};
    assert(extrusionPlanner.prepareSteps({moveTarget.machineMM(E_AXIS),moveTarget.remainderMM(E_AXIS)},1.0f,1280.0f,probe));
    assert(!probe.steps&&!probe.requestedSteps&&probe.remainder==extrusionPlanner.stepRemainder());
}
int main(){
    unsigned cases=0,commits=0;
    for(auto e:{Event::None,Event::Manual,Event::ManualABA,Event::MinimumP,Event::MaxEdit,Event::DefaultEdit,Event::Context,Event::NewSelection,Event::Stop,Event::Terminal,Event::Presentation,Event::CmpLoss})
    for(bool after:{false,true})for(bool enabled:{false,true})for(bool ready:{false,true})
    for(bool producer:{false,true})for(bool settled:{false,true})for(bool skip:{false,true}){
        reset();event=e;late=after;
        GCode c{enabled,ready,producer,settled,skip};startLine.run(c);
        const bool expected=e==Event::None&&enabled&&ready&&producer&&settled&&!skip;
        const int16_t p=expected?1500:e==Event::Manual?1600:e==Event::MinimumP?500:1000;
        const int16_t cap=e==Event::MaxEdit?90:e==Event::DefaultEdit?200:180;
        check(unsigned(expected),p,cap,e==Event::DefaultEdit?2400:1000,cap);
        assert(producers==1); // recognition OFF or failure never skips ordinary producer
        assert(moveTarget.machineMM(E_AXIS)==(settled?10:0));
        // The next ordinary prime cannot reuse a stale proposal; manual edit
        // after successful recognition is retained, no fresh auto attempt.
        if(e==Event::None){senseOffsetControl.setThresholdDigits(1700);GCode off{false,true,true,true,false};startLine.run(off);check(unsigned(expected),1700,180,1000,180);assert(producers==2);}
        ++cases;commits+=expected;
    }
    assert(cases==768&&commits==2);
    std::printf("Task0043 actual prime exit: %u scenarios, %u qualified fixture proposals; late revoke/manual ABA/no stale reuse, unchanged Z and settled/unsettled logical-E zero preview PASS\n",cases,commits);
}
