#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "PrintJob.h"

static bool finish(SenseOffsetControl& c,bool admitted,int16_t p){
    InterruptProtectedBlock lock;return c.finishPresetLocked(admitted,p);
}
static bool attempt(SenseOffsetControl& c,bool admitted,int16_t p){
    if(!c.beginPreset())return false;
    assert(c.preparePreset());return finish(c,admitted,p);
}
static void eq(const SenseOffsetControl& c,int16_t p,int16_t saved,int16_t cap){
    const auto live=c.limits(),defaults=c.storedLimits();
    assert(live.thresholdDigits==p&&defaults.thresholdDigits==saved);
    assert(live.maxMicrometers==cap&&defaults.maxMicrometers==cap&&interruptsEnabled);
}
static void priorCounterexample(){
    SenseOffsetControl c{180};eq(c,7500,7500,180);
    assert(attempt(c,true,1500));c.setThresholdDigits(1600);
    assert(attempt(c,true,2500));eq(c,2500,7500,180);
    std::puts("Task0043 previous single-P overlay: second recognition overwrites later manual value (counterexample)");
}
static void exitMatrix(){
    unsigned n=0,accepted=0;
    for(int p:{-32768,-1,0,1,1500,11000,11001,32767})
    for(bool admitted:{false,true})for(bool prepared:{false,true})
    for(unsigned change=0;change<6;++change){
        SenseOffsetControl c{180};c.publishStoredLimits(2400,180);c.setThresholdDigits(1600);
        assert(c.beginPreset());if(prepared)assert(c.preparePreset());
        // Read, rejected manual value, actual manual write, default/cap
        // write, explicit epoch reset, or same-value manual write.
        if(change==0)eq(c,1600,2400,180);
        if(change==1)c.setThresholdDigits(-1);
        if(change==2)c.setThresholdDigits(1700);
        if(change==3)c.publishStoredLimits(3200,90);
        if(change==4)c.resetSelection();
        if(change==5)c.setThresholdDigits(1600);
        const bool validWriter=change<2;
        if(!prepared)assert(c.preparePreset()==validWriter);
        const bool want=admitted&&validWriter&&p>0&&p<=11000;
        assert(finish(c,admitted,int16_t(p))==want);accepted+=want;
        const int16_t saved=change==3?3200:2400,cap=change==3?90:180;
        eq(c,want?p:change==2?1700:change==4?2400:1600,saved,cap);
        // Failed/revoked/invalid recognition is not a successful selection.
        // A later valid prime is allowed only if none has succeeded.
        assert(attempt(c,true,2000)==!want);
        eq(c,want?p:2000,saved,cap);
        c.setThresholdDigits(1800);eq(c,1800,saved,cap);
        assert(!attempt(c,true,2500));assert(!finish(c,false,0));
        assert(!attempt(c,true,2500));eq(c,1800,saved,cap);
        c.resetSelection();eq(c,saved,saved,cap);
        assert(attempt(c,true,2200));eq(c,2200,saved,cap);++n;
    }
    assert(n==192&&accepted==12);
    std::printf("Task0043 selection epoch: %u result/writer cases, %u initial successes, no repeat overwrite PASS\n",n,accepted);
}
static void lifetime(){
    unsigned n=0;
    for(unsigned gaps:{0U,1U,4U,20U})for(bool present:{false,true})for(bool manual:{false,true}){
        SenseOffsetControl c{180};PrintJob job;
        job.admitPrintMotion();assert(attempt(c,true,1500));
        if(manual)c.setThresholdDigits(1600);
        const int16_t selected=manual?1600:1500;
        for(unsigned i=0;i<gaps;++i){
            job.finishPrintMotion();assert(job.isIdle());
            job.admitPrintMotion();assert(job.isPrinting());
            assert(!attempt(c,true,2800));eq(c,selected,7500,180);
        }
        c.publishStoredLimits(3500,90);eq(c,selected,3500,90);
        assert(!attempt(c,true,2800));
        assert(job.beginCompletion()&&job.isPrinting());
        assert(!attempt(c,true,2800));
        if(present){assert(job.beginPresentation());job.leaveCompletion();assert(job.isIdle());}
        else {job.leaveCompletion();assert(job.isPrinting());assert(job.beginStop());}
        // Explicit settled owner event supplied, NOT inferred from Idle,
        // beginCompletion, arbitrary G28 or repeated M3912.
        c.resetSelection();eq(c,3500,3500,90);
        assert(attempt(c,true,1900));eq(c,1900,3500,90);++n;
    }
    assert(n==16);std::printf("Task0043 selection epoch: %u actual PrintJob phase/explicit reset cases PASS\n",n);
}
static void staleExit(){
    for(bool prepared:{false,true}){
        SenseOffsetControl c{180};assert(c.beginPreset());if(prepared)assert(c.preparePreset());
        c.resetSelection();eq(c,7500,7500,180);
        assert(!c.beginPreset()&&!c.preparePreset()); // old owner still unwinding
        assert(!finish(c,true,1500));eq(c,7500,7500,180);
        assert(attempt(c,true,1700));assert(!c.beginPreset());
    }
    std::puts("Task0043 selection epoch: collecting/prepared boundary revocation and serialized stale exit PASS");
}
int main(int argc,char** argv){
    assert(argc==2);if(!std::strcmp(argv[1],"prior")){priorCounterexample();return 0;}
    assert(!std::strcmp(argv[1],"once"));exitMatrix();lifetime();staleExit();
}
