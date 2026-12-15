// Installed foreground decision, driver, minimum and physical Z fragments.
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <new>
#include <vector>
#include "Constants.h"
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define TEMP_TOLERANCE 2.0f
#define MIN_DEFECT_TEMPERATURE -10
#define MAX_DEFECT_TEMPERATURE 300
#define NUM_TEMPERATURE_LOOPS 3
#define INLINE inline
constexpr uint8_t FOR_QUEUE=1, FOR_DIRECT=0;
using millis_t=uint32_t;
constexpr uint8_t Z_MIN_PIN=0,Z_MAX_PIN=1,Z_DIR_PIN=2,Z_STEP_PIN=3;
constexpr bool LOW=false,INVERT_Z_DIR=false;
constexpr float Z_ENDSTOP_DRIVE_OVER=0.25f;
static bool interruptsEnabled=true;
static uint32_t clockMs=1000;
static bool leaseFault=false;
static void (*beforeLock)()=nullptr;
static void (*duringDriver)()=nullptr;
static void (*duringConversion)()=nullptr;
static void (*duringPublication)()=nullptr;
static void (*duringScale)()=nullptr;
static int16_t suppliedPressure=3000;
static unsigned acceptedConversions=0,completedDecisions=0,zeroDecisions=0;
static unsigned cutSite=0,cutKind=0,cutSamples=0;
static bool cutArmed=false,cutFired=false;
static void driverCut(unsigned site,uint8_t events=0);
struct InterruptProtectedBlock {
    bool previous;
    InterruptProtectedBlock() {
        if (interruptsEnabled && beforeLock) {auto fn=beforeLock;beforeLock=nullptr;fn();}
        previous=interruptsEnabled;interruptsEnabled=false;
    }
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
    void unprotect(){interruptsEnabled=previous;}
};
// Independent supplied-interruption history and actual ADC effect identity.
// No observation phase, dirty bit, numeric count or driver event flag is used
// to decide whether the consumed acquisition enclosed a context break.
namespace DriverWitness {
struct Publication {
    unsigned trigger,breakAtCall;
    uint32_t startedAt,readAt;
    uint16_t sequence;
};
static unsigned breaks=0,callBreaks=0,triggerBreaks=0,triggers=0,lastConsumed=0;
static uint32_t triggeredAt=0;
static Publication published{};
static void reset(){
    breaks=callBreaks=triggerBreaks=triggers=lastConsumed=0;
    triggeredAt=0;published={};
}
static void beginCall(){assert(interruptsEnabled);callBreaks=breaks;}
static void trigger(uint32_t now){
    assert(interruptsEnabled);
    ++triggers;triggeredAt=now;triggerBreaks=callBreaks;
}
static void publish(uint32_t startedAt,uint32_t readAt,uint16_t sequence){
    assert(interruptsEnabled&&triggers>published.trigger&&startedAt==triggeredAt);
    published={triggers,triggerBreaks,startedAt,readAt,sequence};
}
static void consume(uint32_t startedAt,uint32_t readAt,uint16_t sequence){
    assert(interruptsEnabled&&published.trigger>lastConsumed);
    assert(startedAt==published.startedAt&&readAt==published.readAt&&sequence==published.sequence);
    assert(published.breakAtCall==breaks&&"ADC sample crossed an interrupted driver enclosure");
    lastConsumed=published.trigger;
}
}
namespace HAL {
using HeaterSample=uint8_t;
uint32_t timeInMilliseconds(){return clockMs;}
bool heaterLeaseFault(){assert(!interruptsEnabled);return leaseFault;}
}
namespace ThermalEmergency {
struct SensorObservation {bool rawKnown=true;uint32_t publishedAt=0;};
}
#include "TemperatureReading.h"
struct TemperatureController {
    uint8_t pwmIndex=0,sensorType=1;
    float currentTemperatureC=210,targetTemperatureC=210;
    bool calibrated=true;
    bool defect=false,decoupled=false;
    mutable unsigned readinessChecks=0;
    bool pidCalibrationValid()const{++readinessChecks;return calibrated;}
    bool heatingRequested()const{return targetTemperatureC>=40;}
    bool isSensorDefect(){return defect;}bool isSensorDecoupled(){return decoupled;}
    uint16_t maximumTargetC(){return 275;}uint16_t effectiveCutoffC(){return 280;}
    bool withinTargetTolerance(float tolerance)const{return std::fabs(targetTemperatureC-currentTemperatureC)<=tolerance;}
    bool cachedReadingFresh(uint32_t,bool)const;
    bool displayReadingFresh(uint32_t now)const{return cachedReadingFresh(now,true);}
    uint16_t displayReadingValidFor(uint32_t now)const;
    bool sampleForControl(HAL::HeaterSample*,ThermalEmergency::SensorObservation&);
    bool updateCurrentTemperature(HAL::HeaterSample*,ThermalEmergency::SensorObservation*,bool){
        if(duringConversion)duringConversion();
        return sensorType!=0;
    }
    void invalidatePidCalibration();
    void configureSensor(uint8_t);
};
struct Extruder {TemperatureController tempControl;static Extruder* current;};
static Extruder hotend;
Extruder* Extruder::current=&hotend;
#include "SenseOffsetControl.h"
#include "ZOffset.h"
struct PressureProtection {
#include "fresh-pressure-type.inc"
};
#include "BedMeshProfileStore.h"
#include "QueueTask.h"
#include "fresh-slot-flags.inc"
#include "fresh-direct-phases.inc"
static bool directActive=false;
struct PrintLine {
    uint8_t flags=0,joinFlags=FLAG_JOIN_EXTRUDING,dir=153,primaryAxis=X_AXIS;
    int32_t delta[4]{100,0,0,100},stepsRemaining=99;
    float fullSpeed=12;
    QueueTask task=QueueTask::None;
    QueueTask queueTaskId()const{return task;}
    struct DirectSlot{char task=DIRECT_IDLE;};static DirectSlot direct;
    static bool directMoveActive(){return directActive||direct.task!=DIRECT_IDLE;}
    // The supplied active geometry in this fixture is X/E deposition.
    struct Active {bool usesAxis(uint8_t axis)const{return axis==X_AXIS||axis==E_AXIS;}};
    static Active activeMove(){return {};}
    static void reserveDirectMove(bool);
    struct Queue {PrintLine* current=nullptr;PrintLine* active(){return current;}};
private:
    friend class FirstModelLayer;
    static Queue queue;
public:
    static void selectForFixture(PrintLine* move){queue.current=move;}
#include "fresh-slot-methods.inc"
};
PrintLine::Queue PrintLine::queue;
PrintLine::DirectSlot PrintLine::direct;
static PrintLine segment;
#include "SenseOffsetMinimum.h"
static uint8_t timerMask=1;
#define EXTRUDER_TIMSK timerMask
#define EXTRUDER_OCIE 0
#define _BV(bit) (1U<<(bit))
#include "ExtrusionOutput.h"
void ExtrusionOutput::startTimer(int16_t,uint8_t){timerMask=1;}
void ExtrusionOutput::stopTimer(){timerMask=0;}
static bool zDirection=true,zPulse=false;
static int32_t physicalZ=0;
namespace Gpio {
template<int PinNumber> struct Pin {
    static bool read(){return PinNumber==Z_DIR_PIN?zDirection:true;}
    static void write(bool value){if(PinNumber==Z_DIR_PIN)zDirection=value;else if(PinNumber==Z_STEP_PIN){zPulse=value;if(value)physicalZ+=zDirection?1:-1;}}
    static void high(){write(true);}static void low(){write(false);}
};
}
#include "ZMotion.h"
#include "BedCompensation.h"
#include "ExtrusionCompensation.h"
#include "PrintLayers.h"
#include "PressureFeatures.h"
#include "fresh-device.inc"
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
FirstModelLayer senseOffsetMinimum;
ZOffset zOffset;
ZMotion zMotion{100};
ExtrusionOutput extrusionOutput;
ExtrusionCompensation extrusionCompensation;
PrintLayers layers{100};
StrainGauge strainGauge;
bool injectedFault=false,homed=true,toolHome=false;
bool areAxisHomed(){assert(interruptsEnabled);return homed;}
bool heatingInhibited(){return false;}
bool toolHomingRequired(){return toolHome;}
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);if(duringScale){auto fn=duringScale;duringScale=nullptr;fn();}return 100.0f;}
struct Job {bool printing=true,blocked=false;bool isPrinting(){return printing;}bool commandsBlocked(){return blocked;}bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked(){return blocked;}}printJob;
struct Pause {bool ready=true;bool allowsQueueAdvance(){return ready;}void recordDirectExtrusion(int8_t){}
    void discardPendingExtrusion(int16_t){assert(!interruptsEnabled);}}pause;
