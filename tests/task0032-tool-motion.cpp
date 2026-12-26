// Finite actual-source C1 regression. Hardware/drain/thermal stubs are explicit.
// Extract and run through the sibling task0032-tool-motion.py driver.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <limits>
#include <sstream>
#include <string>
#include <vector>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "AccessoryOutputs.h"
#include "Eeprom.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneSession.h"
#include "PhysicalEClock.h"
#include "clamps.inc"
#undef str
#undef xstr
using namespace EepromZones;
#define PSTR(x) x
std::vector<std::string> messages;
#define UI_STATUS(x) do { messages.emplace_back(x); } while (0)
#define UI_STATUS_UPD(x) UI_STATUS(x)
void injectTerminal();
extern bool busy;
bool resultObserved=false,observedResult=false;
void assertMicroStorageContext();
bool microOperation=false,driveDisabled=false,completedDrain=false;
bool homed=false;
bool injectThermalApply=false;
struct Device {
    std::array<uint8_t,4096> bytes;
    unsigned programs=0;
    bool allowForeground=true,dropNextWrite=false,terminalAtClean=false,resultPending=false;
    int terminalOnRead=-1,dropAddress=-1;
    unsigned transactionReads=0;
    unsigned injectedProgram=0,injectedRead=0;
    Device(){bytes.fill(0xff);}
    bool foreground() const {return allowForeground;}
    bool ready() const {return true;}
    uint32_t now() const {return 0;}
    uint8_t readReady(uint16_t p) {
        assertMicroStorageContext();++transactionReads;
        assert(!resultPending || (busy && !resultObserved));
        if(terminalOnRead==p) {terminalOnRead=-1;injectedRead=p;injectTerminal();}
        return bytes[p];
    }
    void updateReady(uint16_t p,uint8_t v) {
        assertMicroStorageContext();
        if(microOperation)assert(driveDisabled);
        assert(!resultPending || (busy && !resultObserved));
        ++programs;
        if(dropNextWrite || dropAddress==p) {dropNextWrite=false;dropAddress=-1;return;}
        bytes[p]=v;
        if(terminalAtClean && p==Header::StateInverse && v==uint8_t(~Header::Clean)) {
            terminalAtClean=false;injectedProgram=programs;injectTerminal();
        }
    }
    void service(){assert(false);}
} device;
bool busy=false,loaded=false,settingsFaultLatched=false;
volatile bool outputsAdmitted=false;
bool publicationExpectedOwned=false;
Session<Device> session(){return Session<Device>(device,busy,configuredProfile());}
Field at(Field field,uint8_t delta){return shifted(field,delta);}

namespace Com {
    void printErrorFLN(const char* x){messages.emplace_back(x);}
    void printFLN(const char* x){messages.emplace_back(x);}
    void printF(const char* x){messages.emplace_back(x);}
    template<class T> void printFLN(const char* x,T v){std::ostringstream s;s<<x<<v;messages.push_back(s.str());}
    template<class T> void printF(const char* x,T v){printFLN(x,v);}
}
namespace HAL {float maxExtruderTimerFrequency(){return PhysicalEClock::timerHz;}}
namespace RMath {
    template<class T> T max(T a,T b){return std::max(a,b);}
    template<class T> T min(T a,T b){return std::min(a,b);}
}
bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool old=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=old;}
};
#include "SenseOffsetControl.h"
struct TemperatureController {
    float targetTemperatureC=0;
    static bool autotuneActive(){return false;}
    void invalidatePidCalibration(){assert(false);}
    uint8_t cutoff=120;
    void setTargetTemperature(float x){targetTemperatureC=x;}
    bool setBedEmergencyCutoff(uint8_t x){cutoff=x;return true;}
    void updateTempControlVars(){if(injectThermalApply){injectThermalApply=false;injectTerminal();}}
};
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
TemperatureController heaters[NUM_TEMPERATURE_LOOPS];
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
TemperatureController& heatedBedController=heaters[NUM_EXTRUDER];

#include "tool-offsets.inc"
struct Extruder {
    uint8_t id=0;
    ToolOffsets offsetMM{0,0};
    float stepsPerMM=2,maxAcceleration=10000,maxFeedrate=1,maxEJerk=1,advanceL=0;
    TemperatureController tempControl;
    static Extruder* current;
    static void applyCurrentSettings();
    static bool selectExtruderById(uint8_t,bool=false);
#include "motion-jerk-getter.inc"
private:
    static float motionJerk_;
};
Extruder extruder[NUM_EXTRUDER];
Extruder* Extruder::current=extruder;
#include "motion-jerk-storage.inc"

