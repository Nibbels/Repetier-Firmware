#!/usr/bin/env python3
"""Actual pair planner, independent physical component and stop-reserve oracle."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/"tools/task0032"))
from printline_layout import QUEUE_CAPACITY
queue_header=(ROOT/"Repetier/MoveQueue.h").read_text()
assert queue_header.count(f"static constexpr uint8_t capacity = {QUEUE_CAPACITY};")==1
source=(ROOT/"Repetier/MotionPlanner.cpp").read_text()
actual=source[source.index("void MotionPlanner::unfittedRampSteps("):]
# The fixture fabricates prepared slots, including the direction of material demand.
motion=(ROOT/"Repetier/Motion.h").read_text()
demand_flags="\n".join(line for line in motion.splitlines()
                       if line.startswith(("constexpr int FLAG_JOIN_EXTRUDING ", "constexpr int FLAG_JOIN_RETRACTING ")))
cpp=demand_flags+f"\nconstexpr unsigned capacity={QUEUE_CAPACITY};"+r'''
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
// Host interleavings observe the source-level publication contract. The
// linked G1 witness separately proves AVR byte stores and actual SREG order.
static unsigned maskDepth=0,maskEntries=0,countReads=0,endWrites=0,fixedWrites=0;
static uint8_t observedCounts[2];
static const void* observedTail=nullptr;
static const void* observedEnd=nullptr;
static void (*duringPairCalculation)()=nullptr;
struct EndRate {
    uint16_t value=0;
    operator uint16_t() const {return value;}
    EndRate& operator=(uint16_t v){
        if(this==observedEnd){
            assert(maskDepth==1 && maskEntries==2 && countReads==2);
            assert(observedCounts[1]>=3 && !endWrites && !fixedWrites);
            ++endWrites;
        }
        value=v;return *this;
    }
};
namespace RMath { template<class T> T min(T a,T b){return std::min(a,b);} }
namespace HAL { uint32_t U16SquaredToU32(uint16_t x){return uint32_t(x)*x;} }
namespace Printer {
    float xyJerkLimit(){
        assert(!maskDepth);
        if(duringPairCalculation){
            auto interrupt=duringPairCalculation;duringPairCalculation=nullptr;
            interrupt();
        }
        return xyJerk;
    }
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
    struct {uint16_t vMax=0,vStart=0;EndRate vEnd;} stepProfile;
    bool isStepProfileReady(){return ready;}
    void invalidateStepProfile(){ready=false;}
    void markStepProfileReady(){ready=true;}
    bool isWarmUp(){return warm;}
    bool isBlocked(){return blocked;}
    void block(){assert(this!=observedTail);blocked=true;}
    void unblock(){assert(this!=observedTail);blocked=false;}
    bool isEndSpeedFixed(){return endFixed;}
    void setEndSpeedFixed(bool v){
        if(this==observedTail){
            assert(v && maskDepth==1 && maskEntries==2 && countReads==2);
            assert(observedCounts[1]>=3 && endWrites==1 && !fixedWrites);
            ++fixedWrites;
        }
        endFixed=v;
    }
    void setStartSpeedFixed(bool v){startFixed=v;}
    QueueTask queueTaskId(){return task;}
    bool isEOnlyMove(){return (dir&240)==128;}
    bool isEMove(){return dir&128;}
    bool isEPositiveMove(){return (dir&136)==136;}

};
struct MoveQueue {
    PrintLine slots[capacity];
    uint8_t read=0,write=0,n=0;
    PrintLine& slot(uint8_t i){return slots[i];}
    PrintLine& writeSlot(){return slot(write);}
    uint8_t writeIndex(){return write;}
    uint8_t count(){
        assert(maskDepth==1 && maskEntries==countReads+1 && countReads<2);
        observedCounts[countReads++]=n;return n;
    }
    static void previousIndex(uint8_t& i){i=i?i-1:capacity-1;}
};
static MoveQueue* retiring=nullptr;
static bool retireOnUnlock=false;
static unsigned retireCount=capacity;
static bool mutateActive=false;
static void retire(){
    assert(!maskDepth);
    unsigned left=retireCount;
    while(left-- && retiring->n){
        auto& front=retiring->slot(retiring->read);
        assert(!front.blocked);
        if(mutateActive){front.stepsRemaining=0;front.dir=0;}
        retiring->read=(retiring->read+1)%capacity;
        --retiring->n;
    }
    if(mutateActive && retiring->n){
        auto& active=retiring->slot(retiring->read);
        active.stepsRemaining=1;active.dir=0;
    }
}
struct InterruptProtectedBlock {
    InterruptProtectedBlock(){assert(!maskDepth);++maskDepth;++maskEntries;}
    ~InterruptProtectedBlock(){
        assert(maskDepth==1);--maskDepth;
        if(!retireOnUnlock || maskEntries!=1)return;
        retireOnUnlock=false;
        retire();
    }
};
static void observe(PrintLine& tail){
    assert(!maskDepth && !observedTail && !observedEnd);
    maskEntries=countReads=endWrites=fixedWrites=0;
    observedTail=&tail;observedEnd=&tail.stepProfile.vEnd;
}
static void finishObservation(){
    assert(!maskDepth && countReads>=1 && countReads<=2 && maskEntries==countReads);
    assert(endWrites==fixedWrites);
    observedTail=observedEnd=nullptr;
}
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

static void projectionCases(){
    unsigned compared=0;
    auto compare=[&](PrintLine p,PrintLine n){
        PrintLine refP=p,refN=n;
        referenceJunction(refP,refN);
        const uint16_t out=MotionPlanner::limitJunction(p,n,uint32_t(p.stepsRemaining));
        assert(out==refP.stepProfile.vEnd && n.stepProfile.vStart==refN.stepProfile.vStart);
        assert(!p.stepProfile.vEnd && !n.stepProfile.vEnd);
        ++compared;
    };
    // Exactly 2*a*n == 8000^2. Change just one prepared operand at a
    // time. Even one ULP of the inverse changes the quantized entry.
    const PrintLine p=make({{32,0,0,4}},8000,1000000);
    compare(p,p);
    PrintLine n=p;
    --n.stepProfile.vMax; compare(p,n);
    n=p; n.lookahead.invFullSpeed=std::nextafter(p.lookahead.invFullSpeed,0.f); compare(p,n);
    n=p; --n.lookahead.accelerationPrim; compare(p,n);
    n=p; --n.stepsRemaining; compare(p,n);

    // Same projection and envelope with real changes in direction and
    // material demand. The XY, Z and E budgets must still be applied first.
    assert(compared==5);
    const unsigned boundaries=compared;
    for(int32_t length:{1,24,32,64,INT32_MAX})
    for(unsigned maximum:{1u,12u,3824u,3825u,9142u,31250u})
    for(unsigned accel:{62u,228570u,1023999967u})
    for(unsigned mask=0;mask<16;++mask){
        Geometry a{{length,length/2,length/4,length/8}},b=a;
        for(unsigned axis=0;axis<3;++axis)if(mask&(1u<<axis))b.steps[axis]*=-1;
        if(mask&8)b.steps[3]=0;
        const PrintLine prev=make(a,maximum,accel),next=make(b,maximum,accel);
        assert(prev.lookahead.invFullSpeed==next.lookahead.invFullSpeed);
        compare(prev,next);
    }
    assert(compared-boundaries==1440);
    std::printf("%u shared projections and five single-boundary cases PASS\n",compared-boundaries);
}

int main(){
    projectionCases();
    // Independent former binary32 expression. Check every shortcut
    // input below unity, both branch boundaries, and all uint16 maxima.
    using namespace MotionNumericDomain;
    for(uint32_t m=0;m<=65535;++m){
        for(uint32_t raw=0x3f7ffeffUL;raw<=0x3f800001UL;++raw){
            const float factor=floatFromBits(raw);
            const float rate=m*factor;
            const uint16_t expected=rate>=m ? m : uint16_t(rate);
            assert(quantizedProfileRate(factor,1,uint16_t(m))==expected);
        }
        for(uint32_t raw:{0,0x3f000000,0x3fffffff,0x40000000,0x7f7fffff,0x7f800000,0x7fc00000}){
            const float factor=floatFromBits(raw);
            const float rate=m*factor;
            const uint16_t expected=!std::isfinite(rate) || rate<=0 ? 0 : rate>=m ? m : uint16_t(rate);
            assert(quantizedProfileRate(factor,1,uint16_t(m))==expected);
            assert(!quantizedProfileRate(-factor,1,uint16_t(m)));
        }
    }
    std::puts("65536 projection maxima, all 256 near-unity predecessors, boundaries and nonfinites PASS");
    // Every nonzero representable clipped root. An acceleration of 1
    // and ceil(root^2/2) slots yields floor(sqrt(2*slots)) == root.
    unsigned subnormal=0;
    for(uint32_t root=1;root<65535;++root)
    for(uint32_t maximum:{root+1,65535u})
    for(int exponent:{-120,0,120,126,127}){
        const float requested=std::ldexp(1.f,-exponent);
        const float inverse=std::ldexp(1.f,exponent);
        uint16_t rate=0;
        const float cap=limitRestProfileSpeed(requested,inverse,uint16_t(maximum),
            1,(root*root+1)/2,rate);
        assert(cap>0 && cap<requested);
        const float accepted=maximum*(cap*inverse);
        const float rejected=maximum*(std::nextafter(cap,requested)*inverse);
        assert(accepted<root+1 && rejected>=root+1);
        assert(rate==uint16_t(accepted));
        if(bits(cap)<0x00800000UL) ++subnormal;
    }
    assert(subnormal);
    std::printf("655340 clipped projections including %u subnormal caps PASS\n",subnormal);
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
        MoveQueue q;q.n=3;q.read=i%capacity;q.write=(q.read+q.n)%capacity;
        auto& p=q.slot((q.write+capacity-1)%capacity);auto& n=q.writeSlot();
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
        observe(p);
        MotionPlanner::updateLookahead(q);
        finishObservation();
        assert(observedCounts[0]==3);
        if(i%7==0){
            // Timer1 can reach the old tail during the floating-point
            // calculation. The writer must then discard both endpoints.
            assert(!q.n && q.read==q.write && !p.stepProfile.vEnd && !n.stepProfile.vStart);
            assert(!endWrites && !p.endFixed);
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
    for(uint8_t read=0;read<capacity;++read)for(uint8_t count=0;count<capacity;++count){
        MoveQueue q;q.read=read;q.n=count;q.write=(read+count)%capacity;
        Geometry a{{100,50,0,20}},b{{100,51,0,20}};
        auto& p=q.slot((q.write+capacity-1)%capacity);auto& n=q.writeSlot();
        p=make(a,5000,100000);n=make(b,5000,100000);
        p.markStepProfileReady();
        for(unsigned barrier=0;barrier<4;++barrier){
            p.task=barrier==1?QueueTask::Pause:QueueTask::None;
            p.warm=barrier==2;p.endFixed=barrier==3;
            p.stepProfile.vEnd=0;
            n.startFixed=false;n.ready=false;n.stepProfile.vStart=0;
            observe(p);
            MotionPlanner::updateLookahead(q);
            finishObservation();
            assert(observedCounts[0]==count);
            assert(n.stepProfile.vEnd==0);
            if(count<3 || barrier){
                assert(!n.stepProfile.vStart && !p.stepProfile.vEnd);
                assert(countReads==1 && !endWrites);
            }else{
                assert(n.stepProfile.vStart && p.stepProfile.vEnd);
                assert(countReads==2 && endWrites==1 && observedCounts[1]==count);
            }
        }
    }
    unsigned interleavings=0;
    for(uint8_t read=0;read<capacity;++read)for(unsigned during=0;during<2;++during)
    for(unsigned scenario=0;scenario<4;++scenario){
        // 3->2: old tail is reserved; 4->3: old tail remains editable;
        // 3->1/0: old tail has become active/retired, including mutable
        // direction and remaining-length changes during the calculation.
        const uint8_t before=scenario==1?4:3;
        const uint8_t removed=scenario<2?1:scenario==2?2:3;
        MoveQueue q;q.read=read;q.n=before;q.write=(read+before)%capacity;
        Geometry a{{100,50,0,20}},b{{100,51,0,20}};
        auto& p=q.slot((q.write+capacity-1)%capacity);auto& n=q.writeSlot();
        p=make(a,5000,100000);n=make(b,5000,100000);p.markStepProfileReady();
        PrintLine refP=p,refN=n;referenceJunction(refP,refN);
        assert(refP.stepProfile.vEnd && refN.stepProfile.vStart);
        retiring=&q;retireCount=removed;mutateActive=true;
        retireOnUnlock=!during;
        if(during)duringPairCalculation=retire;
        observe(p);
        MotionPlanner::updateLookahead(q);
        finishObservation();
        assert(!duringPairCalculation && !retireOnUnlock);
        assert(q.n==before-removed && q.read==(read+removed)%capacity);
        assert(countReads==2 && observedCounts[0]==before && observedCounts[1]==q.n);
        assert(n.ready && p.ready && !p.blocked && !n.blocked && n.startFixed);
        assert(!n.stepProfile.vEnd);
        if(q.n>=3){
            assert(endWrites==1 && p.endFixed);
            assert(p.stepProfile.vEnd==refP.stepProfile.vEnd && n.stepProfile.vStart==refN.stepProfile.vStart);
            check(p,n,a,b);
        }else{
            assert(!endWrites && !p.endFixed);
            assert(!p.stepProfile.vEnd && !n.stepProfile.vStart);
        }
        if(q.n<=1)assert(p.stepsRemaining==(q.n?1:0) && !p.dir);
        else assert(p.stepsRemaining==refP.stepsRemaining && p.dir==refP.dir);
        ++interleavings;
    }
    assert(interleavings==capacity*2*4);
    std::printf("20000 actual pair plans; %u nonzero joins, %u primary-axis swaps; "
        "queue wrap/barriers and %u two-guard retirement interleavings PASS\n",
        nonzero,changedPrimary,interleavings);
}
'''
with tempfile.TemporaryDirectory() as d:
    build=Path(d)
    def run(program,label,expected_assertion=None):
        src=build/(label+".cpp");exe=build/label
        src.write_text(program)
        subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
            "-fsanitize=undefined,float-cast-overflow","-fno-sanitize-recover=all",
            "-I",str(ROOT/"Repetier"),"-I",str(ROOT/"tools/task0032"),str(src),"-o",str(exe)],check=True)
        if expected_assertion is None:
            subprocess.run([str(exe)],check=True,cwd=build)
        else:
            result=subprocess.run([str(exe)],capture_output=True,text=True,cwd=build)
            assert result.returncode!=0 and expected_assertion in result.stderr, (label,result)

    run(cpp,"junction")
    # These are deliberately broken source variants, never firmware variants.
    # They must compile and fail the intended behavioral assertion, not merely
    # stop because the extractor or C++ build rejects an obsolete signature.
    controls=(
        ("missing-recheck", "            if (queue.count()>=3) {",
         "            if (true) {", "maskDepth==1 && maskEntries==2 && countReads==2"),
        ("unmasked-publication", "            InterruptProtectedBlock lock;\n            if (queue.count()>=3) {",
         "            if (queue.count()>=3) {", "maskDepth==1 && maskEntries==countReads+1 && countReads<2"),
        ("stale-entry", "                newest.stepProfile.vStart=0;",
         "                // Incorrectly retain the calculated entry after lost admission.",
         "!p.stepProfile.vEnd && !n.stepProfile.vStart"),
    )
    assert cpp.count(actual)==1
    for label,before,after,assertion in controls:
        assert actual.count(before)==1, label
        run(cpp.replace(actual,actual.replace(before,after,1),1),label,assertion)
    print("3 source-level two-guard publication negative controls PASS")
