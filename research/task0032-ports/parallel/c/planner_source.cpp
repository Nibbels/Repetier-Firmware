// Ordinary G1 after successful preflight. Host fixture, no elapsed-time model.
#include <cassert>
#include <cstdio>
#include <algorithm>
#include "MotionNumericDomain.h"
#include "ExtrusionPlanner.h"

constexpr uint8_t X_AXIS=0, Y_AXIS=1, Z_AXIS=2, E_AXIS=3;
using speed_t=uint16_t;
#define INLINE inline
namespace Printer {
    struct { void revokeObservationLocked() {} } senseOffsetControl;
    struct { bool machineFaulted(){return false;} bool commandsBlocked(){return false;} } printJob;
    struct { void cancel() {} } idleStatus;
    struct { bool advanceEnabled(){return true;} } extrusionOutput;
    float mmPerStep(uint8_t axis){return axis==E_AXIS ? 1.f/280 : 1.f/152.38f;}
    float xyJerkLimit(){return 10;}
    float zJerkLimit(){return .3f;}
}
namespace HAL {
    void forbidInterrupts(){}
    uint32_t U16SquaredToU32(uint16_t x){return uint32_t(x)*x;}
}
namespace RMath { template<class T> T min(T x,T y){return std::min(x,y);} }
struct Extruder {static float motionJerk(){return 2;}};
#include "Motion.h"
#include "MotionPlanner.h"

struct GCode {unsigned number;};
struct {bool borrowedText=false;} frame;
enum Service {Processing};
namespace Commands { void checkForPeriodicalActions(Service); }
static bool observing, masked, prefilled;
static unsigned guards, between, visits;
struct InterruptProtectedBlock {
    InterruptProtectedBlock(){assert(!masked); masked=true;}
    ~InterruptProtectedBlock();
};

class StepExecutor {
    static bool queuedBrakeRequested(){return false;}
    static bool hasQueuedOvertravel(){return false;}
    static bool enableSteppers(PrintLine&){return true;}
    static PrintLine* readyQueuedSuccessor();
    static uint32_t reserveQueuedExit(PrintLine&);
    static PrintLine prepared(uint8_t axis, bool extrude=true);
public:
    static void retire(unsigned n);
    static void restart(unsigned offset, bool warm);
    static void test(unsigned offset, unsigned depth, unsigned removed, bool late, bool barrier, bool two=false);
};
static struct {uint32_t ticks,steps;} stepClocks[2];
#include <planner.inc>

void StepExecutor::retire(unsigned n){
    auto& q=PrintLine::queue;
    assert(!masked && n<=q.count());
    while(n--){
        if(!q.active()) q.activateFront();
        q.retireFront();
    }
}
InterruptProtectedBlock::~InterruptProtectedBlock(){
    assert(masked);
    masked=false;
    if(observing && ++guards==1) StepExecutor::retire(between);
}

static void admit(unsigned line){
    assert(receiveReady());
    commandQueue.writeSlot().number=line;
    commandQueue.publish();
}
void Commands::checkForPeriodicalActions(Service){
    // No normal readFrame during an ordinary Processing wait. Test the
    // already full FIFO separately, without creating an extra parser visit.
    assert(commandQueue.front()->number==1);
    assert(commandQueue.full()==prefilled && receiveReady()!=prefilled);
    assert(++visits<=2);
    if(visits==2) StepExecutor::retire(1);
}

PrintLine StepExecutor::prepared(uint8_t axis,bool extrude){
    PrintLine m{};
    m.dir=(17<<axis) | (extrude?136:0);
    m.joinFlags=extrude?FLAG_JOIN_EXTRUDING:0;
    m.primaryAxis=axis;
    m.delta[axis]=m.stepsRemaining=100;
    m.delta[E_AXIS]=extrude?4:0;
    m.stepProfile.vMax=5000;
    m.fullSpeed=5000*Printer::mmPerStep(axis);
    m.lookahead.invFullSpeed=1/m.fullSpeed;
    if(axis==X_AXIS) m.lookahead.speedX=m.fullSpeed;
    else m.lookahead.speedY=m.fullSpeed;
    m.lookahead.speedE=m.delta[E_AXIS]*50*Printer::mmPerStep(E_AXIS);
    m.lookahead.accelerationPrim=100000;
    return m;
}

