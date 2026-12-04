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
#define DEFAULT_MANUAL_MM_X 0.1f
#define DEFAULT_MANUAL_MM_Y 0.1f
#define DEFAULT_MANUAL_MM_E 0.25f
#define SCRIPT_RETRACT_MM 1.0f
#define Z_ENDSTOP_DRIVE_OVER 1.3f
#define ACCELERATION_MIN_XY 100
#define ACCELERATION_MAX_XY 6000
#define ACCELERATION_MIN_Z 5
#define ACCELERATION_MAX_Z 100
#define NUM_ACCEPTABLE_STEP_SIZE_TABLE 7
#define ACCEPTABLE_STEP_SIZE_TABLE {5,13,26,51,64,128,256}
using PGM_P = const char*;
struct GCode;
#include "Eeprom.h"
#define EEPROM_OFFSET 0
#define DRV8711_NUM_CHANNELS 5
enum { X_AXIS, Y_AXIS, Z_AXIS, E_AXIS };
enum { UI_ACTION_MICROSTEPS_XY, UI_ACTION_MICROSTEPS_Z, UI_ACTION_MICROSTEPS_E,
       UI_ACTION_HOMING_FEEDRATE_X, UI_ACTION_HOMING_FEEDRATE_Y, UI_ACTION_HOMING_FEEDRATE_Z,
       UI_ACTION_MAX_FEEDRATE_X, UI_ACTION_MAX_FEEDRATE_Y, UI_ACTION_MAX_FEEDRATE_Z };