struct Prime {bool running=false;bool active(){return running;}}startLine;
struct XY {bool overtravel=false;bool hasQueuedOvertravel(){return overtravel;}int32_t nominalStepsLocked(uint8_t){return 0;}}xyMotion;
void beginSenseOffsetSelection();void loseSenseOffsetReferenceLocked();
void disableCMPnow(bool){InterruptProtectedBlock lock;loseSenseOffsetReferenceLocked();zMotion.disableCompensationLocked();}
}
void TemperatureController::invalidatePidCalibration(){calibrated=false;InterruptProtectedBlock lock;Printer::senseOffsetControl.revokeObservationLocked();}
static bool moving=true;
static unsigned queuedMotionChecks=0;
struct ErrorState {void start(int32_t){}}stepErrors[2];
struct StepExecutor {
    enum class DirectionOwner{Direct,Queued};
    static DirectionOwner directionOwner;
    static int32_t queuedPrimarySteps;
    static float nominalFeedrate_;
    static bool queuedMotionMoving(){assert(!interruptsEnabled);++queuedMotionChecks;return moving;}
    static void initializeQueuedPath(PrintLine&);
    static void adjustDirections(PrintLine&){}
};
StepExecutor::DirectionOwner StepExecutor::directionOwner=StepExecutor::DirectionOwner::Direct;
int32_t StepExecutor::queuedPrimarySteps=0;float StepExecutor::nominalFeedrate_=0;
#include "fresh-activation.inc"
#include "fresh-lifecycle.inc"
#include "fresh-direct.inc"
namespace Calibration {
struct Pressure {StrainGauge::TriggerMode mode=StrainGauge::TriggerMode::Free;StrainGauge::TriggerMode conversionMode(uint32_t){return mode;}}scanPressure;
}
struct Commands {static void serviceStrainGauge();};
#include "fresh-z.inc"
static int32_t meshShape=0;
bool bedCalibrationReady(){return true;}bool bedMeshAvailable(){return true;}
int32_t bedMeshHighestZSteps(){return 100;}int16_t bedMeshLowestZSteps(){return 0;}
int32_t getZMeshShape(int32_t,int32_t){return meshShape;}
#include "fresh-cmp.inc"
#include "fresh-thermal.inc"
#include "fresh-service.inc"
#include "fresh-command.inc"

