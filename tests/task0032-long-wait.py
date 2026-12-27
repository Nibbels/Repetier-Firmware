#!/usr/bin/env python3
"""Actual Timer1 compare/arm/queue-discard source with a host time/event model.

The host supplies registers, interrupt admission, periodic event arrivals and
physical slot completion. It does not emulate AVR instruction timing, pulse
GPIO or independent watchdog hardware. The linked replay separately covers
real Timer1 pulse execution and compare-tail costs.
"""
from pathlib import Path
import subprocess
import tempfile
import sys

root = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'Repetier'
hal = (root/'HAL.cpp').read_text()
executor = (root/'StepExecutor.cpp').read_text()
queue = (root/'MoveQueue.h').read_text()
motion = (root/'Motion.cpp').read_text()
motion_header = (root/'Motion.h').read_text()
commands = (root/'Commands.cpp').read_text()

def section(s, start, end):
    a=s.index(start)
    return s[a:s.index(end,a+len(start))]

vector = section(hal, 'static inline __attribute__((always_inline)) uint16_t setTimer(', '} // ISR(TIMER1_COMPA_vect)')+'}\n'
# Translate only the five exact AVR-only admission fragments. The host
# checks their state boundary; the linked image proves instruction timing.
# Entry and post-correction now have the same three opportunities.
# Check both locations before translating the two distinct host boundaries.
entry_gate = r'asm volatile("sei\n\tnop\n\tnop\n\tnop\n\tcli" ::: "memory");'
assert vector.count(entry_gate)==2
assert vector.index(entry_gate)==vector.index("asm volatile(")
assert vector.index("StepExecutor::serviceCorrectionBetweenSlots();") < vector.rindex(entry_gate) < vector.index("delay = remaining - 1U;")
assert vector.index('StepExecutor::stoppedBeforeFirstDirectSlot()') < vector.index(entry_gate) < vector.index('    uint32_t delay = 3000U;')
vector=vector.replace(entry_gate, 'entryOpportunity();', 1)
# Only compare A may run here. The linked CFG tests verify the two
# skips. This host fixture models the boundary with no pending E.
import hashlib
i=vector.index('    asm volatile(\n')
j=vector.index('    uint32_t delay = 3000U;',i)
assert hashlib.sha256(vector[i:j].encode()).hexdigest()=='e5edd7c0e082055c8e3a0d5577e07f3ed274374476336da34a951036c4269fbc'
assert i>vector.index('entryOpportunity();')
vector=vector[:i]+'    assert(!irq&&!(TIMSK1&_BV(OCIE1A))&&OCR1A==61000);\n'+vector[j:]
cmp_pre_gate = r'asm volatile("sei\n\tnop\n\tnop\n\tnop\n\tnop\n\tcli" ::: "memory");'
assert vector.count(cmp_pre_gate)==1
vector=vector.replace(cmp_pre_gate, 'cmpPreOpportunity();')
cmp_gate = entry_gate
assert vector.count(cmp_gate) == 1
vector=vector.replace(cmp_gate, 'cmpOpportunity();')
idle_gate = r'asm volatile("sei\n\tnop\n\tnop\n\tcli" ::: "memory");'
assert vector.count(idle_gate) == 1
assert vector.index('if (!PrintLine::hasActiveQueuedMove())') < vector.index(idle_gate) < vector.index('StepExecutor::stepSlowedZCompensation();')
vector = vector.replace(idle_gate, 'idleOpportunity();')
idle_return_gate = r'asm volatile("sei\n\tnop\n\tnop\n\tnop\n\tnop\n\tnop\n\tcli" ::: "memory");'
assert vector.count(idle_return_gate) == 1
assert vector.index('StepExecutor::stepSlowedZCompensation();') < vector.index(idle_return_gate) < vector.index('cmpWait = StepExecutor::needCmpWait();')
vector = vector.replace(idle_return_gate, 'idleReturnOpportunity();')
assert 'asm volatile' not in vector
normal_dispatch = section(vector, '    uint32_t delay = 3000U;', '    // One final compare commit')
actual = '\n'.join([
    section(queue,'class MoveQueue {','inline const MoveQueue&'),
    'MoveQueue PrintLine::queue; PrintLine PrintLine::direct;',
    section(motion,'void PrintLine::stopDirectMove()', 'void PrintLine::publishWarmup()'),
    section(queue,'inline uint8_t PrintLine::queuedMoveCount()', 'inline void PrintLine::queueTask('),
    section(executor,'bool StepExecutor::queuedMotionMoving()', '// Every caller has a fixed XY axis'),
    section(executor,'static bool queuedBrakeRequested()', 'PrintLine* StepExecutor::readyQueuedSuccessor()'),
    'static uint32_t queuedEnergyPeriod(uint16_t d);',
    section(executor,'uint32_t StepExecutor::startQueuedEnergy(', '// Isolate completion from step scheduling.'),
    section(executor,'static inline bool pendingNominalExtrusionLocked()', '/**'),
    section(executor,'long StepExecutor::performQueueMove()', '// A pause/direct-owner admission'),
    section(executor,'void StepExecutor::initializeQueuedPath(', 'uint32_t StepExecutor::finishQueuedSegment('),
    vector,
    section(motion,'bool PrintLine::waitForFreeLine(', '} // waitForFreeLine')+'}',
    section(commands,'bool Commands::serviceTemperatureTick()', 'static void serviceThermalEmergency()'),
    section(commands,'void Commands::checkForPeriodicalActions(', '} // checkForPeriodicalActions')+'}',
])

