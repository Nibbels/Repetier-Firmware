#!/usr/bin/env python3
"""Actual pair planner, independent physical component and stop-reserve oracle."""
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/"Repetier/MotionPlanner.cpp").read_text()
actual=source[source.index("void MotionPlanner::unfittedRampSteps("):]
# The fixture fabricates prepared slots, including the direction of material demand.
motion=(ROOT/"Repetier/Motion.h").read_text()
demand_flags="\n".join(line for line in motion.splitlines()
                       if line.startswith(("constexpr int FLAG_JOIN_EXTRUDING ", "constexpr int FLAG_JOIN_RETRACTING ")))
cpp=demand_flags+r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <random>
#include "MotionNumericDomain.h"
#include "PreparedQueuedProfile.h"
#include "junction-reference.h"
using std::fabs;
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
constexpr float mm[4]={1.0f/152.38f,1.0f/152.38f,1.0f/1280.0f,1.0f/280.0f};
constexpr float xyJerk=10,zJerk=.3f,eJerk=2;
namespace RMath { template<class T> T min(T a,T b){return std::min(a,b);} }
namespace HAL { uint32_t U16SquaredToU32(uint16_t x){return uint32_t(x)*x;} }
namespace Printer {
    float xyJerkLimit(){return xyJerk;}
    float zJerkLimit(){return zJerk;}
    float mmPerStep(uint8_t a){return mm[a];}
    struct { bool enabled=false; bool advanceEnabled(){return enabled;} } extrusionOutput;
}
struct Extruder { float maxEJerk=eJerk; static Extruder* current;
    static float motionJerk(){return current->maxEJerk;} };
Extruder tool; Extruder* Extruder::current=&tool;
enum class QueueTask:uint8_t {None,Pause};
struct PrintLine {
    uint8_t dir=0,joinFlags=0;
    bool warm=false,blocked=false,ready=false,startFixed=false,endFixed=false;
    QueueTask task=QueueTask::None;
    int32_t stepsRemaining=0;
    float fullSpeed=0;
    struct {float speedX=0,speedY=0,speedZ=0,speedE=0,invFullSpeed=0,
        distance=0;uint32_t accelerationPrim=0;} lookahead;
    struct GuardedRamp {uint32_t accelSteps,decelSteps;} guardedRamp;
    struct {uint16_t vMax=0,vStart=0,vEnd=0;} stepProfile;
    bool isStepProfileReady(){return ready;}
    void invalidateStepProfile(){ready=false;}
    void markStepProfileReady(){ready=true;}
    bool isWarmUp(){return warm;}
    bool isBlocked(){return blocked;}
    void block(){blocked=true;}
    void unblock(){blocked=false;}
    bool isEndSpeedFixed(){return endFixed;}
    void setEndSpeedFixed(bool v){endFixed=v;}
    void setStartSpeedFixed(bool v){startFixed=v;}
    QueueTask queueTaskId(){return task;}
    bool isEOnlyMove(){return (dir&240)==128;}
    bool isEMove(){return dir&128;}
    bool isEPositiveMove(){return (dir&136)==136;}

};
struct MoveQueue {
    PrintLine slots[24];
    uint8_t read=0,write=0,n=0;
    PrintLine& slot(uint8_t i){return slots[i];}
    PrintLine& writeSlot(){return slot(write);}
    uint8_t writeIndex(){return write;}
    uint8_t count(){return n;}
    static void previousIndex(uint8_t& i){i=i?i-1:23;}
};
static MoveQueue* retiring=nullptr;
static bool retireOnUnlock=false;
struct InterruptProtectedBlock {
    ~InterruptProtectedBlock(){
        if(!retireOnUnlock)return;
        retireOnUnlock=false;
        while(retiring->n && !retiring->slot(retiring->read).blocked){
            retiring->read=(retiring->read+1)%24;
            --retiring->n;
        }
    }
};
class MotionPlanner {
public:
    static void unfittedRampSteps(const PrintLine&,uint32_t&,uint32_t&);
    static void prepareStepProfile(PrintLine&);
    static void updateLookahead(MoveQueue&);
    static uint16_t limitJunction(const PrintLine&,PrintLine&,uint32_t);
};
''' + actual + r'''
// Test-only original pair from d15be417. Keep exact float order and
// compare both integer endpoints, not just the conservative envelope.
static void referenceJunction(PrintLine& previous, PrintLine& next) {
    const auto& from=previous.lookahead;
    const auto& to=next.lookahead;
    float join=RMath::min(previous.fullSpeed,next.fullSpeed);

    // L1 bounds the actual XY velocity-vector change conservatively.
    // Reserve independent endpoint truncation and reduced-rate transfer
    // error (up to three axis steps/s on each component).
    const float xyJump=fabs(to.speedX*to.invFullSpeed-from.speedX*from.invFullSpeed)
        +fabs(to.speedY*to.invFullSpeed-from.speedY*from.invFullSpeed);
    const float xyBudget=Printer::xyJerkLimit()
        -3.0f*(Printer::mmPerStep(X_AXIS)+Printer::mmPerStep(Y_AXIS));
    if (xyBudget<=0) join=0;
    else if (join*xyJump>xyBudget) join=xyBudget/xyJump;

    if ((previous.dir|next.dir)&(16<<Z_AXIS)) {
        const float jump=fabs(to.speedZ*to.invFullSpeed-from.speedZ*from.invFullSpeed);
        const float budget=Printer::zJerkLimit()-3.0f*Printer::mmPerStep(Z_AXIS);
        if (budget<=0) join=0;
        else if (join*jump>budget) join=budget/jump;
    }
    if ((previous.dir|next.dir)&(16<<E_AXIS)) {
        const float jump=fabs(to.speedE*to.invFullSpeed-from.speedE*from.invFullSpeed);
        const float budget=Extruder::motionJerk()-3.0f*Printer::mmPerStep(E_AXIS);
        if (budget<=0) join=0;
        else if (join*jump>budget) join=budget/jump;
    }
    // Both endpoints of every segment are bounded by that segment's
    // own full-length rest envelope. A reduced entry or a future
    // stop-only exit always has a reachable distance corridor.
    join=Task0032Reference::referenceProfileSpeed(0.0f,join,from.invFullSpeed,
        previous.stepProfile.vMax,from.accelerationPrim,uint32_t(previous.stepsRemaining));
    join=Task0032Reference::referenceProfileSpeed(0.0f,join,to.invFullSpeed,
        next.stepProfile.vMax,to.accelerationPrim,uint32_t(next.stepsRemaining));
    uint16_t exitRate = MotionNumericDomain::quantizedProfileRate(join,from.invFullSpeed,previous.stepProfile.vMax);
    uint16_t entryRate = MotionNumericDomain::quantizedProfileRate(join,to.invFullSpeed,next.stepProfile.vMax);
    if (!exitRate || !entryRate) {
        exitRate=entryRate=0;
    }
    previous.stepProfile.vEnd=exitRate;
    next.stepProfile.vStart=entryRate;
}

