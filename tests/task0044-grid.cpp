// Isolate scalar planning and armed boundary transfer. Hardware, motor wake,
// transport and physical extrusion are separate from this host test.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include "MotionNumericDomain.h"
#include "ExactQueuedPeriod.h"
#include "MotionPlanner.h"
using speed_t = uint16_t;
constexpr uint8_t X_AXIS=0, Y_AXIS=1, Z_AXIS=2, E_AXIS=3;
static bool irq=true;
static void (*beforeLock)()=nullptr;
struct InterruptProtectedBlock {
    bool saved=irq;
    InterruptProtectedBlock() {
        if (irq && beforeLock) beforeLock();
        irq=false;
    }
    ~InterruptProtectedBlock() { irq=saved; }
};
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
struct Z { int32_t nominalStepsLocked() const { return 20; } } zMotion;
}
#define INLINE inline
#define private public
#include "Motion.h"
#include "StepExecutor.h"
#undef private
#undef INLINE
#include "SenseOffsetMinimum.h"
namespace Printer { FirstModelLayer senseOffsetMinimum; }

namespace HAL {
void forbidInterrupts() { irq=false; }
void allowInterrupts() { irq=true; }
void discardMotionWaitLocked() {}
uint32_t nowMs;
uint32_t timeInMilliseconds() { return nowMs; }
uint16_t integerSqrt(int32_t e) { return uint16_t(std::sqrt(double(e))); }
uint32_t U16SquaredToU32(uint16_t v) { return uint32_t(v)*v; }
}
namespace RMath { using std::min; using std::max; }
static float eJerk=2;
struct Extruder { static float motionJerk() { return eJerk; } };
namespace Printer {
bool injectedFault=false;
struct { bool stop=false; bool stopBraking(){return stop;} bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked(){return false;} } printJob;
struct { bool run=true; bool allowsQueueAdvance(){return run;} } pause;
struct { void cancel(){} void schedule(uint32_t){} } idleStatus;
struct { uint16_t scale=0; uint16_t intervalScale(){return scale;} } digitCompensation;
struct { bool advanceEnabled(){return false;} } extrusionOutput;
float xyJerkLimit() { return 10; }
float zJerkLimit() { return .3f; }
float ePitch=1.f/160;
float mmPerStep(uint8_t axis) { return axis==E_AXIS ? ePitch : 1.f/160; }
void latchMotionFault() { assert(false); }
void stopDirectAxis(uint8_t) { assert(false); }
}
#include "queue.inc"
MoveQueue PrintLine::queue;
PrintLine PrintLine::direct;
bool StepExecutor::enableSteppers(PrintLine&) { return true; }
void StepExecutor::adjustDirections(PrintLine&) {}
void StepExecutor::updateAdvanceSteps(const PrintLine&,uint16_t) {}
static bool overtravel, pending;
static unsigned basePulses;
static bool hasQueuedOvertravel() { return overtravel; }
static bool pendingNominalExtrusion() { return pending; }
static bool isAnyScanRunning() { return false; }
static uint32_t queuedEnergyPeriod(uint16_t);
#include "motion.inc"

using Timer=StepExecutor;
static MoveQueue& q=PrintLine::queue;
constexpr unsigned length=16, rise=2*152380, peak=15238;
constexpr unsigned segments=MoveQueue::capacity-3;
static_assert(segments==37,"expect two protected slots and one blocked sentinel in a 40-slot queue");

static PrintLine segment(unsigned steps=length, unsigned rate=peak) {
    PrintLine m{};
    m.dir=17;
    m.delta[X_AXIS]=m.stepsRemaining=steps;
    m.lookahead.accelerationPrim=rise/2;
    m.stepProfile.vMax=rate;
    m.fullSpeed=m.lookahead.speedX=float(rate)/160;
    m.lookahead.distance=float(steps)/160;
    m.lookahead.invFullSpeed=1.f/m.fullSpeed;
    return m;
}

// Strictly positive material demand even when the fractional carry
// causes a move to contain no integer base step.
static void deposit(PrintLine& m, unsigned steps) {
    m.dir|=8;
    if (steps) m.dir|=128;
    m.delta[E_AXIS]=steps;
    m.lookahead.speedE=Printer::mmPerStep(E_AXIS)*steps*
        (float(m.stepProfile.vMax)/m.stepsRemaining);
    m.joinFlags|=FLAG_JOIN_EXTRUDING;
}

// The first two protected slots are warmup stand-ins. A final blocked
// sentinel must never contribute any length to the braking horizon.
static void prepare(unsigned steps,bool fractional,unsigned copies=1) {
    eJerk=fractional ? 12 : 2;
    basePulses=0;
    HAL::allowInterrupts();
    q.clear();
    // Rotate the seam between trials, even with a full queue.
    q.publishTask(QueueTask::PauseAndPark);
    q.activateFront();
    q.retireFront();
    HAL::allowInterrupts();
    for (unsigned i=0; i<2; ++i) q.publishTask(QueueTask::Pause);
    for (unsigned i=0; i<=segments; ++i) {
        auto& m=q.writeSlot();
        m=segment(steps);
        if (fractional) deposit(m,(i+1)%2);
        MotionPlanner::updateLookahead(q);
        m.joinFlags |= FLAG_JOIN_HOST;
        if (i==segments) m.block();
        if (copies==2 && i<segments) assert(!q.storeRepeat());
        q.publish(true);
        q.extendLookahead();
        if (copies==2 && i<segments) {
            auto& again=q.writeSlot();
            again=segment(steps);
            MotionPlanner::updateLookahead(q);
            again.joinFlags |= FLAG_JOIN_HOST;
            assert(q.storeRepeat() && q.count()==i+3);
            q.extendLookahead();
        }
        assert(q.count()==i+3);
    }
    assert(q.count()==MoveQueue::capacity && q.readIndex()==q.writeIndex());
    for (unsigned i=0; i<2; ++i) {
        q.activateFront();
        q.retireFront();
        HAL::allowInterrupts();
    }
    auto index=q.readIndex();
    for (unsigned i=0; i<segments; ++i, MoveQueue::nextIndex(index)) {
        const auto& m=q.slot(index);
        if (i+1==segments) assert(!(m.joinFlags & FLAG_JOIN_GRID));
        else {
            assert(m.joinFlags & FLAG_JOIN_GRID);
            assert(m.lookahead.gridExit()==std::min(peak*peak,(segments-1-i)*steps*rise*copies));
        }
    }
    assert(q.slot(index).isBlocked());
}

