// Actual current consumers; detached lifetime experiment, not shipping code.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>

#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"
#include "PrintJob.h"

struct GCode {
    int32_t P, S;
    bool explicitP, explicitS;
    bool hasP() const { return explicitP; }
    bool hasS() const { return explicitS; }
};
struct Com {
    static constexpr const char* tSenseOffsetDisabled = "disabled";
    template<class... T> static void printFLN(T...) {}
    template<class... T> static void printF(T...) {}
};
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
struct ZMotionFixture {
    bool enabled;
    bool compensationEnabled() const { return enabled; }
} zMotion;
void admitPrintMotion();
void enableSenseOffsetnow();
}
struct UIDisplay {
    void senseOffsetUpAction();
    void senseOffsetDownAction();
} ui;
enum class QueueTask { EnableSenseOffset };
static unsigned queued=0, stores=0;
static bool writeOK=true;
static int16_t eeP=0, eeS=180;
void queueTask(QueueTask task) { assert(task==QueueTask::EnableSenseOffset); ++queued; }
enum class Field { F_RF_MOD_SENSEOFFSET_DIGITS, F_RF_MOD_SENSEOFFSET_OFFSET_MAX };
struct Patch {
    Field field; int16_t value;
    static Patch word(Field f,int16_t v) { return {f,v}; }
};
bool persist(const Patch* p,uint8_t n) {
    ++stores;
    if(!writeOK)return false;
    for(uint8_t i=0;i<n;++i) {
        if(p[i].field==Field::F_RF_MOD_SENSEOFFSET_DIGITS)eeP=p[i].value;
        else eeS=p[i].value;
    }
    return true;
}
namespace EEPROM { void storeSenseOffsetSettings(int16_t,int16_t,bool,bool); }
#include "persist.inc"
#include "actions.inc"
#include "activate.inc"
#include "admission.inc"
#include "command.inc"

static void reset(int16_t p,int16_t s,bool automatic,bool cmp) {
    using namespace Printer;
    printJob=PrintJob{}; zMotion.enabled=cmp;
    // Simulated successful boot load: EEPROM values are the input premise.
    eeP=p;eeS=s;stores=queued=0;writeOK=true;
    senseOffsetControl.publishStoredLimits(p,s);
    senseOffsetControl.setThresholdDigits(3200); // stale preceding active value
    senseOffsetControl.setMaxMicrometers(55);
    senseOffsetControl.setAutoStart(automatic);
}
static void eq(int16_t p,int16_t s) {
    const auto active=Printer::senseOffsetControl.limits();
    assert(active.thresholdDigits==p&&active.maxMicrometers==s);
}
static void stored(int16_t p,int16_t s) {
    const auto saved=Printer::senseOffsetControl.storedLimits();
    assert(saved.thresholdDigits==p&&saved.maxMicrometers==s&&eeP==p&&eeS==s);
}
static void actualAdmissions() {
    using namespace Printer;
    unsigned cases=0, mismatches=0;
    for(int16_t p:{0,1,499,500,1300,3200,10999,11000})
    for(int16_t s:{1,55,180,299,300})
    for(bool automatic:{false,true})for(bool cmp:{false,true}) {
        reset(p,s,automatic,cmp);
        admitPrintMotion(); assert(printJob.isPrinting());
        // Independent expected pair for the *proposed* admission policy:
        // retain explicit AutoStart in this experiment, never retain a
        // previous job's selected value, and do not conflate selection with CMP.
        const int16_t targetP=automatic?p:0, targetS=s;
#ifdef PRESET_CANDIDATE
        eq(targetP,targetS);
#else
        eq(automatic&&cmp&&p>0&&p<11000?p:3200,
           automatic&&cmp&&s>0&&s<300?s:55);
#endif
        const auto actual=senseOffsetControl.limits();
        mismatches+=actual.thresholdDigits!=targetP||actual.maxMicrometers!=targetS;
        stored(p,s);assert(!stores);
        // Existing admission owner is one-shot: re-entry in the same print
        // must not erase a later manual or automatic selection.
        senseOffsetControl.setThresholdDigits(1800);
        admitPrintMotion();eq(1800,actual.maxMicrometers);assert(!stores);
        ++cases;
    }
#ifdef PRESET_CANDIDATE
    assert(!mismatches);
#else
    assert(mismatches>0);
#endif
    std::printf("Task0043 preset admission: cases=%u proposedPairMismatches=%u PASS\n",cases,mismatches);
}
static void actualLiveAndPersist() {
    using namespace Printer;
    reset(1000,180,true,true);admitPrintMotion();eq(1000,180);
    // Successful auto-prime result supplied as a premise, not a sensor test.
    senseOffsetControl.setThresholdDigits(1500);stored(1000,180);assert(!stores);
    ui.senseOffsetUpAction();eq(1600,180);
    ui.senseOffsetDownAction();eq(1500,180);
#ifdef PRESET_CANDIDATE
    stored(1000,180);assert(!stores);
#else
    stored(1500,180);assert(stores==2);
#endif
    printJob.finishPrintMotion();assert(printJob.isIdle());
    const auto previous=stores;
    // Existing explicit EEPROM settings owner, including a failed write.
    writeOK=false;EEPROM::storeSenseOffsetSettings(2000,0,true,false);
#ifdef PRESET_CANDIDATE
    stored(1000,180);
#else
    stored(1500,180);
#endif
    writeOK=true;EEPROM::storeSenseOffsetSettings(2000,200,true,true);
    stored(2000,200);assert(stores==previous+2);
    admitPrintMotion();eq(2000,200);
    // Live on/off endpoints remain available without new persistence.
    senseOffsetControl.setThresholdDigits(8800);
    ui.senseOffsetUpAction();eq(0,200);stored(2000,200);
    ui.senseOffsetDownAction();eq(8800,200);stored(2000,200);
    assert(stores==previous+2);
    // Tail is still a printing context; a second admission cannot reset it.
    assert(printJob.beginCompletion()&&printJob.isPrinting());
    admitPrintMotion();eq(8800,200);
    assert(printJob.beginPresentation()&&!printJob.isPrinting());
    printJob.leaveCompletion();assert(printJob.isIdle());
    admitPrintMotion();eq(2000,200);assert(stores==previous+2);
    std::puts("Task0043 preset: actual live buttons, EEPROM success/failure, off/wrap, consecutive job and completion PASS");
}
static void unresolvedQueueContract() {
    using namespace Printer;
    reset(1000,180,true,true);admitPrintMotion();
    // Actual legacy bare M3909 still queues a stored-pair activation.
    // Neither this detached lifetime candidate nor a new setter alone
    // resolves that wire contract. Expose the counterexample in both builds.
    senseOffsetControl.setThresholdDigits(1500);
    GCode bare{0,0,false,false};setSenseOffsetParameters(&bare);
    assert(queued==1&&!stores);eq(1500,180);
    --queued;enableSenseOffsetnow();eq(1000,180);
    // Admit a second queue entry before P0, then dispatch it afterward.
    setSenseOffsetParameters(&bare);assert(queued==1);
    // A later explicit P is deliberately not changed by this experiment.
    GCode off{0,0,true,false};setSenseOffsetParameters(&off);eq(0,180);
    // A previously admitted queue activation can rearm P0 unless retired.
    assert(queued==1);--queued;enableSenseOffsetnow();eq(1000,180);stored(1000,180);
    std::puts("Task0043 preset negative controls: bare M3909 overwrites auto preset; outstanding activation can rearm P0 (OPEN)");
}
int main() {
    actualAdmissions();actualLiveAndPersist();unresolvedQueueContract();
}