struct Geometry { int32_t steps[4]; };
static PrintLine make(const Geometry& g,uint16_t maximum,uint32_t accel) {
    PrintLine p;
    float v[4];
    for(uint8_t a=0;a<4;++a){
        p.stepsRemaining=std::max(p.stepsRemaining,int32_t(std::abs(g.steps[a])));
        v[a]=float(g.steps[a])*mm[a];
        if(g.steps[a])p.dir|=16<<a;
        if(g.steps[a]>0)p.dir|=1<<a;
    }
    if(g.steps[3]>0)p.joinFlags=FLAG_JOIN_EXTRUDING;
    if(g.steps[3]<0)p.joinFlags=FLAG_JOIN_RETRACTING;
    assert(p.stepsRemaining>0);
    const float d=std::max(float(std::sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2])),fabs(v[3]));
    const float t=float(maximum)/p.stepsRemaining;
    p.lookahead.distance=d;p.fullSpeed=d*t;p.lookahead.invFullSpeed=1.0f/p.fullSpeed;
    p.lookahead.speedX=v[0]*t;p.lookahead.speedY=v[1]*t;
    p.lookahead.speedZ=v[2]*t;p.lookahead.speedE=v[3]*t;
    p.lookahead.accelerationPrim=accel;p.stepProfile.vMax=maximum;
    return p;
}
static void check(const PrintLine& p,const PrintLine& n,const Geometry& a,const Geometry& b) {
    const uint16_t pe=p.stepProfile.vEnd,ne=n.stepProfile.vStart;
    assert(uint64_t(pe)*pe<=2ULL*p.lookahead.accelerationPrim*p.stepsRemaining);
    assert(uint64_t(ne)*ne<=2ULL*n.lookahead.accelerationPrim*n.stepsRemaining);
    assert((pe==0)==(ne==0));
    if(!pe)return;
    for(uint16_t k:{uint16_t(0),uint16_t(pe/20),uint16_t(pe/3),uint16_t(pe/2),uint16_t(pe-1),pe}){
        const uint16_t r=PreparedQueuedProfile::continuationRate(ne,pe,k);
        assert(r<=ne && uint64_t(r)*r<=2ULL*n.lookahead.accelerationPrim*n.stepsRemaining);
        double jump[4];
        for(uint8_t i=0;i<4;++i)
            jump[i]=fabs((double(k)*a.steps[i]/p.stepsRemaining-
                          double(r)*b.steps[i]/n.stepsRemaining)*mm[i]);
        assert(jump[0]+jump[1]<=xyJerk+1e-5);
        assert(jump[2]<=zJerk+1e-5);
        assert(jump[3]<=eJerk+1e-5);
    }
}
int main(){
    std::mt19937 rng(3201597);
    unsigned nonzero=0,changedPrimary=0;
    for(unsigned i=0;i<20000;++i){
        Geometry a{},b{};
        for(uint8_t axis=0;axis<4;++axis){
            a.steps[axis]=int32_t(rng()%401)-200;
            b.steps[axis]=int32_t(rng()%401)-200;
        }
        // Include dense straight/chord pairs, primary-axis changes,
        // low rate and arbitrary mixed E/Z cases.
        if(i%3==0){a={{100,99,0,20}};b={{99,100,0,21}};}
        else if(i%3==1){a.steps[2]=b.steps[2]=0;a.steps[3]=b.steps[3]=0;}
        a.steps[0]=a.steps[0]?a.steps[0]:1;b.steps[0]=b.steps[0]?b.steps[0]:1;
        MoveQueue q;q.n=3;q.read=i%24;q.write=(q.read+q.n)%24;
        auto& p=q.slot((q.write+23)%24);auto& n=q.writeSlot();
        p=make(a,1+rng()%31250,62+rng()%500000);
        n=make(b,1+rng()%31250,62+rng()%500000);
        p.markStepProfileReady();
        Printer::extrusionOutput.enabled=i&1;
        PrintLine refP=p,refN=n;
        if(p.isEOnlyMove()==n.isEOnlyMove()
            && (Printer::extrusionOutput.advanceEnabled()
                ? !((p.joinFlags ^ n.joinFlags) & (FLAG_JOIN_EXTRUDING | FLAG_JOIN_RETRACTING))
                : !(p.isEMove() && n.isEMove() && p.isEPositiveMove()!=n.isEPositiveMove())))
            referenceJunction(refP,refN);
        retiring=&q;retireOnUnlock=i%7==0;
        MotionPlanner::updateLookahead(q);
        if(i%7==0){
            // Timer1 can reach the old tail during the floating-point
            // calculation. The writer must then discard both endpoints.
            assert(!q.n && q.read==q.write && !p.stepProfile.vEnd && !n.stepProfile.vStart);
        }else assert(p.stepProfile.vEnd==refP.stepProfile.vEnd && n.stepProfile.vStart==refN.stepProfile.vStart);
        assert(n.ready && p.ready && !p.blocked && !n.blocked && n.startFixed);
        assert(n.stepProfile.vEnd==0);
        check(p,n,a,b);
        if(p.stepProfile.vEnd){
            ++nonzero;
            if(i%3==0)++changedPrimary;
        }
    }
    assert(nonzero>500 && changedPrimary>500);
    for(uint8_t read=0;read<24;++read)for(uint8_t count=0;count<=23;++count){
        MoveQueue q;q.read=read;q.n=count;q.write=(read+count)%24;
        Geometry a{{100,50,0,20}},b{{100,51,0,20}};
        auto& p=q.slot((q.write+23)%24);auto& n=q.writeSlot();
        p=make(a,5000,100000);n=make(b,5000,100000);
        p.markStepProfileReady();
        for(unsigned barrier=0;barrier<4;++barrier){
            p.task=barrier==1?QueueTask::Pause:QueueTask::None;
            p.warm=barrier==2;p.endFixed=barrier==3;
            p.stepProfile.vEnd=0;
            n.startFixed=false;n.ready=false;n.stepProfile.vStart=0;
            MotionPlanner::updateLookahead(q);
            assert(n.stepProfile.vEnd==0);
            if(count<3 || barrier)assert(!n.stepProfile.vStart && !p.stepProfile.vEnd);
            else assert(n.stepProfile.vStart && p.stepProfile.vEnd);
        }
    }
    std::printf("20000 actual pair plans; %u nonzero joins, %u primary-axis swaps; queue wrap, barriers and retirement exclusion PASS\n",
        nonzero,changedPrimary);
}
'''
with tempfile.TemporaryDirectory() as d:
    src=Path(d)/"junction.cpp";exe=Path(d)/"junction"
    src.write_text(cpp)
    subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
        "-fsanitize=undefined,float-cast-overflow","-fno-sanitize-recover=all",
        "-I",str(ROOT/"Repetier"),"-I",str(ROOT/"tools/task0032"),str(src),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