// Request stop, pause or a direct owner AFTER arming slot cut. That step
// is still executed. Then the independently calculated energy drops at
// maximum acceleration until rest across as many boundaries as required.
static unsigned replay(unsigned cut, unsigned reason,unsigned steps,bool fractional,unsigned copies) {
    Printer::printJob.stop=false;
    Printer::pause.run=true;
    PrintLine::direct.task=DIRECT_IDLE;
    prepare(steps,fractional,copies);
    const unsigned moves=segments*copies;
    const unsigned total=moves*steps;
    // Equal even-length moves from rest to rest. With an odd number
    // of moves, the middle one would rise by half a move's energy
    // above two equal endpoints. From 16 moves per side this is at
    // most 1/32 of the endpoint energy, so expect a flat middle.
    // Even move counts peak exactly on a boundary.
    const unsigned half=moves/2;
    const bool flat=(moves%2 && half>=16);
    const unsigned top=flat ? std::min(peak*peak,half*steps*rise) : peak*peak;
    auto& m=*q.activateFront();
    Timer::initializeQueuedPath(m);
    auto delay=Timer::startQueuedEnergy(m);
    unsigned crossed=0, before=0;
    for (unsigned i=0; i<total; ++i) {
        const unsigned expected=i<=cut ? std::min(top,std::min(i+1,total-i-1)*rise)
                                        : before>rise ? before-rise : 0;
        const auto& armed=Timer::stepClocks[FOR_QUEUE];
        if (armed.ticks!=expected)
            std::fprintf(stderr,"first difference: slots=%u steps=%u copies=%u cut=%u i=%u v^2=%u expected=%u\n",
                         unsigned(MoveQueue::capacity),steps,copies,cut,i,unsigned(armed.ticks),expected);
        assert(armed.ticks==expected && armed.peak==uint16_t(std::sqrt(double(expected))));
        const unsigned roots=unsigned(std::sqrt(double(before)))+armed.peak;
        assert(roots && delay==(32000000u+roots-1)/roots);
        if (i==cut) {
            if (!reason) Printer::printJob.stop=true;
            else if (reason==1) Printer::pause.run=false;
            else PrintLine::direct.task=DIRECT_PREPARED;
        }
        auto* current=q.active();
        assert(current && !current->isBlocked());
        const bool boundary=current->stepsRemaining==1;
        delay=Timer::performMove<FOR_QUEUE>(current);
        // E starts at phase zero: the first primary step of every other
        // move emits one base pulse. Check every prefix, also while braking.
        assert(basePulses==(fractional ? i/(2*steps)+1 : 0));
        if (!expected) {
            assert(!Timer::queuedRate && (!q.active() || armed.epochs==2));
            return crossed;
        }
        if (boundary && i>=cut) ++crossed;
        before=expected;
    }
    assert(false);
    return 0;
}

static void barriers() {
    // Even when stale geometry remains in a recycled slot, a command,
    // a closed pair join or an excessive component jump stops propagation.
    for (int kind=0; kind<18; ++kind) {
        q.clear();
        for (int i=0; i<4; ++i) {
            auto& m=q.writeSlot();
            m=segment(length,kind>=16 ? 4000 : peak);
            m.joinFlags=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
            m.stepProfile.vStart=m.stepProfile.vEnd=100;
            if (kind==10 || kind==11) {
                m.dir=51;
                m.delta[Y_AXIS]=4;
            }
            if (kind==13) deposit(m,i==3 ? 14 : 1);
            if (kind==14) { m.dir|=68; m.delta[Z_AXIS]=i==3 ? 2 : 1; }
            if (kind==15) {
                m.dir=136;
                m.primaryAxis=E_AXIS;
                m.delta[X_AXIS]=0;
                deposit(m,length);
                if (i==3) m.dir^=8;
                m.lookahead.speedX=0;
            }
            // A three-step vs one-step E ratio at 4000 steps/s
            // exceeds the 2 mm/s budget in both directions.
            if (kind>=16) {
                deposit(m,i==3 ? 3 : 1);
                if (kind==17) {
                    m.dir^=8;
                    m.joinFlags^=FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING;
                    m.lookahead.speedE=-m.lookahead.speedE;
                }
            }
            if (i==3) {
                switch (kind) {
                    case 0: q.publishTask(QueueTask::Pause); continue;
                    case 1: m.flags=FLAG_WARMUP; break;
                    case 2: m.flags=FLAG_ABORT_AT_ENDSTOPS; break;
                    case 3: m.block(); break;
                    case 4: m.invalidateStepProfile(); break;
                    case 5: m.stepProfile.vStart=0; break;
                    case 6: m.joinFlags|=FLAG_JOIN_RETRACTING; break;
                    case 7: m.stepProfile.advanceL=1; break;
                    case 8: m.dir=16; break;
                    case 9: m.joinFlags&=~FLAG_JOIN_HOST; break;
                    case 10: m.delta[Y_AXIS]=6; break;
                    case 11: m.primaryAxis=Y_AXIS; break;
                    case 12: m.stepsRemaining=m.delta[X_AXIS]=65536; break;
                }
            }
            q.publish(true);
        }
        q.extendLookahead();
        auto index=q.readIndex();
        for (int i=0; i<4; ++i,MoveQueue::nextIndex(index))
            assert(!(q.slot(index).joinFlags & FLAG_JOIN_GRID));
    }
}