#define MAX_FEEDRATE_X 150
#define MAX_FEEDRATE_Y 150
#define MAX_FEEDRATE_Z 15
static bool masked = false, driveDisabled = false, panelExcluded = false;
static bool queued = false, direct = false, scanning = false, script = false, drainOk = true;
static unsigned drains = 0, reports = 0;
static void reportJerk() { assert(!masked && driveDisabled && panelExcluded); ++reports; }
static std::array<uint8_t, 4096> image{};
static unsigned writes = 0, reads = 0, saves = 0, meshInvalidations = 0;
static uint32_t savedMask = 0;
static size_t address(const void* ptr) { return reinterpret_cast<uintptr_t>(ptr); }
static void get(void* dest, const void* src, size_t n) {
    assert(!masked && address(src)+n <= image.size());
    reads += n;
    memcpy(dest, image.data()+address(src), n);
}
static void update(const void* src, void* dest, size_t n) {
    assert(!masked && address(dest)+n <= image.size());
    for (size_t i=0; i<n; ++i) {
        ++reads;
        uint8_t byte = static_cast<const uint8_t*>(src)[i];
        uint8_t& old = image[address(dest)+i];
        if (old != byte) { old = byte; ++writes; }
    }
}
static void eeprom_update_byte(uint8_t* p, uint8_t v) { update(&v,p,1); }
static void eeprom_update_word(uint16_t* p, uint16_t v) { update(&v,p,2); }
static void eeprom_update_dword(uint32_t* p, uint32_t v) { update(&v,p,4); }
static void eeprom_update_block(const void* v, void* p, size_t n) { update(v,p,n); }
static uint8_t eeprom_read_byte(uint8_t* p) { uint8_t v; get(&v,p,1); return v; }
static uint16_t eeprom_read_word(uint16_t* p) { uint16_t v; get(&v,p,2); return v; }
static uint32_t eeprom_read_dword(uint32_t* p) { uint32_t v; get(&v,p,4); return v; }
static void eeprom_read_block(void* v,const void* p,size_t n) { get(v,p,n); }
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
    uint8_t microstepMode(uint8_t i) { assert(i<5); return modes[i]; }
    void setMicrostepMode(uint8_t i,uint8_t v) { assert(!masked && driveDisabled && panelExcluded && i<5); modes[i]=v; }
}
static unsigned short drv8711ModeValue_2_MicroSteps(uint8_t m) { return 1U << std::min<int>(m,8); }
struct Extruder { uint8_t id; float stepsPerMM; float maxAcceleration; static Extruder* current; static void applyCurrentSettings() { reportJerk(); } };
std::array<Extruder, NUM_EXTRUDER> extruder{};
Extruder* Extruder::current=&extruder.at(0);
namespace Printer {
    struct Job { bool busy=false; bool isIdle(){return !busy;} } printJob;
    bool blockAll = false;
    struct Pause {
        bool allowed=true;
        int32_t parked[3]={0,100,100};
        bool blocksCalibration(){return !allowed;}
        int32_t parkSteps(int axis)const{return parked[axis];}
        void scaleParkSteps(int axis,float f){assert(!masked && driveDisabled);parked[axis]*=f;}
    } pause;
    struct Layers {
        int32_t start=100;
        unsigned resets=0;
        void resetTracking(int32_t oneMM){assert(!masked && driveDisabled);start=oneMM;++resets;}
    } layers;
    struct Manual {
        uint16_t z=100,xy[2]={10,10};
        void rescaleSteps(int axis,float f){assert(!masked && driveDisabled && axis==Z_AXIS);z=uint16_t(z*f);}
        uint16_t steps(int axis){assert(axis==Z_AXIS);return z;}
        void setSteps(int axis,uint16_t value){assert(!masked && driveDisabled && axis<Z_AXIS);xy[axis]=value;}
    } manualMotion;
    struct Offset { void refreshSteps(float){assert(!masked);} } zOffset;
    float steps[3],accel[3]={1500,1500,100};
    float stepsPerMm(int i){assert(i<3);return steps[i];}
    float axisLengthMm(int i){assert(i<3);return 200;}
    float getMaxExtruderOffsetMM(int i){assert(i<2);return 36;}
    float printAcceleration(int i){assert(i<3);return accel[i];}
    float travelAcceleration(int i){assert(i<3);return accel[i];}
    void setStepsPerMm(int i,float v){assert(!masked && driveDisabled && i<3);steps[i]=v;}
    void disableAllSteppersNow(){ assert(!masked && panelExcluded && !queued && !direct && !scanning); driveDisabled=true; }
    void updateDerivedParameter(){reportJerk();}
}
struct PrintLine { static bool hasLines(){return queued;} static bool directMoveActive(){return direct;} };
static bool isAnyScanRunning(){return scanning;}
namespace GCodeInput { bool flashScriptActive(){return script;} }
namespace Commands {
enum class MotionWait { AllOutputs };
enum class PauseWait { Cancel };
bool waitForMotion(MotionWait,PauseWait){assert(!masked && panelExcluded); ++drains; return drainOk;}
}
static void invalidateBedMeshForReload(){assert(!masked && driveDisabled);}
#define INCREMENT_MIN_MAX(a, steps, lo, hi) a = std::min<int>(hi,std::max<int>(lo,(a + increment * steps)))
#include "EepromZonePatch.h"
using namespace EepromZones;
// Exercise actual runtime's typed field selection and durable block intent.
// Checked storage and unrelated-field preservation are covered separately on all boards.
static bool invalidateMeshes(){assert(!masked && driveDisabled && panelExcluded);++meshInvalidations;return true;}
enum class Result { Invalid };
static void failSettings(Result){assert(false && "invalid microstep group in admitted UI");}
static Field at(Field field,uint8_t delta){return static_cast<Field>(EepromZones::address(field)+delta);}
static bool persist(const Patch* edits,uint8_t count){
    assert(!masked && driveDisabled && panelExcluded && count<=4);
    savedMask=patchMask(edits,count);assert(savedMask);++saves;return true;
}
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
#undef INCREMENT_MIN_MAX
#define INCREMENT_MIN_MAX(a, steps, lo, hi) a = std::min<float>(hi,std::max<float>(lo,(a + increment * steps)))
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
    for (auto& s:Printer::steps) s=100;
    for (uint8_t i=0;i<NUM_EXTRUDER;++i) extruder.at(i)={i,100.0f,1000.0f};
    Printer::accel[0]=Printer::accel[1]=1500;Printer::accel[2]=100;
    Printer::pause.parked[0]=0;Printer::pause.parked[1]=Printer::pause.parked[2]=100;
    Printer::layers.start=100;Printer::layers.resets=0;
    Printer::manualMotion.z=100;Printer::manualMotion.xy[0]=Printer::manualMotion.xy[1]=10;
    Printer::printJob.busy=false; Printer::pause.allowed=true;
    Printer::blockAll=false; driveDisabled=panelExcluded=queued=direct=scanning=script=false;
    drainOk=true; drains=reports=0;
}
int main() {
    feedrateAdmission();
    setup();
    HAL::eprSetInt32(500,100); writes=0;
    HAL::eprSetInt32(500,101); assert(writes==1);
    HAL::eprSetInt32(500,101); assert(writes==1);
    HAL::eprSetInt16(510,0x100); writes=0;
    HAL::eprSetInt16(510,0x101); assert(writes==1);
    HAL::eprSetFloat(520,1.0f); writes=0;
    HAL::eprSetFloat(520,1.0f); assert(writes==0);
    HAL::eprSetFloat(520,2.0f); assert(writes==2);
    setup();
    edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(!masked && saves==1 && meshInvalidations==1 && savedMask==blockBit(Geometry) && Drv8711::modes[0]==6 && Drv8711::modes[1]==6);
    assert(Printer::steps[0]==200 && Printer::steps[1]==200);
    assert(Printer::manualMotion.xy[0]==20 && Printer::manualMotion.xy[1]==20);
    edit(UI_ACTION_MICROSTEPS_XY,1); assert(saves==1 && meshInvalidations==1);
    // Mismatched pair: secondary already at target, primary still changes.
    Drv8711::modes[0]=4; Drv8711::modes[1]=5; Printer::steps[0]=100; Printer::steps[1]=200;
    edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(Drv8711::modes[0]==5 && Drv8711::modes[1]==5);
    assert(Printer::steps[0]==200 && Printer::steps[1]==200);
    // Z coupled steps, jog increment, mesh invalidation and IRQ-enabled save.
    edit(UI_ACTION_MICROSTEPS_Z,-1);
    assert(Printer::steps[2]==50 && Printer::manualMotion.z==50);
    assert(Printer::layers.start==50 && Printer::layers.resets==1);
    assert(saves==3 && meshInvalidations==3 && savedMask==blockBit(Geometry));
    // E1 is a physical driver on one-tool configurations, not an Extruder object.
    edit(UI_ACTION_MICROSTEPS_E,2);
    assert(Drv8711::modes[3]==7 && Drv8711::modes[4]==7);
    for(uint8_t i=0;i<NUM_EXTRUDER;++i) {
        assert(extruder.at(i).stepsPerMM==400);
    }
    // Even an absent E1 tool has a physical DRV channel and persistent mode.
    assert(saves==4 && meshInvalidations==3 && savedMask==(blockBit(Extruder0Motion)|blockBit(Extruder1Motion)));
    unsigned before=saves; writes=0;
    Printer::printJob.busy=true; edit(UI_ACTION_MICROSTEPS_E,-1);
    assert(writes==0 && saves==before);
    Printer::printJob.busy=false; Printer::pause.allowed=false; edit(UI_ACTION_MICROSTEPS_E,-1);
    assert(writes==0 && saves==before);
    // Exercise every denied owner, and an unsuccessful drain. Neither
    // driver programming nor a blocking report may run in those cases.
    for (bool* denied : {&queued,&direct,&scanning,&script,&Printer::blockAll}) {
        setup(); *denied=true; edit(UI_ACTION_MICROSTEPS_XY,1);
        assert(!masked && !panelExcluded && !driveDisabled && !drains && !reports && !writes && !saves);
    }
    // Failure in the second member must not change the first driver,
    // settings, parking, reporting or persistence.
    setup();Printer::steps[1]=400000;
    edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(!driveDisabled && !reports && !saves && Drv8711::modes[0]==5 && Drv8711::modes[1]==5);
    assert(Printer::steps[0]==100 && Printer::steps[1]==400000);
    setup();Printer::pause.parked[1]=INT32_MAX;
    edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(!driveDisabled && !reports && !saves && Drv8711::modes[0]==5 && Drv8711::modes[1]==5);
    setup();Printer::manualMotion.z=1;
    edit(UI_ACTION_MICROSTEPS_Z,-1);
    assert(!driveDisabled && !reports && !saves && Drv8711::modes[2]==5 && Printer::manualMotion.z==1);
    setup();extruder.at(NUM_EXTRUDER-1).stepsPerMM=200000;
    edit(UI_ACTION_MICROSTEPS_E,2);
    assert(!driveDisabled && !reports && !saves && Drv8711::modes[3]==5 && Drv8711::modes[4]==5);
    setup();drainOk=false;edit(UI_ACTION_MICROSTEPS_XY,1);
    assert(drains==1 && !driveDisabled && !reports && !writes && !panelExcluded);
    setup();edit(UI_ACTION_MICROSTEPS_XY,1);edit(UI_ACTION_MICROSTEPS_E,1);
    assert(reports==2 && drains==2 && !masked && !panelExcluded);
    assert(saves==2 && meshInvalidations==1 && savedMask==(blockBit(Extruder0Motion)|blockBit(Extruder1Motion)));
    printf("EEPROM byte updates / new-schema microstep IRQ boundary, %d tool(s): PASS\n",NUM_EXTRUDER);
}