unsigned toolOffsetMoves = 0;
struct Printer {
    static SenseOffsetControl senseOffsetControl;
    static float axisStepsPerMM_[4],axisMMPerSteps_[4],maxFeedrate_[4];
    static float maxTravelAccelerationMMPerSquareSecond_[4],maxAccelerationMMPerSquareSecond_[4];
    static uint32_t maxTravelAccelerationStepsPerSquareSecond_[4],maxPrintAccelerationStepsPerSquareSecond_[4];
    static bool injectedFault,locked,motionFault,menuPaused;
    static void stopForSettingsFault(){injectedFault=true;}
    struct Job {
        bool active=false,terminal=false,completion=false;
        bool isBusy()const{return active || completion;}
        bool isIdle()const{return !active && !completion && !terminal;}
        bool commandsBlocked()const{return terminal;}
        bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked()const{return terminal;}
    };
    struct Pause {
        float values[4]={0,100.25f,16.125f,1.25f};bool blocked=false;
        bool blocksCalibration()const{return blocked;}
    };
    struct Layers {int32_t start=0;unsigned resets=0;void resetTracking(int32_t value){assert(driveDisabled);start=value;++resets;}};
    struct Offset {unsigned refreshes=0;float steps=0;void refreshSteps(float v){assert(driveDisabled);steps=v;++refreshes;}};
    struct Output {
        enum class Inhibit:uint8_t {MotorsDisabled};
        uint32_t interval=0;
        bool enabled=false,inhibited=false;
        unsigned intervalPublications=0,advancePublications=0,directionResets=0;
        void setStepInterval(uint32_t v){assert(!publicationExpectedOwned || busy);interval=v;++intervalPublications;}
        void setAdvanceEnabled(bool v){assert(!publicationExpectedOwned || busy);enabled=v;++advancePublications;}
        void resetDirection(){++directionResets;}
        void inhibit(Inhibit){inhibited=true;}
    };
    static Job printJob;
    static int32_t manualExtrusionSteps();
    static Pause pause;
    static Output extrusionOutput;
    static Layers layers;static Offset zOffset;
    static float lengths[3];
    static void setXYStepsPerMm(float v){assert(driveDisabled);axisStepsPerMM_[X_AXIS]=axisStepsPerMM_[Y_AXIS]=v;}
    static float axisLengthMm(unsigned a){assert(a<3);return lengths[a];}
    static void disableAllSteppersNow();
    static void updateDerivedParameter();
    static void lockMovement(){locked=true;}
    static void latchMotionFault(){motionFault=true;injectTerminal();}
    static float stepsPerMm(unsigned a){return axisStepsPerMM_[a];}
    static float axisMaxFeedrate(unsigned a){return maxFeedrate_[a];}
    static void setAxisMaxFeedrate(unsigned a,float v){maxFeedrate_[a]=v;}
    static bool isMenuMode(unsigned){return menuPaused;}
    static void beginSenseOffsetSelection(){}
    static void setHomed(bool x,bool y,bool z){assert(!x && !y && !z);homed=false;}
    static bool isAxisHomed(unsigned){return homed;}
    static int32_t directSteps(unsigned){assert(false);return 0;}
    static bool toolHomingRequired(){return false;}
    static void requireToolHoming(uint8_t){assert(false);}
    static void offsetRelativeStepsCoordinates(int32_t x,int32_t y,int32_t z,int32_t e){assert(!x&&!y&&!z&&!e);++toolOffsetMoves;}
    static void applyAdvanceSettings();
#include "apply-tool.inc"
};
using ExtrusionOutput=Printer::Output;
SenseOffsetControl Printer::senseOffsetControl{180};
float Printer::axisStepsPerMM_[4]={},Printer::axisMMPerSteps_[4]={},Printer::maxFeedrate_[4]={};
float Printer::maxTravelAccelerationMMPerSquareSecond_[4]={},Printer::maxAccelerationMMPerSquareSecond_[4]={};
uint32_t Printer::maxTravelAccelerationStepsPerSquareSecond_[4]={},Printer::maxPrintAccelerationStepsPerSquareSecond_[4]={};
bool Printer::injectedFault=false,Printer::locked=false,Printer::motionFault=false,Printer::menuPaused=false;
Printer::Job Printer::printJob;
#include "panel-e-steps.inc"
Printer::Pause Printer::pause;
Printer::Output Printer::extrusionOutput;
Printer::Layers Printer::layers;Printer::Offset Printer::zOffset;
float Printer::lengths[3]={};
void injectTerminal(){
    Printer::printJob.terminal=true;Printer::locked=true;outputsAdmitted=false;
    Printer::extrusionOutput.inhibited=true;
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]->targetTemperatureC=0;
}
struct PrintLine {
    static bool queued,direct;
    static bool hasLines(){return queued;}
    static bool directMoveActive(){return direct;}
};
bool PrintLine::queued=false,PrintLine::direct=false;
bool scanActive=false;
bool isAnyScanRunning(){return scanActive;}
unsigned exclusionDepth=0,waitCalls=0;
bool waitAccepted=true;
std::function<void()> duringWait;
struct UIDisplay {
    struct ScopedActionExclusion {
        explicit ScopedActionExclusion(UIDisplay&){++exclusionDepth;}
        ~ScopedActionExclusion(){--exclusionDepth;}
    };
    void changeExtruderSetting(int,int8_t);
    void changeMicrostepSetting(int,int8_t);
    void setStatusP(const char* s){messages.emplace_back(s);}
    void refreshPage(){}
    void dismissRecoveryDialog(){assert(!outputsAdmitted&&Printer::injectedFault);}
} uid;
struct Commands {
    enum class MotionWait:uint8_t {AllOutputs};
    enum class PauseWait:uint8_t {Resume,Cancel};
    static bool waitForMotion(MotionWait,PauseWait){assert(exclusionDepth);++waitCalls;if(duringWait)duringWait();if(microOperation && waitAccepted)completedDrain=true;return waitAccepted;}
};
struct {uint8_t mask=0xff;bool readyFor(uint8_t channels){return (mask&channels)==channels;}} motorWake;

// Hardware/XYZ maintenance adapters are explicit fixture boundaries. The
// production UI, EEPROM owner, storage, field validation and E Apply are real.
void assertMicroStorageContext(){
    if(microOperation)assert(busy && completedDrain && exclusionDepth && interruptsEnabled);
}
void Printer::disableAllSteppersNow(){
    assert(exclusionDepth && interruptsEnabled && completedDrain && !PrintLine::queued && !PrintLine::direct && !scanActive);
    driveDisabled=true;homed=false;locked=true;extrusionOutput.inhibited=true;
}
unsigned derivedCalls=0,driverWrites=0,meshInvalidations=0,workingMeshInvalidations=0;
bool meshAccepts=true;
void Printer::updateDerivedParameter(){assert(driveDisabled && exclusionDepth && interruptsEnabled);++derivedCalls;}
namespace Drv8711 {
    uint8_t modes[5]={5,5,4,5,5};
    MicrostepMode microstepMode(MicrostepGroup group){return static_cast<MicrostepMode>(modes[group==MicrostepGroup::XY?X_AXIS:E_AXIS]);}
    void setMicrostepMode(MicrostepGroup group,MicrostepMode value){
        assert(busy && driveDisabled && exclusionDepth && completedDrain && interruptsEnabled);
        const uint8_t a=group==MicrostepGroup::XY?X_AXIS:E_AXIS;
        assert(device.bytes[group==MicrostepGroup::XY?0x0827:0x08c3]==modeValue(value));
        assert(device.bytes[Header::State]==Header::Clean && device.bytes[Header::StateInverse]==uint8_t(~Header::Clean));
        modes[a]=modes[a+1]=modeValue(value);driverWrites+=2;
    }
}
void invalidateBedMeshForReload(){assert(driveDisabled && exclusionDepth && interruptsEnabled);++workingMeshInvalidations;}
#include "persist-owner.inc"
bool invalidateMeshes(){
    assert(driveDisabled && completedDrain && exclusionDepth && interruptsEnabled);++meshInvalidations;
    if(!meshAccepts){failSettings(Result::TransportFault);return false;}return true;
}
#include "store-microstep.inc"
#include "ui-microstep.inc"
#include "store-tool.inc"
#include "apply-current.inc"
#include "apply-advance.inc"
const char ui_text_home_unknown[]="home unknown",ui_text_set_origin[]="set origin";
void showError(const char*,const char*){assert(false);}
#include "select-tool.inc"
bool observeToolStore(uint8_t tool,EEPROM::ToolMotionSetting setting,float proposed) {
    assert(device.resultPending&&!resultObserved);
    observedResult=EEPROM::storeToolMotion(tool,setting,proposed);
    resultObserved=true;
    return observedResult;
}
#include "ui-tool.inc"

using Setting=EEPROM::ToolMotionSetting;
constexpr Setting fields[]={Setting::Steps,Setting::Advance,Setting::Acceleration,Setting::Feedrate,Setting::Jerk};
constexpr Field schema[]={Field::F_E0_STEPS_PER_MM,Field::F_E0_ADVANCE_L,Field::F_E0_MAX_ACCELERATION,Field::F_E0_MAX_FEEDRATE,Field::F_E0_MAX_START_FEEDRATE};
constexpr int actions[2][5]={
    {UI_ACTION_EXTR_STEPS_E0,UI_ACTION_ADVANCE_L_E0,UI_ACTION_EXTR_ACCELERATION_E0,UI_ACTION_EXTR_MAX_FEEDRATE_E0,UI_ACTION_EXTR_START_FEEDRATE_E0},
    {UI_ACTION_EXTR_STEPS_E1,UI_ACTION_ADVANCE_L_E1,UI_ACTION_EXTR_ACCELERATION_E1,UI_ACTION_EXTR_MAX_FEEDRATE_E1,UI_ACTION_EXTR_START_FEEDRATE_E1}};

