#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){unprotect();}
    void unprotect(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#define private public
#include "PrintJob.h"
#undef private
#include "IdleStatus.h"
#include "idle.inc"

struct GCode {
    int32_t P,S; bool p,s;
    bool hasP() const{return p;} bool hasS() const{return s;}
};
struct Com {
    static constexpr const char* tSenseOffsetDisabled="disabled";
    template<class... T> static void printFLN(T...){}
    template<class... T> static void printF(T...){}
};
static bool scan=false,prime=false,homingOK=true,waitOK=true,paused=false,admitted=true;
static bool queued=false,direct=false;
static unsigned readyMessages=0,stops=0,presentations=0,cmpEnables=0,errors=0;
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
IdleStatus idleStatus;
bool blockAll=false;
struct Prime { bool active()const{return prime;} } startLine;
struct Pause { bool isPaused()const{return paused;} bool blocksCalibration()const{return paused;} void cancel(){paused=false;} } pause;
void admitPrintMotion();
void homeAxesAndEnableCompensation(bool,bool,bool);
bool homeAxis(bool,bool,bool){return homingOK;}
void enableCMPnow(){++cmpEnables;}
void stopPrint();
void finishPrintStop(){++stops;}
void stopForThermalFault(){assert(false);}
}
using namespace Printer;
static bool isAnyScanRunning(){return scan;}
static bool isAnyTempsensorDefect(){return false;}
struct PrintLine {
    static bool hasLines(){return queued;}
    static bool directMoveActive(){return direct;}
    static void stopDirectMove(){direct=false;}
};
struct Extruder {static void setHeatedBedTemperature(int){} static void setTemperatureForAllExtruders(int){}};
namespace HAL {void revokeAllHeaters(){}}
namespace Commands {
enum class MotionWait {AllOutputs};enum class PauseWait {Resume};
bool waitForMotion(MotionWait,PauseWait){return waitOK;}
}
static int ui_text_output_object=0,ui_text_operation_denied=0;
static void showError(int,int){++errors;}
static bool completionAdmitted(){return admitted;}
static void retractForPresentation(){assert(printJob.presenting());}
void PrintJob::presentObject(bool){++presentations;leaveCompletion();}
static void showIdle(){++readyMessages;}
static void visitStandby(uint32_t uTime){
#include "standby.inc"
}
#include "admission.inc"
#include "home.inc"
#include "completion.inc"
#include "stop.inc"
#include "command.inc"
enum class Field {F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX};
struct Patch {Field f;int16_t v;static Patch word(Field f,int16_t v){return {f,v};}};
static bool writeOK=true;
static unsigned writes=0;
static int16_t eeP=1000,eeS=180;
static bool persist(const Patch* p,uint8_t n){
    ++writes;if(!writeOK)return false;
    for(unsigned i=0;i<n;++i){if(p[i].f==Field::F_RF_MOD_SENSEOFFSET_DIGITS)eeP=p[i].v;else eeS=p[i].v;}
    return true;
}
namespace EEPROM {void storeSenseOffsetSettings(int16_t,int16_t,bool,bool);}
#include "persist.inc"
struct UIDisplay {void senseOffsetUpAction();void senseOffsetDownAction();} ui;
#include "actions.inc"

static void eq(int16_t p,int16_t s){const auto a=senseOffsetControl.limits();assert(a.thresholdDigits==p&&a.maxMicrometers==s&&senseOffsetControl.limitsMatch(a));}
static void saved(int16_t p,int16_t s){const auto a=senseOffsetControl.storedLimits();assert(a.thresholdDigits==p&&a.maxMicrometers==s&&eeP==p&&eeS==s);}
static void reset(int16_t p=1000,int16_t s=180,bool automatic=true){
    printJob=PrintJob{};idleStatus.cancel();scan=prime=paused=queued=direct=blockAll=false;
    homingOK=waitOK=admitted=writeOK=true;readyMessages=stops=presentations=cmpEnables=errors=writes=0;
    eeP=p;eeS=s;senseOffsetControl.publishStoredLimits(p,s);senseOffsetControl.setAutoStart(automatic);
    senseOffsetControl.resetSelection();{InterruptProtectedBlock lock;assert(!senseOffsetControl.finishPresetLocked(false,0));}
    eq(automatic?p:0,s);
}
static void command(int32_t p=0,int32_t s=0,bool hp=false,bool hs=false){GCode c{p,s,hp,hs};setSenseOffsetParameters(&c);assert(interruptsEnabled);}
static bool finish(){InterruptProtectedBlock lock;return senseOffsetControl.finishPresetLocked(true,1500);}
static void autoPreset(){assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset()&&finish());}