harness=r'''
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "PreparedQueuedProfile.h"
#include "ExactQueuedPeriod.h"
#include "PreparedDirectProfile.h"
#include "QueueTask.h"
#include "PrintJob.h"
#include "ComparePhaseClock.h"
#define FOR_DIRECT 0
#define FOR_QUEUE 1
#define FLAG_QUEUE_TASK 8
#define FLAG_SCAN_PATH FLAG_QUEUE_TASK
''' + section(motion_header,'enum DirectMovePhase : char {','\n\nenum class GuardedStop') + r'''
constexpr uint8_t Y_AXIS=1;
#define _BV(b) (1U<<(b))
#define OCIE1A 1
#define OCF1A 1
#define cbi(reg,b) ((reg)&=~_BV(b))
#define sbi(reg,b) ((reg)|=_BV(b))
#define ISR(name) void name()
static uint16_t OCR1A=3000, TCNT1=0;
static uint8_t TIMSK1=2,TIFR1=0;
static bool irq=true,expire=false,retreat=false;
static uint64_t now=0,lastEdge=0;
static unsigned pulses=0,entryVisits=0,cmpServices=0,cmpPreAdmissions=0,cmpAdmissions=0,directCalls=0,thermalCalls=0;
static unsigned scans=0,dms=0,features=0,compensations=0,keepalives=0,uiCalls=0;
static unsigned emergencyVisits=0;
static uint64_t tempAt=0,scanAt=0,featureAt=0,cmpAt=0;
static uint32_t correction=0;
static bool pumpVectors=false;
static bool releaseJog=false;
static unsigned directAdmissions=0;
class InterruptProtectedBlock {bool saved=irq;public:InterruptProtectedBlock(){irq=false;}~InterruptProtectedBlock(){irq=saved;}};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
#include "PressureFeatures.h"
// This X-only timer fixture supplies no deposition/learning authority.
SenseOffsetService beginSenseOffsetService(uint32_t){return {0,false};}
void finishSenseOffsetService(const SenseOffsetService& before,uint32_t,uint8_t events){
    assert(!before.eligible&&!before.positiveSteps&&!events);
}
struct HAL {
    static void forbidInterrupts(){irq=false;} static void allowInterrupts(){irq=true;}
    static void discardMotionWaitLocked();
    static uint16_t integerSqrt(int32_t n){return uint16_t(std::sqrt(double(n))+.5);}
    static uint32_t timeInMilliseconds(){return uint32_t(now/16000);}
    static bool tick(uint64_t& prev,uint32_t period){if(now-prev<period)return false;prev=now;return true;}
    static bool takeScanTick(){return tick(scanAt,160000);}
    static bool takeCompensationTick(){return tick(cmpAt,160000);}
    static bool takeTemperatureTick(){return tick(tempAt,1600000);}
    static bool serialByteAvailable(){return false;}
    static bool temperatureTickPending(){return now-tempAt>=1600000;}
    static bool takeFeatureTick(){return tick(featureAt,800000);}
};
struct ZMotion {
    int32_t nominalStepsLocked()const{return 0;}
    static ComparePhaseClock clock;
    static void accountCompare(uint16_t t){clock.onCompare(t);}
    static void observeTopWrite(){clock.afterTopWrite(TIFR1&_BV(OCF1A));}
};
ComparePhaseClock ZMotion::clock;
namespace Calibration { struct { unsigned conversionMode(uint32_t) const {return 0;} } scanPressure; }
#include "StartLine.h"
namespace Printer {
    SenseOffsetControl senseOffsetControl{180};
    ZMotion zMotion;
    StartLine startLine; // no active prime in this long-wait fixture
    PrintJob printJob;
    bool panelJogActive(){return false;}
    void servicePanelJog(){assert(false);}

    struct Pause {enum class Destination{InPlace,Park};bool running=true;
        bool allowsQueueAdvance(){return running;}void request(Destination){running=false;}}pause;
    struct {void cancel(){}}idleStatus;
    struct {void onIdleTick(){}bool nominalDebtLocked()const{return false;}bool blocked()const{return false;}}extrusionOutput;
    struct {uint16_t scale=0;uint16_t intervalScale(){return scale;}}digitCompensation;
    struct {uint8_t service(uint32_t,unsigned mode){assert(mode==0);++dms;return 0;}}strainGauge;
    void enableCMPnow(){}void disableCMPnow(){}void enableSenseOffsetnow(){}
    void latchMotionFault(){assert(false);}
}
using PrintPause=Printer::Pause;
class MoveQueue;
struct PrintLine {
    uint8_t joinFlags=0;
    bool isEPositiveMove()const{return false;}
    bool isXOrYMove()const{return true;}
    bool isZMove()const{return false;}
    uint8_t flags=0, primaryAxis=0;int32_t stepsRemaining=0,delta[4]={};float fullSpeed=0;
    struct {uint16_t vMax=1,vStart=0,vEnd=0;}stepProfile;
    struct {uint32_t accelerationPrim=62;}lookahead;
    volatile char task=0;
    bool isBlocked(){return flags&128;}bool isWarmUp(){return flags&1;}bool isNoMove(){return stepsRemaining==0;}
    uint8_t getWaitForXLinesFilled(){return primaryAxis;}
    QueueTask queueTaskId(){return static_cast<QueueTask>(task);}void setQueueTaskId(QueueTask t){task=static_cast<char>(t);}
''' + section(motion_header,'    static bool directStopping(char phase)', '    uint8_t primaryAxis;') + r'''
    void fixStartAndEndSpeed(){};
    static MoveQueue queue; static PrintLine direct;
    static void stopDirectMove();
''' + section(motion_header,'    static bool directMoveActive()', '    static bool mechanicalRetreatActive()') + section(motion_header,'    static bool hasStoppableDirectMove()', '    inline void setStartSpeedFixed') + r'''
    static bool mechanicalRetreatActive(){return retreat;}
    static uint8_t queuedMoveCount();static bool hasLines(){return queuedMoveCount()!=0;}
    static bool hasActiveQueuedMove();static void discardQueuedMoves();
    static bool waitForFreeLine();
};
constexpr int FLAG_JOIN_EXTRUDING=8;
#include "SenseOffsetMinimum.h"
namespace Printer {FirstModelLayer senseOffsetMinimum;}
struct StepExecutor {
    enum class DirectionOwner:int8_t{None,Direct=-1,Queued=1};
    struct StepClock{uint32_t ticks=0,steps=0;uint16_t peak=0;uint8_t epochs=0;
        void start(uint16_t rate){ticks=steps=0;peak=rate;epochs=0;}};
    struct StepErrors{void start(int32_t){}};
    static StepClock stepClocks[2];static StepErrors stepErrors[2];
    static DirectionOwner directionOwner;static uint16_t queuedRate,queuedCadenceScale,queuedCadencePeriod;
    static uint32_t queuedExitEnergy,stepIntervalTicks;static int32_t queuedPrimarySteps;static float nominalFeedrate_;
    static bool queuedMotionMoving(),suspendQueuedEnergy(),stoppedBeforeFirstDirectSlot();
    static uint32_t startQueuedEnergy(PrintLine&),initializeQueuedEnergy(PrintLine&,uint16_t);
    static uint32_t queuedNextBoundary(const PrintLine&,uint32_t),queuedRestPeriod(const PrintLine&,uint16_t),armQueuedEnergy(PrintLine&);
    static uint32_t reserveQueuedExit(PrintLine&){return 0;}
    static void updateAdvanceSteps(PrintLine&,uint16_t){}static bool enableSteppers(PrintLine&){return true;}
    static void adjustDirections(PrintLine&){}static void initializeQueuedPath(PrintLine&);
    static uint32_t finishQueuedSegment(PrintLine&,uint16_t){assert(false);return 0;} // X-only completed-slot shim retires immediately
    static long performQueueMove();template<uint8_t owner>static long performMove(PrintLine*);
    // Running unguarded direct move. Execute the real first-slot stop
    // check. Count passage to slot work and stub completion and GPIO.
    static void finishMove(PrintLine& move,bool queued){
        assert(!queued && irq && &move==&PrintLine::direct);
        move.task=DIRECT_IDLE;
    }
    static long performDirectMove(){
        ++directCalls;directionOwner=DirectionOwner::Direct;
        PrintLine* move=&PrintLine::direct;
        constexpr bool forQueue=false;
''' + section(executor,'    const bool scan = !forQueue', '    constexpr bool energyQueued') + section(executor,'    // Retain a real nested IRQ admission window', '    // Exactly one physical slot') + r'''
        ++directAdmissions;
        move->task=DIRECT_IDLE;
        return 1000;
    }
    static uint32_t correctionDeadline(){return correction;}
    static void serviceCorrectionBetweenSlots(){++cmpServices;}
    static void stepSlowedZCompensation(){}static bool needCmpWait(){return false;}
};
StepExecutor::StepClock StepExecutor::stepClocks[2];StepExecutor::StepErrors StepExecutor::stepErrors[2];
StepExecutor::DirectionOwner StepExecutor::directionOwner=StepExecutor::DirectionOwner::None;
uint16_t StepExecutor::queuedRate=0,StepExecutor::queuedCadenceScale=0,StepExecutor::queuedCadencePeriod=0;
uint32_t StepExecutor::queuedExitEnergy=0,StepExecutor::stepIntervalTicks=0;int32_t StepExecutor::queuedPrimarySteps=0;float StepExecutor::nominalFeedrate_=0;
void expirePendingHeaterLease(){if(expire){Printer::printJob.beginThermalEmergency();}}
void entryOpportunity(){
    assert(!irq&&!(TIMSK1&_BV(OCIE1A))&&OCR1A==61000);
    ++entryVisits;
    if(releaseJog){
        // Model the braking edge in PWM fastAction(), before CMP.
        assert(!cmpServices&&!cmpPreAdmissions&&PrintLine::hasStoppableDirectMove());
        PrintLine::stopDirectMove();
        releaseJog=false;
    }
}
void idleReturnOpportunity(){assert(!irq&&!(TIMSK1&_BV(OCIE1A))&&OCR1A==61000);}
void idleOpportunity(){assert(!irq&&!(TIMSK1&_BV(OCIE1A))&&OCR1A==61000);}
void cmpPreOpportunity(){assert(!irq&&!(TIMSK1&_BV(OCIE1A))&&OCR1A==61000);assert(cmpServices==cmpAdmissions&&cmpServices==cmpPreAdmissions);++cmpPreAdmissions;}
void cmpOpportunity(){assert(!irq&&!(TIMSK1&_BV(OCIE1A))&&OCR1A==61000);assert(cmpServices==cmpAdmissions+1&&cmpServices==cmpPreAdmissions);++cmpAdmissions;}
enum FirmwareState{NotBusy,Processing,WaitHeater,Paused};using millis_t=uint32_t;
struct GCodeInput {
    static void keepAlive(FirmwareState){++keepalives;}
    static void serviceEmergencyInput(){assert(irq);++emergencyVisits;}
    static void readFromSerial(){assert(false);}
};
struct Extruder{static void manageTemperatures(){++thermalCalls;}};
struct {bool needsFastKeyService(uint32_t) const { return true; }void slowAction(){++uiCalls;}void refreshEmergencyPage(){}void serviceDisplay(){}}uid;
struct Commands{static bool serviceTemperatureTick();static void serviceStrainGauge();static void checkForPeriodicalActions(FirmwareState);static void printTemperatures(){}};
void recalculateZCompensation(){++compensations;}void loopFeatures(){++features;}
void handleScanWorkTasks(bool due){scans+=due;}void serviceThermalEmergency(){}
static void tickVector();
bool serviceTransportFailure(){if(pumpVectors)tickVector();return Printer::printJob.emergencyLocked();}
#include "actual.inc"

// The actual normal/continuation dispatch, independently of the real
// energy/motion simulation above. No dispatch owner changes during the
// idle CMP transaction. The oracle describes the observable action order,
// not the candidate's branch arrangement.
namespace dispatch_probe {
struct State {bool active, direct, blocked, braking, running, hasLines, moving, cmpWait;};
static State state;
static unsigned events;
static void record(unsigned code){events=events*16+code;}
namespace Printer {
    struct {bool machineFaulted() const{return state.blocked;} bool stopBraking() const{return state.braking;}}printJob;
    struct {bool allowsQueueAdvance() const{return state.running;}}pause;
    struct {void onIdleTick(){record(6);}}extrusionOutput;
}
struct PrintLine {
    static bool hasActiveQueuedMove(){return state.active;}
    static bool directMoveActive(){return state.direct;}
    static bool hasLines(){return state.hasLines;}
};
struct StepExecutor {
    static bool queuedMotionMoving(){return state.active&&state.moving;}
    static void stepSlowedZCompensation(){record(1);}
    static bool needCmpWait(){record(2);return state.cmpWait;}
    static long performQueueMove(){record(3);return 1234;}
    static void suspendQueuedEnergy(){record(4);}
    static long performDirectMove(){record(5);return 4321;}
    static void serviceCorrectionBetweenSlots(){record(7);}
};
static void idleOpportunity(){record(10);}
static void idleReturnOpportunity(){record(11);}
static void cmpPreOpportunity(){record(9);}
static void cmpOpportunity(){record(8);}
static uint32_t dispatch(uint32_t remaining){
#include "dispatch.inc"
    return delay;
}
static void test(){
    unsigned count=0;
    for(unsigned bits=0;bits<256;++bits){
        state={bool(bits&1),bool(bits&2),bool(bits&4),bool(bits&8),bool(bits&16),
               bool(bits&32),bool(bits&64),bool(bits&128)};
        for(uint32_t remaining:{0u,1u,65535u,640000000u}){
            unsigned expected=0;
            uint32_t period=3000;
            if(remaining){expected=0x978;period=remaining-1;}
            else {
                const bool idleCorrection=!state.active&&!state.direct;
                if(idleCorrection)expected=0xa1b2;
                if(!(idleCorrection&&state.cmpWait)){
                    if(!state.blocked&&state.active&&state.moving&&
                       (state.braking||state.direct||!state.running)){
                        expected=expected*16+3;period=1234;
                    }else if(state.direct){expected=expected*256+0x45;period=4321;}
                    else if(state.hasLines&&!state.braking&&state.running){
                        expected=expected*16+3;period=1234;
                    }else expected=expected*256+0x46;
                }
            }
            events=0;
            assert(dispatch(remaining)==period&&events==expected);
            ++count;
        }
    }
    assert(count==1024);
    std::printf("Actual Timer1 owner dispatch: %u action-order/period cases PASS\n",count);
}
}

// Physical slot boundary supplied by the host. Execute the real production
// arm/re-arm calculations above, but do not claim actual GPIO instruction timing.
template<uint8_t owner>long StepExecutor::performMove(PrintLine* m){
    static_assert(owner==FOR_QUEUE,"queue only");
    assert(m->stepsRemaining>0);
    auto& clock=stepClocks[FOR_QUEUE];
    assert(!pulses || now-lastEdge>=stepIntervalTicks);
    lastEdge=now;++pulses;--m->stepsRemaining;
    queuedRate=clock.peak;
    if(!m->stepsRemaining){queuedRate=0;PrintLine::queue.retireFront();return 1000;}
    if(!queuedRate&&queuedBrakeRequested()){clock.epochs=2;return 1000;}
    return armQueuedEnergy(*m);
}
static bool sticky=false;
static void tickVector(){
    assert(TIMSK1&_BV(OCIE1A));
    now+=uint32_t(OCR1A)+1;
    // Sticky old compare means no fictitious credit. The model still
    // advances actual time, deliberately conservative versus scheduler.
    TCNT1=0;TIFR1=sticky?_BV(OCF1A):0;sticky=false;
    irq=false;TIMER1_COMPA_vect();irq=true;
    assert(stepperWait>=0&&stepperWait<=640000001L);
}
static void pump(){tickVector();Commands::checkForPeriodicalActions(Processing);}
static void reset(uint16_t scale,uint8_t count=1){
    irq=true;expire=retreat=false;now=lastEdge=0;OCR1A=3000;TCNT1=0;TIMSK1=2;TIFR1=0;
    pulses=entryVisits=cmpServices=cmpPreAdmissions=cmpAdmissions=directCalls=thermalCalls=scans=dms=features=compensations=keepalives=uiCalls=0;
    tempAt=scanAt=featureAt=cmpAt=0;correction=0;sticky=false;pumpVectors=false;
    Printer::printJob=PrintJob{};Printer::printJob.admitPrintMotion();Printer::pause.running=true;
    Printer::digitCompensation.scale=scale;PrintLine::direct={};
    releaseJog=false;directAdmissions=0;
    PrintLine::discardQueuedMoves();StepExecutor::directionOwner=StepExecutor::DirectionOwner::None;
    StepExecutor::queuedRate=0;StepExecutor::stepClocks[FOR_QUEUE]={};
    for(uint8_t i=0;i<count;++i){auto& m=PrintLine::queue.writeSlot();m={};m.delta[0]=m.stepsRemaining=3;PrintLine::queue.publish(true);}
    pump();assert(!pulses&&stepperWait>0);
    assert(StepExecutor::stepIntervalTicks==(scale?640000000UL:32000000UL));
}
int main(){
    dispatch_probe::test();
    // Execute the actual arm routine on either side of the split.
    // A continuation stays on the slow path even with a short remainder.
    for(unsigned delay:{512U,1234U,2999U,3000U,3001U}){
        for(bool continuation:{false,true})for(bool pending:{false,true}){
            for(unsigned phase:{0U,delay-161,delay-160,delay-159,delay-128,delay,delay+1}){
                stepperWait=0; TCNT1=uint16_t(phase); TIFR1=pending?_BV(OCF1A):0;
                setMotionTimer(delay,continuation);
                const unsigned earliest=phase+((delay<3000&&!continuation)?160:128);
                assert(OCR1A==(delay<earliest?earliest:delay));
                assert(stepperWait==(pending?long(delay+1):0L));
            }
        }
    }
    TIFR1=0; TCNT1=0; stepperWait=0; irq=true; ZMotion::clock=ComparePhaseClock{};
    unsigned totalVectors=0;
    // Full 40 s waits (three consecutive slots), with independently
    // scheduled foreground visits and real remainder arithmetic.
    for(uint16_t scale:{uint16_t(0),uint16_t(20480)}){
        reset(scale);const uint64_t first=now;unsigned calls=0;
        while(PrintLine::hasLines()){
            if(calls%997==0)sticky=true;
            if(calls%613==0)correction=3000;else correction=0;
            pump();assert(++calls<100000);
        }
        assert(pulses==3&&lastEdge-first>=uint64_t(scale?640000000UL:16000000UL)*3);
        assert(thermalCalls>0&&compensations>0&&scans>0&&dms>0&&features>0&&keepalives>0&&uiCalls>0);
        assert(entryVisits==calls+1&&cmpServices>0&&cmpAdmissions==cmpServices&&cmpPreAdmissions==cmpServices);totalVectors+=calls;
    }
    for(unsigned at:{0U,1U,9731U,19529U}){
        reset(20480);for(unsigned i=0;i<at;++i)pump();assert(!pulses);
        const auto prefix=PrintLine::queue.active()->stepsRemaining;
        Printer::pause.running=false;
        pump();assert(!pulses&&stepperWait==0&&StepExecutor::stepClocks[FOR_QUEUE].epochs==2);
        assert(PrintLine::queue.active()->stepsRemaining==prefix);
        Printer::pause.running=true;pump();assert(!pulses&&stepperWait>0);
        const uint64_t rearm=now;
        unsigned limit=0;
        while(!pulses){pump();assert(++limit<25000);}
        assert(now-rearm>=640000000UL);
    }
    // Foreground finishes the stationary stop before the next compare.
    // Without the discard fix, a later direct owner inherits the old wait.
    for(unsigned at:{0U,1U,9731U,19529U}){
        reset(20480);for(unsigned i=0;i<at;++i)pump();assert(!pulses);
        assert(Printer::printJob.beginStop());
        assert(!StepExecutor::queuedMotionMoving());
        assert(Printer::printJob.finishStop(HAL::timeInMilliseconds()));
        PrintLine::discardQueuedMoves();assert(!PrintLine::hasLines()&&stepperWait==0);
        PrintLine::direct.task=DIRECT_RUNNING;pump();assert(directCalls==1&&!pulses);
    }
    // Exercise actual wait discard and Timer1 dispatch. The linked test
    // separately exercises physical pulses.
    for(unsigned bits=0;bits<32;++bits){
        reset(0);PrintLine::discardQueuedMoves();
        PrintLine::direct.task=(bits&1)?((bits&16)?DIRECT_RUNNING_STOPPABLE_STOPPING:DIRECT_RUNNING_STOPPING):DIRECT_RUNNING;
        PrintLine::direct.flags=(bits&2)?FLAG_SCAN_PATH:0;
        StepExecutor::stepClocks[FOR_DIRECT].steps=(bits&4)?1:0;
        StepExecutor::directionOwner=(bits&8)?StepExecutor::DirectionOwner::Queued:StepExecutor::DirectionOwner::Direct;
        OCR1A=32768;stepperWait=32000000-32768;
        const bool discard=(bits&15)==1;
        const auto before=pulses;
        pump();assert(pulses==before);
        if(discard)assert(directCalls==1 && stepperWait==0 && !PrintLine::directMoveActive());
        else assert(!directCalls && stepperWait>0 && PrintLine::directMoveActive());
    }
    std::puts("32 stationary direct cancellation / moving, scan and queue exclusion dispatch cases PASS");
    // PWM requests a stop after Timer1 inspected the phase. The current
    // compare remains service-only. The next one must cancel a stationary
    // first slot, whether the previous continuation exhausted the wait or
    // not. A moving or unreleased arm retains its original deadline.
    for(unsigned period:{70000U,100000U})for(bool moving:{false,true})for(bool stop:{false,true}){
        reset(0);PrintLine::discardQueuedMoves();
        auto& move=PrintLine::direct;
        move.task=DIRECT_RUNNING_STOPPABLE;move.stepsRemaining=3;
        StepExecutor::directionOwner=StepExecutor::DirectionOwner::Direct;
        StepExecutor::stepClocks[FOR_DIRECT].steps=moving;
        const auto start=now;
        setMotionTimer(period);
        assert(OCR1A==32768&&stepperWait==long(period)-32768);
        releaseJog=stop;
        tickVector();
        assert(!releaseJog&&!directCalls&&!directAdmissions&&!pulses&&cmpServices==1);
        assert(move.task==(stop?DIRECT_RUNNING_STOPPABLE_STOPPING:DIRECT_RUNNING_STOPPABLE));
        assert(move.stepsRemaining==3&&StepExecutor::stepClocks[FOR_DIRECT].steps==moving);
        const bool last=period==70000;
        assert(OCR1A==(last?37231:32768)&&stepperWait==(last?0:34463));
        tickVector();
        if(stop&&!moving){
            assert(directCalls==1&&!directAdmissions&&!PrintLine::directMoveActive()&&!stepperWait);
        }else{
            if(!last){
                assert(!directCalls&&!directAdmissions&&cmpServices==2&&OCR1A==34462&&!stepperWait);
                tickVector();
            }
            assert(now-start==period+1U&&directCalls==1&&directAdmissions==1&&!stepperWait);
        }
    }
    std::puts("8 PWM jog releases and controls at Timer1 entry during a split wait PASS");
    // Positive boundary retains its already admitted slot before braking.
    reset(0);unsigned limit=0;
    while(!pulses){pump();assert(++limit<2000);}
    assert(StepExecutor::queuedMotionMoving());
    const auto left=PrintLine::queue.active()->stepsRemaining;
    assert(Printer::printJob.beginStop());
    pump();assert(pulses==1&&stepperWait>0&&PrintLine::queue.active()->stepsRemaining==left);
    limit=0;while(StepExecutor::queuedMotionMoving()){pump();assert(++limit<3000);}
    assert(pulses<=3);
    PrintLine::discardQueuedMoves();assert(!stepperWait);
    // Terminal and mechanical fences precede all service or pulse work.
    reset(20480);expire=true;const auto before=entryVisits;tickVector();
    assert(!(TIMSK1&_BV(OCIE1A))&&!pulses&&entryVisits==before&&Printer::printJob.emergencyLocked());
    reset(20480);Printer::printJob.beginMechanicalStop();const auto prior=entryVisits;tickVector();
    assert(!pulses&&!stepperWait&&OCR1A==3000&&entryVisits==prior);
    // One free entry suffices, but never overrides either admission fence.
    reset(20480,MoveQueue::capacity-1);
    const auto beforeFree=emergencyVisits;
    assert(PrintLine::waitForFreeLine());
    const auto savedJob=Printer::printJob;
    assert(Printer::printJob.beginMechanicalStop());
    assert(!PrintLine::waitForFreeLine());
    Printer::printJob=savedJob;
    assert(Printer::printJob.beginStop());
    assert(!PrintLine::waitForFreeLine()&&emergencyVisits==beforeFree);
    // Actual queue-full foreground wait must call the periodic pump; model
    // compare progress on each serviceTransportFailure check in that pump.
    reset(20480,MoveQueue::capacity);pumpVectors=true;
    const auto beforeWait=emergencyVisits;
    assert(PrintLine::waitForFreeLine());pumpVectors=false;
    assert(emergencyVisits>beforeWait);
    assert(PrintLine::queue.count()<MoveQueue::capacity&&pulses>=3&&thermalCalls&&dms&&features&&scans&&compensations);
    std::printf("Actual Timer1 long-wait source + host event model: %u uninterrupted vectors; 40 s consecutive slots, pause/rearm, stationary and moving stop, thermal/mechanical fences, queue-full foreground services PASS\n",totalVectors);
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d);(p/'actual.inc').write_text(actual);(p/'dispatch.inc').write_text(normal_dispatch);(p/'long.cpp').write_text(harness)
    exe=p/'long'
    subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(root),str(p/'long.cpp'),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=30)