template<uint8_t forQueue> static void addBase(PrintLine* move,bool doESteps=true){
    assert(!interruptsEnabled);
#include "fresh-base.inc"
}
static void emitPending(unsigned budget=1000){
    auto& output=Printer::extrusionOutput;
    InterruptProtectedBlock lock;
    while(budget--&&output.pendingSteps())output.addSteps(output.pendingSteps()>0?-1:1);
}
static void baseStep(bool emit=true){
    {InterruptProtectedBlock lock;addBase<FOR_QUEUE>(&segment);}
    if(emit)emitPending();
}
static void freshTemperature(){
    ThermalEmergency::SensorObservation observation;observation.publishedAt=clockMs;
    assert(hotend.tempControl.sampleForControl(nullptr,observation));
}
static void settleZ(){
    InterruptProtectedBlock lock;
    unsigned budget=1000;
    while(!Printer::zMotion.correctionSettledLocked()&&budget--){Printer::zMotion.stepCorrection();ZMotion::finishPulse();}
    assert(budget);
}
static void activate(int32_t height=20,bool oneStep=false){
    segment=PrintLine{};segment.delta[X_AXIS]=oneStep?1:100;segment.stepsRemaining=segment.delta[X_AXIS];
    segment.delta[E_AXIS]=oneStep?1:100;
    {
        InterruptProtectedBlock lock;
        Printer::zMotion.setNominalSteps(height);
        assert(Printer::senseOffsetMinimum.publish(segment,height,true,false,true,100));
        PrintLine::selectForFixture(&segment);
    }
    StepExecutor::initializeQueuedPath(segment);
    if(!oneStep)segment.stepsRemaining=99;
}
static void reset(int16_t pressure=3000,uint32_t at=1000){
    assert(interruptsEnabled&&!beforeLock);
    duringDriver=duringConversion=duringPublication=duringScale=nullptr;clockMs=at;leaseFault=false;suppliedPressure=pressure;
    cutArmed=cutFired=false;cutSite=cutKind=cutSamples=0;
    Printer::strainGauge.settleTerminalTransfer();new(&Printer::strainGauge)StrainGauge{};
    new(&Printer::senseOffsetControl)SenseOffsetControl{180};new(&Printer::zOffset)ZOffset{};
    new(&Printer::zMotion)ZMotion{100};new(&Printer::extrusionOutput)ExtrusionOutput{};
    Printer::senseOffsetMinimum=FirstModelLayer{};Printer::extrusionCompensation={};
    Printer::printJob={};Printer::pause={};Printer::startLine={};Printer::xyMotion={};
    Printer::homed=true;Printer::toolHome=Printer::injectedFault=directActive=false;moving=true;PrintLine::direct={};
    hotend.tempControl=TemperatureController{};std::memset(controllerReadings,0,sizeof(controllerReadings));
    meshShape=0;physicalZ=0;zPulse=false;zDirection=true;timerMask=1;
    adc={};adc.continuous=true;adc.readyAt=clockMs;adc.conversionMs=125;
    DriverWitness::reset();
    acceptedConversions=completedDecisions=zeroDecisions=0;sequenceKnown=false;
    Printer::senseOffsetControl.publishStoredLimits(1500,180);
    Printer::beginSenseOffsetSelection();
    Printer::zMotion.configureTravel(100,100);Printer::zMotion.setHomed(true);Printer::zMotion.enableCompensation();
    freshTemperature();activate();recalculateZCompensation();settleZ();
    Calibration::scanPressure.mode=StrainGauge::TriggerMode::Free;
    Printer::strainGauge.begin(clockMs);
}
static void tick(bool base=true,bool emit=true,bool publish=true,bool settle=true){
    ++clockMs;
    if(clockMs%50==0)freshTemperature();
    if(base&&clockMs%4==0)baseStep(emit);
    Commands::serviceStrainGauge();
    if(publish)recalculateZCompensation();
    if(settle)settleZ();
}
static void decisions(unsigned count,bool base=true,bool emit=true){
    const unsigned goal=completedDecisions+count;
    for(unsigned n=0;completedDecisions<goal&&n<20000;++n)tick(base,emit);
    if(completedDecisions!=goal)std::fprintf(stderr,"decision timeout: samples=%u decisions=%u goal=%u triggers=%u min=%ld flags=%u moving=%u dirty=%u confirmed=%u collect=%u ready=%u\n",
        acceptedConversions,completedDecisions,goal,unsigned(adc.triggers.size()),long(Printer::senseOffsetMinimum.minimumHeight()),unsigned(segment.joinFlags),unsigned(moving),
        unsigned(!Printer::senseOffsetControl.serviceCleanLocked()),unsigned(Printer::senseOffsetControl.confirmedLocked()),unsigned(Printer::senseOffsetControl.collectingLocked()),unsigned(Printer::senseOffsetControl.offsetReadyLocked()));
    assert(completedDecisions==goal);
}
static void basicGainAndFreshness(){
    reset();decisions(1);
    assert(acceptedConversions==10&&Printer::zOffset.senseMicrometers()==13);
    const unsigned before=acceptedConversions;
    decisions(1);
    assert(acceptedConversions==before+10&&Printer::zOffset.senseMicrometers()==26
        &&"actual S change must reset the complete numerical history");
    reset(1000);decisions(1);
    assert(acceptedConversions==10&&zeroDecisions==1&&!Printer::zOffset.senseMicrometers());
    decisions(1);assert(acceptedConversions==15&&zeroDecisions==2);
    std::puts("fresh runtime: installed ADC, first10/later5, positive-only gain and complete reset after actual S PASS");
}
static void serviceGapAndRates(){
    for(unsigned partial:{5,10}){
        reset(1000);Calibration::scanPressure.mode=StrainGauge::TriggerMode::Ready;
        while(acceptedConversions<partial)tick();
        const unsigned priorDecisions=completedDecisions;
        // Keep real thermal conversion metadata fresh while the ADC owner is
        // absent in Phase::Trigger. This isolates ADC expiry from thermal gap.
        for(unsigned n=0;n<2000;++n){++clockMs;if(clockMs%50==0)freshTemperature();if(clockMs%4==0)baseStep();}
        decisions(1);
        assert(completedDecisions==priorDecisions+1&&acceptedConversions==partial+10
            &&"conversion gap retained an old partial or completed-zero half-window");
    }
    for(auto mode:{StrainGauge::TriggerMode::Free,StrainGauge::TriggerMode::Ready,StrainGauge::TriggerMode::Hold})
    for(uint8_t rate:{uint8_t(1),uint8_t(8)})for(uint16_t duration:{uint16_t(125),uint16_t(180)}){
        reset();Calibration::scanPressure.mode=mode;adc.conversionMs=duration;Printer::strainGauge.setSampleRateHz(rate);
        decisions(1);assert(acceptedConversions==10&&Printer::zOffset.senseMicrometers()==13);
    }
    reset(3000,UINT32_MAX-900);decisions(1);assert(acceptedConversions==10&&Printer::zOffset.senseMicrometers()==13);
    std::puts("fresh runtime: partial/zero-decision gaps restart10; Free/Ready/Hold,1/8Hz,125/180ms and clock wrap PASS");
}
static void demandRetirement(){
    reset(1000);decisions(1);
    suppliedPressure=4000;
    // Drop the already submitted old-force conversion, then collect enough
    // new high-force decisions without another positive base step.
    decisions(5,false);
    assert(!Printer::zOffset.senseMicrometers()&&"old zero-decision demand was reused");
    decisions(1,true);assert(Printer::zOffset.senseMicrometers()>0);
    reset();decisions(2,true,false);
    assert(!Printer::zOffset.senseMicrometers()&&"unemitted nominal debt was credited as material output");
    reset();{InterruptProtectedBlock lock;Printer::extrusionOutput.addSteps(200);}
    decisions(2,false,true);
    assert(!Printer::zOffset.senseMicrometers()&&"old debt alone became new positive base evidence");
    reset();duringDriver=+[]{baseStep();};decisions(2,false,true);duringDriver=nullptr;
    assert(!Printer::zOffset.senseMicrometers()&&"steps inside driver service escaped the counting freeze");
    reset();while(!completedDecisions){
        ++clockMs;if(clockMs%50==0)freshTemperature();
        const auto submissions=adc.triggers.size();
        Commands::serviceStrainGauge();
        if(adc.triggers.size()!=submissions)baseStep(); // after submission, before its next-call confirmation
        recalculateZCompensation();settleZ();
    }
    assert(!Printer::zOffset.senseMicrometers()&&"unconfirmed trigger submission authorized positive demand");
    reset();{
        InterruptProtectedBlock lock;Printer::extrusionOutput.setAdvanceEnabled(true);Printer::extrusionOutput.setLeadSteps(500);
    }emitPending();
    duringPublication=+[]{
        if(acceptedConversions!=9)return;
        {InterruptProtectedBlock lock;Printer::extrusionOutput.setLeadSteps(0);}
        emitPending();duringPublication=nullptr;
    };
    decisions(1);
    assert(!Printer::zOffset.senseMicrometers()&&"reverse output during final driver call escaped outer debt endpoint");
    std::puts("fresh runtime: zero decisions retire demand; no output, old debt and inside-driver steps rejected PASS");
}
static void continuousShortMoves(){
    reset();activate(20,true);
    while(!completedDecisions){
        // Supplied seamless join: a real admitted base/XY slot has completed,
        // then the actual initializer activates the equal-height successor.
        baseStep();activate(20,true);tick(false);
    }
    assert(acceptedConversions==10&&Printer::zOffset.senseMicrometers()==13
        &&"continuous one-step model chain never acquired execution evidence");
    reset();while(acceptedConversions<9)tick();
    activate(30);activate(20); // real higher then same-minimum ABA
    assert(!Printer::senseOffsetControl.inLearningRange());
    decisions(1);assert(acceptedConversions==19&&Printer::zOffset.senseMicrometers()==13);
    reset();while(acceptedConversions<9)tick();
    duringScale=+[]{
        InterruptProtectedBlock lock;
        Printer::senseOffsetControl.revokeObservationLocked(); // physical first-step XY guard suppresses output
        assert(!Printer::senseOffsetControl.inLearningRange());
    };
    decisions(1);assert(!Printer::zOffset.senseMicrometers()&&"prepared calculation restored revoked authority");
    decisions(1);assert(acceptedConversions==20&&Printer::zOffset.senseMicrometers()==13);
    std::puts("fresh runtime: continuous one-step joins, higher/same ABA and prepared first-step suppression PASS");
}
static void lowerAndOffsetSettlement(){
    reset();Printer::zOffset.setManualMicrometers(40,100);
    auto old=Printer::zOffset.prepareSenseIncrement(25,180,100);Printer::zOffset.applySenseIncrement(old);
    {InterruptProtectedBlock lock;Printer::senseOffsetControl.expectOffsetLocked(Printer::zOffset.effectiveSteps());}
    recalculateZCompensation();settleZ();
    activate(15);assert(Printer::senseOffsetMinimum.resetPending());
    duringScale=+[]{activate(10);};
    Commands::serviceStrainGauge();
    assert(!Printer::zOffset.senseMicrometers()&&Printer::zOffset.manualMicrometers()==40);
    assert(Printer::senseOffsetMinimum.resetPending()&&"Lower arriving during foreground reset was erased");
    Commands::serviceStrainGauge();assert(!Printer::senseOffsetMinimum.resetPending());
    reset();activate(15);{InterruptProtectedBlock lock;Printer::loseSenseOffsetReferenceLocked();}
    assert(Printer::senseOffsetMinimum.resetPending());Commands::serviceStrainGauge();
    assert(!Printer::senseOffsetMinimum.resetPending()&&!Printer::senseOffsetMinimum.unusedOpening());
    // A logical one-micrometer change rounds to the same whole-step target.
    // The existing target equality cannot substitute for real publication.
    reset();old=Printer::zOffset.prepareSenseIncrement(1,180,100);Printer::zOffset.applySenseIncrement(old);
    {InterruptProtectedBlock lock;Printer::senseOffsetControl.expectOffsetLocked(Printer::zOffset.effectiveSteps());}
    for(unsigned n=0;n<2500;++n)tick(true,true,false,true);
    assert(Printer::zOffset.senseMicrometers()==1&&!acceptedConversions
        &&"rounded-same-step logical offset skipped actual CMP publication");
    recalculateZCompensation();settleZ();decisions(1);assert(Printer::zOffset.senseMicrometers()==14);
    // Direct one-shot boundary assertions keep equal-time and wrap cases
    // independent of the model ADC's trigger schedule.
    auto& c=Printer::senseOffsetControl;
    {InterruptProtectedBlock lock;
     c.expectOffsetLocked(7);c.targetPublishedLocked(6);c.observeSettlementLocked(100,true);assert(!c.admitConversionLocked(101));
     c.targetPublishedLocked(7);c.observeSettlementLocked(UINT32_MAX-1,true);
     assert(!c.admitConversionLocked(UINT32_MAX-1));assert(c.admitConversionLocked(0));
     c.targetPublishedLocked(99);c.observeSettlementLocked(500,false);assert(c.offsetReadyLocked());}
    std::puts("fresh runtime: pending Lower survives lifecycle/reset races; actual rounded-same CMP publication and one-shot fresh Z PASS");
}
static void thermalEndCheck(){
    // A cold start cannot admit a trigger, even if the driver returns
    // with an eligible hotend. A warm start must recheck after the driver.
    for(bool warm:{false,true}){
        reset();
        auto& t=hotend.tempControl;
        auto& control=Printer::senseOffsetControl;
        t.currentTemperatureC=warm?210:110;
        const auto before=beginSenseOffsetService(clockMs);
        assert(before.eligible==warm);
        t.currentTemperatureC=warm?110:210;
        t.readinessChecks=0;
        finishSenseOffsetService(before,clockMs,StrainGauge::Started);
        assert(!control.serviceCleanLocked()&&"ineligible boundary admitted a trigger");
        assert(t.readinessChecks==unsigned(warm)&&"wrong number of thermal rechecks");
        assert(!acceptedConversions&&!Printer::zOffset.senseMicrometers());
    }
    std::puts("fresh runtime: rejected cold starts and rechecked eligible starts PASS");
}
static void thermalBeforeOverwrite(){
    thermalEndCheck();
    reset();while(acceptedConversions<9)tick();
    duringConversion=+[]{clockMs+=TemperatureReading::displayMaxAgeMs+1;};
    ThermalEmergency::SensorObservation next;next.publishedAt=clockMs+TemperatureReading::displayMaxAgeMs+1;
    assert(hotend.tempControl.sampleForControl(nullptr,next));duringConversion=nullptr;
    assert(!Printer::senseOffsetControl.inLearningRange()
        &&"fresh converted metadata concealed expiry of the old converted reading");
    decisions(1);assert(acceptedConversions==19&&Printer::zOffset.senseMicrometers()==13);
    for(unsigned invalid=0;invalid<7;++invalid){
        reset();
        if(invalid==0)hotend.tempControl.calibrated=false;
        if(invalid==1)hotend.tempControl.sensorType=0;
        if(invalid==2)hotend.tempControl.targetTemperatureC=20;
        if(invalid==3)hotend.tempControl.currentTemperatureC=200;
        if(invalid==4)hotend.tempControl.defect=true;
        if(invalid==5)hotend.tempControl.decoupled=true;
        if(invalid==6)leaseFault=true;
        for(unsigned n=0;n<2000;++n){++clockMs;Commands::serviceStrainGauge();recalculateZCompensation();settleZ();}
        assert(!Printer::zOffset.senseMicrometers()&&!acceptedConversions);
    }
    std::puts("fresh runtime: old thermal expiry before overwrite, calibration/sensor/target/band/defect/decoupled/lease guards PASS");
}
static void finalCommitRaces(){
    reset();while(acceptedConversions<9)tick();
    duringScale=+[]{
        StrainGauge::Sample sample;assert(Printer::strainGauge.history(0,sample));
        // Existing8Hz latest-age endpoint:125ms interval+200ms timeout.
        // Keep real thermal publications fresh while numeric work is delayed.
        while(clockMs-sample.startedAtMs<325){++clockMs;if(clockMs%50==0)freshTemperature();}
        beforeLock=+[]{++clockMs;};
    };
    decisions(1);
    assert(!Printer::zOffset.senseMicrometers()&&"cached ADC age expired before the final S publication lock");
    for(unsigned event=0;event<3;++event){
        reset();while(acceptedConversions<9)tick();
        if(event==0)duringScale=+[]{beforeLock=+[]{leaseFault=true;};};
        if(event==1)duringScale=+[]{beforeLock=+[]{Printer::printJob.blocked=true;};};
        if(event==2)duringScale=+[]{Printer::senseOffsetControl.setThresholdDigits(1600);Printer::senseOffsetControl.setThresholdDigits(1500);};
        decisions(1);assert(!Printer::zOffset.senseMicrometers()&&"terminal/lease/selection ABA escaped final commit");
    }
    reset();while(acceptedConversions<9)tick();
    duringScale=+[]{beforeLock=+[]{
        // Timer1 can publish a zero queued rate before retiring a segment,
        // including while a real positive E suffix remains outstanding.
        moving=false;
        Printer::extrusionOutput.addSteps(1);
        assert(Printer::senseOffsetControl.serviceCleanLocked()
            && Printer::senseOffsetControl.positiveStepsLocked()
            && Printer::extrusionOutput.pendingSteps()>0);
    };};
    decisions(1);
    assert(!Printer::zOffset.senseMicrometers()
        &&"zero queued rate with pending E escaped final commit");
    // Settlement may be waiting during a long idle period. An actual context
    // interruption refreshes that unconsumed boundary, never the open gate.
    reset();{
        InterruptProtectedBlock lock;
        auto& control=Printer::senseOffsetControl;
        control.targetPublishedLocked(0);control.observeSettlementLocked(clockMs,true);
        control.revokeObservationLocked();
    }
    clockMs+=0x80000010UL;freshTemperature();
    // The real background driver keeps running during idle. Start a current
    // device session here instead of simulating billions of idle visits.
    Printer::strainGauge.settleTerminalTransfer();new(&Printer::strainGauge)StrainGauge{};
    adc.readyAt=clockMs;adc.continuous=true;Printer::strainGauge.begin(clockMs);
    decisions(1);assert(Printer::zOffset.senseMicrometers()==13);
    std::puts("fresh runtime: final ADC age/lease/terminal/selection/zero-rate races and interrupted long-idle settlement PASS");
}

