// Extract actual HAL EEPROM accessors, UI microstep switch and persistence owner.
// Host adapters count byte programming and reject any EEPROM access with IRQs masked.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cmath>
#include "MotionNumericDomain.h"
#include "PrintJob.h"
#define DEFAULT_MANUAL_MM_E 0.25f
#define SCRIPT_RETRACT_MM 1.0f
#define ACCELERATION_MIN_XY 100
#define ACCELERATION_MAX_XY 6000
using PGM_P = const char*;
struct GCode;
#include "Eeprom.h"
#define EEPROM_OFFSET 0
#include "Drv8711.h"
enum { X_AXIS, Y_AXIS, Z_AXIS, E_AXIS };
enum { UI_ACTION_MICROSTEPS_XY, UI_ACTION_MICROSTEPS_E,
       UI_ACTION_HOMING_FEEDRATE_X, UI_ACTION_HOMING_FEEDRATE_Y, UI_ACTION_HOMING_FEEDRATE_Z,
       UI_ACTION_MAX_FEEDRATE_X, UI_ACTION_MAX_FEEDRATE_Y, UI_ACTION_MAX_FEEDRATE_Z };
#define MAX_FEEDRATE_X 150
#define MAX_FEEDRATE_Y 150
#define MAX_FEEDRATE_Z 15
static bool masked = false, driveDisabled = false, panelExcluded = false;
static bool queued = false, direct = false, scanning = false, drainOk = true, completionDuringDrain = false;
static unsigned drains = 0, reports = 0;
static void reportJerk() { assert(!masked && driveDisabled && panelExcluded); ++reports; }
static std::array<uint8_t, 4096> image{};
static unsigned writes = 0, reads = 0, saves = 0, meshInvalidations = 0;
static uint32_t savedMask = 0;
static size_t address(const void* ptr) { return reinterpret_cast<uintptr_t>(ptr); }
static void eeprom_update_byte(uint8_t* p, uint8_t v) {
    assert(!masked && address(p) < image.size());
    ++reads;
    uint8_t& old = image[address(p)];
    if (old != v) { old = v; ++writes; }
}
static uint8_t eeprom_read_byte(uint8_t* p) {
    assert(!masked && address(p) < image.size());
    ++reads;
    return image[address(p)];
}
struct HAL {
#include "hal-eeprom.inc"
};
struct InterruptProtectedBlock {
    bool old=masked;
    InterruptProtectedBlock() { masked=true; }
    ~InterruptProtectedBlock() { masked=old; }
};
namespace Drv8711 {
    uint8_t modes[5];
    MicrostepMode microstepMode(MicrostepGroup group) {
        return static_cast<MicrostepMode>(modes[group==MicrostepGroup::XY?X_AXIS:E_AXIS]);
    }
    void setMicrostepMode(MicrostepGroup group,MicrostepMode mode) {
        assert(!masked && driveDisabled && panelExcluded && validMicrostepMode(modeValue(mode)));
        const uint8_t i=group==MicrostepGroup::XY?X_AXIS:E_AXIS;
        assert(savedMask==(group==MicrostepGroup::XY?1u<<1:1u<<6) && saves);
        modes[i]=modes[i+1]=modeValue(mode);
    }
}
struct Extruder { uint8_t id; float stepsPerMM; float maxAcceleration; float maxFeedrate; static Extruder* current; static void applyCurrentSettings() { reportJerk(); } };
std::array<Extruder, NUM_EXTRUDER> extruder{};
Extruder* Extruder::current=&extruder.at(0);
namespace Printer {
    PrintJob printJob;
    void stopForSettingsFault(){printJob.beginSettingsFault();}

