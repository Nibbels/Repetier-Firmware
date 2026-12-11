// Shared supplied EEPROM/IRQ boundaries. All setting behavior comes from
// actual controller, panel, menu, store wrapper and zone-decode source.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define NUM_EXTRUDER 2
#define PSTR(x) x
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){unprotect();}
    void unprotect(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "UiSettingIncrement.h"
#include "EepromZoneLayout.h"
using EepromZones::Field;
using EepromZones::SenseOffset;
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
struct Digit {bool enabled=false;void setDigitZEnabled(bool value){enabled=value;}} digitCompensation;
}
static unsigned writes=0;
static bool writeOK=true;
static int16_t eeP=1000,eeS=180;
namespace EEPROM {
struct Patch {
    Field f;int16_t v;
    static Patch word(Field f,int16_t v){return {f,v};}
};
bool persist(const Patch* p,uint8_t n){
    assert(interruptsEnabled&&n&&n<=2);++writes;
    bool seenP=false,seenS=false;
    for(unsigned i=0;i<n;++i){
        if(p[i].f==Field::F_RF_MOD_SENSEOFFSET_DIGITS){assert(!seenP&&!seenS);seenP=true;}
        else {assert(p[i].f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX&&!seenS);seenS=true;}
    }
    if(!writeOK)return false;
    for(unsigned i=0;i<n;++i){
        if(p[i].f==Field::F_RF_MOD_SENSEOFFSET_DIGITS)eeP=p[i].v;
        else eeS=p[i].v;
    }
    return true;
}
void storeSenseOffsetSettings(int16_t,int16_t,bool,bool);
}
#include "persist.inc"
enum Action {UI_ACTION_SENSEOFFSET_DIGITS,UI_ACTION_SENSEOFFSET_MAX};
inline void menu(Action action,int8_t increment){switch(action){
#include "menu.inc"
}}
struct UIDisplay {static void senseOffsetUpAction();static void senseOffsetDownAction();};
#include "actions.inc"
struct Decoder {
    uint16_t u16(Field f)const {
        assert(f==Field::F_RF_MOD_SENSEOFFSET_DIGITS||f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);
        return f==Field::F_RF_MOD_SENSEOFFSET_DIGITS?uint16_t(eeP):uint16_t(eeS);
    }
    uint8_t u8(Field f)const {assert(f==Field::F_RF_DIGIT_CMP_STATE);return 1;}
};
inline bool loadSenseZone(){Decoder d;switch(SenseOffset){
#include "load.inc"
    default:assert(false);
}return true;}
inline void resetSettings(int16_t p=1000,int16_t s=180,int16_t selected=1500){
    assert(interruptsEnabled);
    auto& c=Printer::senseOffsetControl;
    {InterruptProtectedBlock lock;c.discardObservationLocked();}
    assert(c.publishStoredLimits(p,s));c.beginSelection();
    if(selected>=0)assert(c.setThresholdDigits(selected));
    {InterruptProtectedBlock lock;c.takeNumericResetLocked();}
    writes=0;writeOK=true;eeP=p;eeS=s;
}
inline void eq(int16_t p,int16_t s){
    const auto a=Printer::senseOffsetControl.limits();
    assert(a.thresholdDigits==p&&a.maxMicrometers==s&&Printer::senseOffsetControl.limitsMatch(a));
}
inline void saved(int16_t p,int16_t s){
    const auto a=Printer::senseOffsetControl.storedLimits();
    assert(a.thresholdDigits==p&&a.maxMicrometers==s&&eeP==p&&eeS==s);
}
