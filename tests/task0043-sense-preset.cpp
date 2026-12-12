// Actual consumers with supplied durable-write outcome and CMP state.
#include "task0043-selection-settings-fixture.inc"
#include "PrintJob.h"
namespace Printer {
PrintJob printJob;
struct ZMotion {bool enabled=false;bool compensationEnabled()const{return enabled;}} zMotion;
struct Minimum {unsigned selections=0;void beginSelection(){assert(!interruptsEnabled);++selections;}} senseOffsetMinimum;
struct Offset {int32_t effectiveSteps()const{return 0;}} zOffset;
void beginSenseOffsetSelection();
void admitPrintMotion();
}
#include "selection.inc"
#include "admission.inc"
using namespace Printer;

static void reset(int16_t p,int16_t s,bool live,bool cmp){
    printJob=PrintJob{};zMotion.enabled=cmp;senseOffsetMinimum.selections=0;
    resetSettings(p,s,live?3200:-1);
}
static void actualAdmissions(){
    unsigned cases=0;
    for(int16_t p:{500,600,1000,1300,3200,7500,10999,11000})
    for(int16_t s:{1,55,180,299,300})
    for(bool live:{false,true})for(bool cmp:{false,true}){
        reset(p,s,live,cmp);admitPrintMotion();assert(printJob.isPrinting());
        eq(live?3200:p,s);saved(p,s);assert(!writes&&!senseOffsetMinimum.selections);
        // Re-entry never erases a later explicit P, in either CMP state.
        assert(senseOffsetControl.setThresholdDigits(1800));
        admitPrintMotion();eq(1800,s);assert(!writes&&!senseOffsetMinimum.selections);
        ++cases;
    }
    assert(cases==160);
    std::printf("Task0043 saved/live admission: %u positive-default/cap/CMP/override cases, no inferred boundary or store PASS\n",cases);
}
static void actualLiveAndPersist(){
    reset(1000,180,false,true);admitPrintMotion();eq(1000,180);
    assert(senseOffsetControl.setThresholdDigits(1500));
    UIDisplay::senseOffsetUpAction();eq(1600,180);
    UIDisplay::senseOffsetDownAction();eq(1500,180);saved(1000,180);assert(!writes);
    printJob.finishPrintMotion();assert(printJob.isIdle());
    writeOK=false;EEPROM::storeSenseOffsetSettings(2000,0,true,false);
    saved(1000,180);eq(1500,180);assert(writes==1);
    writeOK=true;EEPROM::storeSenseOffsetSettings(2000,200,true,true);
    saved(2000,200);eq(1500,200);assert(writes==2);
    admitPrintMotion();eq(1500,200);assert(!senseOffsetMinimum.selections);
    // Only the actual explicit boundary helper restores the saved P.
    beginSenseOffsetSelection();eq(2000,200);assert(senseOffsetMinimum.selections==1);
    // Panel endpoints are positive saturation; they never wrap or persist.
    assert(senseOffsetControl.setThresholdDigits(10800));
    UIDisplay::senseOffsetUpAction();eq(11000,200);
    UIDisplay::senseOffsetUpAction();eq(11000,200);
    assert(senseOffsetControl.setThresholdDigits(500));
    UIDisplay::senseOffsetDownAction();eq(500,200);saved(2000,200);assert(writes==2);
    assert(senseOffsetControl.setThresholdDigits(8800));
    assert(printJob.beginCompletion()&&printJob.isPrinting());
    admitPrintMotion();eq(8800,200);
    assert(printJob.beginPresentation()&&!printJob.isPrinting());
    beginSenseOffsetSelection();eq(2000,200);
    printJob.leaveCompletion();admitPrintMotion();eq(2000,200);
    assert(writes==2&&senseOffsetMinimum.selections==2);
    std::puts("Task0043 saved/live settings: panel non-persistence, failed/successful EEPROM, shared cap, positive endpoints and completion-tail retention PASS");
}
int main(){actualAdmissions();actualLiveAndPersist();}