bool storeTool(uint8_t tool,Setting setting,float proposed){
    resultObserved=observedResult=false;
    device.resultPending=true;
    const bool result=observeToolStore(tool,setting,proposed);
    device.resultPending=false;
    return result;
}
void editTool(int action,int8_t increment){
    resultObserved=observedResult=false;
    device.resultPending=true;
    uid.changeExtruderSetting(action,increment);
    device.resultPending=false;
}
void assertEffectiveJerk(){
    // Independent real-number form; tolerate the production binary32 intermediates.
    const auto& tool=*Extruder::current;
    const double minimum=1.41*std::sqrt(2.0*tool.maxAcceleration/tool.stepsPerMM);
    const double expected=std::max(double(tool.maxEJerk),minimum);
    assert(std::fabs(double(Extruder::motionJerk())-expected)<=4*std::numeric_limits<float>::epsilon()*expected);
}

float live(uint8_t t,unsigned field){
    const auto& tool=extruder[t];
    switch(fields[field]){
    case Setting::Steps:return tool.stepsPerMM;
    case Setting::Advance:return tool.advanceL;
    case Setting::Acceleration:return tool.maxAcceleration;
    case Setting::Feedrate:return tool.maxFeedrate;
    case Setting::Jerk:return tool.maxEJerk;
    }
    assert(false);return 0;
}
Field toolField(uint8_t tool,unsigned field){return shifted(schema[field],tool*((field==0 || field==2)?8:32));}
float stored(uint8_t tool,unsigned field){
    auto s=session();uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
    const uint8_t id=(field==0 || field==2)?uint8_t(ECalibration):uint8_t(Extruder0Motion+tool);
    assert(s.read(id,data,length(id),alerts)==Result::Ok);
    BlockDecoder d(id,data,length(id));
    return d.f32(toolField(tool,field));
}
void seed(float feed=1,float jerk=1,float step=2,float accel=10000){
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]=&heaters[h];
    FactoryDefaults defaults(1.0f,5);auto s=session();Inspection state;
    assert(s.restore(defaults,state)==Result::Ok);
    for(uint8_t t=0;t<NUM_EXTRUDER;++t){
        const Patch calibration[]={Patch::real(toolField(t,0),step),Patch::real(toolField(t,2),accel)};
        const Patch motion[]={Patch::real(toolField(t,1),0),Patch::real(toolField(t,3),feed),Patch::real(toolField(t,4),jerk)};
        assert(s.patch(calibration,2)==Result::Ok);
        assert(s.patch(motion,3)==Result::Ok);
        auto& e=extruder[t];e.id=t;e.stepsPerMM=step;e.maxAcceleration=accel;e.maxFeedrate=feed;e.maxEJerk=jerk;e.advanceL=10;
    }
    loaded=outputsAdmitted=true;
    Extruder::applyCurrentSettings();Printer::applyAdvanceSettings();
    assert(!Printer::motionFault && !settingsFaultLatched && !Printer::printJob.terminal);
    assertEffectiveJerk();
}
void assertHealthy(){assert(!busy && !settingsFaultLatched && !Printer::printJob.terminal && !Printer::injectedFault && outputsAdmitted);}
void assertTerminal(){assert(!busy && !outputsAdmitted && Printer::locked && (settingsFaultLatched || Printer::printJob.terminal));}
void assertOnlyField(uint8_t tool,unsigned field,float expected,const std::array<std::array<float,5>,NUM_EXTRUDER>& previous){
    for(unsigned t=0;t<NUM_EXTRUDER;++t)for(unsigned f=0;f<5;++f)
        assert(live(t,f)==((t==tool && f==field)?expected:previous[t][f]));
}
std::array<std::array<float,5>,NUM_EXTRUDER> snapshot(){
    std::array<std::array<float,5>,NUM_EXTRUDER> out{};
    for(unsigned t=0;t<NUM_EXTRUDER;++t)for(unsigned f=0;f<5;++f)out[t][f]=live(t,f);
    return out;
}