// Exactly eight X steps, alternating E0/E1. At 160 E steps/mm and
// 2 mm/s E jerk the rate limit is (2*160-3)*8 = 2536 steps/s.
static void fractionalExtrusion() {
    for (bool reverse : {false,true})
    for (unsigned kind=0;kind<11;++kind) {
        q.clear();
        // Case 9 fits the jerk bound but not the E/primary pitch bound.
        // Case 10 hits the inclusive jerk bound exactly with binary pitch.
        Printer::ePitch=kind==9 ? 1.f/100 : kind==10 ? 1.f/256 : 1.f/160;
        for (unsigned i=0;i<2;++i) q.publishTask(QueueTask::Pause);
        for (unsigned i=0;i<2;++i) {
            auto& m=q.writeSlot();
            m=segment(8,kind==9 ? 1000 : kind==10 ? 4072 : kind==1 ? 2537 : 2535);
            m.joinFlags=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
            deposit(m,bool(i)!=reverse);
            m.stepProfile.vStart=m.stepProfile.vEnd=100;
            if (kind==2) m.stepProfile.advanceL=123;
            if (kind==3) m.stepProfile.advanceL=123+i;
            if (kind==4) m.joinFlags&=~FLAG_JOIN_EXTRUDING;
            if (kind==5 && i) m.joinFlags^=FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING;
            if (kind==6 && i) m.dir^=1;
            if (kind==7) { m.dir|=68; m.delta[Z_AXIS]=1; }
            if (kind==8 && i) m.stepProfile.vStart=0;
            q.publish(true);
        }
        q.extendLookahead();
        uint8_t idx=q.readIndex();
        MoveQueue::nextIndex(idx);
        MoveQueue::nextIndex(idx);
        const auto& a=q.slot(idx);
        assert(bool(a.joinFlags & FLAG_JOIN_GRID)==(kind==0 || kind==2 || kind==10));
        if (a.joinFlags & FLAG_JOIN_GRID) assert(a.lookahead.gridExit()==8*rise);
    }
    Printer::ePitch=1.f/160;
}

// Compare the actual grid publication with the original binary32
// criterion on both sides of the pitch, jerk and slope cutoffs.
static void projectedEGrid() {
    unsigned cases=0, allowed=0, certified=0;
    const float pitch=1.f/256;
    for (float mm : {1.f/280, pitch, std::nextafter(pitch,1.f), 1.f/160, 1.f/159})
    for (float jerk : {2.f, std::nextafter(9.f,0.f), 9.f, 12.f})
    for (unsigned speed : {1000u, 11429u, 31250u, 65535u})
    for (unsigned n : {9u, 10u, 16u, 31u, 32u, 33u, 38u, 39u, 4097u, 65535u})
    for (unsigned m : {9u, 10u, 16u, 31u, 32u, 33u, 38u, 39u, 4097u, 65535u})
    for (unsigned x : {0u, 1u, n/8, n-1, n})
    for (unsigned y : {0u, 1u, m/8, m-1, m}) {
        q.clear();
        Printer::ePitch=mm;
        eJerk=jerk;
        q.publishTask(QueueTask::Pause);
        q.publishTask(QueueTask::Pause);
        auto& first=q.writeSlot();
        for (bool right : {false,true}) {
            auto& line=q.writeSlot();
            line=segment(right?m:n,speed);
            line.joinFlags=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
            deposit(line,right?y:x);
            line.stepProfile.vStart=line.stepProfile.vEnd=100;
            assert(q.publish(true));
        }
        q.extendLookahead();
        const uint32_t d=x*m>y*n ? x*m-y*n : y*n-x*m;
        const bool ok=!d || (mm<=Printer::mmPerStep(X_AXIS) &&
            float(d)*mm*speed<=(jerk-3.f*mm)*float(n*m));
        assert(bool(first.joinFlags & FLAG_JOIN_GRID)==ok);
        ++cases;
        allowed+=ok;
        certified+=d && d<=(n*m>>5) && mm<=pitch && jerk>=9;
    }
    assert(cases==200000 && allowed && allowed<cases && certified);
    std::printf("E projection %u pairs, %u admitted, %u certified\n",cases,allowed,certified);
    eJerk=2;
    Printer::ePitch=1.f/160;
}

// Two positive E velocities (or two negative ones) can be larger
// than the available jump budget. Their difference at the slower
// primary rate is what matters, even when the two vMax values differ.
static void projectedJump() {
    for (bool reverse : {false,true})
    for (bool retract : {false,true})
    for (bool allow : {false,true}) {
        q.clear();
        for (unsigned i=0;i<2;++i) q.publishTask(QueueTask::Pause);
        for (unsigned i=0;i<2;++i) {
            const bool larger=bool(i)!=reverse;
            // Accept 1->2 at 4000 with a faster second slot. Reject
            // 1->3 at 4000 even when both full E velocities are equal.
            auto& m=q.writeSlot();
            m=segment(16,allow ? (larger ? 8000 : 4000) : (larger ? 4000 : 12000));
            m.joinFlags=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
            deposit(m,larger ? (allow ? 2 : 3) : 1);
            if (retract) {
                m.dir^=8;
                m.joinFlags^=FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING;
                m.lookahead.speedE=-m.lookahead.speedE;
            }
            m.stepProfile.vStart=m.stepProfile.vEnd=100;
            q.publish(true);
        }
        q.extendLookahead();
        assert(bool(q.slot((q.readIndex()+2)%MoveQueue::capacity).joinFlags & FLAG_JOIN_GRID)==allow);
    }
}

// A shared primary rate on two XY chords preserves the primary
// velocity. Bound the other component independently, including its
// sign and the three-step reserve on each axis. With 160 steps/mm
// and 16 primary steps, a difference of two allows at most 12752/s.
static void chords() {
    for (unsigned primary : {X_AXIS,Y_AXIS})
    for (bool reverse : {false,true})
    for (bool negative : {false,true})
    for (unsigned rate : {7000u,12751u,12753u,15000u}) {
        q.clear();
        q.publishTask(QueueTask::Pause);
        q.publishTask(QueueTask::Pause);
        for (unsigned i=0;i<2;++i) {
            auto& m=q.writeSlot();
            m=segment(16,i ? 15000 : rate);
            m.dir=negative ? 48 : 51;
            m.primaryAxis=primary;
            m.delta[primary]=16;
            m.delta[1-primary]=bool(i)!=reverse ? 6 : 4;
            m.joinFlags=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
            m.stepProfile.vStart=m.stepProfile.vEnd=100;
            q.publish(true);
        }
        q.extendLookahead();
        const auto& a=q.slot((q.readIndex()+2)%MoveQueue::capacity);
        const bool passes=double(rate)*2/16+6<=10*160;
        assert(bool(a.joinFlags & FLAG_JOIN_GRID)==passes);
        if (passes) assert(a.lookahead.gridExit()==16*rise);
    }
}