void StepExecutor::test(unsigned offset,unsigned depth,unsigned removed,bool late,bool barrier,bool two){
    auto& q=PrintLine::queue;
    q=MoveQueue{};
    for(unsigned i=0;i<offset;++i){
        assert(q.publish(true));
        retire(1);
    }
    for(unsigned i=0;i<depth;++i){
        q.writeSlot()=prepared(X_AXIS);
        q.writeSlot().markStepProfileReady();
        q.writeSlot().joinFlags|=FLAG_JOIN_HOST;
        assert(q.publish(true));
    }
    q.activateFront();
    visits=0;
    admit(1);
    prefilled=two;
    if(two) admit(2);
    assert(PrintLine::waitForFreeLine());
    assert(visits==(depth==MoveQueue::capacity?2:0));
    const unsigned before=depth-(visits?1:0);
    assert(q.count()==before && commandQueue.front()->number==1);
    uint8_t index=q.writeIndex();
    MoveQueue::previousIndex(index);
    PrintLine& prev=q.slot(index);
    PrintLine& next=q.writeSlot();
    next=prepared(Y_AXIS,!barrier); // primary axis changes, no repeat/grid shortcut
    guards=0;
    between=removed;
    observing=true;
    MotionPlanner::updateLookahead(q);
    observing=false;
    const unsigned left=before-removed;
    assert(guards==1u+(before>=3 && !barrier) && q.count()==left);
    const bool joined=left>=3 && !barrier;
    const uint32_t exit=prev.stepProfile.vEnd;
    assert(bool(exit)==joined && bool(next.stepProfile.vStart)==joined);
    assert(prev.isEndSpeedFixed()==joined && next.isStepProfileReady());
    assert(exit*exit<=2*prev.lookahead.accelerationPrim*uint32_t(prev.stepsRemaining));
    if(late){
        // Prepared counter-order. This does not claim two retirements fit
        // in the actual AVR interval between second guard and publication.
        assert(joined);
        retire(left-1);
        assert(q.activateFront()==&prev && !q.following());
        assert(reserveQueuedExit(prev)==0);
    }
    next.joinFlags|=FLAG_JOIN_HOST;
    assert(!q.storeRepeat() && q.publish(true));
    q.extendLookahead();
    assert(!(prev.joinFlags & FLAG_JOIN_GRID));
    if(!late && left){
        retire(left-1);
        assert(q.activateFront()==&prev && q.following()==&next);
        assert(reserveQueuedExit(prev)==exit*exit);
    }
    commandQueue.retireFront();
    assert(receiveReady());
    if(two){
        assert(commandQueue.front()->number==2);
        commandQueue.retireFront();
    }
    assert(commandQueue.empty());
}