// End-to-end actual-source microstep UI/EEPROM cases. Hardware programming,
// XYZ derived refresh and the external mesh store are explicit adapters.
Field microModeField(uint8_t axis){
    assert(axis!=Z_AXIS);
    return axis<E_AXIS?Field::F_RF_MICRO_STEPS_XY:Field::F_RF_MICRO_STEPS_E;
}
Field microStepsField(uint8_t axis){
    if(axis<E_AXIS)return axis==Z_AXIS?Field::F_ZAXIS_STEPS_PER_MM:Field::F_XYAXIS_STEPS_PER_MM;
    return shifted(Field::F_E0_STEPS_PER_MM,(axis-E_AXIS)*8);
}
void prepareMicrostep(){
    seed(25,1,280,1000);
    auto s=session();uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
    assert(s.read(Geometry,data,length(Geometry),alerts)==Result::Ok);
    BlockDecoder geometry(Geometry,data,length(Geometry));
    for(uint8_t a=0;a<3;++a){
        Printer::axisStepsPerMM_[a]=geometry.f32(microStepsField(a));
        Printer::lengths[a]=geometry.f32(shifted(Field::F_X_LENGTH,4*a));
        if(a!=Z_AXIS)Drv8711::modes[a]=geometry.u8(microModeField(a));
        Printer::pause.values[a]=16.125f*(a+1);
    }
    assert(s.read(ECalibration,data,length(ECalibration),alerts)==Result::Ok);
    BlockDecoder calibration(ECalibration,data,length(ECalibration));
    Drv8711::modes[E_AXIS]=Drv8711::modes[E_AXIS+1]=calibration.u8(Field::F_RF_MICRO_STEPS_E);
    // Deliberately different, independently valid live settings must not be
    // captured by a resolution save. The committed bytes are the oracle.
    for(uint8_t t=0;t<NUM_EXTRUDER;++t){
        auto& e=extruder[t];e.maxFeedrate=24-t;e.maxAcceleration=900-100*t;
        e.maxEJerk=.75f;e.offsetMM.restoreAxis(0,.125f*(t+1));e.offsetMM.restoreAxis(1,-.25f*(t+1));
        e.advanceL=t?30:10;
    }
    Printer::lengths[X_AXIS]+=1;
    Extruder::applyCurrentSettings();
}
void setMicroMode(uint8_t axis,uint8_t mode){
    auto s=session();const Patch patch=Patch::byte(microModeField(axis),mode);
    assert(s.patch(&patch,1)==Result::Ok);
    const uint8_t first=axis<E_AXIS?X_AXIS:E_AXIS;
    Drv8711::modes[first]=Drv8711::modes[first+1]=mode;
}
void setCustomZCalibration(){
    const float steps=1249.75f;
    const Patch calibration=Patch::real(microStepsField(Z_AXIS),steps);
    auto s=session();assert(s.patch(&calibration,1)==Result::Ok);
    Printer::axisStepsPerMM_[Z_AXIS]=steps;
}
void allowMicroField(std::array<bool,4096>& allowed,Field field,uint8_t width){
    for(uint8_t n=0;n<width;++n)allowed[address(field)+n]=true;
}
void assertUnrelatedPayloads(const std::array<uint8_t,4096>& prior,const std::array<bool,4096>& allowed){
    for(uint8_t id=1;id<=Last;++id)
        for(uint8_t n=0;n<length(id);++n){
            const uint16_t p=address(id)+PayloadOffset+n;
            if(!allowed[p])assert(device.bytes[p]==prior[p]);
        }
}
void runMicrostep(const std::string& name){
#if NUM_EXTRUDER==1
    if(name=="micro-e-active1" || name=="micro-e-second-calibration"){
        printf("{\"name\":\"%s\",\"skipped\":true,\"reason\":\"single tool\"}\n",name.c_str());return;
    }
#endif
    prepareMicrostep();
    int action=UI_ACTION_MICROSTEPS_E;int8_t increment=1;
    bool directOwner=false,expectFault=false,expectDenied=false,expectNoChange=false;
    auto ownerGroup=Drv8711::MicrostepGroup::E;
    auto ownerMode=Drv8711::MicrostepMode::Steps64;
    if(name=="micro-e-high-low"){
        extruder[0].advanceL=30;
#if NUM_EXTRUDER>1
        extruder[1].advanceL=10;
#endif
    }else if(name=="micro-e-active1"){
#if NUM_EXTRUDER>1
        Extruder::current=extruder+1;Extruder::applyCurrentSettings();Printer::applyAdvanceSettings();
#endif
    }else if(name=="micro-e-down")increment=-1;
    else if(name=="micro-e-multistep"){setMicroMode(E_AXIS,4);increment=2;}
    else if(name=="micro-e-unequal-steps"){
        extruder[0].stepsPerMM=220;
#if NUM_EXTRUDER>1
        extruder[1].stepsPerMM=310;
#endif
    }
    else if(name=="micro-e-max-noop" || name=="micro-e-min-noop" ||
            name=="micro-xy-max-noop" || name=="micro-xy-min-noop"){
        const bool xy=name.compare(0,8,"micro-xy")==0;
        const bool maximum=name.find("-max-")!=std::string::npos;
        const unsigned first=xy?X_AXIS:E_AXIS;
        action=xy?UI_ACTION_MICROSTEPS_XY:UI_ACTION_MICROSTEPS_E;
        setMicroMode(first,maximum?6:4);
        increment=maximum?1:-1;homed=true;expectNoChange=true;
    }
    else if(name=="micro-xy-multistep"){
        action=UI_ACTION_MICROSTEPS_XY;setMicroMode(X_AXIS,4);increment=2;
    }
    else if(name=="micro-live-mode-mismatch"){
        Drv8711::modes[E_AXIS]=Drv8711::modes[E_AXIS+1]=4;
        expectFault=true;
    }else if(name=="micro-xy" || name=="micro-mesh-fault"){
        action=UI_ACTION_MICROSTEPS_XY;
        // An independent Z calibration survives edits to XY.
        setCustomZCalibration();
        if(name=="micro-mesh-fault"){meshAccepts=false;expectFault=true;}
    }
    else if(name=="micro-corrupt-first" || name=="micro-corrupt-second"){
        const uint8_t t=name=="micro-corrupt-first"?0:NUM_EXTRUDER-1;
        device.bytes[address(microStepsField(E_AXIS+t))]^=1;expectFault=true;
    }else if(name=="micro-write-fault"){device.dropNextWrite=true;expectFault=true;}
    else if(name=="micro-second-write-fault"){
        device.dropAddress=address(microStepsField(E_AXIS+NUM_EXTRUDER-1))+2;expectFault=true;
    }else if(name=="micro-read-fault"){device.allowForeground=false;expectFault=true;}
    else if(name=="micro-invalid-geometry"){
        action=UI_ACTION_MICROSTEPS_XY;Printer::axisStepsPerMM_[X_AXIS]=std::numeric_limits<float>::quiet_NaN();expectDenied=true;
    }else if(name=="micro-invalid-mode"){
        directOwner=true;ownerMode=static_cast<Drv8711::MicrostepMode>(7);expectDenied=true;
    }else if(name=="micro-invalid-unknown"){
        directOwner=true;ownerGroup=static_cast<Drv8711::MicrostepGroup>(255);expectDenied=true;
    }else if(name=="micro-terminal-commit")device.terminalAtClean=true;
    else if(name=="micro-denied-busy"){Printer::printJob.active=true;expectDenied=true;}
    else if(name=="micro-denied-paused"){Printer::pause.blocked=true;expectDenied=true;}
    else if(name=="micro-denied-queued"){PrintLine::queued=true;expectDenied=true;}
    else if(name=="micro-denied-direct"){PrintLine::direct=true;expectDenied=true;}
    else if(name=="micro-denied-scan"){scanActive=true;expectDenied=true;}
    else if(name=="micro-denied-completion"){Printer::printJob.completion=true;expectDenied=true;}
    else if(name=="micro-denied-blockall"){Printer::injectedFault=true;expectDenied=true;}
    else if(name=="micro-denied-drain"){waitAccepted=false;expectDenied=true;}
    else if(name=="micro-e-second-calibration"){
#if NUM_EXTRUDER>1
        extruder[1].stepsPerMM=200000;expectDenied=true;
#endif
    }else if(name=="micro-xy-live-y-travel"){
        // The stored lengths and live X would all fit the doubled scale.
        action=UI_ACTION_MICROSTEPS_XY;
        Printer::lengths[Y_AXIS]=2000000.0f;
        const float xy=Printer::stepsPerMm(X_AXIS);
        assert(MotionNumericDomain::cartesianGeometry(xy,Printer::lengths[Y_AXIS],0));
        assert(!MotionNumericDomain::cartesianGeometry(2*xy,Printer::lengths[Y_AXIS],0));
        expectDenied=true;
    }else if(name=="micro-xy-resolution"){
        // Both travels still fit, but the selectable acceleration no longer does.
        action=UI_ACTION_MICROSTEPS_XY;
        auto s=session();
        const Patch high=Patch::real(Field::F_XYAXIS_STEPS_PER_MM,100000.0f);
        assert(s.patch(&high,1)==Result::Ok);
        Printer::axisStepsPerMM_[X_AXIS]=Printer::axisStepsPerMM_[Y_AXIS]=100000.0f;
        for(uint8_t a=0;a<2;++a)assert(MotionNumericDomain::cartesianGeometry(200000,Printer::lengths[a],0));
        assert(!MotionNumericDomain::axisResolution(200000,ACCELERATION_MIN_XY,ACCELERATION_MAX_XY));
        expectDenied=true;
    }else if(name=="micro-xy-second-calibration"){
        action=UI_ACTION_MICROSTEPS_XY;Printer::axisStepsPerMM_[Y_AXIS]=400000;expectDenied=true;
    }else assert(name=="micro-e-low-high");
    const auto oldBytes=device.bytes;const unsigned oldPrograms=device.programs,oldReads=device.transactionReads;
    const auto oldLive=snapshot();const unsigned oldIntervals=Printer::extrusionOutput.intervalPublications;
    std::array<uint8_t,5> oldModes;std::array<float,5> oldSteps{};
    std::array<float,4> oldPark;
    std::array<float,NUM_EXTRUDER> oldAdvance;std::array<std::array<float,2>,NUM_EXTRUDER> oldOffsets;
    for(uint8_t a=0;a<5;++a){oldModes[a]=Drv8711::modes[a];if(a<3)oldSteps[a]=Printer::stepsPerMm(a);else if(a-E_AXIS<NUM_EXTRUDER)oldSteps[a]=extruder[a-E_AXIS].stepsPerMM;}
    for(uint8_t a=0;a<4;++a)oldPark[a]=Printer::pause.values[a];
    for(uint8_t t=0;t<NUM_EXTRUDER;++t){oldAdvance[t]=extruder[t].advanceL;oldOffsets[t]={extruder[t].offsetMM[0],extruder[t].offsetMM[1]};}
    microOperation=true;
    if(directOwner){
        // Impossible-group/invalid-payload owner controls deliberately bypass
        // the UI, after explicitly arranging its disabled caller contract.
        completedDrain=true;
        UIDisplay::ScopedActionExclusion guard(uid);assert(!EEPROM::storeMicrostepConfiguration(ownerGroup,ownerMode));
    }else uid.changeMicrostepSetting(action,increment);
    microOperation=false;
    const unsigned ownerReads=device.transactionReads-oldReads;
    assert(exclusionDepth==0 && !busy && interruptsEnabled);
    if(expectDenied){
        assert(!driveDisabled && driverWrites==0 && device.programs==oldPrograms && device.bytes==oldBytes && snapshot()==oldLive);
        assert(!settingsFaultLatched && meshInvalidations==0);
    }else if(expectFault){
        // A preflight SettingsFault revokes admission and latches injectedFault
        // before any driver disable. Timer0 start/compare and Timer1 motor
        // admission also gate on injectedFault; no MotorsDisabled bit is required
        // until the regular drained disable transaction has actually run.
        assertTerminal();
        assert(settingsFaultLatched && Printer::injectedFault && !loaded && !outputsAdmitted);
        assert(Printer::locked && (Printer::extrusionOutput.inhibited || Printer::injectedFault));
        const bool disabledBeforeFault=name=="micro-mesh-fault" ||
            name=="micro-write-fault" || name=="micro-second-write-fault";
        assert(driveDisabled==disabledBeforeFault);
        assert(Printer::extrusionOutput.inhibited==disabledBeforeFault);
        assert(heatedBedController.cutoff==0);
        for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h)assert(tempController[h]->targetTemperatureC==0);
        assert(driverWrites==0 && derivedCalls==0 && snapshot()==oldLive);
        for(uint8_t a=0;a<5;++a)assert(Drv8711::modes[a]==oldModes[a]);
        for(uint8_t a=0;a<3;++a)assert(Printer::stepsPerMm(a)==oldSteps[a]);
        if(name=="micro-second-write-fault"){
            auto s=session();uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
            assert(s.read(ECalibration,data,length(ECalibration),alerts)!=Result::Ok);
            using IO=ReadyByteIO<Device>;IO io(device);Storage<IO> store(io,configuredProfile());
            const auto state=store.inspect();
            assert(!state.clean && (state.uncertain&blockBit(ECalibration))==blockBit(ECalibration));
        }else if(name!="micro-write-fault")assert(device.programs==oldPrograms && device.bytes==oldBytes);
    }else if(name=="micro-terminal-commit"){
        assertTerminal();assert(Printer::printJob.emergencyLocked() && Printer::locked && !outputsAdmitted && Printer::extrusionOutput.inhibited);
        assert(driverWrites==0 && snapshot()==oldLive);
        auto reader=session();uint8_t committed[MaxPayload];uint32_t alerts=AllAlerts;
        assert(reader.read(ECalibration,committed,length(ECalibration),alerts)==Result::Ok);
        assert(committed[0]==6);
    }else{
        assertHealthy();
        std::array<bool,4096> allowed{};
        if(!directOwner){
            const uint8_t first=action==UI_ACTION_MICROSTEPS_XY?X_AXIS:E_AXIS;
            const uint8_t last=first+1;
            const uint8_t expectedMode=uint8_t(std::max(4,std::min(6,int(oldModes[first])+int(increment))));
            unsigned expectedDrivers=0;bool activeChanged=false;
            for(uint8_t a=first;a<=last;++a){
                assert(Drv8711::modes[a]==expectedMode);
                auto reader=session();uint8_t committed[MaxPayload];uint32_t alerts=AllAlerts;
                const uint8_t block=blockOf(address(microModeField(a)));
                assert(reader.read(block,committed,length(block),alerts)==Result::Ok);
                BlockDecoder decoded(block,committed,length(block));
                assert(decoded.u8(microModeField(a))==expectedMode);
                if(oldModes[a]==expectedMode)continue;
                ++expectedDrivers;allowMicroField(allowed,microModeField(a),1);
                const float factor=float(1U<<expectedMode)/float(1U<<oldModes[a]);
                if(a<3 || a-E_AXIS<NUM_EXTRUDER){
                    const float expected=oldSteps[a]*factor;
                    assert((a<3?Printer::stepsPerMm(a):extruder[a-E_AXIS].stepsPerMM)==expected);
                    assert(decoded.f32(microStepsField(a))==expected);
                    allowMicroField(allowed,microStepsField(a),4);
                }
                if(a>=E_AXIS && a-E_AXIS==Extruder::current->id)activeChanged=true;
            }
            assert(Printer::manualExtrusionSteps()==lroundf(Extruder::current->stepsPerMM * DEFAULT_MANUAL_MM_E));
            assert(driverWrites==expectedDrivers);
            assert(Printer::extrusionOutput.intervalPublications==oldIntervals+unsigned(activeChanged));
            assert(meshInvalidations==unsigned(first<E_AXIS && expectedDrivers));
            assert(!workingMeshInvalidations && !Printer::layers.resets && !Printer::zOffset.refreshes);
            assert(Printer::stepsPerMm(Z_AXIS)==oldSteps[Z_AXIS] && Drv8711::modes[Z_AXIS]==4);
            assert(derivedCalls==unsigned(first<E_AXIS && expectedDrivers));
            if(expectNoChange){
                assert(!expectedDrivers && !waitCalls && !completedDrain && !driveDisabled && homed);
                assert(!Printer::locked && !Printer::extrusionOutput.inhibited && !ownerReads);
            }else assert(expectedDrivers && waitCalls==1 && driveDisabled && completedDrain);
        }
        assertUnrelatedPayloads(oldBytes,allowed);
        for(uint8_t t=0;t<NUM_EXTRUDER;++t){
            assert(extruder[t].advanceL==oldAdvance[t] && extruder[t].offsetMM[0]==oldOffsets[t][0] && extruder[t].offsetMM[1]==oldOffsets[t][1]);
            for(unsigned f=1;f<5;++f)assert(live(t,f)==oldLive[t][f]);
            assert(stored(t,1)==0);
        }
        if(expectNoChange)assert(device.programs==oldPrograms && device.bytes==oldBytes);
        auto s=session();uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
        for(uint8_t id=1;id<=Last;++id)assert(s.read(id,data,length(id),alerts)==Result::Ok);
    }
    for(uint8_t a=0;a<4;++a)assert(Printer::pause.values[a]==oldPark[a]);
    // No absent Extruder is accessed: its block keeps 28 canonical zero bytes.