static void creditLimits() {
    for (unsigned n : {255u,256u,65535u,65536u}) {
        q.clear();
        q.publishTask(QueueTask::Pause);
        q.publishTask(QueueTask::Pause);
        for (unsigned i=0;i<3;++i) {
            auto& m=q.writeSlot();
            m=segment(n,31250);
            m.lookahead.accelerationPrim=1023999999;
            m.joinFlags=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
            m.stepProfile.vStart=m.stepProfile.vEnd=100;
            q.publish(true);
            q.extendLookahead();
        }
        for (unsigned offset : {2u,3u}) {
            const unsigned i=(q.readIndex()+offset)%MoveQueue::capacity;
            assert(bool(q.slot(i).joinFlags & FLAG_JOIN_GRID)==(n<=65535));
            if (n<=65535) assert(q.slot(i).lookahead.gridExit()==31250UL*31250);
        }
    }
}

static void retirement() {
    // Slot 2 becomes the reserved successor after lookup but before
    // publication. The occupancy recheck must leave its word intact.
    HAL::allowInterrupts();
    q.clear();
    for (int i=0; i<4; ++i) {
        q.writeSlot()=segment();
        q.writeSlot().joinFlags=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
        q.writeSlot().stepProfile.vStart=q.writeSlot().stepProfile.vEnd=100;
        q.publish(true);
    }
    beforeLock=[] {
        beforeLock=nullptr;
        q.activateFront();
        q.retireFront();
        q.activateFront();
        HAL::allowInterrupts();
    };
    q.extendLookahead();
    assert(!beforeLock && q.count()==3 && !(q.following()->joinFlags & FLAG_JOIN_GRID));
    assert(q.following()->lookahead.invFullSpeed==segment().lookahead.invFullSpeed);

    // Lose the old tail between the pair planner's snapshot and commit.
    // The attempted positive entry and exit must both be discarded.
    q.clear();
    for (unsigned i=0;i<2;++i) q.publishTask(QueueTask::Pause);
    auto& tail=q.writeSlot();
    tail=segment();
    MotionPlanner::updateLookahead(q);
    tail.joinFlags|=FLAG_JOIN_HOST;
    q.publish(true);
    auto& candidate=q.writeSlot();
    candidate=segment();
    beforeLock=[] {
        beforeLock=[] {
            beforeLock=nullptr;
            q.activateFront();
            q.retireFront();
            q.activateFront();
            HAL::allowInterrupts();
        };
    };
    MotionPlanner::updateLookahead(q);
    assert(!beforeLock && q.count()==2 && q.following()==&tail);
    assert(!tail.flags && !tail.stepProfile.vEnd && !tail.isEndSpeedFixed());
    assert(!candidate.stepProfile.vStart && candidate.isStepProfileReady());
}

static void repeatRetirement() {
    // Same race while deciding whether an identical G1 can share the
    // tail. Reject packing and retain the already planned pair.
    q.clear();
    for (unsigned i=0;i<2;++i) q.publishTask(QueueTask::Pause);
    auto& tail=q.writeSlot();
    tail=segment();
    MotionPlanner::updateLookahead(q);
    tail.joinFlags|=FLAG_JOIN_HOST;
    q.publish(true);
    auto& candidate=q.writeSlot();
    candidate=segment();
    MotionPlanner::updateLookahead(q);
    candidate.joinFlags|=FLAG_JOIN_HOST;
    const unsigned prior=tail.stepProfile.vEnd;
    assert(prior && prior==candidate.stepProfile.vStart);
    beforeLock=[] {
        beforeLock=nullptr;
        q.activateFront();
        q.retireFront();
        q.activateFront();
        HAL::allowInterrupts();
    };
    assert(!q.storeRepeat() && !beforeLock && q.following()==&tail);
    assert(!tail.flags && tail.stepProfile.vEnd==prior && tail.isEndSpeedFixed());
}

// At a lower outgoing limit even a small hump must respect the last
// braking steps. Check every armed period, including a possible cache
// hit when the entry itself equals vMax.
static void fallingLimit() {
    prepare(8,false);
    auto& first=*q.activateFront();
    auto& clock=Timer::stepClocks[FOR_QUEUE];
    for (unsigned maximum : {peak,7000u})
    for (unsigned request : {0u,1u,2u}) {
        first.stepsRemaining=8;
        first.stepProfile.vMax=maximum;
        first.lookahead.setGridExit(6900UL*6900);
        Timer::initializeQueuedPath(first);
        clock.ticks=7000UL*7000;
        uint32_t period=Timer::initializeQueuedEnergy(first,7000);
        uint32_t total=0, previous=7000UL*7000;
        for (unsigned i=1;i<=8;++i) {
            const bool reduced=request && i>2;
            const uint32_t wanted=reduced ? previous-rise :
                std::min<uint32_t>(7000UL*7000,6900UL*6900+(8-i)*rise);
            const uint32_t denominator=unsigned(std::sqrt(double(previous)))+
                                       unsigned(std::sqrt(double(wanted)));
            assert(clock.ticks==wanted && clock.peak==unsigned(std::sqrt(double(wanted))));
            assert(period==(32000000u+denominator-1)/denominator);
            total+=period;
            previous=wanted;
            if (i==2 && request==1) Printer::printJob.stop=true;
            if (i==2 && request==2) Printer::digitCompensation.scale=4096;
            if (i<8) period=Timer::performMove<FOR_QUEUE>(&first);
        }
        if (!request) assert(total==18365);
        Printer::printJob.stop=false;
        Printer::digitCompensation.scale=0;
    }
    // A genuine opportunity to accelerate must remain available.
    first.stepsRemaining=8;
    first.stepProfile.vMax=peak;
    first.lookahead.setGridExit(2900UL*2900);
    clock.ticks=3000UL*3000;
    Timer::initializeQueuedEnergy(first,3000);
    assert(clock.ticks==3000UL*3000+rise);
}

