#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <algorithm>
#include <deque>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
static unsigned lockCountdown=0;
static void (*lockHook)()=nullptr;
struct InterruptProtectedBlock {
    InterruptProtectedBlock(){if(lockCountdown && !--lockCountdown){auto h=lockHook;lockHook=nullptr;h();}}
    ~InterruptProtectedBlock() {}
};
#include "SenseOffsetControl.h"
#include "ZOffset.h"
#include "PrintJob.h"
#include "PrintLayers.h"
#include "QueueTask.h"

struct Com {
    static constexpr const char* tSenseOffsetDisabled="disabled";
    template<class... T> static void printFLN(T...) {}
    template<class... T> static void printF(T...) {}
};
struct GCode {
    int32_t P,S; bool p,s;
    bool hasP() const { return p; }
    bool hasS() const { return s; }
};
struct PrintPause {
    struct SenseOffsetSample { bool wasPaused,resetWindow; };
    bool paused=false;
    bool allowsSenseOffsetLearning() const {return !paused;}
};
constexpr uint8_t Z_AXIS=2;
namespace Printer {
    SenseOffsetControl senseOffsetControl{180};
    PrintJob printJob;
    ZOffset zOffset;
    PrintPause pause;
    PrintLayers layers{1280};
    struct ZMotion {
        bool cmp=true; int32_t z=256;
        bool compensationEnabled() const {return cmp;}
        int32_t nominalSteps() const {return z;}
    } zMotion;
    struct Prime {bool on=false; bool active() const {return on;}} startLine;
    float stepsPerMm(uint8_t axis) {assert(axis==Z_AXIS);return 1280;}
    void enableSenseOffsetnow();
}
static unsigned writes=0;
enum class Field {F_RF_MOD_SENSEOFFSET_DIGITS,F_RF_MOD_SENSEOFFSET_OFFSET_MAX};
struct Patch { Field f; int16_t v; static Patch word(Field f,int16_t v){return {f,v};} };
bool persist(const Patch*,uint8_t n) { assert(n);++writes;return true; }
namespace EEPROM {void storeSenseOffsetSettings(int16_t,int16_t,bool,bool);}
#include "persist.inc"
#include "activation.inc"
struct QueueFixture {
    std::deque<QueueTask> slots;
    void retireFront(){assert(!slots.empty());slots.pop_front();}
} queue;
struct PrintLine {
    static bool waitForXFreeLines(uint8_t n){assert(n==1);return !Printer::printJob.commandsBlocked();}
    static void queueTask(QueueTask t){queue.slots.push_back(t);}
};
#include "queue.inc"
int dispatch() {
    assert(!queue.slots.empty());
    switch(queue.slots.front()) {
#include "dispatch.inc"
    default:assert(false);return 0;
    }
}
#include "command.inc"
#include "service.inc"

