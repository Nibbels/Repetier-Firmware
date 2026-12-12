#include <cassert>
#include <cstdint>
#include <cstdio>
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

static void eq(const SenseOffsetControl& c,int16_t p,int16_t saved,int16_t cap){
    const auto live=c.limits(),defaults=c.storedLimits();
    assert(live.thresholdDigits==p&&defaults.thresholdDigits==saved);
    assert(live.maxMicrometers==cap&&defaults.maxMicrometers==cap&&interruptsEnabled);
}
static bool begin(SenseOffsetControl& c){InterruptProtectedBlock lock;return c.beginObservationLocked();}
static bool prepare(SenseOffsetControl& c){InterruptProtectedBlock lock;return c.prepareObservationLocked();}
static bool take(SenseOffsetControl& c){InterruptProtectedBlock lock;return c.takeObservationLocked();}

static void writers(){
    unsigned cases=0;
    for(bool prepared:{false,true})for(unsigned change=0;change<10;++change){
        SenseOffsetControl c{180};
        assert(c.publishStoredLimits(2400,180)&&c.setThresholdDigits(1600));
        assert(begin(c));if(prepared)assert(prepare(c));
        if(change==0)eq(c,1600,2400,180);
        if(change==1)assert(!c.setThresholdDigits(499));
        if(change==2)assert(!c.publishStoredLimits(2400,0));
        if(change==3)assert(c.setThresholdDigits(1600)); // equal value still a writer
        if(change==4)assert(c.publishStoredLimits(2400,180));
        if(change==5){assert(c.setThresholdDigits(1700));assert(c.setThresholdDigits(1600));}
        if(change==6){assert(c.publishStoredLimits(3200,90));assert(c.publishStoredLimits(2400,180));}
        if(change==7){InterruptProtectedBlock lock;c.revokeObservationLocked();}
        if(change==8)c.beginSelection();
        if(change==9){c.beginSelection();assert(c.setThresholdDigits(1600));}
        const bool valid=change<3;
        if(!prepared)assert(prepare(c)==valid);
        assert(!begin(c)&&"old revoked owner must retire before a fresh observation");
        assert(take(c)==valid);assert(!take(c));
        eq(c,change==8?2400:1600,2400,180);
        assert(begin(c)&&prepare(c)&&take(c));assert(!take(c));
        ++cases;
    }
    assert(cases==20);
    std::printf("Task0043 selection epoch: %u actual read/rejected/equal/ABA/context writer cases PASS\n",cases);
}
static void lifetime(){
    unsigned cases=0;
    for(unsigned gaps:{0U,1U,4U,20U})for(bool present:{false,true})for(bool manual:{false,true}){
        SenseOffsetControl c{180};PrintJob job;
        job.admitPrintMotion();
        if(manual)assert(c.setThresholdDigits(1600));
        for(unsigned i=0;i<gaps;++i){
            job.finishPrintMotion();assert(job.isIdle());
            job.admitPrintMotion();assert(job.isPrinting());
            eq(c,manual?1600:7500,7500,180);
        }
        assert(c.publishStoredLimits(3500,90));eq(c,manual?1600:3500,3500,90);
        assert(begin(c)&&prepare(c));
        assert(job.beginCompletion()&&job.isPrinting());
        eq(c,manual?1600:3500,3500,90);
        if(present){assert(job.beginPresentation());job.leaveCompletion();assert(job.isIdle());}
        else{job.leaveCompletion();assert(job.isPrinting());assert(job.beginStop());}
        // The accepted boundary is supplied here; job-boundary compiles its
        // actual callers. Neither ordinary Idle nor FinishingPrint implies it.
        c.beginSelection();eq(c,3500,3500,90);
        assert(!begin(c)&&"old revoked owner must retire before a fresh observation");
        assert(!prepare(c)&&!take(c));assert(begin(c)&&prepare(c)&&take(c));
        ++cases;
    }
    assert(cases==16);
    std::printf("Task0043 selection epoch: %u actual PrintJob phase/explicit reset cases PASS\n",cases);
}
int main(){writers();lifetime();}