static void dirtyFooterRecovery(){
    // Supplied driver events isolate the actual begin/finish seam. The full
    // driver cases separately prove event delivery and ADC consumption.
    for(uint8_t event:{uint8_t(StrainGauge::None),uint8_t(StrainGauge::Confirmed)}){
        reset();Printer::xyMotion.overtravel=true;
        beforeLock=+[]{beforeLock=+[]{
            InterruptProtectedBlock lock;
            // Actual XY repayment revokes before clearing the last debt.
            Printer::senseOffsetControl.revokeObservationLocked();
            Printer::xyMotion.overtravel=false;
        };};
        auto before=beginSenseOffsetService(clockMs);
        auto& control=Printer::senseOffsetControl;
        assert(before.eligible&&!control.serviceCleanLocked());
        finishSenseOffsetService(before,clockMs,event);

        // The next clean begin must observe settlement again. A Started in
        // that very tick is not strictly later, even when Confirmed is later.
        ++clockMs;before=beginSenseOffsetService(clockMs);
        finishSenseOffsetService(before,clockMs,StrainGauge::Started);
        ++clockMs;before=beginSenseOffsetService(clockMs);
        finishSenseOffsetService(before,clockMs,StrainGauge::Confirmed);
        assert(!control.collectingLocked()
            &&"dirty call retained its earlier settlement timestamp");

        // Re-evaluate once without starting; a genuinely later clean pair
        // recovers without retaining the interruption or looping on dirty.
        ++clockMs;before=beginSenseOffsetService(clockMs);
        finishSenseOffsetService(before,clockMs,StrainGauge::None);
        ++clockMs;before=beginSenseOffsetService(clockMs);
        finishSenseOffsetService(before,clockMs,StrainGauge::Started);
        ++clockMs;before=beginSenseOffsetService(clockMs);
        finishSenseOffsetService(before,clockMs,StrainGauge::Confirmed);
        assert(control.serviceCleanLocked()&&control.confirmedLocked()&&control.collectingLocked());
    }
    std::puts("fresh runtime: supplied-event dirty/Fresh seam, new settlement and clean Started/Confirmed recovery PASS");
}