    struct Pause {
        bool allowed=true;
        float parked[3]={0,100.25f,1.125f};
        bool blocksCalibration(){return !allowed;}
    } pause;
    struct Layers {
        int32_t start=100;
        unsigned resets=0;
        void resetTracking(int32_t oneMM){assert(!masked && driveDisabled);start=oneMM;++resets;}
    } layers;
    struct Offset { void refreshSteps(float){assert(!masked);} } zOffset;
    float steps[3],accel[3]={1500,1500,100};
    float stepsPerMm(int i){assert(i<3);return steps[i];}
    float axisLengthMm(int i){assert(i<3);return 200;}
    float getMaxExtruderOffsetMM(int i){assert(i<2);return 36;}
    float printAcceleration(int i){assert(i<3);return accel[i];}
    float travelAcceleration(int i){assert(i<3);return accel[i];}
    void setXYStepsPerMm(float v){assert(!masked && driveDisabled);steps[X_AXIS]=steps[Y_AXIS]=v;}
    void disableAllSteppersNow(){ assert(!masked && panelExcluded && !queued && !direct && !scanning); driveDisabled=true; }
    void updateDerivedParameter(){reportJerk();}
}
struct PrintLine { static bool hasLines(){return queued;} static bool directMoveActive(){return direct;} };
static bool isAnyScanRunning(){return scanning;}
namespace Commands {
enum class MotionWait { AllOutputs };
enum class PauseWait { Cancel };
bool waitForMotion(MotionWait,PauseWait){
    assert(!masked && panelExcluded); ++drains;
    if(completionDuringDrain) assert(Printer::printJob.beginCompletion());
    return drainOk;
}
}
#include "UiSettingIncrement.h"
#include "EepromZonePatch.h"
#include "PhysicalEClock.h"
#include "EepromZoneCodec.h"
using namespace EepromZones;
// Exercise actual runtime's typed field selection and durable block intent.
// Checked storage and unrelated-field preservation are covered separately on all boards.
static bool invalidateMeshes(){assert(!masked && driveDisabled && panelExcluded);++meshInvalidations;return true;}
enum class Result { Ok, NeedsRecovery, AdmissionRejected };
static bool loaded=true,settingsFaultLatched=false;
static void failSettings(Result){assert(false && "invalid microstep group in admitted UI");}
static bool accept(Result r){assert(r==Result::Ok);return true;}
static Field at(Field field,uint8_t delta){return static_cast<Field>(EepromZones::address(field)+delta);}
// The full checked storage and semantic validator are exercised in the
// zoned storage and actual-source tool-motion replays. Here isolate the
// interrupt/exclusion boundary, with independent durable bytes.
static uint8_t durable[2][MaxPayload];
static unsigned slot(uint8_t id){assert(id==Geometry || id==ECalibration);return id==Geometry?0:1;}
static bool validBlock(uint8_t id,const uint8_t* data,uint8_t n){
    assert(n==length(id));
    const auto offset=id==Geometry?4:0;
    return data[offset]>=4 && data[offset]<=6;
}
struct SessionStub {
    Result checkToolClock(uint8_t tool,bool changeSteps,float value){
        assert(!masked && panelExcluded && tool<NUM_EXTRUDER && changeSteps);
        return PhysicalEClock::prepareInterval(25,value)?Result::Ok:Result::AdmissionRejected;
    }
    Result read(uint8_t id,uint8_t* data,uint8_t n,uint32_t& alerts){
        assert(!masked && panelExcluded && n==length(id));
        memcpy(data,durable[slot(id)],n);alerts=0;return Result::Ok;
    }
    template<class Publish> Result patchAndPublish(const Patch* edits,uint8_t count,Publish publish){
        assert(!masked && driveDisabled && panelExcluded && count>=2 && count<=3);
        const uint8_t id=blockOf(edits[0].pos);
        auto* data=durable[slot(id)];
        for(uint8_t i=0;i<count;++i) {
            assert(blockOf(edits[i].pos)==id);
            for(uint8_t b=0;b<edits[i].width;++b)
                data[edits[i].pos-address(id)-PayloadOffset+b]=uint8_t(edits[i].bits>>(8*b));
        }
        savedMask=patchMask(edits,count);assert(savedMask==blockBit(id));++saves;
        assert(publish(id,data,length(id),0,edits,count));return Result::Ok;
    }
};
static SessionStub session(){return SessionStub{};}
#include "microstep-persist.inc"
struct UIDisplay {
    struct ScopedActionExclusion {
        explicit ScopedActionExclusion(UIDisplay&){assert(!panelExcluded);panelExcluded=true;}
        ~ScopedActionExclusion(){panelExcluded=false;}
    };
#include "microstep-ui.inc"
};
// Replay the actual axis-feedrate cases. The stub persistence asserts
// the same coupled invariant as the production EEPROM validator.
namespace Printer {
    float maxRates[3]={100,100,10},homeRates[3]={20,20,5};
    float axisMaxFeedrate(int axis){return maxRates[axis];}
    float axisHomingFeedrate(int axis){return homeRates[axis];}
    void setAxisMaxFeedrate(int axis,float v){maxRates[axis]=v;}
    void setAxisHomingFeedrate(int axis,float v){homeRates[axis]=v;}
}
static unsigned feedrateWrites=0;
void EEPROM::storeAxisFeedrate(uint8_t axis,bool home,float v){
    assert(!masked && Printer::homeRates[axis]>0 &&
           Printer::homeRates[axis]<=Printer::maxRates[axis]);
    assert(v==(home?Printer::homeRates[axis]:Printer::maxRates[axis]));
    ++feedrateWrites;
}
static void editFeedrate(int action,int8_t increment){
    switch(action) {
#include "feedrate-ui.inc"
    }
}
static void feedrateAdmission(){
    for(uint8_t a=0;a<3;++a){
        const int home=UI_ACTION_HOMING_FEEDRATE_X+a;
        const int maximum=UI_ACTION_MAX_FEEDRATE_X+a;
        const float initial=a==2?10:100, step=a==2?1:5;
        Printer::maxRates[a]=Printer::homeRates[a]=initial;
        const unsigned before=feedrateWrites;
        editFeedrate(home,1);
        assert(Printer::homeRates[a]==initial && feedrateWrites==before);
        editFeedrate(maximum,-1);
        assert(Printer::maxRates[a]==initial && feedrateWrites==before);
        editFeedrate(home,-1);
        assert(Printer::homeRates[a]==initial-step && feedrateWrites==before+1);
        editFeedrate(maximum,-1);
        assert(Printer::maxRates[a]==initial-step && feedrateWrites==before+2);
    }
}
static UIDisplay display;
static void edit(int action, int8_t increment){display.edit(action,increment);}
static void setup() {
    image.fill(0xff); writes=reads=saves=meshInvalidations=0; savedMask=0;
    for (auto& m:Drv8711::modes) m=5;
    Drv8711::modes[Z_AXIS]=4;
    for (auto& s:Printer::steps) s=100;
    for (uint8_t i=0;i<NUM_EXTRUDER;++i) extruder.at(i)={i,100.0f,1000.0f,25.0f};
    Printer::accel[0]=Printer::accel[1]=1500;Printer::accel[2]=100;
    Printer::pause.parked[0]=0;Printer::pause.parked[1]=100.25f;Printer::pause.parked[2]=1.125f;
    Printer::layers.start=100;Printer::layers.resets=0;
    Printer::printJob=PrintJob(); Printer::pause.allowed=true;
     driveDisabled=panelExcluded=queued=direct=scanning=completionDuringDrain=false;
    drainOk=true; drains=reports=0;
    memset(durable,0,sizeof durable);
    BlockEncoder g(Geometry,durable[0],length(Geometry));
    g.f32(Field::F_XYAXIS_STEPS_PER_MM,100);
    g.f32(Field::F_ZAXIS_STEPS_PER_MM,100);
    for(uint8_t a=0;a<3;++a){
        g.f32(at(Field::F_X_LENGTH,4*a),200);
    }
    g.u8(Field::F_RF_MICRO_STEPS_XY,5);assert(g.complete());
    BlockEncoder e(ECalibration,durable[1],length(ECalibration));
    e.u8(Field::F_RF_MICRO_STEPS_E,5);
    for(uint8_t t=0;t<NUM_EXTRUDER;++t){
        e.f32(at(Field::F_E0_STEPS_PER_MM,8*t),100);
        e.f32(at(Field::F_E0_MAX_ACCELERATION,8*t),1000);
    }
    assert(e.complete());
}
int main() {
    feedrateAdmission();
    setup();
    // The extracted production HAL must address precisely one byte and
    // avoid physical programming when that byte already has the desired value.
    assert(HAL::eprGetByte(500)==0xff && writes==0);
    HAL::eprSetByte(500,100);
    assert(writes==1 && HAL::eprGetByte(500)==100);
    HAL::eprSetByte(500,101);
    assert(writes==2 && HAL::eprGetByte(500)==101);
    HAL::eprSetByte(500,101);
    assert(writes==2 && HAL::eprGetByte(500)==101);
    assert(image[499]==0xff && image[501]==0xff);
    HAL::eprSetByte(0,0x12);
    HAL::eprSetByte(image.size()-1,0x34);
    assert(writes==4 && HAL::eprGetByte(0)==0x12 &&
           HAL::eprGetByte(image.size()-1)==0x34);
    assert(image[1]==0xff && image[image.size()-2]==0xff);
    setup();
    edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(!masked && saves==1 && meshInvalidations==1 && savedMask==blockBit(Geometry) && Drv8711::modes[0]==6 && Drv8711::modes[1]==6);
    assert(Printer::steps[0]==200 && Printer::steps[1]==200);
    edit(UI_ACTION_MICROSTEPS_XY,1); assert(saves==1 && meshInvalidations==1);
    // A split live pair must never become a valid calibration through rescaling.
    Printer::steps[0]=180; Printer::steps[1]=220;
    edit(UI_ACTION_MICROSTEPS_XY,-1);
    assert(saves==1 && meshInvalidations==1 && Drv8711::modes[0]==6 && Drv8711::modes[1]==6);
    Printer::steps[1]=180;
    edit(UI_ACTION_MICROSTEPS_XY,-1);
    assert(Drv8711::modes[0]==5 && Drv8711::modes[1]==5);
    assert(Printer::steps[0]==90 && Printer::steps[1]==90);
    // Z16, Z steps/mm survive adjacent XY edits.
    assert(Drv8711::modes[2]==4 && Printer::steps[2]==100);
    assert(Printer::layers.start==100 && !Printer::layers.resets);
    assert(saves==2 && meshInvalidations==2 && savedMask==blockBit(Geometry));
    // E1 is a physical driver on one-tool configurations, not an Extruder object.
    edit(UI_ACTION_MICROSTEPS_E,2);
    assert(Drv8711::modes[3]==6 && Drv8711::modes[4]==6);
    for(uint8_t i=0;i<NUM_EXTRUDER;++i) {
        assert(extruder.at(i).stepsPerMM==200);
    }
    // Even an absent E1 tool has a physical DRV channel; mode stored once.
    assert(saves==3 && meshInvalidations==2 && savedMask==blockBit(ECalibration));
    unsigned before=saves; writes=0;
    Printer::printJob.admitPrintMotion(); edit(UI_ACTION_MICROSTEPS_E,-1);
    assert(writes==0 && saves==before);
    Printer::printJob.finishPrintMotion(); Printer::pause.allowed=false; edit(UI_ACTION_MICROSTEPS_E,-1);
    assert(writes==0 && saves==before);
    // Exercise every denied owner, and an unsuccessful drain. Neither
    // driver programming nor a blocking report may run in those cases.
    for (bool* denied : {&queued,&direct,&scanning,static_cast<bool*>(nullptr)}) {
        setup(); if(denied)*denied=true;else assert(Printer::printJob.beginMechanicalStop()); edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(!masked && !panelExcluded && !driveDisabled && !drains && !reports && !writes && !saves);
    }
    // The retired script flag is now represented by actual PrintJob owners.
    // Admission must refuse configuration before any physical or durable change.
    for (unsigned state=0; state<5; ++state) {
        setup();
        if(state==1) Printer::printJob.admitPrintMotion();
        if(state==4) {
            assert(Printer::printJob.beginThermalEmergency());
        } else {
            assert(Printer::printJob.beginCompletion());
            if(state>=2) assert(Printer::printJob.beginPresentation());
            if(state==3) assert(Printer::printJob.beginStop());
        }
        edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(!masked && !panelExcluded && !driveDisabled && !drains && !reports && !writes && !saves);
        assert(Drv8711::modes[X_AXIS]==5 && Drv8711::modes[Y_AXIS]==5);
    }
    // A changed owner during a cooperative wait must also refuse the edit.
    setup(); completionDuringDrain=true; edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(Printer::printJob.finishing() && drains==1);
    assert(!masked && !panelExcluded && !driveDisabled && !reports && !writes && !saves);
    assert(Drv8711::modes[X_AXIS]==5 && Drv8711::modes[Y_AXIS]==5);
    // Failure in the second member must not change the first driver,
    // settings, parking, reporting or persistence.
    setup();Printer::steps[1]=400000;
    edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(!driveDisabled && !reports && !saves && Drv8711::modes[0]==5 && Drv8711::modes[1]==5);
    assert(Printer::steps[0]==100 && Printer::steps[1]==400000);
    // Physical wishes are not rescaled. The retired step-overflow guard
    // must not reject an otherwise valid calibration; motion admission
    // applies the new travel/representation bounds (CU-050 replay).
    setup();Printer::pause.parked[1]=100.25f;
    edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(driveDisabled && reports==1 && saves==1 && Drv8711::modes[0]==6 && Drv8711::modes[1]==6);
    assert(Printer::pause.parked[0]==0 && Printer::pause.parked[1]==100.25f && Printer::pause.parked[2]==1.125f);
    setup();extruder.at(NUM_EXTRUDER-1).stepsPerMM=200000;
    edit(UI_ACTION_MICROSTEPS_E,2);
    assert(!driveDisabled && !reports && !saves && Drv8711::modes[3]==5 && Drv8711::modes[4]==5);
    setup();drainOk=false;edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(drains==1 && !driveDisabled && !reports && !writes && !panelExcluded);
    setup();edit(UI_ACTION_MICROSTEPS_XY,1);edit(UI_ACTION_MICROSTEPS_E,1);
    assert(reports==2 && drains==2 && !masked && !panelExcluded);
    assert(saves==2 && meshInvalidations==1 && savedMask==blockBit(ECalibration));
    printf("EEPROM byte updates / new-schema microstep IRQ boundary, %d tool(s): PASS\n",NUM_EXTRUDER);
}