#if NUM_EXTRUDER==1
    if(!expectFault){for(uint8_t p=0;p<20;++p)assert(device.bytes[address(Extruder1Motion)+PayloadOffset+p]==0);}
#endif
    printf("{\"name\":\"%s\",\"eepromWrites\":%u,\"eepromReads\":%u,\"driverWrites\":%u,\"settingsFault\":%s,\"terminal\":%s,\"directOwnerControl\":%s}\n",name.c_str(),device.programs-oldPrograms,ownerReads,driverWrites,settingsFaultLatched?"true":"false",Printer::printJob.terminal?"true":"false",directOwner?"true":"false");
}

// Decoded M206 with an idle, cold machine. Production edit and tool-motion
// publication, unrelated branches forbidden. XYZ refresh is outside this test.
struct GCode {
    int32_t P,T,S;
    float X;
    bool hasP() const {return true;}
    bool hasT() const {return true;}
    bool hasS() const {return false;}
    bool hasX() const {return true;}
};
bool idle(){return true;}
bool heatersOff(){return true;}
namespace BedMesh {bool setManualOffset(int32_t){assert(false);return false;}}
namespace AccessoryOutputs {
    void initializeBoardOutputs(){assert(false);}
    void initializeCaseLight(){assert(false);}
    void set(Output,char){assert(false);}
}
TemperatureController& controller(uint8_t){assert(false);return heatedBedController;}
unsigned loadedBlocks=0;
struct LiveSettings {
    uint8_t bedCutoff() const {return 0;}
    bool applyDriveLimits(uint8_t,const uint8_t*,uint8_t,const Patch*,uint8_t){assert(false);return false;}
    bool applyBlock(uint8_t id,const uint8_t* data,uint8_t n,uint32_t){
        ++loadedBlocks;
        assert(validBlock(id,data,n));
        BlockDecoder d(id,data,n);
        switch(id){
#include "publish-tool.inc"
        default:return true; // load ignores all non-tool blocks after real validation
        }
        return d.good();
    }
    void finishMotion(){Extruder::applyCurrentSettings();Printer::applyAdvanceSettings();}
};
#include "m206.inc"
#include "ScanSettings.h"
#include "CalibrationScan.h"
uint32_t pending=AllAlerts;
constexpr uint32_t OrdinaryAlerts=AllAlerts&~blockBit(BedSafety);
namespace CaseFan {void initialize(){assert(false);}}
void reportRecovery(){}
#include "load-full.inc"