static void finishWithoutPublication(){
    auto visit=[](uint8_t event){
        const auto before=beginSenseOffsetService(++clockMs);
        finishSenseOffsetService(before,clockMs,event);
    };
    for(uint8_t event:{uint8_t(StrainGauge::None),uint8_t(StrainGauge::Started),uint8_t(StrainGauge::Confirmed)})
    for(unsigned cut=0;cut<12;++cut){
        reset();submittedAt=UINT32_MAX;
        auto& control=Printer::senseOffsetControl;
        visit(StrainGauge::None); // observe settlement before a later trigger
        if(event!=StrainGauge::Started)visit(StrainGauge::Started);
        if(event==StrainGauge::None)visit(StrainGauge::Confirmed);
        const auto before=beginSenseOffsetService(++clockMs);
        assert(before.eligible&&control.serviceCleanLocked());
        const auto previous=submittedAt;
        if(cut==1)beforeLock=+[]{moving=false;};
        if(cut==2)beforeLock=+[]{InterruptProtectedBlock lock;Printer::senseOffsetControl.revokeObservationLocked();};
        if(cut==3)beforeLock=+[]{leaseFault=true;};
        if(cut==4)hotend.tempControl.currentTemperatureC=110;
        // The driver separates the two foreground checks. Timer1 may
        // still change motion or latch a terminal after the second check.
        if(cut==6)Printer::homed=false;
        if(cut==7)Printer::startLine.running=true;
        if(cut==8)beforeLock=+[]{Printer::injectedFault=true;};
        if(cut==9)beforeLock=+[]{Printer::pause.ready=false;};
        if(cut==10)beforeLock=+[]{directActive=true;};
        if(cut==11)beforeLock=+[]{Printer::xyMotion.overtravel=true;};
        // Supply Failed both alone and alongside a successor event. Failure must win.
        queuedMotionChecks=0;
        finishSenseOffsetService(before,clockMs,event|(cut==5?StrainGauge::Failed:0));
        assert(!beforeLock&&interruptsEnabled&&!acceptedConversions&&!Printer::zOffset.senseMicrometers());
        if(cut){
            assert(!control.serviceCleanLocked()&&!control.confirmedLocked()&&!control.collectingLocked()
                &&submittedAt==previous&&"failed or interrupted service admitted a successor");
        }else{
            const bool started=event==StrainGauge::Started;
            assert(queuedMotionChecks==1&&"expected one locked motion check without publication");
            assert(control.serviceCleanLocked()&&control.confirmedLocked()==!started&&control.collectingLocked()==!started);
            assert(submittedAt==(started?clockMs:previous));
        }
    }
    std::puts("fresh runtime: single locked motion check without publication and rejection before submission/confirmation PASS");
}

