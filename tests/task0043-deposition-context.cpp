#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <math.h>
#include <limits>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define INLINE inline
#define PSTR(x) x
#define COMPENSATION_MESH_MAX_X 5
#define COMPENSATION_MESH_MAX_Y 5
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
#include "DisplayModes.h"
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "PrintJob.h"
#include "StartLine.h"
#include "MoveTarget.h"
#include "ExtrusionPlanner.h"
#include "ExtrusionCompensation.h"
#include "PrintLayers.h"
#include "DigitCompensation.h"
#include "ZOffset.h"
#include "BedMesh.h"
#include "BedMeshProfileStore.h"
#include "UiSettingIncrement.h"
// Only the private test exposes publication after supplied storage verify.
#define private public
#include "BedMeshState.h"
#undef private
namespace RMath {float min(float a,float b){return a<b?a:b;}}
struct GCode {
    bool recognize;
    explicit GCode(bool enable):recognize(enable){}
    int32_t S=0,P=0;
    float E=20,F=15,Y=0;
    bool hasS()const{return false;}bool hasP()const{return false;}
    bool hasE()const{return false;}bool hasF()const{return false;}bool hasI()const{return false;}bool hasY()const{return false;}
    float getI()const{return 2;}
};
struct Tool {uint8_t id;};
struct Extruder {static Tool* current;static bool allHeatersCalibrated(){return true;}};
static Tool tool{0};Tool* Extruder::current=&tool;
struct Com {
    static constexpr const char* tSpeedMultiply="speed";static constexpr const char* tFlowMultiply="flow";
    template<class... T> static void printFLN(T...){}
};
static bool scan=false,paused=false;
bool isAnyScanRunning(){return scan;}
bool bedCalibrationReady(){return true;}
namespace EEPROM {bool settingsReady(){return true;}}
struct TemperatureController {static bool autotuneActive(){return false;}};
struct PrintLine {static bool directMoveActive(){return false;}static bool hasLines(){return false;}};
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
extern StartLine startLine;
PrintLayers layers{1280};
MoveTarget moveTarget;
ExtrusionPlanner extrusionPlanner;
ExtrusionCompensation extrusionCompensation;
DigitCompensation digitCompensation{2000,6100};
ZOffset zOffset;
struct {bool relative=true;bool relativeEOverride()const{return relative;}void setRelativeEOverride(bool v){relative=v;}} gcodeModes;
struct {bool compensationEnabled()const{return true;}} zMotion;
struct Pause {bool menuPauseActive()const{return paused;}bool isSettled()const{return paused;}bool blocksCalibration()const{return paused;}} pause;
struct Protection {struct Limits{int16_t maximum;};Limits pauseLimits()const{return {11000};}} pressureProtection;
bool blockAll=false;
float feedrate=20,menuExtrusionFactor=1;
int feedrateMultiply=100;
#include "multipliers.inc"
#include "eposition.inc"
#include "mode.inc"
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return 1280;}
float mmPerStep(uint8_t){return 1.0f/1280;}
int32_t xyMaxSteps(uint8_t){return 128000;}
bool areAxisHomed(){return true;}
void admitPrintMotion(){printJob.admitPrintMotion();}
bool panelJogActive(){return false;}bool toolHomingRequired(){return false;}
bool canStartPanelJog();
}
namespace Commands {
enum class MotionWait {QueueAndZ};enum class PauseWait {Resume};
bool waitForMotion(MotionWait,PauseWait){return !Printer::printJob.commandsBlocked();}
bool panelJogEntryAllowed(){return true;}
void changeFeedrateMultiply(int32_t);void changeFlowrateMultiply(int32_t);
}
namespace HAL {uint8_t readFlashByte(const char* p){return uint8_t(*p);}}
// This deposition fixture supplies no homing trajectory.
struct UIDisplay {bool menuHomingActive()const{return false;}} uid;
struct UIMenuEntry {uint8_t filter,nofilter;bool showEntry()const;};
#include "digit-menu.inc"
#include "entry.inc"
#include "jog.inc"
static void revokeContext(){InterruptProtectedBlock lock;Printer::senseOffsetControl.revokeContextLocked();}
#include "profile.inc"
#include "reference.inc"
#include "command.inc"
using Flow=DigitCompensation::FlowProfile;
static bool equal(Flow a,Flow b){return a.minDigits==b.minDigits&&a.maxDigits==b.maxDigits&&a.extrusionPercent==b.extrusionPercent&&a.speedPercent==b.speedPercent;}
static void externalFlowEdit(Flow p){
    const auto old=Printer::digitCompensation.flowProfile();
    Printer::digitCompensation.setFlowProfile(p); // same actual normalization
    if(!equal(old,Printer::digitCompensation.flowProfile()))revokeContext();
}
enum Action {UI_ACTION_FEEDRATE_MULTIPLY,UI_ACTION_FLOWRATE_MULTIPLY,UI_ACTION_FLOW_MIN,UI_ACTION_FLOW_MAX,UI_ACTION_FLOW_DF,UI_ACTION_FLOW_DV};
static void menu(Action a,int8_t increment){switch(a){
#include "ui-edits.inc"
}}
using namespace Printer;
static WorkingBedMesh mesh{};
static const BedMeshProfile::Verified original{{1,2,2,{1280,-10}},0x12345678};
static bool prepared=false,recognition=false;
static unsigned commits=0,events=0;
static void beginRecognition(const GCode& c){
    assert(!interruptsEnabled&&startLine.active());recognition=c.recognize;prepared=false;
    if(recognition)assert(senseOffsetControl.beginPreset());
}
static void prepareRecognition(){assert(interruptsEnabled);if(recognition)prepared=senseOffsetControl.preparePreset();}
static void finishRecognition(bool settled,bool skipped){
    assert(!interruptsEnabled);if(senseOffsetControl.finishPresetLocked(recognition&&prepared&&settled&&!skipped&&printJob.isPrinting(),1500))++commits;
    recognition=false;
}
struct Event {void (*act)();bool revoke;};
static const Event variants[]={
    {+[]{assert(mesh.profileReady()&&zOffset.manualMicrometers()==-10);},false},
    {+[]{auto p=original;p.header.offset.manualMicrometers=20;assert(mesh.publishProfile(p,50));assert(zOffset.manualMicrometers()==20);assert(mesh.publishProfile(original,50));},true},
    {+[]{auto p=original;p.payloadCrc^=1;assert(mesh.publishProfile(p,50));assert(mesh.payloadCrc_!=original.payloadCrc);assert(mesh.publishProfile(original,50));},true},
    {+[]{auto p=original;p.header.offset.referenceFine=INT32_MAX;assert(!mesh.publishProfile(p,50));},false},
    {+[]{auto p=original;p.header.offset.manualMicrometers=10001;assert(!mesh.publishProfile(p,50));},false},
    {+[]{assert(!mesh.publishProfile(original,-1));},false},
    {+[]{blockAll=true;assert(!mesh.publishProfile(original,50));blockAll=false;},false},
    {+[]{menu(UI_ACTION_FEEDRATE_MULTIPLY,1);assert(feedrateMultiplier()==101);menu(UI_ACTION_FEEDRATE_MULTIPLY,-1);assert(feedrateMultiplier()==100);},true},
    {+[]{Commands::changeFeedrateMultiply(100);assert(feedrateMultiplier()==100);},false},
    {+[]{menu(UI_ACTION_FLOWRATE_MULTIPLY,1);assert(flowMultiplier()==1.01f);menu(UI_ACTION_FLOWRATE_MULTIPLY,-1);assert(flowMultiplier()==1.0f);},true},
    {+[]{Commands::changeFlowrateMultiply(100);assert(flowMultiplier()==1.0f);},false},
    {+[]{auto p=digitCompensation.flowProfile();menu(UI_ACTION_FLOW_MIN,1);assert(digitCompensation.flowProfile().minDigits==p.minDigits+200);menu(UI_ACTION_FLOW_MIN,-1);assert(equal(p,digitCompensation.flowProfile()));},true},
    {+[]{auto p=digitCompensation.flowProfile();menu(UI_ACTION_FLOW_MAX,1);assert(digitCompensation.flowProfile().maxDigits==p.maxDigits+200);menu(UI_ACTION_FLOW_MAX,-1);assert(equal(p,digitCompensation.flowProfile()));},true},
    {+[]{auto p=digitCompensation.flowProfile();menu(UI_ACTION_FLOW_DF,1);assert(digitCompensation.flowProfile().extrusionPercent==p.extrusionPercent+1);menu(UI_ACTION_FLOW_DF,-1);assert(equal(p,digitCompensation.flowProfile()));},true},
    {+[]{auto p=digitCompensation.flowProfile();menu(UI_ACTION_FLOW_DV,1);assert(digitCompensation.flowProfile().speedPercent==p.speedPercent+1);menu(UI_ACTION_FLOW_DV,-1);assert(equal(p,digitCompensation.flowProfile()));},true},
    {+[]{auto p=digitCompensation.flowProfile();menu(UI_ACTION_FLOW_MIN,0);menu(UI_ACTION_FLOW_MAX,0);menu(UI_ACTION_FLOW_DF,0);menu(UI_ACTION_FLOW_DV,0);assert(equal(p,digitCompensation.flowProfile()));},false},
    {+[]{auto p=digitCompensation.flowProfile();p.extrusionPercent=-128;externalFlowEdit(p);assert(equal(p,digitCompensation.flowProfile())==false);assert(digitCompensation.flowProfile().extrusionPercent==-70);},false},
};
static const Event* event=nullptr;
static bool late=false;
static void invoke(){assert(interruptsEnabled&&startLine.active()&&event);event->act();++events;}
static void externalEdit(Flow p){
    // Real setup has installed the temporary profile and set the logical E
    // origin, but the writer fence must still be live. This is a supplied
    // queue body, not a reconstruction of actual movement or pressure.
    assert(startLine.active()&&equal(digitCompensation.flowProfile(),p));
    assert(!gcodeModes.relativeEOverride()&&moveTarget.machineMM(E_AXIS)==0&&moveTarget.remainderMM(E_AXIS)==0);
    // Actual menu predicate hides Digit-Z in print context; CU068 retired E-origin.
    const UIMenuEntry& hidden=ui_menu_digits_cmp;
    assert(!hidden.showEntry()&&!canStartPanelJog());
    paused=true;assert(!canStartPanelJog());paused=false; // even a settled pause cannot admit a prime-local jog
    if(!late)invoke();
}
static void lateExternalEdit(){if(late)invoke();}
#include "prime.inc"
int main(){
    unsigned n=0,allowed=0,revocations=0;
    for(bool enabled:{false,true})for(bool afterPrepare:{false,true})for(const auto& e:variants){
        printJob=PrintJob{};scan=paused=blockAll=false;commits=events=0;
        event=&e;late=afterPrepare;
        assert(!startLine.active()&&!recognition);
        assert(mesh.publishProfile(original,50));
        senseOffsetControl.publishStoredLimits(1000,180);senseOffsetControl.setThresholdDigits(1200);senseOffsetControl.setMaxMicrometers(90);
        digitCompensation.setFlowProfile({2000,6100,0,-30});const auto savedFlow=digitCompensation.flowProfile();
        feedrate=20;feedrateMultiply=100;menuExtrusionFactor=1;
        setEPositionMM(10,0.25f);extrusionPlanner.restoreStepRemainder(0.125f);extrusionCompensation.restoreRemainderUnits(77);gcodeModes.relative=true;
        const UIMenuEntry& hidden=ui_menu_digits_cmp;
        assert(hidden.showEntry()&&canStartPanelJog());
        GCode command{enabled};startLine.run(command);
        // Independent expected result of the selected external writer.
        const bool ok=enabled&&!e.revoke;
        assert(commits==unsigned(ok)&&events==1&&!startLine.active()&&interruptsEnabled);
        assert(equal(savedFlow,digitCompensation.flowProfile())&&gcodeModes.relativeEOverride());
        assert(moveTarget.machineMM(E_AXIS)==10&&moveTarget.remainderMM(E_AXIS)==0.25f&&extrusionPlanner.stepRemainder()==0.125f&&extrusionCompensation.remainderUnits()==77);
        const auto a=senseOffsetControl.limits(),saved=senseOffsetControl.storedLimits();
        assert(a.thresholdDigits==(ok?1500:1200)&&a.maxMicrometers==90&&saved.thresholdDigits==1000&&saved.maxMicrometers==180);
        assert(zOffset.manualMicrometers()==-10&&zOffset.senseMicrometers()==50&&mesh.payloadCrc_==original.payloadCrc);
        assert(senseOffsetControl.beginPreset());{InterruptProtectedBlock lock;assert(!senseOffsetControl.finishPresetLocked(true,1600));}
        allowed+=ok;revocations+=enabled&&e.revoke;++n;
    }
    std::printf("Task0043 deposition context: %u actual prime-frame cases, %u allowed, %u revoked (queue body supplied) PASS\n",n,allowed,revocations);
}
