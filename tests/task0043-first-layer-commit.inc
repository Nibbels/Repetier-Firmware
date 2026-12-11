// Extend the existing commit comparison with the same per-slot layer policy.
// This is an actual arithmetic/publication fragment with supplied active-slot
// snapshots and observation events, not a physical motion or ADC replay.
#include "QueueTask.h"
constexpr uint8_t X_AXIS=0,Y_AXIS=1,E_AXIS=3;
#include "commit-layer-flags.inc"
constexpr uint8_t FLAG_JOIN_FIRST_LAYER=32;
constexpr int32_t oneMM=1280;
class MoveQueue;
struct PrintLine {
    uint8_t joinFlags=0,flags=0,dir=0,primaryAxis=X_AXIS;
    int32_t delta[4]{},stepsRemaining=0;
    QueueTask task=QueueTask::None;
    QueueTask queueTaskId()const{return task;}
#include "commit-layer-axis.inc"
#include "commit-layer-guards.inc"
};
#include "task0043-first-layer-policy.inc"
static FirstLayerTag layerTag;
static PrintLine firstSlot,joinSlot,laterSlot;
static PrintLine* activeSlot=nullptr;
static bool moving=false,ownerContinuous=false;
static bool layerEligibleLocked(){
    using namespace Printer;
    assert(!interruptsEnabled);
    const bool context=ownerContinuous&&printJob.isPrinting()&&!blockAll
        && zMotion.compensationEnabled()&&!startLine.active()
        && pause.allowsSenseOffsetLearning()&&!extrusionOutput.blocked();
    return layerTag.eligible(activeSlot,zMotion.nominalSteps(),moving,context)
        && !activeSlot->isBlocked()&&!activeSlot->isAbortAtEndstops();
}
static bool layerEligibleNow(){InterruptProtectedBlock lock;return layerEligibleLocked();}
namespace tagged {
#include "commit-layer.inc"
}
static PrintLine flatSlot(){
    PrintLine p;
    p.dir=153; // positive X and E, no Z
    p.joinFlags=FLAG_JOIN_EXTRUDING;
    p.delta[X_AXIS]=200;p.delta[E_AXIS]=35;p.stepsRemaining=199;
    return p;
}
static void layerSlots(){
    layerTag.reset();firstSlot=joinSlot=laterSlot=flatSlot();
    assert(layerTag.publish(firstSlot,256,true,false));
    assert(layerTag.publish(joinSlot,256,true,false));
    assert(!layerTag.publish(laterSlot,512,true,false)); // planner ahead
    assert(!layerTag.publish(laterSlot,256,true,false)); // no rearm
    activeSlot=&firstSlot;moving=ownerContinuous=true;Printer::zMotion.nominal=256;
}
static void layerReset(){reset();layerSlots();assert(layerEligibleNow());}
static void layerBegin(){InterruptProtectedBlock lock;assert(fence.beginLocked());}
static void layerPrepare(){InterruptProtectedBlock lock;assert(fence.prepareLocked());}
static void layerRetire(){InterruptProtectedBlock lock;fence.discardLocked();assert(!fence.takeLocked());}
static void layerSamples(unsigned n){
    using namespace Printer;
    while(n--)tagged::serviceSenseOffset(true,3000,pause.beginSenseOffsetSample());
}
static void layerEndpoints(){
    using namespace Printer;
    for(unsigned scenario=0;scenario<21;++scenario){
        layerReset();
        switch(scenario){
        case 0:break; // older tagged slot, planner already closed
        case 1:activeSlot=&laterSlot;break;
        case 2:activeSlot=nullptr;break;
        case 3:moving=false;break;
        case 4:ownerContinuous=false;break;
        case 5:firstSlot.flags|=FLAG_WARMUP;break;
        case 6:firstSlot.task=QueueTask::Pause;break;
        case 7:firstSlot.stepsRemaining=200;break; // armed only
        case 8:firstSlot.stepsRemaining=0;break; // E suffix
        case 9:firstSlot.dir=17;break; // travel
        case 10:firstSlot.dir=145;break; // retract
        case 11:firstSlot.dir|=68;break; // simultaneous Z
        case 12:firstSlot.dir=136;break; // E only
        case 13:firstSlot.primaryAxis=E_AXIS;break;
        case 14:zMotion.nominal=257;break;
        case 15:firstSlot.flags|=FLAG_BLOCKED;break;
        case 16:firstSlot.flags|=FLAG_ABORT_AT_ENDSTOPS;break;
        case 17:printJob.finishPrintMotion();break;
        case 18:{InterruptProtectedBlock lock;extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Pressure);break;}
        case 19:zMotion.enabled=false;break;
        case 20:pause.request(PrintPause::Destination::InPlace);break;
        }
        assert(layerEligibleNow()==(scenario==0));
        layerBegin();layerSamples(9);assert(!zOffset.senseMicrometers());
        assert(senseOffsetControl.inLearningRange()==(scenario==0));
        layerPrepare();layerSamples(1);
        assert(zOffset.senseMicrometers()==(scenario==0?25:0));
        assert(senseOffsetControl.limits().thresholdDigits==1000);
        layerRetire();
    }
    // Leave the actual learned clearance untouched on subsequent layers.
    layerReset();layerBegin();layerSamples(9);layerPrepare();layerSamples(1);
    assert(zOffset.senseMicrometers()==25&&zOffset.effectiveSteps()==32);
    activeSlot=&laterSlot;layerSamples(20);
    assert(zOffset.senseMicrometers()==25&&zOffset.effectiveSteps()==32);
    assert(!senseOffsetControl.inLearningRange());layerRetire();
    std::puts("Task0043 tagged commit: 21 endpoint cases and retained learned clearance PASS");
}
static unsigned layerEvent;
static void layerBeforeCommit(){
    using namespace Printer;
    assert(!interruptsEnabled);
    switch(layerEvent){
    case 0:break;
    case 1:activeSlot=&joinSlot;break; // supplied continuous valid join
    // Endpoint guard is independent of notification delivery.
    case 2:activeSlot=&laterSlot;break;
    case 3:activeSlot=nullptr;break;
    case 4:moving=false;break;
    case 5:ownerContinuous=false;break;
    case 6:firstSlot.flags|=FLAG_BLOCKED;break;
    // Identical eligible endpoints do not repair an interrupted block.
    case 7:activeSlot=&laterSlot;fence.revokeLocked();activeSlot=&firstSlot;break;
    case 8:layerSlots();fence.revokeLocked();break; // supplied new epoch
    case 9:fence.revokeLocked();break; // supplied ADC failure
    case 10:extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Pressure);
        fence.revokeLocked();extrusionOutput.allow(ExtrusionOutput::Inhibit::Pressure);break;
    case 11:zMotion.nominal=512;break;
    }
    assert(!fence.beginLocked());
}
static void layerCommitControls(){
    using namespace Printer;
    layerEndpoints();
    unsigned admitted=0,revoked=0;
    for(layerEvent=0;layerEvent<12;++layerEvent){
        layerReset();layerBegin();layerSamples(9);assert(!zOffset.senseMicrometers());layerPrepare();
        const auto sample=pause.beginSenseOffsetSample();
        // limits snapshot, layer snapshot, then the actual commit lock.
        injectAt=3;inject=layerBeforeCommit;
        tagged::serviceSenseOffset(true,3000,sample);
        assert(!injectAt&&!inject&&interruptsEnabled);
        const bool expected=layerEvent<2;
        assert(zOffset.senseMicrometers()==(expected?25:0));
        assert(zOffset.effectiveSteps()==(expected?32:0));
        {InterruptProtectedBlock lock;assert(!fence.takeLocked());}
        if(expected){++admitted;continue;}
        ++revoked;
        // A denied publication discards its numerical window. Restore only
        // the fixture context, not the controller; nine fresh visits may
        // not immediately use the rejected ten old values.
        layerSlots();layerBegin();layerSamples(9);assert(!zOffset.senseMicrometers());
        layerPrepare();layerSamples(1);assert(zOffset.senseMicrometers()==25);layerRetire();
    }
    assert(admitted==2&&revoked==10);
    std::printf("Task0043 tagged commit: %u admitted, %u denied late, fresh-window rearm PASS (events supplied)\n",admitted,revoked);
}