static void energyLimits() {
    prepare(length,false);
    auto& first=*q.activateFront();
    auto& clock=Timer::stepClocks[FOR_QUEUE];
    auto enter=[&](uint16_t rate) {
        clock.ticks=uint32_t(rate)*rate;
        first.lookahead.setGridExit(clock.ticks);
        Timer::initializeQueuedEnergy(first,rate);
    };
    // At 10k the symmetric hump fits the 1/32 squared-speed threshold.
    // At 5k the same distance can profitably accelerate.
    enter(10000);
    assert(!clock.steps && clock.ticks==100000000);
    enter(5000);
    assert(clock.steps && clock.ticks==25000000+rise);
    // A lower pressure-limited rate still wins over the plateau.
    Printer::digitCompensation.scale=2048;
    enter(10000);
    assert(!clock.steps && clock.ticks==100000000-rise);
    Printer::digitCompensation.scale=0;
    overtravel=true;
    enter(10000);
    assert(Timer::queuedExitEnergy==100000000-length*rise && clock.ticks==100000000-rise);
    overtravel=false;

    prepare(length,false,2);
    auto& pair=*q.activateFront();
    Timer::initializeQueuedPath(pair);
    Timer::startQueuedEnergy(pair);
    for (unsigned i=1;i<length;++i) Timer::performMove<FOR_QUEUE>(&pair);
    pending=true;
    assert(Timer::performMove<FOR_QUEUE>(&pair)==1000);
    assert(!pair.stepsRemaining && !(pair.flags & FLAG_REPEAT_DONE));
    assert(q.active()==&pair && clock.ticks==length*rise);
    pending=false;
    Timer::finishQueuedSegment(pair,0);
    assert(q.active()==&pair && pair.stepsRemaining==length && (pair.flags & FLAG_REPEAT_DONE));
    assert(clock.ticks==(length+1)*rise);

    // Delay the last nominal E pulse past the exhausted X8 move.
    // Keep ownership, then transfer exactly once to the zero-E successor.
    prepare(8,true);
    auto& old=*q.activateFront();
    auto* next=q.following();
    assert(old.isEMove() && next && !next->isEMove());
    Timer::initializeQueuedPath(old);
    Timer::startQueuedEnergy(old);
    for (unsigned i=1;i<8;++i) Timer::performMove<FOR_QUEUE>(&old);
    pending=true;
    assert(Timer::performMove<FOR_QUEUE>(&old)==1000);
    assert(!old.stepsRemaining && q.active()==&old && q.count()==segments+1);
    assert(basePulses==1 && clock.ticks==8*rise);
    pending=false;
    Timer::finishQueuedSegment(old,0);
    assert(q.active()==next && q.count()==segments && next->stepsRemaining==8);
    assert(basePulses==1 && clock.ticks==9*rise);
    eJerk=2;
}

// Two positive, identical logical depositions use one physical slot.
// A pause at the midpoint brakes to rest precisely between the copies.
// Identical geometry and height must not revive the prepared observation.
static void repeatedObservation(bool pause) {
    auto& layer=Printer::senseOffsetMinimum;
    auto& control=Printer::senseOffsetControl;
    layer.beginSelection();
    Printer::pause.run=true;
    HAL::allowInterrupts();
    q.clear();
    basePulses=0;
    for (unsigned i=0;i<2;++i) q.publishTask(QueueTask::Pause);
    for (unsigned i=0;i<2;++i) {
        auto& m=q.writeSlot();
        m=segment();
        deposit(m,1);
        MotionPlanner::updateLookahead(q);
        m.joinFlags|=FLAG_JOIN_HOST;
        {
            InterruptProtectedBlock lock;
            assert(layer.publish(m,20,true,false,true,160));
        }
        const bool shared=q.storeRepeat();
        assert(shared==bool(i));
        if (!shared) q.publish(true);
        q.extendLookahead();
        assert(q.count()==3 && layer.minimumHeight()==0);
    }
    for (unsigned i=0;i<2;++i) {
        q.activateFront();
        q.retireFront();
        HAL::allowInterrupts();
    }
    auto& pair=*q.activateFront();
    Timer::initializeQueuedPath(pair);
    Timer::startQueuedEnergy(pair);
    for (unsigned i=0;i<length;++i) {
        if (i==2) {
            InterruptProtectedBlock lock;
            assert(basePulses==1 && layer.eligible(&pair,20,true,true));
            assert(control.beginObservationLocked() && control.prepareObservationLocked());
        }
        if (pause && i+1==length/2) Printer::pause.run=false;
        Timer::performMove<FOR_QUEUE>(&pair);
    }
    assert(q.count()==1 && q.active()==&pair && (pair.flags & FLAG_REPEAT_DONE));
    assert(pair.stepsRemaining==length && basePulses==1 && layer.continuesAtMinimum(&pair,20));
    assert((Timer::queuedRate==0)==pause);
    {
        InterruptProtectedBlock lock;
        assert(control.takeObservationLocked()==!pause && "repeat observation survived rest or lost continuity");
        assert(!control.takeObservationLocked());
    }
    if (pause) {
        assert(Timer::stepClocks[FOR_QUEUE].epochs==2);
        Printer::pause.run=true;
        Timer::startQueuedEnergy(pair);
    }
    for (unsigned i=0;i<length;++i) Timer::performMove<FOR_QUEUE>(&pair);
    assert(basePulses==2 && !q.count() && !q.active());
    HAL::allowInterrupts();
}

// Same travel in 12 short G1s. Sum armed nominal periods, excluding
// warmup, timer overhead and any UART starvation.
static void straight(bool grid,bool pack) {
    q.clear();
    for (unsigned i=0;i<2;++i) q.publishTask(QueueTask::Pause);
    for (unsigned i=0;i<12;++i) {
        auto& m=q.writeSlot();
        m=segment();
        MotionPlanner::updateLookahead(q);
        m.joinFlags|=FLAG_JOIN_HOST;
        if (!pack || !q.storeRepeat()) q.publish(true);
        if (grid) q.extendLookahead();
    }
    for (unsigned i=0;i<2;++i) {
        q.activateFront();
        q.retireFront();
        HAL::allowInterrupts();
    }
    auto& first=*q.activateFront();
    Timer::initializeQueuedPath(first);
    auto period=Timer::startQueuedEnergy(first);
    unsigned ticks=0, valleys=0, previous=0;
    bool falling=false;
    std::printf("12x16 grid=%d pack=%d joins",grid,pack);
    for (unsigned i=1;i<=192;++i) {
        const auto& clock=Timer::stepClocks[FOR_QUEUE];
        ticks+=period;
        if (grid) {
            const unsigned squared=std::min(i,192-i)*rise;
            const unsigned rate=unsigned(std::sqrt(double(squared)));
            assert(clock.ticks==squared && clock.peak==rate);
            assert(period==(32000000u+previous+rate-1)/(previous+rate));
        }
        if (falling && clock.peak>previous) ++valleys;
        if (clock.peak!=previous) falling=clock.peak<previous;
        previous=clock.peak;
        if (!(i%16)) std::printf(" %u",previous);
        assert(q.active());
        period=Timer::performMove<FOR_QUEUE>(q.active());
    }
    assert(!q.count() && !q.active());
    if (grid) assert(!valleys && ticks==1136218);
    else assert(valleys==9 && ticks==1506464);
    std::printf(" valleys=%u ticks=%u\n",valleys,ticks);
}

