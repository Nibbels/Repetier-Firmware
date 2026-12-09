// Actual FIFO and motion-flag fragments; private comparison of planned
// per-slot membership vs the old mutable fade height. Not a new executor.
#include <cassert>
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <deque>
#include "PrintLayers.h"
#include "QueueTask.h"
using std::signbit;
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
#include "flags.inc"
constexpr uint8_t FLAG_JOIN_FIRST_LAYER=32;
constexpr int32_t oneMM=1280;
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
namespace HAL {void forbidInterrupts(){interruptsEnabled=false;}}
namespace Printer {
PrintLayers layers{float(oneMM)};
struct Idle {unsigned cancels=0;void cancel(){++cancels;}} idleStatus;
struct Output {bool relaxed=false;bool relaxDelayElapsed(){return relaxed;}} extrusionOutput;
struct Prime {bool running=false;bool active(){return running;}} startLine;
struct Planner {int32_t z=0;int32_t lastQueuedSteps(uint8_t a){assert(a==Z_AXIS);return z;}} cartesianPlanner;
float stepsPerMm(uint8_t a){assert(a==Z_AXIS);return oneMM;}
}
class MoveQueue;
struct PrintLine {
    static MoveQueue queue;
    uint8_t joinFlags=0,flags=0,dir=0,primaryAxis=0;
    int32_t delta[4]{},stepsRemaining=0;
    QueueTask task=QueueTask::None;
    QueueTask queueTaskId()const{return task;}
    void setQueueTaskId(QueueTask t){task=t;}
    bool isWarmUp()const{return flags&FLAG_WARMUP;}
    void setWaitForXLinesFilled(uint8_t v){primaryAxis=v;}
    void setAxisSteps(uint8_t,int32_t);
    static uint8_t insertWaitMovesIfNeeded(uint8_t,uint8_t);
#include "axis.inc"
#include "lookahead.inc"
};
#include "queue.inc"
MoveQueue PrintLine::queue;
#include "axis-set.inc"
#include "warmup.inc"
#include "phase.inc"
static void recordFlow(PrintLine& move,float eSteps){
#include "flow.inc"
}

// One retained geometric witness: positive=admitting first flat height,
// negative=closed but retain that height for older queued tags, zero=unseen.
// INT32_MIN closes an unsupported first deposition with no admitted height.
// Foreground publication/explicit reset only. No new ISR or per-step work.
class FirstLayerTag {
    int32_t height_=0;
public:
    void reset(){height_=0;}
    bool publish(PrintLine& move,int32_t z,bool ordinaryHost,bool prime){
        move.joinFlags &= ~FLAG_JOIN_FIRST_LAYER;
        if(!ordinaryHost||prime||!move.isXOrYMove()||!(move.joinFlags&FLAG_JOIN_EXTRUDING)||height_<0)return false;
        if(move.isZMove()||z<=0||z>=oneMM||(height_&&height_!=z)){
            height_=height_?-height_:INT32_MIN;
            return false;
        }
        height_=z;
        if(!move.isEPositiveMove())return false; // fractional E intent may round to zero
        move.joinFlags|=FLAG_JOIN_FIRST_LAYER;
        return true;
    }
    bool eligible(PrintLine* move,int32_t executedZ,bool moving,bool continuous)const{
        if(!move||!moving||!continuous||move->queueTaskId()!=QueueTask::None||move->isWarmUp()
           ||!(move->joinFlags&FLAG_JOIN_FIRST_LAYER)||!move->isEPositiveMove()||!move->isXOrYMove()||move->isZMove()
           ||move->primaryAxis>Y_AXIS||move->stepsRemaining<=0||move->stepsRemaining>=move->delta[move->primaryAxis]
           ||executedZ<=0)return false;
        return height_==executedZ||height_==-executedZ;
    }
};

