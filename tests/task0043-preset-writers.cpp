#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <deque>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "writer-features.inc"
#include "SenseOffsetControl.h"
#include "PrintJob.h"
#include "QueueTask.h"
#include "UiSettingIncrement.h"
struct GCode {
    int32_t P,S; bool p,s;
    bool hasP() const{return p;} bool hasS() const{return s;}
};
struct Com {
    static constexpr const char* tSenseOffsetDisabled="disabled";
    template<class... T> static void printFLN(T...){}
    template<class... T> static void printF(T...){}
};
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
struct Gauge {void setZeroingEnabled(bool){}} strainGauge;
struct Digit {void setDigitZEnabled(bool){}} digitCompensation;
void enableSenseOffsetnow();
}
using namespace Printer;
enum class Field {F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX,
                  F_RF_MOD_SENSEOFFSET_AUTOSTART,F_RF_ZERO_DIGIT_STATE,F_RF_DIGIT_CMP_STATE};
struct Patch {
    Field f; int16_t v;
    static Patch word(Field f,int16_t v){return {f,v};}
    static Patch byte(Field f,bool v){return {f,int16_t(v)};}
};
static unsigned writes=0;
static bool writeOK=true;
static int16_t eeP=1000,eeS=180;
static bool eeAuto=true;
bool persist(const Patch* p,uint8_t n){
    assert(n);++writes;if(!writeOK)return false;
    for(unsigned i=0;i<n;++i){
        if(p[i].f==Field::F_RF_MOD_SENSEOFFSET_DIGITS)eeP=p[i].v;
        else if(p[i].f==Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX)eeS=p[i].v;
        else if(p[i].f==Field::F_RF_MOD_SENSEOFFSET_AUTOSTART)eeAuto=p[i].v;
        else assert(false);
    }
    return true;
}
bool persist(Patch p){return persist(&p,1);}
namespace EEPROM {
void storeSenseOffsetSettings(int16_t,int16_t,bool,bool);
#if TASK0043_HAS_AUTO_MENU_WRITER
void storeSenseAutoStart(bool);
#endif
}
#include "persist.inc"
#if TASK0043_HAS_AUTO_MENU_WRITER
#include "persist-auto.inc"
#endif
struct QueueFixture {
    std::deque<QueueTask> slots;
    void retireFront(){assert(!slots.empty());slots.pop_front();}
} queue;
struct PrintLine {
    static bool waitForXFreeLines(uint8_t n){assert(n==1);return !printJob.commandsBlocked();}
    static void queueTask(QueueTask t){queue.slots.push_back(t);}
};
#include "queue.inc"
#include "activate.inc"
int dispatch(){
    InterruptProtectedBlock lock;
    assert(!queue.slots.empty());
    switch(queue.slots.front()){
#include "dispatch.inc"
    default:assert(false);return 0;
    }
}
#include "command.inc"
enum Action {UI_ACTION_SENSEOFFSET_DIGITS,UI_ACTION_SENSEOFFSET_MAX
#if TASK0043_HAS_AUTO_MENU_WRITER
    ,UI_ACTION_SENSEOFFSET_AUTOSTART
#endif
};
struct UIDisplay {void senseOffsetUpAction();void senseOffsetDownAction();} ui;
#include "actions.inc"
void menu(Action a,int8_t increment){switch(a){
#include "menu.inc"
#if TASK0043_HAS_AUTO_MENU_WRITER
#include "auto.inc"
#endif
}}
enum Zone {SenseOffset};
struct Decoder {
    uint16_t u16(Field f) const{return f==Field::F_RF_MOD_SENSEOFFSET_DIGITS?eeP:eeS;}
    uint8_t u8(Field f) const{return f==Field::F_RF_MOD_SENSEOFFSET_AUTOSTART?eeAuto:1;}
};
void load(){Decoder d;switch(SenseOffset){
#include "load.inc"
}}
static bool finish(bool admitted=true){InterruptProtectedBlock lock;return senseOffsetControl.finishPresetLocked(admitted,1500);}
static void reset(int16_t p){
    assert(interruptsEnabled);assert(!finish(false));
    printJob=PrintJob{};printJob.admitPrintMotion();
    writes=0;writeOK=true;queue.slots.clear();eeP=1000;eeS=180;eeAuto=true;
    senseOffsetControl.publishStoredLimits(1000,180);
    senseOffsetControl.setThresholdDigits(p);senseOffsetControl.setMaxMicrometers(90);
    senseOffsetControl.setAutoStart(true);senseOffsetControl.resetWindow();
}
static void command(int32_t p,int32_t s,bool hasP,bool hasS){GCode c{p,s,hasP,hasS};setSenseOffsetParameters(&c);}
struct Event {const char* name;void (*act)();bool revoke;};
const Event events[]={
    {"read",+[]{auto a=senseOffsetControl.limits();assert(senseOffsetControl.limitsMatch(a));senseOffsetControl.storedLimits();senseOffsetControl.autoStart();},false},
    {"sample-reset",+[]{senseOffsetControl.resetWindow();senseOffsetControl.leaveLearningRange();},false},
    {"same-P",+[]{senseOffsetControl.setThresholdDigits(senseOffsetControl.limits().thresholdDigits);},true},
    {"P-ABA",+[]{auto p=senseOffsetControl.limits().thresholdDigits;senseOffsetControl.setThresholdDigits(1600);senseOffsetControl.setThresholdDigits(p);},true},
    {"S-ABA",+[]{senseOffsetControl.setMaxMicrometers(100);senseOffsetControl.setMaxMicrometers(90);},true},
    {"saved-ABA",+[]{senseOffsetControl.publishStoredLimits(2400,200);senseOffsetControl.publishStoredLimits(1000,180);},true},
    {"disable",+[]{senseOffsetControl.disable();},true},
    {"activation",+[]{enableSenseOffsetnow();},true},
    {"same-auto",+[]{senseOffsetControl.setAutoStart(true);},true},
    {"up",+[]{ui.senseOffsetUpAction();},true},
    {"down",+[]{ui.senseOffsetDownAction();},true},
    {"up-down",+[]{ui.senseOffsetUpAction();ui.senseOffsetDownAction();},true},
    {"menu-P",+[]{menu(UI_ACTION_SENSEOFFSET_DIGITS,1);},true},
    {"menu-S",+[]{menu(UI_ACTION_SENSEOFFSET_MAX,1);},true},
#if TASK0043_HAS_AUTO_MENU_WRITER
    {"menu-auto",+[]{menu(UI_ACTION_SENSEOFFSET_AUTOSTART,1);},true},
#endif
    {"menu-failed-write",+[]{writeOK=false;menu(UI_ACTION_SENSEOFFSET_DIGITS,1);},false},
    {"M3909-P0",+[]{command(0,0,true,false);},true},
    {"M3909-P",+[]{command(1600,0,true,false);},true},
    {"M3909-S",+[]{command(0,100,false,true);},true},
    {"M3909-invalid",+[]{command(-1,301,true,true);},false},
    {"bare-not-retired",+[]{command(0,0,false,false);assert(queue.slots.size()==1);},false},
    {"bare-retired",+[]{command(0,0,false,false);assert(dispatch()==1000);},true},
    {"load",+[]{load();},true},
};
int main(){
    static_assert(sizeof(events)/sizeof(events[0])==22+TASK0043_HAS_AUTO_MENU_WRITER,
                  "all remaining actual setting writer events must be retained");
    unsigned cases=0,accepted=0,missedByEquality=0;
    for(int16_t p:{0,25,400,1000,1200,8800,10999})
    for(bool preparedBefore:{false,true})for(bool exitAdmitted:{false,true})
    for(const auto& e:events){
        reset(p);assert(senseOffsetControl.beginPreset());
        if(preparedBefore)assert(senseOffsetControl.preparePreset());
        const auto initial=senseOffsetControl.limits();
        e.act();assert(interruptsEnabled);
        const auto active=senseOffsetControl.limits(),saved=senseOffsetControl.storedLimits();
        if(e.revoke&&senseOffsetControl.limitsMatch(initial))++missedByEquality;
        const auto beforeWrites=writes;
        assert(!senseOffsetControl.beginPreset()); // cannot re-arm a live/revoked session
        if(!preparedBefore)assert(senseOffsetControl.preparePreset()==!e.revoke);
        else assert(!senseOffsetControl.preparePreset());
        const bool expected=!e.revoke&&exitAdmitted;
        if(finish(exitAdmitted)!=expected){std::fprintf(stderr,"writer %s P=%d prepared=%u admitted=%u\n",e.name,int(p),unsigned(preparedBefore),unsigned(exitAdmitted));assert(false);}
        const auto result=senseOffsetControl.limits(),after=senseOffsetControl.storedLimits();
        assert(result.thresholdDigits==(expected?1500:active.thresholdDigits)&&result.maxMicrometers==active.maxMicrometers);
        assert(after.thresholdDigits==saved.thresholdDigits&&after.maxMicrometers==saved.maxMicrometers&&writes==beforeWrites);
        assert(!finish()); // consumed, even on failure
        assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset()&&finish());
        ++cases;accepted+=expected;
    }
    // Existing payloadless activation is still an unresolved command-order
    // contract. A write-owner fence cannot cancel a later queue retirement.
    reset(1200);assert(senseOffsetControl.beginPreset());command(0,0,false,false);
    assert(senseOffsetControl.preparePreset()&&finish());
    assert(senseOffsetControl.limits().thresholdDigits==1500);
    assert(dispatch()==1000&&senseOffsetControl.limits().thresholdDigits==1000);
#if !TASK0043_HAS_AUTO_MENU_WRITER
    std::puts("Task0043 retired AutoStart menu writer: UI/persistence owners absent; 22 actual writer events retained PASS");
#endif
    std::printf("Task0043 actual preset writers: %u cases, %u auto commits, %u invalidations missed by active equality; legacy delayed activation OPEN PASS\n",cases,accepted,missedByEquality);
}