static void deepSupplyRise() {
    // At 1600 steps/s the increase saturates at 300. Check both edges of
    // the depth boundary and a window shortened by the step budget.
    ShortRun window{};
    window.count=8;
    window.rate=1600;
    constexpr uint8_t deep=MoveQueue::capacity-8;
    assert(window.nextRate(6400,deep-1,9000)==2200);
    assert(window.nextRate(6400,deep,9000)==1900);
    assert(window.nextRate(6400,MoveQueue::capacity-1,9000)==1900);
    assert(window.nextRate(3999,deep,9000)==1899);
    assert(window.nextRate(4000,deep,9000)==1900);
    assert(window.nextRate(4008,deep,9000)==1900);
    assert(window.nextRate(1000,deep,9000)==1600);
    assert(window.nextRate(0,deep,9000)==0);
    window.count=7;
    assert(window.nextRate(6400,deep,9000)==2200);

    // Independent wide arithmetic covers every possible prior estimate.
    window.count=8;
    for (uint32_t r=1;r<=31250;++r) {
        window.rate=uint16_t(r);
        const uint32_t cap=std::max(uint32_t(1),3*r/16);
        const uint32_t threshold=r+8*cap;
        for (auto sample : {r,r+1,threshold-1,threshold,threshold+8,uint32_t(31250)}) {
            if (sample>31250) continue;
            const auto update=(sample-r)/8;
            assert(window.nextRate(sample,deep,32000)==r+std::min(update,cap));
            assert(window.nextRate(sample,deep-1,32000)==r+update);
        }
    }
}

static void supplyWindows() {
    deepSupplyRise();
    q.clear();
    q.publishTask(QueueTask::Pause);
    auto record=[](unsigned n, uint32_t now) {
        auto move=segment(n);
        move.joinFlags=FLAG_JOIN_HOST;
        move.primaryAxis=X_AXIS;
        HAL::nowMs=now;
        MotionPlanner::recordSupply(move);
    };
    // Two 38-step moves cross the previous single-command cutoff.
    // The total over eight intervals including six 8-step moves is 124.
    record(8,UINT32_MAX-3);
    for (unsigned i=1;i<=8;++i) record(i%4 ? 8 : 38,UINT32_MAX-3+i);
    assert(supply.count==1 && supply.rate==15500);
    assert(supply.continues(X_AXIS,64,12) && !supply.continues(X_AXIS,65,12));
    assert(supply.windowStart==4 && supply.continues(X_AXIS,8,13));
    assert(supply.continues(X_AXIS,8,1004) && !supply.continues(X_AXIS,8,1005));
    assert(!supply.continues(Y_AXIS,8,5));
    // At 192 there is still room for the largest command. A full
    // 256-step sample in four ms must cap without wrapping.
    for (unsigned i=1;i<=3;++i) record(64,4+i);
    assert(supply.count==4 && supply.steps==192 && supply.rate==15500);
    record(64,8);
    assert(supply.count==1 && supply.rate==17468); // 15500 + (31250 - 15500) / 8
    // At 193 the old 257-step sequence now splits before overflow.
    for (unsigned n : {64,64,63}) record(n,9);
    record(2,12);
    assert(supply.count==1 && !supply.steps && supply.rate==19190);
    record(64,12);
    assert(supply.count==2 && supply.steps==64 && supply.rate==19190);
    record(65,12);
    assert(!supply.count && !supply.continues(X_AXIS,8,12));
    record(8,13);
    assert(supply.count==1 && !supply.rate && !supply.steps && supply.windowStart==13);
    record(38,13); // No elapsed time. Do not count staging as supply.
    assert(supply.count==1 && !supply.steps && !supply.rate);
    // Six intervals at 38 steps close in just 3 ms, too short to learn.
    for (unsigned i=1;i<=6;++i) record(38,13+(i+1)/2);
    assert(supply.count==1 && !supply.rate);
    for (unsigned i=1;i<=6;++i) record(38,16+i);
    assert(supply.count==1 && supply.rate==31250);
    record(65,22);
    assert(!supply.count);

    // Two fast arrivals are not a shortage if the reserved sample
    // meets the current ceiling. Keep the second as the time anchor.
    for (unsigned maximum : {303,438,439}) {
        record(8,0);
        auto next=segment(7,maximum);
        next.joinFlags=FLAG_JOIN_HOST;
        next.primaryAxis=X_AXIS;
        HAL::nowMs=14;
        MotionPlanner::recordSupply(next);
        assert(supply.count==1 && supply.windowStart==14 && !supply.steps);
        assert(supply.rate==(maximum>438 ? 500 : 0));
        record(65,15);
    }
    // A seed must be measurable. Slow starts use at most one eighth
    // of the normal horizon. Never apply a partial estimate at depth two.
    record(2,22);
    record(2,25);
    assert(supply.count==2 && supply.steps==2 && !supply.rate);
    record(65,25);
    record(2,25);
    record(2,29);
    assert(supply.count==1 && supply.rate==500);
    record(65,30);
    record(2,31);
    record(2,156);
    assert(supply.count==1 && supply.rate==16);
    record(65,157);
    record(2,158);
    record(2,284);
    assert(supply.count==2 && !supply.rate);
    record(65,285);
    q.publishTask(QueueTask::Pause);
    record(8,286);
    record(8,290);
    assert(supply.count==2 && !supply.rate);
    record(65,291);
    assert(!supply.count);

    // G1 409 in the mixed replay used to lose an active estimate just
    // because depth rose from 31 to 32. Keep continuity through 39.
    constexpr unsigned beforeDeep=MoveQueue::capacity-9;
    while (q.count()<beforeDeep) q.publishTask(QueueTask::Pause);
    for (unsigned i=0;i<9;++i) record(8,20+3*i);
    assert(supply.count==1 && supply.rate==2666);
    for (unsigned i=1;i<=8;++i) {
        q.publishTask(QueueTask::Pause);
        record(8,44+3*i);
        assert(supply.count && supply.rate==2666);
    }
    // A slow sample while the producer waits on a nearly full queue
    // must not lower its own ceiling. Still accept faster supply.
    for (unsigned i=1;i<=8;++i) record(8,68+6*i);
    assert(supply.count==1 && supply.rate==2666);
    for (unsigned i=1;i<=8;++i) record(8,116+2*i);
    assert(supply.count==1 && supply.rate==2832); // 2666 + (4000 - 2666) / 8

    // A ceiling already met retires the window.
    auto met=segment(8,2832);
    met.joinFlags=FLAG_JOIN_HOST;
    met.primaryAxis=X_AXIS;
    HAL::nowMs=135;
    MotionPlanner::recordSupply(met);
    assert(!supply.count);
    record(8,138);
    assert(!supply.count);
    // No rate yet: crossing into the reserve must also cancel a partially
    // collected window. Otherwise the steady L20 path gets extra lead changes.
    q.clear();
    while (q.count()<beforeDeep) q.publishTask(QueueTask::Pause);
    for (unsigned i=0;i<8;++i) record(8,140+3*i);
    assert(supply.count==8 && !supply.rate);
    q.publishTask(QueueTask::Pause);
    record(8,164);
    assert(!supply.count);
    q.clear();
    // The timer consumed the previous move before the next admission.
    // Learn the interval at zero depth too, across a clock wrap.
    record(2,UINT32_MAX-100);
    record(2,24);
    assert(supply.count==1 && supply.rate==16);
    assert(supply.ceiling(2,0)==14 && supply.ceiling(64,0)==448);
    assert(supply.ceiling(64,13)==448 && supply.ceiling(64,14)==512);
    assert(supply.ceiling(64,beforeDeep)==512 && supply.ceiling(64,beforeDeep+1)==576);
    assert(supply.rate==16 && supply.continues(X_AXIS,64,1024));
    record(64,1025);
    assert(supply.count==1 && supply.rate==0 && supply.steps==0);
    record(2,1151);
    assert(supply.count==2 && !supply.rate);
    record(65,1152);
    assert(!supply.count);

    // Two entries until the last interval. On a drain, keep both
    // intervals and seed on the exact mean limit, but not one ms later.
    for (unsigned elapsed : {250,251}) {
        q.publishTask(QueueTask::Pause);
        q.publishTask(QueueTask::Pause);
        record(16,0);
        record(17,130);
        assert(supply.count==2 && !supply.rate);
        q.clear();
        record(16,elapsed);
        if (elapsed==250) assert(supply.count==1 && supply.rate==132);
        else assert(supply.count==3 && !supply.rate);
        record(65,252);
    }
    // A complete slow window corrects the optimistic first pair while
    // there is still one entry left. Keep filtering at both neighbours,
    // on early closure after seven intervals and on recovery.
    for (unsigned depth : {0,1,2}) {
        for (unsigned steps : {8,28}) {
            q.clear();
            q.publishTask(QueueTask::Pause);
            record(8,0);
            record(8,10);
            assert(supply.count==1 && supply.rate==800);
            q.clear();
            while (q.count()<depth) q.publishTask(QueueTask::Pause);
            const unsigned length=steps==8 ? 8 : 7;
            for (unsigned i=1;i<=length;++i) record(steps,10+i*100);
            const unsigned sample=steps*10;
            const unsigned rate=depth==1 && length==8 ? sample : 800-(800-sample)/4;
            assert(supply.count==1 && !supply.steps && supply.rate==rate);
            for (unsigned i=1;i<=8;++i) record(8,10+length*100+i*10);
            assert(supply.rate==rate+(800-rate)/8);
            record(65,900);
            q.clear();
        }
    }
    // The existing 800 steps/s lose 100 to the reserve. Learn a
    // shortage immediately at equality, filter below it.
    for (unsigned maximum : {699,700}) {
        q.publishTask(QueueTask::Pause);
        record(8,0);
        record(8,10);
        for (unsigned i=1;i<8;++i) record(8,10+i*100);
        assert(supply.count==8 && supply.rate==800);
        auto last=segment(8,maximum);
        last.joinFlags=FLAG_JOIN_HOST;
        last.primaryAxis=X_AXIS;
        HAL::nowMs=810;
        MotionPlanner::recordSupply(last);
        assert(supply.count==1 && supply.rate==(maximum==700 ? 80 : 620));
        record(65,811);
        q.clear();
    }
    // A five-interval 200-step window can include waiting for prior Z
    // and travel moves. Do not start a slow estimate with ample reserve.
    for (unsigned depth : {13,14}) {
        while (q.count()<depth) q.publishTask(QueueTask::Pause);
        for (unsigned i=0;i<=5;++i) record(40,i*60);
        assert(supply.count==1 && !supply.steps);
        assert(supply.rate==(depth==13 ? 666 : 0));
        record(65,301);
        q.clear();
    }
    HAL::nowMs=0;
}

