// Real controller, real schema codec; other device/EEPROM outcomes supplied.
#define NUM_EXTRUDER 2
#include "EepromZoneCodec.h"
#include "ZOffset.h"
#include "PrintLayers.h"
constexpr uint8_t Z_AXIS=2;
struct Extruder {static void applyCurrentSettings(){}static void initHeatedBed(){}};
namespace Printer {
// The shared thermal EEPROM fixture already owns the actual ZOffset.
PrintLayers layers{1280};
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return 1280;}
void updateDerivedParameter(){}
void applyAdvanceSettings(){}
struct Digit {bool enabled=false;void setDigitZEnabled(bool b){enabled=b;}bool digitZEnabled()const{return enabled;}} digitCompensation;
}
static unsigned selectionResets=0,storageFailureAt=0,lateLoad=0;
static int16_t recordP=2400,recordCap=90;
static uint8_t recordMode=0,recordReserved=1,recordDigit=2;
static bool finishObservation(){
    InterruptProtectedBlock lock;return Printer::senseOffsetControl.takeObservationLocked();
}
static bool beginObservation(bool prepared=true){
    InterruptProtectedBlock lock;
    auto& c=Printer::senseOffsetControl;
    if(!c.beginObservationLocked())return false;
    return !prepared || c.prepareObservationLocked();
}
static void eqSelection(int16_t p,int16_t saved,int16_t cap){
    const auto live=Printer::senseOffsetControl.limits(),stored=Printer::senseOffsetControl.storedLimits();
    assert(live.thresholdDigits==p&&stored.thresholdDigits==saved&&live.maxMicrometers==cap&&stored.maxMicrometers==cap&&interruptsEnabled);
}
static void seedSelection(){
    auto& c=Printer::senseOffsetControl;
    {InterruptProtectedBlock lock;c.discardObservationLocked();}
    c.beginSelection();
    assert(c.publishStoredLimits(7500,180) && c.setThresholdDigits(1600));
    assert(beginObservation());
    selectionResets=storageFailureAt=lateLoad=0;recordP=2400;recordCap=90;recordMode=0;recordReserved=1;recordDigit=2;
    Printer::senseOffsetMinimum.selections=0;
    Printer::digitCompensation.enabled=false;
    assert(Printer::zOffset.setPersistentOffset({0,-5},25,1280));
    Printer::layers.resetTracking(1280);Printer::layers.recordPlannedMove({256,false,true,true},1280);
    assert(Printer::layers.currentLayerSteps()==256);
    eqSelection(1600,7500,180);assert(!beginObservation());
}
static uint8_t encodeSelection(uint8_t* data){
    using namespace EepromZones;
    static_assert(address(Field::ReservedDigitHoming)==0x09C8,"reserved Digit Homing address");
    static_assert(sizeof(StoredType<Field::ReservedDigitHoming>)==1,"reserved Digit Homing width");
    const uint8_t n=length(SenseOffset);BlockEncoder w(SenseOffset,data,n);
    w.u16(Field::F_RF_MOD_SENSEOFFSET_DIGITS,recordP);
    w.u16(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX,recordCap);
    w.u8(Field::ReservedSenseOffsetAutoStart,recordMode);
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
    ++selectionResets;Printer::beginSenseOffsetSelection();
    assert(Printer::senseOffsetMinimum.selections==selectionResets);
}
static void injectLateLoadBoundary(){
    if(lateLoad==1)terminal=true;
    if(lateLoad==2)block=true;
}
