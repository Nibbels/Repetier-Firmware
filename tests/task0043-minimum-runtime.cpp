// Installed publication/activation/lifecycle fragments and actual owners.
// Device outcomes and prepared slots are supplied; full queue execution is
// retained in first-model, and physical Z/ADC reset in minimum-reset.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
constexpr uint8_t FOR_QUEUE=1;
#include "QueueTask.h"
#include "minimum-slot-flags.inc"
static bool directActive=false;
struct PrintLine {
    uint8_t flags=0,joinFlags=0,dir=153,primaryAxis=X_AXIS;
    int32_t delta[4]{20,0,0,3},stepsRemaining=20;
    float fullSpeed=12;
    QueueTask task=QueueTask::None;
    QueueTask queueTaskId()const{return task;}
    static bool directMoveActive(){assert(!interruptsEnabled);return directActive;}
#include "minimum-slot-methods.inc"
};
#include "SenseOffsetMinimum.h"
#include "SenseOffsetControl.h"

namespace Printer {
FirstModelLayer senseOffsetMinimum;
SenseOffsetControl senseOffsetControl{180};
bool homed=true,injectedFault=false,toolHome=false;
float calibration=1280;
unsigned calibrationReads=0;
bool areAxisHomed(){assert(!interruptsEnabled);return homed;}
bool toolHomingRequired(){assert(!interruptsEnabled);return toolHome;}
float stepsPerMm(uint8_t axis){assert(interruptsEnabled&&axis==Z_AXIS);++calibrationReads;return calibration;}
struct Z {
    bool compensation=true,overtravel=false;
    int32_t nominal=0;
    bool compensationEnabled(){assert(!interruptsEnabled);return compensation;}
    bool hasQueuedOvertravel(){assert(!interruptsEnabled);return overtravel;}
    int32_t nominalStepsLocked(){assert(!interruptsEnabled);return nominal;}
    void disableCompensationLocked(){
        assert(!interruptsEnabled&&senseOffsetMinimum.minimumHeight()==INT32_MIN);
        compensation=false;
    }
}zMotion;
struct XY {bool overtravel=false;bool hasQueuedOvertravel(){assert(!interruptsEnabled);return overtravel;}}xyMotion;
struct Pause {bool ready=true;bool allowsQueueAdvance(){assert(!interruptsEnabled);return ready;}}pause;
struct Job {bool blocked=false;bool machineFaulted() { return injectedFault; } bool commandsBlocked(){assert(!interruptsEnabled);return blocked;}}printJob;
struct Output {bool inhibited=false;bool blocked(){assert(!interruptsEnabled);return inhibited;}}extrusionOutput;
struct Cartesian {int32_t z=0;int32_t lastQueuedSteps(uint8_t axis){assert(!interruptsEnabled&&axis==Z_AXIS);return z;}}cartesianPlanner;
struct Prime {bool running=false;bool active(){return running;}}startLine;
struct Ecmp {float ratio=1;void publishRatio(float value){assert(!interruptsEnabled);ratio=value;}}extrusionCompensation;
struct Offset {int32_t effectiveSteps(){assert(!interruptsEnabled);return 0;}}zOffset;
void beginSenseOffsetSelection();
void loseSenseOffsetReferenceLocked();
}
#include "minimum-lifecycle.inc"

static unsigned directions=0;
static int32_t expectedMinimum=INT32_MIN;
struct ErrorState {int32_t count=0;void start(int32_t value){count=value;}}stepErrors[2];
struct StepExecutor {
    enum class DirectionOwner {Queued,Direct};
    static DirectionOwner directionOwner;
    static int32_t queuedPrimarySteps;
    static float nominalFeedrate_;
    static void initializeQueuedPath(PrintLine&);
    static void adjustDirections(PrintLine&){
        assert(interruptsEnabled);
        assert(Printer::senseOffsetMinimum.minimumHeight()==expectedMinimum
               &&"actual activation missed the executed minimum, including a one-step slot");
        ++directions;
    }
};
StepExecutor::DirectionOwner StepExecutor::directionOwner=StepExecutor::DirectionOwner::Direct;
int32_t StepExecutor::queuedPrimarySteps=0;
float StepExecutor::nominalFeedrate_=0;
#include "minimum-activation.inc"