// A clean old image can contain two separately valid, incompatible records.
// Bypass current edit guards to exercise the real restore/load path.
void runLegacy(uint8_t tool,bool valid){
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]=&heaters[h];
    for(uint8_t i=0;i<NUM_EXTRUDER;++i)extruder[i].id=i;
    const float feed=MotionNumericDomain::floatFromBits(valid?0x37f42403u:0x37f42402u);
    assert(bool(PhysicalEClock::prepareInterval(feed,2))==valid);
    auto factory=[=](uint8_t id,uint8_t* data,uint8_t n){
        if(!FactoryDefaults(1,5)(id,data,n))return false;
        BlockEncoder w(id,data,n);
        if(id==ECalibration)w.f32(toolField(tool,0),2);
        if(id==Extruder0Motion+tool){
            w.f32(toolField(tool,3),feed);w.f32(toolField(tool,4),feed);
        }
        assert(validBlock(id,data,n));
        return true;
    };
    using IO=ReadyByteIO<Device>;IO io(device);Storage<IO> store(io,configuredProfile());
    assert(store.initialize(factory));
    const auto prior=device.bytes;
    const bool ready=loadFull(false,true);
    if(valid){
        assert(ready && loaded && outputsAdmitted && prior==device.bytes && loadedBlocks==Last);
        if(tool)assert(Extruder::selectExtruderById(tool));
        assert(Printer::extrusionOutput.interval==PhysicalEClock::prepareInterval(feed,2));
        assertHealthy();
    }else{
        // No default rewrite or output admission for a cross-block fault.
        assert(!ready && !loaded && settingsFaultLatched && prior==device.bytes && !loadedBlocks && !driverWrites);
        assertTerminal();
    }
}


// At 4 steps/mm a feed of 0.00002 fits, at 2 it needs 6,250,000,000
// Timer0 ticks. A group edit must consider the inactive tool as well.
// pair 0 = both fail, 1 = live only, 2 = persisted only, 3 = positive control.
void runClock(const std::string& path,uint8_t tool,unsigned pair){
    const bool feed=path=="ui-feed" || path=="host-feed";
    const bool sibling=path=="host-advance";
    const bool mode=path=="mode";
    const float limit=MotionNumericDomain::floatFromBits(0x37f42403u);
    assert(!PhysicalEClock::prepareInterval(std::nextafter(limit,0.0f),2));
    assert(PhysicalEClock::prepareInterval(limit,2));
    const float low=pair==3?limit:0.00002f;
    const float storedFeed=feed || (pair==1 && !sibling)?1:low;
    const float liveFeed=feed || pair==2 || sibling?1:low;
    const float storedSteps=feed && pair!=1?2:4;
    const float liveSteps=(feed && pair!=2) || sibling?2:4;
    seed(1,low,4,6000);
    auto s=session();
    const auto calibration=Patch::real(toolField(tool,0),storedSteps);
    const auto motion=Patch::real(toolField(tool,3),storedFeed);
    assert(s.patch(&calibration,1)==Result::Ok && s.patch(&motion,1)==Result::Ok);
    auto& e=extruder[tool];e.stepsPerMM=liveSteps;e.maxFeedrate=liveFeed;
    assert(PhysicalEClock::prepareInterval(storedFeed,storedSteps) && PhysicalEClock::prepareInterval(liveFeed,liveSteps));
    Extruder::applyCurrentSettings();assertHealthy();
    const auto bytes=device.bytes;
    const auto prior=snapshot();
    const unsigned before=device.programs, published=Printer::extrusionOutput.intervalPublications;
    const uint32_t interval=Printer::extrusionOutput.interval;
    const auto jerk=Extruder::motionJerk();
    bool accepted=false;
    if(mode){
        microOperation=true;uid.changeMicrostepSetting(UI_ACTION_MICROSTEPS_E,-1);microOperation=false;
        assert(waitCalls==1 && completedDrain);
        accepted=driverWrites!=0;
    }else if(path.compare(0,3,"ui-")==0){
        editTool(actions[tool][feed?3:0],feed?-1:-2);
        assert(waitCalls==1 && resultObserved);accepted=observedResult;
    }else{
        // Unlike the field-only panel, M206 publishes the full tool-motion
        // block on any changed sibling, including Advance.
        GCode com{address(toolField(tool,sibling?1:feed?3:0)),3,0,sibling?20:feed?low:2};
        completedDrain=true;UIDisplay::ScopedActionExclusion guard(uid);
        accepted=EEPROM::update(&com);
    }
    assert(!exclusionDepth && interruptsEnabled && !busy);
    if(pair==3){
        assert(accepted && device.programs>before);
        assert(stored(tool,3)==low && e.maxFeedrate==low);
        if(!sibling)assert(stored(tool,0)==2 && e.stepsPerMM==2);
        else assert(stored(tool,1)==20 && e.advanceL==20);
        if(mode)assert(driverWrites==2 && Drv8711::modes[E_AXIS]==4);
        if(tool)assert(Extruder::selectExtruderById(tool));
        assert(Printer::extrusionOutput.interval==PhysicalEClock::prepareInterval(low,2));
    }else{
        assert(!accepted && !driveDisabled && !driverWrites && Drv8711::modes[E_AXIS]==5);
        assert(before==device.programs && bytes==device.bytes && prior==snapshot());
        assert(interval==Printer::extrusionOutput.interval && published==Printer::extrusionOutput.intervalPublications);
        assert(jerk==Extruder::motionJerk());
    }
    assertHealthy();
}