// Independent fixed stream expectations, not another layer classifier.
// Model flags and requested geometry are supplied; actual source record,
// queue publication/activation/retirement and Bresenham are reused.
struct Request {int32_t z,x,y,e;float intent;bool host,prime,tag;};
static constexpr Request sequence[]={
    {448,12,0,2,2,false,true,false}, // generated prime
    {1280,0,0,0,0,true,false,false}, // no extrusion
    {256,0,0,0,0,true,false,false}, // first height approach
    {256,0,0,4,4,true,false,false}, // E-only unretract
    {256,18,0,0,0,true,false,false}, // travel before deposition
    {256,18,0,0,0.2f,true,false,false}, // positive intent, no integer E
    {256,18,0,3,3,true,false,true},
    {640,0,0,0,0,true,false,false}, // hop
    {640,18,0,0,0,true,false,false},
    {256,0,0,0,0,true,false,false},
    {256,18,0,-3,-3,true,false,false},
    {256,0,18,3,3,true,false,true},
    {256,2,0,7,7,true,false,true}, // E-primary; tag but no fast-path learning
    {512,0,0,0,0,true,false,false},
    {512,16,0,0,0.1f,true,false,false}, // closes epoch despite rounding
    {512,16,0,3,3,true,false,false},
    {128,0,0,0,0,true,false,false},
    {128,16,0,3,3,true,false,false}, // descent must never reopen
    {256,0,0,0,0,true,false,false},
    {256,16,0,3,3,true,false,false},
};
static FirstLayerTag witness;
struct Expect {Request r;int32_t dz;};
static std::deque<Expect> expected;
static unsigned tagged=0,admitted=0,legacyFalse=0,visits=0,taskDenied=0;
static int32_t plannedZ=0,executedZ=0;
static void reset(){
    auto& q=PrintLine::queue;q.clear();expected.clear();witness.reset();
    Printer::layers.resetTracking(oneMM);plannedZ=executedZ=0;
    Printer::cartesianPlanner.z=0;Printer::startLine.running=false;
}
static void enqueue(Request r){
    auto& q=PrintLine::queue;assert(q.count()<q.capacity);
    auto* p=&q.writeSlot();p->joinFlags=0;p->dir=0;p->flags=0;p->setQueueTaskId(QueueTask::None);
    const int32_t dz=r.z-plannedZ;
    p->setAxisSteps(X_AXIS,r.x);p->setAxisSteps(Y_AXIS,r.y);p->setAxisSteps(Z_AXIS,dz);p->setAxisSteps(E_AXIS,r.e);
    p->primaryAxis=X_AXIS;
    for(uint8_t a=1;a<4;++a)if(p->delta[a]>=p->delta[p->primaryAxis])p->primaryAxis=a;
    p->stepsRemaining=p->delta[p->primaryAxis];assert(p->stepsRemaining>0);
    recordFlow(*p,r.intent);
    Printer::startLine.running=r.prime;Printer::cartesianPlanner.z=r.z;
#include "layer.inc"
    assert(witness.publish(*p,r.z,r.host,r.prime)==r.tag);
    // Existing lookahead's fixed-edge mutators and flow mask preserve tag.
    p->setStartSpeedFixed(true);p->setEndSpeedFixed(false);recordFlow(*p,r.intent);p->fixStartAndEndSpeed();
    assert(bool(p->joinFlags&FLAG_JOIN_FIRST_LAYER)==r.tag);
    tagged+=r.tag;plannedZ=r.z;expected.push_back({r,dz});q.publish(true);
    Printer::startLine.running=false;
}
static void retire(){
    auto& q=PrintLine::queue;assert(q.count()&&!expected.empty());
    const auto item=expected.front();expected.pop_front();auto* p=q.activateFront();
    assert(bool(p->joinFlags&FLAG_JOIN_FIRST_LAYER)==item.r.tag);
    assert(!witness.eligible(p,executedZ,true,true)); // armed, no completed slot
    StepErrors phase;const int32_t primary=p->stepsRemaining;phase.start(primary);
    int32_t x=0,y=0,e=0;
    for(int32_t n=1;n<=primary;++n){
        if(phase.advanceQueued(X_AXIS,p->delta[X_AXIS],primary))++x;
        if(phase.advanceQueued(Y_AXIS,p->delta[Y_AXIS],primary))++y;
        if(phase.advanceQueued(E_AXIS,p->delta[E_AXIS],primary))++e;
        if(phase.advanceQueued(Z_AXIS,p->delta[Z_AXIS],primary))executedZ+=item.dz>0?1:-1;
        --p->stepsRemaining;
        const bool want=item.r.tag&&p->primaryAxis<=Y_AXIS&&n<primary;
        assert(witness.eligible(p,executedZ,true,true)==want);
        assert(!witness.eligible(p,executedZ,false,true)&&!witness.eligible(p,executedZ,true,false));
        if(want){assert((x||y)&&e);++admitted;assert(!witness.eligible(p,executedZ+1,true,true));}
        const bool old=!item.r.prime&&executedZ<=Printer::layers.fadeStartSteps();
        legacyFalse+=old&&!want;++visits;
    }
    assert(executedZ==item.r.z&&e==p->delta[E_AXIS]);q.retireFront();interruptsEnabled=true;
    assert(!witness.eligible(q.active(),executedZ,true,true));
}
static void runStream(unsigned lookahead){
    reset();auto& q=PrintLine::queue;
    for(auto r:sequence){while(q.count()>=lookahead)retire();enqueue(r);}
    while(q.count())retire();
    // The full old ring must be reused. Even a stale tagged task is denied.
    auto& slot=q.writeSlot();slot.joinFlags=FLAG_JOIN_FIRST_LAYER;slot.flags=0;slot.dir=153;slot.primaryAxis=X_AXIS;
    slot.delta[X_AXIS]=3;slot.stepsRemaining=2;q.publishTask(QueueTask::Pause);auto* p=q.activateFront();
    assert(!witness.eligible(p,256,true,true));++taskDenied;q.retireFront();interruptsEnabled=true;
    Printer::extrusionOutput.relaxed=true;assert(PrintLine::insertWaitMovesIfNeeded(1,0)==1);
    while(q.count()){p=q.activateFront();assert(p->isWarmUp()&&!(p->joinFlags&FLAG_JOIN_FIRST_LAYER));assert(!witness.eligible(p,256,true,true));q.retireFront();interruptsEnabled=true;}
    Printer::extrusionOutput.relaxed=false;
}
int main(){
    for(unsigned repeat=0;repeat<3;++repeat)for(unsigned depth=1;depth<=20;++depth)runStream(depth);
    assert(tagged==180&&taskDenied==60&&admitted&&legacyFalse);
    reset();enqueue({0,0,0,1,1,true,false,false});retire(); // E-only zero height
    enqueue({128,16,0,3,3,true,false,false});retire(); // first positive XY+Z ramp: unsupported
    enqueue({128,16,0,3,3,true,false,false});retire(); // no delayed rearm
    // A positive deposition at the unsupported provisional upper boundary
    // must not grant an implicit later first layer. Internal queued XY/E
    // does not establish a model height either.
    reset();enqueue({0,0,0,1,1,true,false,false});retire();
    enqueue({1280,0,0,0,0,true,false,false});retire();
    enqueue({1280,16,0,3,3,true,false,false});retire();
    enqueue({256,0,0,0,0,true,false,false});retire();
    enqueue({256,16,0,3,3,true,false,false});retire();
    reset();enqueue({128,0,0,0,0,false,false,false});retire();
    enqueue({128,16,0,3,3,false,false,false});retire();
    enqueue({256,0,0,0,0,true,false,false});retire();
    enqueue({256,16,0,3,3,true,false,true});retire();
    // A later deposition intent can round to zero integer E. Even if
    // the next real positive E returns to the first height, stay closed.
    reset();enqueue({256,0,0,0,0,true,false,false});retire();
    enqueue({256,16,0,3,3,true,false,true});retire();
    enqueue({512,0,0,0,0,true,false,false});retire();
    enqueue({512,16,0,0,0.1f,true,false,false});retire();
    enqueue({256,0,0,0,0,true,false,false});retire();
    enqueue({256,16,0,3,3,true,false,false});retire();
    assert(tagged==182);
    std::printf("Task0043 first-layer tag: 60 streams plus boundary controls, tags=%u, admitted-prefix=%u, legacy-height-false=%u, visits=%u, task/warmup reuse PASS\n",tagged,admitted,legacyFalse,visits);
}