static unsigned profileStores=0;
static bool storageFails=false;
static BedMeshProfile::Offset savedOffset{};
namespace EEPROM {
void meshTransferFault(){Printer::injectedFault=true;}
}
struct ProfileIO{bool bootEye;};
struct ProfileStore{
    explicit ProfileStore(ProfileIO&){}
    bool saveOffset(const BedMeshProfile::Verified& before,const BedMeshProfile::Offset& offset,BedMeshProfile::Verified& saved){
        assert(interruptsEnabled);++profileStores;
        const unsigned observed=acceptedConversions;
        for(unsigned n=0;n<2500;++n)tick();
        assert(acceptedConversions==observed&&"live SenseOffset learned while saved manual-transfer snapshot was in flight");
        saved=before;saved.header.offset=offset;savedOffset=offset;return !storageFails;
    }
};
struct WorkingBedMesh{
    int16_t referenceZSteps_=0;uint32_t payloadCrc_=0;bool ready=true;
    bool profileReady(){return ready;}
    bool referenceFits(int32_t fine,int32_t& reference){return BedMeshProfile::fineToSteps(fine,100,reference);}
    void clearWorking(){ready=false;}
    void publishVerifiedGeometry(uint8_t){ready=true;}
    BedMeshProfile::Header currentHeader(){return {1,1,1,Printer::zOffset.persistentOffset()};}
    void abandonProfile();bool publishProfile(const BedMeshProfile::Verified&,int16_t);
    bool saveProfileOffset(const BedMeshProfile::Offset&,int16_t);bool adjustManualOffset(int16_t);
};
bool requireNoScan(){return true;}
#include "fresh-profile.inc"
static void doEmergencyStop(){assert(false&&"X/E pressure fixture must not stop a Z-only move");}
#include "fresh-pressure-stop.inc"
static void pressureInhibitRoundTrip(){
    applyPressureStopDecision(PressureProtection::StopDecision::LimitExceeded);
    assert(Printer::extrusionOutput.blocked());
    applyPressureStopDecision(PressureProtection::StopDecision::InRange);
    assert(!Printer::extrusionOutput.blocked());
    assert(!Printer::senseOffsetControl.inLearningRange()&&"pressure inhibit/allow ABA restored old observation");
}
static void actualOwnerBoundaries(){
    reset();while(acceptedConversions<9)tick();pressureInhibitRoundTrip();
    decisions(1);assert(acceptedConversions==19&&Printer::zOffset.senseMicrometers()==13);
    reset();while(acceptedConversions<9)tick();
    {InterruptProtectedBlock lock;PrintLine::reserveDirectMove(false);PrintLine::direct.task=DIRECT_IDLE;}
    assert(!Printer::senseOffsetControl.inLearningRange()&&"direct reservation/cancel ABA restored old observation");
    decisions(1);assert(acceptedConversions==19&&Printer::zOffset.senseMicrometers()==13);
    reset();WorkingBedMesh mesh;profileStores=0;storageFails=false;
    assert(Printer::zOffset.setManualMicrometers(40,100));
    auto old=Printer::zOffset.prepareSenseIncrement(25,180,100);Printer::zOffset.applySenseIncrement(old);
    {InterruptProtectedBlock lock;Printer::senseOffsetControl.expectOffsetLocked(Printer::zOffset.effectiveSteps());}
    recalculateZCompensation();settleZ();while(acceptedConversions<9)tick();
    const int32_t before=Printer::zOffset.effectiveSteps();
    assert(mesh.adjustManualOffset(-5));
    assert(Printer::zOffset.manualMicrometers()==40&&Printer::zOffset.senseMicrometers()==20&&savedOffset.manualMicrometers==40);
    assert(mesh.adjustManualOffset(5));
    assert(Printer::zOffset.manualMicrometers()==45&&Printer::zOffset.senseMicrometers()==20&&savedOffset.manualMicrometers==45);
    assert(profileStores==2&&Printer::zOffset.effectiveSteps()==before&&Printer::senseOffsetControl.limits().thresholdDigits==1500);
    storageFails=true;assert(!mesh.adjustManualOffset(5));
    assert(Printer::injectedFault&&!mesh.ready&&!Printer::zOffset.senseMicrometers());
    assert(Printer::senseOffsetControl.limits().thresholdDigits==1500);
    std::puts("fresh runtime: actual pressure/direct reservation and reentrant5um profile transfer/failure PASS");
}
static void driverCut(unsigned site,uint8_t events){
    if(!cutArmed||cutFired||site!=cutSite)return;
    if(site==5&&!(events&(StrainGauge::Published|StrainGauge::Started)))return;
    assert(interruptsEnabled);cutFired=true;cutSamples=acceptedConversions;
    assert(cutSamples>=8&&cutSamples<=9&&!completedDecisions&&!Printer::zOffset.senseMicrometers());
    ++DriverWitness::breaks; // supplied event identity, independent of owner notification
    if(cutKind==0){InterruptProtectedBlock lock;Printer::senseOffsetControl.revokeObservationLocked();}
    if(cutKind==1){Printer::senseOffsetControl.setThresholdDigits(1600);Printer::senseOffsetControl.setThresholdDigits(1500);}
    if(cutKind==2){InterruptProtectedBlock lock;PrintLine::reserveDirectMove(false);PrintLine::direct.task=DIRECT_IDLE;}
    if(cutKind==3)pressureInhibitRoundTrip();
    assert(!Printer::senseOffsetControl.inLearningRange());
}
static void driverCutMatrix(){
    unsigned cases=0;
    for(auto mode:{StrainGauge::TriggerMode::Free,StrainGauge::TriggerMode::Ready,StrainGauge::TriggerMode::Hold})
    for(bool wrap:{false,true})for(unsigned site=1;site<=6;++site)for(unsigned kind=0;kind<4;++kind){
        reset(3000,wrap?UINT32_MAX-900:1000);Calibration::scanPressure.mode=mode;
        const unsigned arm=(site==3||site==4)?8:9;
        while(acceptedConversions<arm)tick();
        cutSite=site;cutKind=kind;cutArmed=true;
        unsigned budget=10000;while(!cutFired&&budget--)tick();
        assert(budget&&cutFired&&!completedDecisions&&!Printer::zOffset.senseMicrometers());
        decisions(1);
        assert(acceptedConversions==cutSamples+10&&Printer::zOffset.senseMicrometers()==13
            &&"driver-call interruption reused the old numerical window");
        assert(Printer::senseOffsetControl.limits().thresholdDigits==1500&&!PrintLine::directMoveActive());
        assert(DriverWitness::breaks==1);
        ++cases;
    }
    assert(cases==144&&interruptsEnabled&&!zPulse);
    std::puts("ADC cuts: 144 actual publication/submission/transfer/return cuts; context/P-ABA/direct/pressure, Free/Ready/Hold and clock wrap PASS");
}
int main(int argc,char** argv){
    if(argc==2){assert(!std::strcmp(argv[1],"adc-cuts"));driverCutMatrix();return 0;}
    assert(argc==1);basicGainAndFreshness();demandRetirement();serviceGapAndRates();continuousShortMoves();lowerAndOffsetSettlement();thermalBeforeOverwrite();finalCommitRaces();dirtyFooterRecovery();actualOwnerBoundaries();finishWithoutPublication();assert(interruptsEnabled&&!zPulse);
}