int main(int argc,char** argv){
    assert(argc==4);
    const std::string name=argv[1];const unsigned tool=unsigned(std::atoi(argv[2])),field=unsigned(std::atoi(argv[3]));
    assert(tool<2 && field<5);
    if(name.compare(0,6,"clock-")==0){
        if(tool<NUM_EXTRUDER){
            if(name=="clock-legacy")runLegacy(tool,field==3);
            else runClock(name.substr(6),tool,field);
        }
        printf("{\"name\":\"%s\",\"tool\":%u,\"pair\":%u,\"skipped\":%s}\n",
            name.c_str(),tool,field,tool<NUM_EXTRUDER?"false":"true");return 0;
    }
    if(name.compare(0,6,"micro-")==0){runMicrostep(name);return 0;}
    if((name=="store-field" || name=="ui-field" || name=="ui-fault-field") && tool>=NUM_EXTRUDER){
        printf("{\"name\":\"%s\",\"tool\":%u,\"field\":%u,\"skipped\":true}\n",name.c_str(),tool,field);return 0;
    }
    if(name=="uninitialized-cache"){
        assert(Extruder::motionJerk()==0 && !MotionNumericDomain::positive(Extruder::motionJerk()));
        printf("{\"name\":\"uninitialized-cache\",\"unadmitted\":true}\n");return 0;
    }
    if(name=="ui-high-feed")seed(90,80);
    else if(name=="ui-subunit-down" || name=="ui-subunit-up")seed(.75f,.1f);
    else if(name.find("companion-mode-")==0)seed(1,1,4,6000);
    else if(name=="unrepresentable-period")seed(.0001f,1e-9f);
    else seed(name=="ui-field" || name=="ui-fault-field"?4:1);
    const unsigned before=device.programs;
    const auto prior=snapshot();
    const float priorJerk=Extruder::motionJerk();
    const uint32_t priorInterval=Printer::extrusionOutput.interval;
    const unsigned priorIntervalPubl=Printer::extrusionOutput.intervalPublications;
    const unsigned priorAdvancePubl=Printer::extrusionOutput.advancePublications;
    bool result=true;

    if(name=="store-field" || name=="ui-field"){
        Printer::maxAccelerationMMPerSquareSecond_[E_AXIS]=1234;
        Printer::maxTravelAccelerationMMPerSquareSecond_[E_AXIS]=2345;
        Printer::maxPrintAccelerationStepsPerSquareSecond_[E_AXIS]=2468;
        Printer::maxTravelAccelerationStepsPerSquareSecond_[E_AXIS]=4690;
        const float directValues[]={3,0,9800,2,.5f};
        const float uiValues[]={3,0,9800,5,2};
        const float expected=name=="store-field"?directValues[field]:uiValues[field];
        publicationExpectedOwned=true;
        if(name=="store-field")result=storeTool(tool,fields[field],expected);
        else editTool(actions[tool][field],field==1 || field==2?-1:1);
        publicationExpectedOwned=false;
        assert(result && resultObserved && observedResult);assertHealthy();assertOnlyField(tool,field,expected,prior);
        assert(stored(tool,field)==expected && stored(tool,1)==0);
        if(field==1){assert(device.programs==before);assert(extruder[tool].advanceL==0);}
        else{assert(device.programs>before);assert(extruder[tool].advanceL==10);}
        const bool apply=tool==0 && field!=1;
        assert(Printer::extrusionOutput.intervalPublications==priorIntervalPubl+unsigned(apply));
        assert(Printer::extrusionOutput.advancePublications==priorAdvancePubl+unsigned(tool==0 && field==1));
        if(!apply)assert(Extruder::motionJerk()==priorJerk && Printer::extrusionOutput.interval==priorInterval);
        assertEffectiveJerk();
        assert(Printer::extrusionOutput.enabled==(tool!=0 || field!=1));
        assert(Printer::maxAccelerationMMPerSquareSecond_[E_AXIS]==(apply?extruder[0].maxAcceleration:1234));
        assert(Printer::maxTravelAccelerationMMPerSquareSecond_[E_AXIS]==(apply?extruder[0].maxAcceleration:2345));
        assert(Printer::maxPrintAccelerationStepsPerSquareSecond_[E_AXIS]==(apply?uint32_t(extruder[0].maxAcceleration*extruder[0].stepsPerMM):2468));
        assert(Printer::maxTravelAccelerationStepsPerSquareSecond_[E_AXIS]==(apply?uint32_t(extruder[0].maxAcceleration*extruder[0].stepsPerMM):4690));
        if(name=="ui-field")assert(waitCalls==1 && exclusionDepth==0);
    }else if(name=="ui-fault-field"){
        // Inject corruption into the record actually being edited: steps
        // and acceleration now live in ECalibration, not tool motion.
        device.bytes[address(toolField(tool,field))]^=1;
        publicationExpectedOwned=true;
        editTool(actions[tool][field],field==1 || field==2?-1:1);
        publicationExpectedOwned=false;
        assert(resultObserved && !observedResult);
        assertTerminal();assert(snapshot()==prior && device.programs==before && waitCalls==1 && exclusionDepth==0);
    }else if(name=="ui-c1-feed" || name=="ui-high-feed"){
        editTool(actions[0][3],1);
        assertHealthy();assert(resultObserved && observedResult && extruder[0].maxFeedrate==(name=="ui-high-feed"?91:2));
        assert(stored(0,3)==extruder[0].maxFeedrate && extruder[0].maxEJerk==prior[0][4]);
        assert(Extruder::motionJerk()==141);
    }else if(name=="ui-subunit-down" || name=="ui-subunit-up"){
        editTool(actions[0][4],name=="ui-subunit-down"?-1:1);
        assertHealthy();
        if(name=="ui-subunit-down")assert(!resultObserved && snapshot()==prior && device.programs==before);
        else assert(resultObserved && observedResult && extruder[0].maxEJerk==.75f && stored(0,4)==.75f);
    }else if(name=="panel-e-calibration"){
        assert(storeTool(0,Setting::Steps,282));
        assert(Printer::manualExtrusionSteps()==71 && -Printer::manualExtrusionSteps()==-71);
#if NUM_EXTRUDER > 1
        assert(storeTool(1,Setting::Steps,406));
        assert(Printer::manualExtrusionSteps()==71);
        assert(Extruder::selectExtruderById(1) && Printer::manualExtrusionSteps()==102);
        assert(Extruder::selectExtruderById(0) && Printer::manualExtrusionSteps()==71);
#endif
        assertHealthy();
    }else if(name=="repeat-apply"){
        const auto count=messages.size();
        Extruder::applyCurrentSettings();Extruder::applyCurrentSettings();
        assert(messages.size()==count && snapshot()==prior && Extruder::motionJerk()==priorJerk);
    }else if(name=="cache-transition"){
        assert(storeTool(0,Setting::Acceleration,200));
        assertHealthy();assert(extruder[0].maxEJerk==1 && stored(0,4)==1 && Extruder::motionJerk()<priorJerk);
        assertEffectiveJerk();
        const auto count=messages.size();const auto next=Extruder::motionJerk();
        Extruder::applyCurrentSettings();assert(messages.size()==count && Extruder::motionJerk()==next);
        assert(storeTool(0,Setting::Acceleration,10000));assert(Extruder::motionJerk()==priorJerk);
        assertEffectiveJerk();
    }else if(name=="reject-invalid"){
        const float invalid[]={0,10,0,.5f,2};
        for(unsigned f=0;f<5;++f){assert(!storeTool(0,fields[f],invalid[f]));assert(resultObserved&&!observedResult);assertHealthy();assert(snapshot()==prior && device.programs==before);}
    }else if(name=="corrupt-stored" || name=="transport-fault" || name=="write-fault" || name=="terminal-before-publish" || name=="preflight-terminal"){
        if(name=="corrupt-stored")device.bytes[address(schema[3])]^=1;
        if(name=="transport-fault")device.allowForeground=false;
        if(name=="write-fault")device.dropNextWrite=true;
        if(name=="terminal-before-publish")device.terminalAtClean=true;
        if(name=="preflight-terminal")device.terminalOnRead=address(schema[3]);
        result=storeTool(0,Setting::Feedrate,2);
        assert(!result);assertTerminal();assert(snapshot()==prior);
        if(name=="corrupt-stored" || name=="transport-fault" || name=="preflight-terminal")assert(device.programs==before);
        if(name=="terminal-before-publish")assert(device.injectedProgram>before && stored(0,3)==2 && extruder[0].maxFeedrate==1);
        if(name=="preflight-terminal")assert(device.injectedRead==address(schema[3]));
    }else if(name.find("companion-")==0){
        const bool host=name.find("host")!=std::string::npos;
        const bool mode=name.find("mode")!=std::string::npos;
        const bool broken=name.find("corrupt")!=std::string::npos;
        const auto addr=address(schema[mode?3:0]);
        if(broken)device.bytes[addr]^=1;
        else device.terminalOnRead=addr;
        const auto bytes=device.bytes;
        if(host){
            GCode com{address(schema[3]),3,0,2};
            completedDrain=true;UIDisplay::ScopedActionExclusion guard(uid);
            result=EEPROM::update(&com);
        }else if(mode){
            microOperation=true;uid.changeMicrostepSetting(UI_ACTION_MICROSTEPS_E,-1);microOperation=false;
            assert(waitCalls==1 && completedDrain);result=driverWrites!=0;
        }else result=storeTool(0,Setting::Feedrate,2);
        if(broken)assert(settingsFaultLatched);
        else assert(device.injectedRead==addr);
        assert(!result && !driverWrites && !driveDisabled);
        assertTerminal();assert(snapshot()==prior && device.programs==before && device.bytes==bytes);
    }else if(name=="thermal-during-apply"){
        injectThermalApply=true;
        result=storeTool(0,Setting::Feedrate,2);
        assert(!result);assertTerminal();assert(stored(0,3)==2 && extruder[0].maxFeedrate==2);
    }else if(name=="unrepresentable-period"){
        assert(!storeTool(0,Setting::Feedrate,1e-8f));
        assertHealthy();assert(snapshot()==prior && device.programs==before);
        // Keep the independent terminal protection even after preflight rejects the edit.
        extruder[0].maxFeedrate=1e-8f;
        Extruder::applyCurrentSettings();
        assertTerminal();assert(Printer::motionFault && !Printer::extrusionOutput.interval && Printer::axisMaxFeedrate(E_AXIS)==0 && Extruder::motionJerk()==0);
    }else if(name=="ui-wait-rejected"){
        waitAccepted=false;editTool(actions[0][3],1);
        assert(!resultObserved && waitCalls==1 && exclusionDepth==0 && snapshot()==prior && device.programs==before);assertHealthy();
    }else if(name=="ui-steps-busy" || name=="ui-feed-busy-warm"){
        Printer::printJob.active=true;tempController[0]->targetTemperatureC=180;
        editTool(actions[0][name=="ui-steps-busy"?0:3],1);
        if(name=="ui-steps-busy")assert(!resultObserved && snapshot()==prior && device.programs==before);
        else assert(resultObserved && observedResult && extruder[0].maxFeedrate==2 && stored(0,3)==2);
        assertHealthy();assert(tempController[0]->targetTemperatureC==180);
    }else if(name=="preexisting-terminal"){
        injectTerminal();result=storeTool(0,Setting::Feedrate,2);
        assert(!result && resultObserved && !observedResult && snapshot()==prior && device.programs==before && !outputsAdmitted);
    }else if(name=="invalid-cache"){
        // An invalid configured value must not reuse a formerly valid active cache.
        extruder[0].maxEJerk=std::numeric_limits<float>::quiet_NaN();
        Extruder::applyCurrentSettings();
        assert(!MotionNumericDomain::positive(Extruder::motionJerk()));
    }else if(name=="tool-switch" || name=="tool-switch-wait-rejected" ||
             name=="tool-switch-hbs" || name=="tool-switch-hbs-during-wait" || name=="tool-switch-zos" || name=="tool-switch-zos-during-wait"){
#if NUM_EXTRUDER > 1
        assert(storeTool(1,Setting::Acceleration,200));
        assert(Extruder::motionJerk()==priorJerk);
        const auto oldCurrent=Extruder::current;
        scanActive=name=="tool-switch-hbs" || name=="tool-switch-zos";
        duringWait=[&]{
            assert(Extruder::current==oldCurrent && Extruder::motionJerk()==priorJerk &&
                   Printer::extrusionOutput.interval==priorInterval);
            if(name=="tool-switch-hbs-during-wait" || name=="tool-switch-zos-during-wait") scanActive=true;
        };
        waitAccepted=name!="tool-switch-wait-rejected";
        result=Extruder::selectExtruderById(1);
        assert(result==(waitAccepted && !scanActive) && waitCalls==1 && exclusionDepth==0);
        duringWait=nullptr;
        if(result){
            assert(!toolOffsetMoves && Extruder::current==extruder+1 &&
                   Extruder::motionJerk()<priorJerk && extruder[1].maxEJerk==1);
            assertEffectiveJerk();
            assert(Extruder::selectExtruderById(0));assert(Extruder::motionJerk()==priorJerk && Extruder::current==extruder);
        }else {
            assert(!toolOffsetMoves && Extruder::current==oldCurrent && Extruder::motionJerk()==priorJerk &&
                   Printer::extrusionOutput.interval==priorInterval);
        }
#else
        printf("{\"name\":\"%s\",\"skipped\":true,\"reason\":\"single tool\"}\n",name.c_str());return 0;
#endif
    }else assert(false);
    std::ostringstream effectiveText,configuredText;
    if(std::isfinite(Extruder::motionJerk()))effectiveText<<Extruder::motionJerk();else effectiveText<<"null";
    if(std::isfinite(extruder[0].maxEJerk))configuredText<<extruder[0].maxEJerk;else configuredText<<"null";
    printf("{\"name\":\"%s\",\"tool\":%u,\"field\":%u,\"result\":%s,\"eepromWrites\":%u,\"observedResult\":%s,\"settingsFault\":%s,\"terminal\":%s,\"outputsAdmitted\":%s,\"effectiveJerk\":%s,\"configuredJerk\":%s}\n",
        name.c_str(),tool,field,result?"true":"false",device.programs-before,resultObserved?(observedResult?"true":"false"):"null",settingsFaultLatched?"true":"false",Printer::printJob.terminal?"true":"false",outputsAdmitted?"true":"false",effectiveText.str().c_str(),configuredText.str().c_str());
}
