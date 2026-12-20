// Actual queue successor, retirement and join bodies. Rate/settlement and
// owner inputs are supplied, not a full executor or wall-time proof.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "QueueTask.h"
#include "PrintJob.h"
#include "PreparedQueuedProfile.h"
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3,FOR_QUEUE=1;
#include "flags.inc"
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
namespace HAL {void forbidInterrupts(){interruptsEnabled=false;}void allowInterrupts(){interruptsEnabled=true;}uint32_t timeInMilliseconds(){return 0;}}
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
struct Z {int32_t nominalStepsLocked()const{return 20;}} zMotion;
PrintJob printJob;

struct Pause {bool advance=true;bool allowsQueueAdvance(){return advance;}} pause;
struct Idle {void cancel(){}void schedule(uint32_t){}} idleStatus;
unsigned faults=0;
void latchMotionFault(){++faults;}
void stopDirectAxis(uint8_t){assert(false);}
}
class MoveQueue;
struct PrintLine {
    static MoveQueue queue;
    uint8_t joinFlags=FLAG_JOIN_STEP_PROFILE_READY|FLAG_JOIN_EXTRUDING,flags=0,dir=153,primaryAxis=X_AXIS;
    int32_t stepsRemaining=20,delta[4]{20,0,0,4};
    float fullSpeed=1;
    char task=0;
    struct {uint16_t vMax=31250,vStart=100,vEnd=100;} stepProfile;
    QueueTask queueTaskId()const{return QueueTask(task);}
    void setQueueTaskId(QueueTask t){task=char(t);}
    void fixStartAndEndSpeed(){joinFlags|=FLAG_JOIN_START_FIXED|FLAG_JOIN_END_FIXED;}
    bool isWarmUp()const{return flags&FLAG_WARMUP;}
    bool isBlocked()const{return flags&FLAG_BLOCKED;}
    bool isStepProfileReady()const{return joinFlags&FLAG_JOIN_STEP_PROFILE_READY;}
    bool isAbortAtEndstops()const{return flags&FLAG_ABORT_AT_ENDSTOPS;}
    static bool directMoveActive(){return false;}
#include "axis.inc"
};
#include "queue.inc"
#include "SenseOffsetMinimum.h"
namespace Printer {FirstModelLayer senseOffsetMinimum;}
MoveQueue PrintLine::queue;
constexpr char DIRECT_IDLE=0;
static bool isAnyScanRunning(){return false;}
static bool motorReady=true,pendingE=false;
static bool enableSteppers(PrintLine&){return motorReady;}
static bool pendingNominalExtrusion(){return pendingE;}
#include "task0043-observation-fence.inc"
static Fence legacy,tagged;
static uint8_t oldMask=0;
static void task0043ModelBreak(uint8_t reason){
    oldMask|=reason;
    if(reason&7){InterruptProtectedBlock lock;legacy.revokeLocked();tagged.revokeLocked();}
}
static void task0043TagJoin(const PrintLine& before,const PrintLine& after,uint16_t entry){
    InterruptProtectedBlock lock;
    if(!entry||!(before.joinFlags&FLAG_JOIN_FIRST_LAYER)||!(after.joinFlags&FLAG_JOIN_FIRST_LAYER))tagged.revokeLocked();
}
static void task0043TagGap(){InterruptProtectedBlock lock;tagged.revokeLocked();}
struct StepExecutor {
    static PrintLine* readyQueuedSuccessor();
    static void finishMove(PrintLine&,bool);
    static uint32_t finishQueuedSegment(PrintLine&,uint16_t);
    static void initializeQueuedPath(PrintLine&);
};
static uint16_t queuedRate=0,lastEntry=0;
static uint32_t queuedExitEnergy=0;
static float nominalFeedrate_=0;
static struct {uint8_t epochs=0;uint32_t ticks=0;} stepClocks[2];
static void updateAdvanceSteps(PrintLine&,uint16_t){}
enum class DirectionOwner { Queued };
static DirectionOwner directionOwner=DirectionOwner::Queued;
static int32_t queuedPrimarySteps=0;
#include "phase.inc"
static StepErrors stepErrors[2];
static void adjustDirections(PrintLine&){}
static uint32_t initializeQueuedEnergy(PrintLine&,uint16_t entry){lastEntry=queuedRate=entry;return 2345;}
#include "ready.inc"
#include "finish.inc"
#include "init.inc"
#include "join.inc"
static uint32_t finishQueuedSegment(PrintLine& m,uint16_t anchor){return StepExecutor::finishQueuedSegment(m,anchor);}
#include "tail.inc"
#include "exhausted.inc"
static void reset(){
    PrintLine::queue.clear();Printer::printJob=PrintJob{};Printer::printJob.admitPrintMotion();
    Printer::pause.advance=true;Printer::faults=0;
    motorReady=true;pendingE=false;oldMask=0;lastEntry=UINT16_MAX;queuedRate=0;queuedExitEnergy=0;
    InterruptProtectedBlock lock;legacy.discardLocked();tagged.discardLocked();
    assert(legacy.beginLocked()&&legacy.prepareLocked());assert(tagged.beginLocked()&&tagged.prepareLocked());
}
static PrintLine& append(bool tag){
    auto& q=PrintLine::queue;auto& m=q.writeSlot();m=PrintLine{};
    if(tag)m.joinFlags|=FLAG_JOIN_FIRST_LAYER;
    q.publish(true);return m;
}
static void check(bool prior,bool selected){
    InterruptProtectedBlock lock;assert(legacy.takeLocked()==prior);assert(tagged.takeLocked()==selected);
    assert(!legacy.takeLocked()&&!tagged.takeLocked());
}
int main(){
    unsigned n=0,admitted=0,zero=0,oldFalse=0,oldTagFalse=0;
    const uint16_t rates[]={1,2,7,32,100,1000,31250};
    for(auto prev:rates)for(auto next:rates)for(auto actual:rates)if(actual<=prev)
    for(bool oldTag:{false,true})for(bool newTag:{false,true}){
        reset();auto& a=append(oldTag);auto& b=append(newTag);
        a.stepProfile.vEnd=prev;b.stepProfile.vStart=next;a.stepsRemaining=0;
        assert(PrintLine::queue.activateFront()==&a);queuedExitEnergy=uint32_t(prev)*prev;
        const uint16_t expected=uint16_t(uint64_t(next)*actual/prev);
        // Both existing profile endpoints and attained rate are positive.
        // The integer transfer can nevertheless yield zero.
        assert(completedTail(&a,actual,17)==2362);
        assert(lastEntry==expected&&PrintLine::queue.active()==&b&&PrintLine::queue.count()==1);
        assert(queuedPrimarySteps==20&&(b.joinFlags&(FLAG_JOIN_START_FIXED|FLAG_JOIN_END_FIXED))==(FLAG_JOIN_START_FIXED|FLAG_JOIN_END_FIXED));
        assert(oldMask==8&&!Printer::faults);
        const bool ok=oldTag&&newTag&&expected;
        check(true,ok);++n;admitted+=ok;zero+=oldTag&&newTag&&!expected;oldFalse+=!ok;oldTagFalse+=oldTag&&!ok;
    }
    assert(n==784&&zero&&admitted&&oldFalse);
    // All existing successor readiness refusals remain fault barriers.
    for(unsigned reason=0;reason<13;++reason){
        reset();auto& a=append(true);PrintLine* b=reason==0?nullptr:&append(true);
        if(b)switch(reason){
        case 1:b->setQueueTaskId(QueueTask::Pause);break;
        case 2:b->flags|=FLAG_WARMUP;break;
        case 3:b->flags|=FLAG_BLOCKED;break;
        case 4:b->joinFlags&=~FLAG_JOIN_STEP_PROFILE_READY;break;
        case 5:b->flags|=FLAG_ABORT_AT_ENDSTOPS;break;
        case 6:b->dir=0;break;
        case 7:b->stepsRemaining=0;break;
        case 8:b->stepProfile.vStart=0;break;
        case 9:motorReady=false;break;
        case 10:b->stepProfile.vStart=31251;break;
        case 11:Printer::printJob.beginMechanicalStop();break;
        case 12:assert(Printer::printJob.beginMotionEmergency());break;
        }
        a.stepsRemaining=0;PrintLine::queue.activateFront();queuedExitEnergy=10000;
        assert(completedTail(&a,100,0)==1000&&Printer::faults==1&&oldMask==4);
        assert(PrintLine::queue.active()==&a);check(false,false);
    }
    // Exhausted E suffix is a gap at the first return, not only when the
    // executor subsequently visits the same exhausted slot. No new credit
    // even if the later legal join still has positive transferred entry.
    for(bool visit:{false,true}){
        reset();auto& a=append(true);auto& b=append(true);a.stepsRemaining=0;
        PrintLine::queue.activateFront();queuedExitEnergy=10000;pendingE=true;
        assert(completedTail(&a,100,0)==1000&&PrintLine::queue.active()==&a&&!oldMask);
        if(visit){
            // The first wait stays at 1000. On a new masked Timer1 entry
            // the physical-E retry must preserve its reservation, mark the
            // gap and admit other vectors on the way back to setMotionTimer.
            HAL::forbidInterrupts();
            assert(exhaustedVisit(&a)==1280&&oldMask==1);
            assert(interruptsEnabled&&PrintLine::queue.active()==&a);
            HAL::forbidInterrupts();
            pendingE=false;assert(exhaustedVisit(&a)==2345&&PrintLine::queue.active()==&b&&oldMask==9);
        }
        check(!visit,false);
    }
    // Zero-rate continuation during braking follows the existing suspension
    // branch instead of initializing the next energy profile.
    reset();auto& old=append(true);auto& next=append(true);
    old.stepProfile.vEnd=100;old.stepsRemaining=0;next.stepProfile.vStart=1;
    PrintLine::queue.activateFront();queuedExitEnergy=10000;Printer::pause.advance=false;
    assert(completedTail(&old,1,0)==1000&&oldMask==9&&lastEntry==UINT16_MAX);
    assert(PrintLine::queue.active()==&next&&queuedRate==0&&stepClocks[FOR_QUEUE].epochs==2);
    check(false,false);
    // No reserved exit: actual stationary retirement revokes both.
    reset();auto& c=append(true);c.stepsRemaining=0;PrintLine::queue.activateFront();
    assert(completedTail(&c,0,0)==1000&&oldMask==1&&!PrintLine::queue.active());check(false,false);
    std::printf("Task0043 tagged join: transfers=%u admitted=%u tagged-zero-entry=%u old-unwitnessed=%u (old-tagged=%u); 13 successor refusals, E-suffix, brake and rest controls PASS (entry/owner supplied)\n",n,admitted,zero,oldFalse,oldTagFalse);
}