static void domains(){
    unsigned cases=0;
    for(bool automatic:{false,true})for(bool printing:{false,true})
    for(bool hp:{false,true})for(bool hs:{false,true})
    for(int32_t p:{INT32_MIN,-1,0,1,499,1000,10999,11000,32768,INT32_MAX})
    for(int32_t s:{INT32_MIN,0,1,55,299,300,301,INT32_MAX}){
        reset(1000,180,automatic);if(printing)admitPrintMotion();
        const bool valid=(!hp||(p>=0&&p<11000))&&(!hs||(s>=1&&s<=300));
        command(p,s,hp,hs);eq(valid&&hp?int16_t(p):automatic?1000:0,valid&&hs?int16_t(s):180);
        const auto a=senseOffsetControl.limits();command();eq(a.thresholdDigits,a.maxMicrometers);
        saved(1000,180);assert(!writes);
        // Any accepted explicit prestart value survives admission and a
        // real >500 ms IdleStatus transition, including timer wrap.
        admitPrintMotion();idleStatus.schedule(UINT32_MAX-200);visitStandby(300);
        assert(printJob.isIdle()&&readyMessages==1);admitPrintMotion();eq(a.thresholdDigits,a.maxMicrometers);
        ++cases;
    }
    std::printf("Task0043 M3909 transaction: %u domain/mask/phase cases, no persistence, query and idle-gap retention PASS\n",cases);
}
static void boundaries(){
    unsigned cases=0;
    for(bool automatic:{false,true})for(bool pOverride:{false,true})for(bool sOverride:{false,true})
    for(bool homed:{false,true})for(unsigned axes=0;axes<8;++axes){
        reset(1000,180,automatic);command(1600,90,pOverride,sOverride);
        homingOK=homed;homeAxesAndEnableCompensation(axes&1,axes&2,axes&4);
        const bool retire=homed&&axes==7;
        eq(!retire&&pOverride?1600:automatic?1000:0,!retire&&sOverride?90:180);
        assert(cmpEnables==unsigned(homed));saved(1000,180);assert(!writes);++cases;
    }
    // Normal completion owns the admitted print tail; failed wait/entry
    // must not erase the selection. Stop reset only on accepted admission.
    for(bool goodWait:{false,true})for(bool allowed:{false,true}){
        reset();admitPrintMotion();autoPreset();assert(printJob.beginCompletion());
        eq(1500,180);waitOK=goodWait;admitted=allowed;printJob.runCompletion(true);
        eq(goodWait&&allowed?1000:1500,180);assert(presentations==unsigned(goodWait&&allowed));
        saved(1000,180);assert(!writes);++cases;
    }
    reset();command(1600,90,true,true);stopPrint();eq(1600,90);assert(!stops);++cases;
    admitPrintMotion();stopPrint();eq(1000,180);assert(stops==1&&printJob.stopBraking());++cases;
    std::printf("Task0043 actual boundary wrappers: %u home/completion/Stop cases PASS (physical outcomes supplied)\n",cases);
}
static void settings(){
    reset();autoPreset();ui.senseOffsetUpAction();eq(1600,180);saved(1000,180);assert(!writes);
    command();eq(1600,180);command(0,0,true,false);eq(0,180);command();eq(0,180);
    // Updating stored preset changes only an inherited field. An explicit
    // selected value remains job-local. A later boundary returns to default.
    EEPROM::storeSenseOffsetSettings(2400,200,true,true);saved(2400,200);eq(0,200);assert(writes==1);
    writeOK=false;EEPROM::storeSenseOffsetSettings(999,99,true,true);saved(2400,200);eq(0,200);assert(writes==2);
    senseOffsetControl.resetSelection();eq(2400,200);
    // The recognition request is an explicit opt-in in this comparison;
    // whether it overrides persistent AutoStart OFF is an owner decision.
    reset(1000,180,false);autoPreset();eq(1500,180);saved(1000,180);
    // Query/invalid explicit pair do not revoke; a valid edit including
    // same-value ABA does, and cannot be overwritten by the auto result.
    reset();assert(senseOffsetControl.beginPreset());command();command(1200,301,true,true);
    assert(senseOffsetControl.preparePreset()&&finish());eq(1500,180);
    assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());command(1600,0,true,false);command(1500,0,true,false);
    assert(!finish());eq(1500,180);
    for(unsigned gate=0;gate<5;++gate){
        reset();admitPrintMotion();autoPreset();
        if(gate==0)blockAll=true;
        if(gate==1)scan=true;
        if(gate==2)prime=true;
        if(gate==3)assert(printJob.beginStop());
        if(gate==4)assert(printJob.beginMotionEmergency());
        command(1600,90,true,true);eq(1500,180);saved(1000,180);assert(!writes);
    }
    std::puts("Task0043 preset writers: live edit, persistent/failed default, explicit off, auto precedence, blocked admission PASS");
}
int main(){domains();boundaries();settings();}