// Preloaded paths. Two protected placeholders are retired before the first
// step. Units are primary steps and seconds. Swapped chords have equal
// lengths so the scalar conversion does not change across a corner.
enum Path { Straight, Alternating, Mixed, Slow, Two, Four, RightAngle, SquareWave,
            Shallow, Zigzag, Diagonal };

static void reference(Path path) {
    q.clear();
    HAL::allowInterrupts();
    for (unsigned i=0;i<2;++i) q.publishTask(QueueTask::Pause);
    unsigned position[segments+1]={}, limit[segments+1]={};
    for (unsigned i=0;i<segments;++i) {
        const unsigned n=path==Two ? 2 : path==Four ? 4 : path==Alternating && i%2 ? 7 :
                         path==Mixed && (i+1)%13==0 ? 40 : 8;
        const unsigned rate=path==Slow && (i==9 || i==27) ? 3200 : 9600;
        const bool single=path==RightAngle || path==Shallow;
        const bool many=path==SquareWave || path==Zigzag;
        const bool exchange=single ? i>=segments/2 : many && i%2;
        const unsigned minor=path>=Shallow ? 7 : 0;
        auto& m=q.writeSlot();
        m=segment(n,rate);
        m.primaryAxis=exchange ? Y_AXIS : X_AXIS;
        m.dir=minor ? 51 : exchange ? 34 : 17;
        m.delta[m.primaryAxis]=n;
        m.delta[1-m.primaryAxis]=minor;
        m.lookahead.speedX=float(m.delta[X_AXIS]*rate)/(160*n);
        m.lookahead.speedY=float(m.delta[Y_AXIS]*rate)/(160*n);
        m.lookahead.distance=std::sqrt(float(n*n+minor*minor))/160;
        m.fullSpeed=m.lookahead.distance*rate/n;
        m.lookahead.invFullSpeed=1.f/m.fullSpeed;
        position[i+1]=position[i]+n;
        // |delta X|+|delta Y| = 2*(n-minor)/n of the primary rate
        // at a swap. XY budget is 10 mm/s * 160 steps/mm less 6 steps/s.
        if (i) {
            limit[i]=std::min(limit[i],rate);
            if (many || (single && i==segments/2))
                limit[i]=std::min(limit[i],1594*n/(2*(n-minor)));
        }
        if (i+1<segments) limit[i+1]=rate;
        MotionPlanner::updateLookahead(q);
        m.joinFlags|=FLAG_JOIN_HOST;
        q.publish(true);
        q.extendLookahead();
    }
    for (unsigned i=0;i<2;++i) { q.activateFront(); q.retireFront(); HAL::allowInterrupts(); }

    // Independent all-pairs envelope. Do not reuse the queue's reverse
    // recurrence or step clock. Every reachable energy must satisfy every
    // boundary, including the stationary start and end. Slow has two
    // entire segments at the lower rate, also between their endpoints.
    auto envelope=[&](unsigned step, unsigned first) {
        unsigned cap=9600*9600;
        for (unsigned j=first;j<=segments;++j) {
            const unsigned distance=step>position[j] ? step-position[j] : position[j]-step;
            cap=std::min(cap,limit[j]*limit[j]+rise*distance);
        }
        return cap;
    };
    if (path<RightAngle || path==Diagonal) {
        auto slot=q.readIndex();
        for (unsigned i=1;i<segments;++i,MoveQueue::nextIndex(slot)) {
            const auto& m=q.slot(slot);
            assert(m.joinFlags & FLAG_JOIN_GRID);
            assert(m.lookahead.gridExit()==envelope(position[i],i));
        }
    }

    auto& first=*q.activateFront();
    Timer::initializeQueuedPath(first);
    unsigned period=Timer::startQueuedEnergy(first);
    unsigned previous=0, root=0, ideal=0, step=0, end=1, losses=0;
    uint64_t ticks=0;
    double idealSeconds=0;
    while (q.count()) {
        auto* active=q.active();
        assert(active && period && end<=segments);
        auto& clock=Timer::stepClocks[FOR_QUEUE];
        ++step;
        unsigned bound=envelope(step,0);
        if (path==Slow && (end==10 || end==28)) bound=std::min(bound,3200u*3200);
        assert(clock.ticks<=bound && clock.ticks<=previous+rise && previous<=clock.ticks+rise);
        assert(clock.peak==unsigned(std::sqrt(double(clock.ticks))));
        assert(period==(32000000u+root+clock.peak-1)/(root+clock.peak));
        if (step==position[end]) {
            if (clock.ticks!=bound) ++losses;
            ++end;
        }
        idealSeconds+=2/(std::sqrt(double(ideal))+std::sqrt(double(bound)));
        ideal=bound;
        previous=clock.ticks;
        root=clock.peak;
        ticks+=period;
        period=Timer::performMove<FOR_QUEUE>(active);
    }
    assert(end==segments+1 && step==position[segments] && !Timer::queuedRate && !previous);
    if (path<RightAngle || path==Diagonal) assert(!losses);
    std::printf("reference %u, %u steps, %u exits below bound, ideal %.6f ms, actual %.6f ms\n",
                unsigned(path),step,losses,1000*idealSeconds,ticks/16000.);
}