using namespace Printer;
static void eq(int16_t p,int16_t s) {
    const auto a=senseOffsetControl.limits();
    assert(a.thresholdDigits==p&&a.maxMicrometers==s);
}
static void reset(bool printing=true) {
    printJob=PrintJob{};if(printing)printJob.admitPrintMotion();
    senseOffsetControl.publishStoredLimits(1000,180);
    senseOffsetControl.setThresholdDigits(1000);senseOffsetControl.setMaxMicrometers(180);
    senseOffsetControl.resetWindow();writes=0;queue.slots.clear();
    pause.paused=false;zMotion.cmp=true;zMotion.z=256;startLine.on=false;
    assert(zOffset.setPersistentOffset({0,-10},0,1280));
}
static void legacyQueue() {
    reset();GCode a{1200,0,true,false},b{2400,90,true,true};
    setSenseOffsetParameters(&a);eq(1000,180);
    setSenseOffsetParameters(&b);eq(1000,90); // S is not queued at all
    assert(queue.slots.size()==2&&writes==2);
    assert(dispatch()==1000);eq(2400,90); // first activation reads later P/S
    assert(dispatch()==1000);eq(2400,90);
    reset();senseOffsetControl.setThresholdDigits(1500);
    GCode bare{0,0,false,false};setSenseOffsetParameters(&bare);
    eq(1500,180);assert(dispatch()==1000);eq(1000,180);
    setSenseOffsetParameters(&a);GCode off{0,0,true,false};setSenseOffsetParameters(&off);
    eq(0,180);assert(dispatch()==1000);eq(1200,180);
    // These are actual legacy semantics; a supplied queue retirement is not
    // a real Timer1 timing claim. Preserve negative controls on both builds.
    std::puts("Task0043 M3909 actual: later P/S leaks into earlier slot; S immediate; bare overwrites auto; queued rearm after P0 PASS (counterexamples)");
}
#ifdef SELECTION_CANDIDATE
// Narrow live-only alternative. No choice about idle M3909 persistence or
// host motion-boundary compatibility is made by this experiment.
static bool liveCommand(const GCode& c) {
    if(!c.hasP()&&!c.hasS())return true; // status only
    if(!printJob.isPrinting()||startLine.active())return false;
    if((c.hasP()&&(c.P<0||c.P>=EMERGENCY_PAUSE_DIGITS_MAX)) ||
       (c.hasS()&&(c.S<1||c.S>300)))return false;
    auto pair=senseOffsetControl.limits();
    if(c.hasP())pair.thresholdDigits=int16_t(c.P);
    if(c.hasS())pair.maxMicrometers=int16_t(c.S);
    senseOffsetControl.publishActiveLimits(pair);
    return true;
}
static void proposedLiveCommand() {
    unsigned cases=0;
    for(int32_t p:{INT32_MIN,-1,0,1,499,1000,10999,11000,32768,INT32_MAX})
    for(int32_t s:{INT32_MIN,0,1,55,299,300,301,INT32_MAX})
    for(bool hasP:{false,true})for(bool hasS:{false,true}) {
        reset();senseOffsetControl.setThresholdDigits(1500);
        const bool valid=(!hasP||(p>=0&&p<11000))&&(!hasS||(s>=1&&s<=300));
        assert(liveCommand({p,s,hasP,hasS})==valid);
        eq(valid&&hasP?int16_t(p):1500,valid&&hasS?int16_t(s):180);
        const auto saved=senseOffsetControl.storedLimits();
        assert(saved.thresholdDigits==1000&&saved.maxMicrometers==180&&!writes&&queue.slots.empty());
        ++cases;
    }
    reset();assert(liveCommand({2000,0,true,false}));eq(2000,180);
    assert(liveCommand({0,0,true,false}));eq(0,180);
    assert(liveCommand({0,0,false,false}));eq(0,180);
    reset(false);assert(!liveCommand({1200,0,true,false}));eq(1000,180);
    reset();startLine.on=true;assert(!liveCommand({1200,0,true,false}));eq(1000,180);
    // Immediate application is before preceding queued motion completes.
    // This is a compatibility decision, not an ordered-motion solution.
    std::printf("Task0043 M3909 live-only alternative: %u domain/mask cases; no EEPROM or queue writes; idle/prestart and ordered-boundary contract OPEN\n",cases);
}
#endif
static void enter(unsigned phase) {
    // Independent named scenario construction using actual PrintJob API.
    if(phase==0)return; // idle
    if(phase==3) {assert(printJob.beginCompletion());return;} // finishing idle
    printJob.admitPrintMotion();
    if(phase==2||phase==4)assert(printJob.beginCompletion());
    if(phase==4)assert(printJob.beginPresentation());
    if(phase==5)assert(printJob.beginStop());
    if(phase==6)assert(printJob.beginMotionEmergency());
}
static void eligibility() {
    unsigned cases=0,unexpected=0,forgotten=0;
    for(unsigned phase=0;phase<7;++phase)
    for(bool cmp:{false,true})for(bool paused:{false,true})
    for(bool prime:{false,true})for(bool above:{false,true}) {
        reset(false);enter(phase);zMotion.cmp=cmp;pause.paused=paused;startLine.on=prime;
        zMotion.z=above?1281:256;
        // Supply fresh positive force with nonzero configured threshold;
        // not every artificially held CMP/phase combination is reachable.
        for(unsigned i=0;i<10;++i)serviceSenseOffset(true,3000,{paused,false});
        const bool expected=(phase==1||phase==2)&&cmp&&!paused&&!prime&&!above;
        const bool lifted=zOffset.senseMicrometers()>0;
#ifdef SELECTION_CANDIDATE
        assert(lifted==expected&&senseOffsetControl.inLearningRange()==expected);eq(1000,180);
#else
        assert(lifted==(cmp&&!paused&&!prime&&!above));eq(cmp?1000:0,180);
#endif
        unexpected+=lifted&&!expected;
        forgotten+=senseOffsetControl.limits().thresholdDigits!=1000;
        assert(zOffset.manualMicrometers()==-10);
        ++cases;
    }
#ifdef SELECTION_CANDIDATE
    assert(!unexpected&&!forgotten);
#else
    assert(unexpected==5&&forgotten==56);
#endif
    std::printf("Task0043 settings vs eligibility: cases=%u nonprintLift=%u forgottenSelection=%u PASS\n",cases,unexpected,forgotten);
}
static void lateTransition() {
    unsigned admitted=0;
    for(auto h:{+[]{assert(printJob.beginStop());},+[]{assert(printJob.beginMotionEmergency());},
                +[]{assert(printJob.beginCompletion()&&printJob.beginPresentation());},
                +[]{startLine.on=true;}}) {
        reset();for(unsigned i=0;i<9;++i)serviceSenseOffset(true,3000,{false,false});
        assert(!zOffset.senseMicrometers());
        lockHook=h;lockCountdown=2; // limits snapshot, then publication
        serviceSenseOffset(true,3000,{false,false});
        assert(!lockCountdown&&!lockHook);
        admitted+=zOffset.senseMicrometers()>0;
    }
#ifdef SELECTION_CANDIDATE
    assert(!admitted);
#else
    assert(admitted==4);
#endif
    std::printf("Task0043 late phase/prime transition: cases=4 unwitnessedCommit=%u PASS\n",admitted);
}
static void cap() {
    unsigned cases=0,lowered=0;
    for(int16_t applied=0;applied<=300;++applied)
    for(int16_t limit=1;limit<=300;++limit)
    for(uint8_t increment:{1,5,25}) {
        assert(zOffset.setPersistentOffset({0,-10},applied,1280));
        const int32_t previous=zOffset.effectiveSteps();
        zOffset.applySenseIncrement(zOffset.prepareSenseIncrement(increment,limit,1280));
        const int16_t oldExpected=std::min<int>(int(applied)+increment,limit);
#ifdef SELECTION_CANDIDATE
        assert(zOffset.senseMicrometers()==std::max(applied,oldExpected));
        assert(zOffset.effectiveSteps()>=previous);
#else
        assert(zOffset.senseMicrometers()==oldExpected);
        assert((zOffset.effectiveSteps()<previous)==(limit<applied));
#endif
        lowered+=zOffset.senseMicrometers()<applied;
        assert(zOffset.manualMicrometers()==-10);++cases;
    }
#ifdef SELECTION_CANDIDATE
    assert(!lowered);
#else
    assert(lowered==134550);
#endif
    std::printf("Task0043 applied cap: cases=%u lowerClearance=%u PASS\n",cases,lowered);
}
int main() {
    legacyQueue();
#ifdef SELECTION_CANDIDATE
    proposedLiveCommand();
#endif
    eligibility();lateTransition();cap();
}
