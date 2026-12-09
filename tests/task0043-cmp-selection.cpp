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

constexpr uint8_t Z_AXIS=2;
static bool scan=false,prime=false,paused=false,calibration=true,unlocked=true;
struct PrintPause {
    struct SenseOffsetSample {bool wasPaused,resetWindow;};
    bool allowsSenseOffsetLearning() const{return !paused;}
};
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
ZMotion zMotion{1280};
PrintLayers layers{1280};
ZOffset zOffset;
ExtrusionCompensation extrusionCompensation;
PrintPause pause;
struct Prime {bool active()const{return prime;}} startLine;
struct Gauge {void setZeroingEnabled(bool v){enabled=v;}bool enabled=false;} strainGauge;
struct Digit {void setDigitZEnabled(bool v){enabled=v;}bool enabled=false;} digitCompensation;
float axisStepsPerMM_[3]={160,160,1280};
bool blockAll=false;
bool areAxisHomed(){return zMotion.isHomed();} // XY held homed in this fixture
bool movementUnlocked(){return unlocked;}
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return axisStepsPerMM_[axis];}
void disableCMPnow();void enableCMPnow();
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
enum Zone {SenseOffset};
enum class Field {F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX,F_RF_MOD_SENSEOFFSET_AUTOSTART,F_RF_ZERO_DIGIT_STATE,F_RF_DIGIT_CMP_STATE};
struct Decoder {
    int16_t p,s;bool automatic,zero,digitZ;
    uint16_t u16(Field f) const{assert(f==Field::F_RF_MOD_SENSEOFFSET_DIGITS||f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);return f==Field::F_RF_MOD_SENSEOFFSET_DIGITS?p:s;}
    uint8_t u8(Field f) const{
        if(f==Field::F_RF_MOD_SENSEOFFSET_AUTOSTART)return automatic;
        if(f==Field::F_RF_ZERO_DIGIT_STATE)return zero?1:2;
        assert(f==Field::F_RF_DIGIT_CMP_STATE);return digitZ?1:2;
    }
};
static void decode(const Decoder& d){switch(SenseOffset){
#include "decoder.inc"
}}
using namespace Printer;
static void eq(int16_t p,int16_t s){const auto a=senseOffsetControl.limits();assert(a.thresholdDigits==p&&a.maxMicrometers==s&&senseOffsetControl.limitsMatch(a));}
static void saved(int16_t p,int16_t s){const auto a=senseOffsetControl.storedLimits();assert(a.thresholdDigits==p&&a.maxMicrometers==s);}
static bool finish(){InterruptProtectedBlock lock;return senseOffsetControl.finishPresetLocked(true,1500);}
static void reset(bool automatic=true){
    assert(interruptsEnabled&&!beforeLock);{InterruptProtectedBlock lock;assert(!senseOffsetControl.finishPresetLocked(false,0));}
    scan=prime=paused=blockAll=false;calibration=unlocked=true;printJob=PrintJob{};printJob.admitPrintMotion();
    senseOffsetControl.resetSelection();decode({1000,180,automatic,true,true});
    senseOffsetControl.resetWindow();zMotion.setHomed(true);zMotion.setNominalSteps(256);zMotion.resetDirectPosition();enableCMPnow();
    assert(zMotion.compensationEnabled());layers.resetTracking(1280);zMotion.clearScanAndCorrection();
    assert(zOffset.setPersistentOffset({1280,-10},0,1280));
    extrusionCompensation.reset();
}
static void sample(unsigned n=1){while(n--)serviceSenseOffset(true,3000,{false,false});}
static void select(int16_t p,int16_t s,uint8_t mask){InterruptProtectedBlock lock;senseOffsetControl.selectFieldsLocked({p,s},mask);}
static void assertPhysical(int16_t sense){
    assert(zOffset.senseMicrometers()==sense&&zOffset.manualMicrometers()==-10);
    assert(zOffset.persistentOffset().referenceFine==1280);
}
static void physicalReset(){
    unsigned cases=0;
    for(bool automatic:{false,true})for(unsigned mask=0;mask<4;++mask)
    for(int16_t p:{0,25,1200,10999})for(int16_t s:{1,90,300})for(bool home:{false,true}){
        reset(automatic);select(p,s,uint8_t(mask));
        const auto initial=senseOffsetControl.limits();
        assert(zOffset.setPersistentOffset({1280,-10},50,1280));
        zMotion.requestCorrection(27);zMotion.requestDirectMove(7);
        extrusionCompensation.publishRatio(1);extrusionCompensation.restoreRemainderUnits(17);
        layers.recordPlannedMove({100,true,true,true},1280);
        assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());
        if(home)beginZHome();else disableCMPnow();
        eq(initial.thresholdDigits,initial.maxMicrometers);saved(1000,180);
        assert(!finish()&&!zMotion.compensationEnabled()&&!zMotion.correctionTarget());
        assert(extrusionCompensation.ratio()==0);
        if(home){assert(!zMotion.isHomed()&&!zMotion.directPosition().remaining());assert(!extrusionCompensation.remainderUnits()&&layers.fadeStartSteps()==1280);assertPhysical(0);}
        else{assert(extrusionCompensation.remainderUnits()==17&&zMotion.directPosition().remaining()==7);assertPhysical(50);}
        // The original no-CMP service still owns its physical offset clear.
        sample(20);assertPhysical(0);eq(initial.thresholdDigits,initial.maxMicrometers);
        assert(!senseOffsetControl.inLearningRange());
        ++cases;
    }
    std::printf("Task0043 CMP/physical home selection: %u actual-owner cases PASS\n",cases);
}
static void eligibility(){
    unsigned cases=0;
    for(unsigned phase=0;phase<5;++phase)for(bool cmp:{false,true})for(bool homed:{false,true})
    for(bool isPrime:{false,true})for(bool isPaused:{false,true})for(bool blocked:{false,true})for(bool above:{false,true}){
        reset();
        if(phase==0)printJob.finishPrintMotion();
        else if(phase==2)assert(printJob.beginCompletion());
        else if(phase==3)assert(printJob.beginCompletion()&&printJob.beginPresentation());
        else if(phase==4)assert(printJob.beginMotionEmergency());
        if(!cmp)disableCMPnow();
        zMotion.setHomed(homed);prime=isPrime;paused=isPaused;blockAll=blocked;zMotion.setNominalSteps(above?1281:256);
        const bool expected=(phase==1||phase==2)&&cmp&&homed&&!isPrime&&!isPaused&&!blocked&&!above;
        sample(10);assert((zOffset.senseMicrometers()>0)==expected);
        assert(senseOffsetControl.inLearningRange()==expected);eq(1000,180);saved(1000,180);++cases;
    }
    std::printf("Task0043 CMP/learning eligibility: %u supplied phase/context cases PASS\n",cases);
}
static void toggleAndCap(){
    reset();sample(9);assertPhysical(0);assert(senseOffsetControl.inLearningRange());
    // Off/on without a pressure service visit must reset the old window.
    disableCMPnow();enableCMPnow();sample();assertPhysical(0);sample(9);assert(zOffset.senseMicrometers()>0);
    reset();sample(9);assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());
    // Directed interrupt-exclusion boundary fixture, not a physical ISR trace.
    // limits() and nominalSteps() read locks precede the publication lock.
    beforeLock=+[]{disableCMPnow();enableCMPnow();};locksUntilHook=3;
    sample();assert(!beforeLock&&zMotion.compensationEnabled());assertPhysical(0);assert(!finish());eq(1000,180);
    reset();assert(zOffset.setPersistentOffset({1280,-10},50,1280));
    select(1200,25,3);sample(20);assertPhysical(50);eq(1200,25);
    std::puts("Task0043 transient CMP off/on, stale publication and lowered cap PASS");
}
static void decodedDefaults(){
    unsigned cases=0;
    for(bool automatic:{false,true})for(unsigned mask=0;mask<4;++mask)
    for(int16_t p:{0,500,11000})for(int16_t s:{1,180,300}){
        reset();select(1200,90,uint8_t(mask));
        assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());
        decode({p,s,automatic,false,true});
        assert(!finish());saved(p,s);eq(mask&1?1200:automatic?p:0,mask&2?90:s);
        assert(!strainGauge.enabled&&digitCompensation.enabled);senseOffsetControl.resetSelection();eq(automatic?p:0,s);++cases;
    }
    std::printf("Task0043 actual decoder selection: %u valid stored-domain/override cases PASS\n",cases);
}
int main(){physicalReset();eligibility();toggleAndCap();decodedDefaults();}