// Synthetic counterfactual. Keep the same X/X/Y/Y ordering but vary the
// number of leading warmup slots. Fill further behind both protected
// slots, checking that an extended grid cannot open their stationary link.
void StepExecutor::restart(unsigned offset,bool warm){
    auto& q=PrintLine::queue;
    q=MoveQueue{};
    for(unsigned i=0;i<offset;++i){
        assert(q.publish(true));
        retire(1);
    }
    if(warm) for(unsigned i=0;i<MoveQueue::warmupLines;++i){
        q.writeSlot().flags=FLAG_WARMUP;
        assert(q.publish(true));
    }
    PrintLine* first[4]{};
    for(unsigned i=0;i<=26;++i){
        const auto axis=i<2?X_AXIS:i<4?Y_AXIS:((i&1)?Y_AXIS:X_AXIS);
        auto& next=q.writeSlot();
        next=prepared(axis);
        if(i<4) first[i]=&next;
        // Alternate E amounts so no accepted edge is stored as a repeat.
        next.delta[E_AXIS]=4+(i&1);
        next.lookahead.speedE=next.delta[E_AXIS]*50*Printer::mmPerStep(E_AXIS);
        MotionPlanner::updateLookahead(q);
        next.joinFlags|=FLAG_JOIN_HOST;
        assert(!q.storeRepeat() && q.publish(true));
        q.extendLookahead();
        if(i==1 || i==2) assert(bool(next.stepProfile.vStart)==warm);
        if(i==3) assert(next.stepProfile.vStart);
        if(i==(warm?3u:0u)){
            if(warm) retire(MoveQueue::warmupLines);
            assert(q.activateFront()==first[0]);
            assert(bool(reserveQueuedExit(*first[0]))==warm);
        }
        if(i==15 || i==26){
            const unsigned j=i==15?0:1;
            assert(q.count()==(i==15?16:26) && q.active()==first[j]);
            // Re-evaluate the reservation even at this much later depth.
            assert(bool(reserveQueuedExit(*first[j]))==warm);
            assert(bool(first[j]->stepProfile.vEnd)==warm);
            assert(bool(first[j+1]->stepProfile.vStart)==warm);
            retire(1);
            assert(q.activateFront()==first[j+1]);
            assert(bool(reserveQueuedExit(*first[j+1]))==(warm || j==1));
        }
    }
}

static void lastY(){
    // N55 traverses 62 Y steps. Exercise every E phase implied by
    // starting this slot at zero, plus the E-primary counterexample.
    for(int e=0;e<=62;++e){
        StepErrors errors;
        errors.start(62);
        int pulses=0;
        for(int i=1;i<62;++i) pulses+=errors.advanceQueued(E_AXIS,e,62);
        assert(errors.value[E_AXIS]==e%62);
        assert((errors.value[E_AXIS]<e)==(e==62));
        pulses+=errors.advanceQueued(E_AXIS,e,62);
        assert(pulses==e && !errors.value[E_AXIS]);
    }
    for(int p=INT16_MIN;p<=INT16_MAX;++p){
        Debt d{true,int16_t(p)};
        assert(!d.nominalDebtLocked());
        d.advanceEnabled_=false;
        assert(d.nominalDebtLocked()==(p!=0));
    }
}

static void layers(){
    ExtrusionPlanner planner;
    int total=0;
    for(int i=1;i<=192;++i){
        ExtrusionPlanner::Prepared next;
        assert(planner.prepareSteps({i/64.f,0.f},1.f,280.f,next));
        planner.commitPrepared(next);
        total+=next.steps;
        assert(total==(35*i+4)/8);
        if(i%12==0 && i<192){ // Z rise, E target unchanged
            assert(planner.prepareSteps({i/64.f,0.f},1.f,280.f,next) && !next.steps);
            planner.commitPrepared(next);
        }
    }
    assert(total==840);
}

int main(){
    layers();
    lastY();
    static_assert(MoveQueue::capacity==40 && GCODE_BUFFER_SIZE==2,"X44 capacities");
    unsigned first=0,second=0,open=0;
    Relax r{};
    r.postponeRelaxation();
    for(unsigned i=0;i<70;++i){
        assert(!r.relaxDelayElapsed() && r.relaxTicks_==70-i);
        r.onIdleTick();
    }
    assert(r.relaxDelayElapsed());
    for(unsigned offset=0;offset<40;++offset){
        StepExecutor::restart(offset,false);
        StepExecutor::restart(offset,true);
        for(unsigned n=1;n<=40;++n){
            unsigned before=std::min(n,39u);
            for(unsigned r=0;r<=(before>=3 ? before : 0);++r){
                StepExecutor::test(offset,n,r,false,false);
                if(before<3) ++first;
                else if(before-r<3) ++second;
                else ++open;
            }
        }
        StepExecutor::test(offset,40,0,false,false,true);
        StepExecutor::test(offset,3,0,false,true);
        StepExecutor::test(offset,3,0,true,false);
    }
    std::printf("first=%u second=%u pair=%u prefilled=40 barrier=40 late=40 restart=80 releaseProof=False\n",first,second,open);
}
