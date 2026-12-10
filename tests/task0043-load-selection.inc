// Real controller, real schema codec; other device/EEPROM outcomes supplied.
#define NUM_EXTRUDER 2
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "EepromZoneCodec.h"
#include "ZOffset.h"
#include "PrintLayers.h"
constexpr uint8_t Z_AXIS=2;
struct Extruder {static void applyCurrentSettings(){}static void initHeatedBed(){}};
namespace Printer {
ZOffset zOffset;
PrintLayers layers{1280};
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return 1280;}
void updateDerivedParameter(){}
void applyAdvanceSettings(){}
SenseOffsetControl senseOffsetControl{180};
struct Digit {bool enabled=false;void setDigitZEnabled(bool b){enabled=b;}bool digitZEnabled()const{return enabled;}} digitCompensation;
}
static unsigned selectionResets=0,storageFailureAt=0,lateLoad=0;
static int16_t recordP=2400,recordCap=90;
static uint8_t recordMode=0,recordReserved=1,recordDigit=2;
static bool finishSelection(bool admitted,int16_t p){
    InterruptProtectedBlock lock;return Printer::senseOffsetControl.finishPresetLocked(admitted,p);
}
static bool attemptSelection(int16_t p){
    auto& c=Printer::senseOffsetControl;
    if(!c.beginPreset())return false;
    assert(c.preparePreset());return finishSelection(true,p);
}
static void eqSelection(int16_t p,int16_t saved,int16_t cap){
    const auto live=Printer::senseOffsetControl.limits(),stored=Printer::senseOffsetControl.storedLimits();
    assert(live.thresholdDigits==p&&stored.thresholdDigits==saved&&live.maxMicrometers==cap&&stored.maxMicrometers==cap&&interruptsEnabled);
}
static void seedSelection(){
    auto& c=Printer::senseOffsetControl;
    finishSelection(false,0);c.resetSelection();finishSelection(false,0);
    c.publishStoredLimits(7500,180);assert(attemptSelection(1500));c.setThresholdDigits(1600);
    selectionResets=storageFailureAt=lateLoad=0;recordP=2400;recordCap=90;recordMode=0;recordReserved=1;recordDigit=2;
    Printer::digitCompensation.enabled=false;
    assert(Printer::zOffset.setPersistentOffset({0,-5},25,1280));
    Printer::layers.resetTracking(1280);Printer::layers.recordPlannedMove({256,false,true,true},1280);
    assert(Printer::layers.currentLayerSteps()==256);
    eqSelection(1600,7500,180);assert(!c.beginPreset());
}
static uint8_t encodeSelection(uint8_t* data){
    using namespace EepromZones;
    static_assert(address(Field::ReservedDigitHoming)==0x09C8,"reserved Digit Homing address");
    static_assert(sizeof(StoredType<Field::ReservedDigitHoming>)==1,"reserved Digit Homing width");
    const uint8_t n=length(SenseOffset);BlockEncoder w(SenseOffset,data,n);
    w.u16(Field::F_RF_MOD_SENSEOFFSET_DIGITS,recordP);
    w.u16(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX,recordCap);
    w.u8(Field::F_RF_MOD_SENSEOFFSET_AUTOSTART,recordMode);
    w.u8(Field::ReservedDigitHoming,recordReserved);
    w.u8(Field::F_RF_DIGIT_CMP_STATE,recordDigit);
    // Supplied storage may contain either historical switch value. Its
    // seven-byte payload retains every live field at the original position.
    const uint8_t expected[]={uint8_t(recordCap),uint8_t(recordCap>>8),
        uint8_t(recordP),uint8_t(recordP>>8),recordMode,recordReserved,recordDigit};
    assert(w.complete()&&n==sizeof(expected)&&!memcmp(data,expected,n));return n;
}
static uint8_t captureSelection(uint8_t* data){
    using namespace EepromZones;
    const uint8_t n=length(SenseOffset);BlockEncoder w(SenseOffset,data,n);
    switch(SenseOffset){
#include "selection-encode.inc"
    default:assert(false);
    }
    assert(w.complete());return n;
}
static bool decodeSelection(const uint8_t* data,uint8_t n){
    using namespace EepromZones;
    BlockDecoder d(SenseOffset,data,n);
    switch(SenseOffset){
#include "selection-decode.inc"
    default:assert(false);
    }
    return d.good();
}
static void resetSelectionAtLoadLocked(){
    assert(!interruptsEnabled&&!loaded&&!outputsAdmitted&&!terminal&&!block);
    assert(Printer::layers.currentLayerSteps()==0);
    ++selectionResets;Printer::senseOffsetControl.resetSelection();
}
static void injectLateLoadBoundary(){
    if(lateLoad==1)terminal=true;
    if(lateLoad==2)block=true;
}