static void reset() {
    assert(interruptsEnabled);
    Printer::senseOffsetMinimum=FirstModelLayer{};
    Printer::homed=true;Printer::injectedFault=Printer::toolHome=directActive=false;
    Printer::calibration=1280;Printer::calibrationReads=0;
    Printer::zMotion={};Printer::xyMotion={};Printer::pause={};
    Printer::printJob={};Printer::extrusionOutput={};Printer::startLine={};
    Printer::extrusionCompensation.ratio=1;
    auto& control=Printer::senseOffsetControl;
    {InterruptProtectedBlock lock;control.discardObservationLocked();}
    assert(control.publishStoredLimits(2400,90));control.beginSelection();
    assert(control.setThresholdDigits(1600));
}
static PrintLine flat(int32_t steps=20) {
    PrintLine slot;slot.joinFlags=FLAG_JOIN_EXTRUDING;
    slot.delta[X_AXIS]=steps;slot.stepsRemaining=steps;return slot;
}
static void publish(PrintLine& move,int32_t z,bool ordinaryHost=true,bool primeRequest=false) {
    Printer::cartesianPlanner.z=z;Printer::startLine.running=primeRequest;
    PrintLine* p=&move;
#include "minimum-publication.inc"
}
static void prepareObservation() {
    InterruptProtectedBlock lock;
    auto& control=Printer::senseOffsetControl;
    control.discardObservationLocked();
    assert(control.beginObservationLocked()&&control.prepareObservationLocked());
}
static bool takeObservation(){InterruptProtectedBlock lock;return Printer::senseOffsetControl.takeObservationLocked();}
static bool takeReset(){InterruptProtectedBlock lock;return Printer::senseOffsetMinimum.takeResetLocked();}
static void activate(PrintLine& move,int32_t z,int32_t minimum) {
    Printer::zMotion.nominal=z;expectedMinimum=minimum;
    const unsigned before=directions;
    StepExecutor::initializeQueuedPath(move);
    assert(interruptsEnabled&&directions==before+1);
    assert(StepExecutor::queuedPrimarySteps==move.delta[move.primaryAxis]
           &&stepErrors[FOR_QUEUE].count==move.delta[move.primaryAxis]);
    assert((move.joinFlags&(FLAG_JOIN_START_FIXED|FLAG_JOIN_END_FIXED))
           ==(FLAG_JOIN_START_FIXED|FLAG_JOIN_END_FIXED));
    assert(StepExecutor::directionOwner==StepExecutor::DirectionOwner::Queued
           &&StepExecutor::nominalFeedrate_==move.fullSpeed);
}

static void publicationContexts() {
    // Independent context truth table. Each absent support condition consumes
    // the opening at the first ordinary model; later restoration cannot delay it.
    for(unsigned mask=0;mask<1024;++mask){
        reset();
        Printer::homed=!(mask&1);Printer::zMotion.compensation=!(mask&2);
        Printer::pause.ready=!(mask&4);Printer::injectedFault=mask&8;
        Printer::printJob.blocked=mask&16;Printer::extrusionOutput.inhibited=mask&32;
        directActive=mask&64;Printer::xyMotion.overtravel=mask&128;
        Printer::zMotion.overtravel=mask&256;Printer::toolHome=mask&512;
        auto move=flat();publish(move,256);
        assert(bool(move.joinFlags&FLAG_JOIN_FIRST_LAYER)==(mask==0));
        assert(!Printer::senseOffsetMinimum.unusedOpening());
        assert(Printer::senseOffsetMinimum.minimumHeight()==(mask?INT32_MIN:0)
               &&"publication changed the executed minimum");
        Printer::homed=Printer::zMotion.compensation=Printer::pause.ready=true;
        Printer::injectedFault=Printer::printJob.blocked=Printer::extrusionOutput.inhibited=false;
        directActive=Printer::xyMotion.overtravel=Printer::zMotion.overtravel=Printer::toolHome=false;
        auto next=flat();publish(next,256);
        assert(bool(next.joinFlags&FLAG_JOIN_FIRST_LAYER)==(mask==0));
    }
    struct Row {int32_t z;uint8_t dir,join;bool host,prime,tag,consumes;};
    const Row rows[]={
        {256,153,8,true,false,true,true},{0,153,8,true,false,false,true},
        {-1,153,8,true,false,false,true},{1280,153,8,true,false,false,true},
        {1536,153,8,true,false,false,true},{256,221,8,true,false,false,true},
        {256,17,8,true,false,false,true},{256,17,0,true,false,false,false},
        {256,136,8,true,false,false,false},{256,145,16,true,false,false,false},
        {256,153,8,false,false,false,false},{256,153,8,true,true,false,false}};
    for(const auto& row:rows){
        reset();auto move=flat();move.dir=row.dir;move.joinFlags=row.join;
        publish(move,row.z,row.host,row.prime);
        assert(Printer::calibrationReads==unsigned(row.consumes));
        assert(bool(move.joinFlags&FLAG_JOIN_FIRST_LAYER)==row.tag);
        assert(Printer::senseOffsetMinimum.unusedOpening()==!row.consumes);
        assert(Printer::senseOffsetMinimum.minimumHeight()==(row.consumes?0:INT32_MIN));
        auto next=flat();publish(next,256);assert(next.joinFlags&FLAG_JOIN_FIRST_LAYER);
    }
    // Strict z < one calibrated millimeter, including fractional calibrations.
    for(float calibration:{100.0f,100.5f,1280.0f,2560.5f})
    for(int32_t z:{99,100,101,1279,1280,2560,2561}){
        reset();Printer::calibration=calibration;auto move=flat();publish(move,z);
        const bool expected=double(z)<double(calibration);
        assert(bool(move.joinFlags&FLAG_JOIN_FIRST_LAYER)==expected
               &&"minimum domain did not use the calibrated one-millimeter bound");
    }
    std::puts("Task0043 minimum runtime: actual publication, 1024 support contexts, 12 intent/geometry rows and 28 calibration boundaries PASS");
}