#include "task0032-ramp.inc"

// Hold the primary geometry and depth fixed. Increasing requested time
// must not shorten a prepared interval for q >= 2. Compare adjacent
// binary32 inputs as well as the ideal affine interpolation.
static void shortMoveOrder() {
    static_assert(MOVE_CACHE_LOW==10 && LOW_TICKS_PER_MOVE==250000, "review pacing bounds");
    constexpr float T=LOW_TICKS_PER_MOVE;
    // The existing startup weights still exceed one below depth two.
    assert(paceShortMove(14000,0)==722000 && paceShortMove(14000,1)==368000);
    unsigned checks=0;
    for (uint8_t depth=2;depth<=MOVE_CACHE_LOW;++depth) {
        for (unsigned i=1;i<=LOW_TICKS_PER_MOVE;++i) {
            const float t=float(i);
            const float before=paceShortMove(std::nextafter(t,0.f),depth);
            const float at=paceShortMove(t,depth);
            const float after=paceShortMove(std::nextafter(t,T+1),depth);
            assert(before<=at && at<=after && at>=t);
            if (depth==2) assert(at==T);
            assert(paceShortMove(std::nextafter(t,0.f),depth-1)>=before);
            assert(paceShortMove(t,depth-1)>=at);
            const double exact=depth==MOVE_CACHE_LOW ? t : i+3.0*(T-i)/(depth+1);
            assert(std::fabs(at-exact)<=0.03125);
            ++checks;
        }
    }
    // Nominal durations of two adjacent binary G1 feed codes on RF1000.
    const float faster=paceShortMove(16495.9453125f,3);
    const float slower=paceShortMove(16495.947265625f,3);
    assert(faster<=slower && 16000000/int(faster/8)>=16000000/int(slower/8));
    std::printf("Short move order at depths 2..10: %u binary32 triples PASS\n",checks);
}

int main() {
    shortMoveOrder();
    rampDifferential();
    for (unsigned path=Straight;path<=Diagonal;++path) reference(Path(path));
    supplyWindows();
    straight(false,false);
    straight(true,false);
    straight(true,true);
    barriers();
    fractionalExtrusion();
    projectedEGrid();
    projectedJump();
    chords();
    creditLimits();
    retirement();
    repeatRetirement();
    fallingLimit();
    energyLimits();
    repeatedObservation(false);
    repeatedObservation(true);
    for (unsigned steps : {16u,32u,8u})
    for (unsigned copies=1;copies<=(steps==16 ? 2u : 1u);++copies)
    for (unsigned reason=0; reason<3; ++reason) {
        const bool fractional=steps==8;
        unsigned longest=0;
        const unsigned total=segments*steps*copies;
        for (unsigned cut=0;cut<total;++cut)
            longest=std::max(longest,replay(cut,reason,steps,fractional,copies));
        assert(longest>=3);
        std::printf("PASS X%u%s x%u reason %u, %u cuts, longest brake crosses %u joins\n",
                    steps,fractional ? "/E" : "",copies,reason,total,longest);
    }
}
