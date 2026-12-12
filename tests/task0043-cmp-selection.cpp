#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define INLINE inline
#define Z_ENDSTOP_DRIVE_OVER 0.5f
#define Z_MIN_PIN 1
#define Z_MAX_PIN 2
#define Z_DIR_PIN 3
#define Z_STEP_PIN 4
#define INVERT_Z_DIR false
#define LOW 0
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
#define MOTHERBOARD DEVICE_TYPE_RF1000
namespace Gpio {
template<unsigned PinNumber> struct Pin {
    static int read(){return 1;}
    static void write(bool){}
    static void low(){}
    static void high(){}
};
}
static bool interruptsEnabled=true;
static void (*beforeLock)()=nullptr;
static unsigned locksUntilHook=0;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){
        if(previous&&beforeLock&&!--locksUntilHook){auto hook=beforeLock;beforeLock=nullptr;hook();}
        interruptsEnabled=false;
    }
    ~InterruptProtectedBlock(){unprotect();}
    void unprotect(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "PrintJob.h"
#include "ZMotion.h"
#include "PrintLayers.h"
#include "ZOffset.h"
#include "ExtrusionCompensation.h"
#define NUM_EXTRUDER 2
#include "EepromZoneLayout.h"

constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
#include "home-model-slot.inc"
#include "SenseOffsetMinimum.h"
static bool scan=false,prime=false,paused=false,calibration=true,unlocked=true;
struct PrintPause {
    bool allowsQueueAdvance() const{return !paused;}
};
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
FirstModelLayer senseOffsetMinimum;
PrintJob printJob;
ZMotion zMotion{1280};
PrintLayers layers{1280};
ZOffset zOffset;
ExtrusionCompensation extrusionCompensation;
PrintPause pause;
struct Prime {bool active()const{return prime;}} startLine;
struct Digit {void setDigitZEnabled(bool v){enabled=v;}bool enabled=false;} digitCompensation;
float axisStepsPerMM_[3]={160,160,1280};
bool blockAll=false;
bool areAxisHomed(){return zMotion.isHomed();} // XY held homed in this fixture
bool movementUnlocked(){return unlocked;}
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return axisStepsPerMM_[axis];}
void disableCMPnow();void enableCMPnow();
void beginSenseOffsetSelection();void loseSenseOffsetReferenceLocked();
// Actual homeZAxis prefix calls the real CMP transaction via setHomed.
// XY admission and physical endstop motion are outside this replay.
void setHomed(int8_t x,int8_t y,int8_t z){assert(x==-1&&y==-1&&z==0);zMotion.setHomed(false);disableCMPnow();}
}
static bool bedCalibrationReady(){return calibration;}
static bool isAnyScanRunning(){return scan;}
#include "disable.inc"
#include "enable.inc"
#include "service.inc"
namespace Printer {void beginZHome(){
#include "home.inc"
}}
using EepromZones::SenseOffset;
using EepromZones::Field;
struct Decoder {
    int16_t p,s;bool digitZ;
    uint16_t u16(Field f) const{assert(f==Field::F_RF_MOD_SENSEOFFSET_DIGITS||f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);return f==Field::F_RF_MOD_SENSEOFFSET_DIGITS?p:s;}
    uint8_t u8(Field f) const{
        assert(f==Field::F_RF_DIGIT_CMP_STATE);return digitZ?1:2;
    }
};
static bool decode(const Decoder& d){switch(SenseOffset){
#include "decoder.inc"
default:assert(false);
}return true;}
using namespace Printer;
static void eq(int16_t p,int16_t s){const auto a=senseOffsetControl.limits();assert(a.thresholdDigits==p&&a.maxMicrometers==s&&senseOffsetControl.limitsMatch(a));}
static void saved(int16_t p,int16_t s){const auto a=senseOffsetControl.storedLimits();assert(a.thresholdDigits==p&&a.maxMicrometers==s);}
// Explicit prior numeric history, not repeated cached ADC delivery. The
// separate fresh-runtime fixture proves complete conversion admission.
static void seedSenseWindow(unsigned n=1){
    {InterruptProtectedBlock lock;senseOffsetControl.takeNumericResetLocked();}
    while(n--)assert(!senseOffsetControl.observe(3000,0,senseOffsetControl.limits()).completed);
}
static void assertPhysical(int16_t sense){
    assert(zOffset.senseMicrometers()==sense&&zOffset.manualMicrometers()==-10);
    assert(zOffset.persistentOffset().referenceFine==1280);
}
#ifdef TASK0043_SELECTED_CMP
#include "task0043-cmp-selected.inc"
#endif
