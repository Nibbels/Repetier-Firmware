#include "task0043-selection-settings-fixture.inc"
#define private public
#include "PrintJob.h"
#undef private
#include "IdleStatus.h"
#include "idle.inc"
static bool prime=false,homingOK=true,waitOK=true,paused=false,admitted=true;
static bool queued=false,direct=false;
static unsigned readyMessages=0,stops=0,presentations=0,cmpEnables=0,errors=0;
namespace Printer {
PrintJob printJob;
IdleStatus idleStatus;
bool blockAll=false;
struct Prime {bool active()const{return prime;}} startLine;
struct Pause {bool isPaused()const{return paused;}bool blocksCalibration()const{return paused;}void cancel(){paused=false;}} pause;
struct Minimum {unsigned selections=0;void beginSelection(){assert(!interruptsEnabled);++selections;}} senseOffsetMinimum;
struct Offset {int32_t effectiveSteps()const{return 0;}} zOffset;
void beginSenseOffsetSelection();
void admitPrintMotion();
void homeAxesAndEnableCompensation(bool,bool,bool);
bool homeAxis(bool,bool,bool){return homingOK;}
void enableCMPnow(){++cmpEnables;}
void stopPrint();
void finishPrintStop(){++stops;}
void stopForThermalFault(){assert(false);}
}
using namespace Printer;
static bool isAnyTempsensorDefect(){return false;}
struct PrintLine {
    static bool hasLines(){return queued;}
    static bool directMoveActive(){return direct;}
    static void stopDirectMove(){direct=false;}
};
struct Extruder {static void setHeatedBedTemperature(int){}static void setTemperatureForAllExtruders(int){}};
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
#include "selection.inc"
#include "admission.inc"
#include "home.inc"
#include "completion.inc"
#include "stop.inc"
static void reset(int16_t p=1000,int16_t s=180,bool live=false){
    printJob=PrintJob{};idleStatus.cancel();prime=paused=queued=direct=blockAll=false;
    homingOK=waitOK=admitted=true;readyMessages=stops=presentations=cmpEnables=errors=0;
    senseOffsetMinimum.selections=0;resetSettings(p,s,live?1600:-1);
}
static void domains(){
    unsigned cases=0;
    for(bool live:{false,true})for(bool printing:{false,true})
    for(bool hp:{false,true})for(bool hs:{false,true})
    for(int16_t p:{INT16_MIN,-1,0,1,499,500,1000,10999,11000,INT16_MAX})
    for(int16_t s:{INT16_MIN,0,1,55,299,300,301,INT16_MAX}){
        reset(1000,180,live);if(printing)admitPrintMotion();
        const bool valid=(!hp||(p>=500&&p<=11000))&&(!hs||(s>=1&&s<=300));
        EEPROM::storeSenseOffsetSettings(p,s,hp,hs);
        const int16_t storedP=valid&&hp?p:1000,cap=valid&&hs?s:180;
        const int16_t activeP=live?1600:storedP;
        eq(activeP,cap);saved(storedP,cap);assert(writes==unsigned(valid&&(hp||hs)));
        const auto before=senseOffsetControl.limits();
        (void)senseOffsetControl.storedLimits();assert(senseOffsetControl.limitsMatch(before));
        // Accepted explicit/default selection survives a real >500 ms idle
        // transition, including timer wrap. Neither reader changes the owner.
        admitPrintMotion();idleStatus.schedule(UINT32_MAX-200);visitStandby(300);
        assert(printJob.isIdle()&&readyMessages==1);admitPrintMotion();eq(activeP,cap);
        assert(!senseOffsetMinimum.selections);++cases;
    }
    assert(cases==1280);
    std::printf("Task0043 installed settings transaction: %u domain/mask/phase cases, atomic pair validation, read-only query and idle-gap retention PASS\n",cases);
}
static void boundaries(){
    unsigned cases=0;
    for(int16_t p:{1000,7500})for(bool pOverride:{false,true})for(bool capEdit:{false,true})
    for(bool homed:{false,true})for(unsigned axes=0;axes<8;++axes){
        reset(p,180);
        if(pOverride)assert(senseOffsetControl.setThresholdDigits(1600));
        if(capEdit)EEPROM::storeSenseOffsetSettings(0,90,false,true);
        homingOK=homed;homeAxesAndEnableCompensation(axes&1,axes&2,axes&4);
        eq(pOverride?1600:p,capEdit?90:180);
        assert(cmpEnables==unsigned(homed)&&!senseOffsetMinimum.selections);
        saved(p,capEdit?90:180);assert(writes==unsigned(capEdit));++cases;
    }
    // Actual normal-completion owner retains the admitted tail; denied or
    // failed completion does not reset. Accepted Stop alone restores saved P.
    for(bool goodWait:{false,true})for(bool allowed:{false,true}){
        reset();admitPrintMotion();assert(senseOffsetControl.setThresholdDigits(1500));
        assert(printJob.beginCompletion());eq(1500,180);
        waitOK=goodWait;admitted=allowed;printJob.runCompletion(true,true);
        eq(goodWait&&allowed?1000:1500,180);
        assert(presentations==unsigned(goodWait&&allowed));
        assert(senseOffsetMinimum.selections==unsigned(goodWait&&allowed));
        saved(1000,180);assert(!writes);++cases;
    }
    reset(1000,90,true);stopPrint();eq(1600,90);assert(!stops&&!senseOffsetMinimum.selections);++cases;
    admitPrintMotion();stopPrint();eq(1000,90);
    assert(stops==1&&printJob.stopBraking()&&senseOffsetMinimum.selections==1);++cases;
    assert(cases==134);
    std::printf("Task0043 installed boundary wrappers: %u home/completion/Stop cases, positive P and shared cap PASS (physical outcomes supplied)\n",cases);
}
static void settings(){
    reset();assert(senseOffsetControl.setThresholdDigits(1500));
    UIDisplay::senseOffsetUpAction();eq(1600,180);saved(1000,180);assert(!writes);
    assert(!senseOffsetControl.setThresholdDigits(0));eq(1600,180);
    EEPROM::storeSenseOffsetSettings(2400,200,true,true);saved(2400,200);eq(1600,200);assert(writes==1);
    writeOK=false;EEPROM::storeSenseOffsetSettings(999,99,true,true);saved(2400,200);eq(1600,200);assert(writes==2);
    beginSenseOffsetSelection();eq(2400,200);
    {InterruptProtectedBlock lock;senseOffsetControl.discardObservationLocked();assert(senseOffsetControl.beginObservationLocked());}
    (void)senseOffsetControl.limits();(void)senseOffsetControl.storedLimits();
    EEPROM::storeSenseOffsetSettings(1200,301,true,true);
    {InterruptProtectedBlock lock;assert(senseOffsetControl.prepareObservationLocked()&&senseOffsetControl.takeObservationLocked());}
    eq(2400,200);saved(2400,200);assert(writes==2);
    {InterruptProtectedBlock lock;assert(senseOffsetControl.beginObservationLocked()&&senseOffsetControl.prepareObservationLocked());}
    assert(senseOffsetControl.setThresholdDigits(1600)&&senseOffsetControl.setThresholdDigits(2400));
    {InterruptProtectedBlock lock;assert(!senseOffsetControl.takeObservationLocked());}
    eq(2400,200);
    std::puts("Task0043 retained settings ownership: live edit, failed/successful durable default, read/invalid preservation and explicit P ABA veto PASS");
}
int main(){domains();boundaries();settings();}