static void executedMinimum() {
    reset();auto first=flat(),higher=flat(),lower=flat(1),lowest=flat(1);
    publish(first,384);publish(higher,512);publish(lower,256);publish(lowest,128);
    auto& minimum=Printer::senseOffsetMinimum;
    assert(minimum.minimumHeight()==0&&!minimum.resetPending()
           &&"lookahead changed the executed minimum or reset request");
    prepareObservation();activate(first,384,384);
    assert(!minimum.resetPending()&&takeObservation());
    prepareObservation();activate(higher,512,384);
    assert(!minimum.resetPending()&&!takeObservation()
           &&"higher activation restored old equal-minimum observation");
    prepareObservation();activate(lower,256,256);
    assert(minimum.resetPending()&&lower.stepsRemaining==1);
    assert(!takeObservation()&&"actual lower activation failed to revoke a prepared observation");
    auto equalPending=flat();publish(equalPending,256);activate(equalPending,256,256);
    --equalPending.stepsRemaining;
    {
        InterruptProtectedBlock lock;
        assert(!minimum.eligible(&equalPending,256,true,true)
               &&"pending reset authorized equal-height learning before foreground take");
    }
    assert(takeReset()&&!takeReset());
    {
        InterruptProtectedBlock lock;
        // Taking the request permits geometry only. Foreground still supplies
        // false continuity until its physical reset and fresh settlement end.
        assert(!minimum.eligible(&equalPending,256,true,false));
        assert(minimum.eligible(&equalPending,256,true,true));
    }
    // Another real short activation after take, before foreground reset ends.
    prepareObservation();activate(lowest,128,128);
    assert(minimum.resetPending()&&!takeObservation());
    assert(takeReset()&&!takeReset());
    auto equal=flat();publish(equal,128);activate(equal,128,128);
    --equal.stepsRemaining;
    {InterruptProtectedBlock lock;assert(minimum.eligible(&equal,128,true,true));}
    assert(!minimum.resetPending());
    std::puts("Task0043 minimum runtime: actual initializeQueuedPath keeps first/higher/equal and both one-step lower events, with immediate controller revocation PASS");
}

static void lifecycle() {
    reset();auto first=flat(),lower=flat(1);publish(first,384);activate(first,384,384);
    publish(lower,256);activate(lower,256,256);prepareObservation();
    auto& minimum=Printer::senseOffsetMinimum;
    Printer::disableCMPnow();
    assert(!Printer::zMotion.compensation&&Printer::extrusionCompensation.ratio==0);
    assert(minimum.minimumHeight()==INT32_MIN&&!minimum.unusedOpening());
    assert(minimum.resetPending()&&"reference loss erased an unconsumed minimum reset");
    assert(!takeObservation()&&Printer::senseOffsetControl.limits().thresholdDigits==1600);
    Printer::zMotion.compensation=true;auto afterReference=flat();publish(afterReference,256);
    assert(!(afterReference.joinFlags&FLAG_JOIN_FIRST_LAYER));
    prepareObservation();Printer::beginSenseOffsetSelection();
    assert(minimum.unusedOpening()&&minimum.minimumHeight()==INT32_MIN);
    assert(minimum.resetPending()&&"selection boundary erased an unconsumed minimum reset");
    assert(!takeObservation()&&Printer::senseOffsetControl.limits().thresholdDigits==2400);
    assert(Printer::senseOffsetControl.limits().maxMicrometers==90);
    assert(takeReset()&&!takeReset());auto next=flat();publish(next,256);activate(next,256,256);
    assert(!minimum.resetPending());
    std::puts("Task0043 minimum runtime: actual CMP/selection owners preserve P on reference loss, consumed opening and pending reset; new selection inherits stored P PASS");
}
int main(){publicationContexts();executedMinimum();lifecycle();}
