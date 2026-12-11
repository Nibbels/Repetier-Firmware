#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <float.h>
#include <math.h>
#include <string.h>
#include <limits>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define MAX_ROOM_TEMPERATURE 33
#define DECOUPLING_TEST_MAX_HOLD_VARIANCE 20
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#define PSTR(x) x
#define UI_STATUS_UPD(x) ((void)0)
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "PrintJob.h"
#define private public
#include "PrintPause.h"
#undef private
#include "QueueTask.h"
#include "BedTemperatureLimit.h"
#include "HotendTemperatureLimit.h"
#include "PidPower.h"
using millis_t=uint32_t;
static bool scan=false,inhibited=false;
static bool isAnyScanRunning(){return scan;}
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
PrintPause pause;
bool blockAll=false;
bool heatingInhibited(){return inhibited||printJob.emergencyLocked();}
}
#include "pause.inc"
static struct RetireFixture {
    unsigned count=0;
    void retireFront(){assert(!interruptsEnabled);++count;}
} queue;
static int dispatch(QueueTask task){
    InterruptProtectedBlock lock;
    switch(task){
#include "pause-dispatch.inc"
    default:assert(false);return 0;
    }
}
namespace HAL {
struct HeaterSample {};
uint32_t timeInMilliseconds(){return 0;}
static unsigned dutyClears=0;
static uint8_t lastChannel=255;
void setHeaterDuty(uint8_t channel,uint8_t duty){assert(interruptsEnabled&&channel<NUM_TEMPERATURE_LOOPS&&!duty);++dutyClears;lastChannel=channel;}
}
namespace ThermalEmergency {struct SensorObservation {};}
#include "controller.inc"
struct Com {template<class... T> static void printErrorFLN(T...){}};
namespace HotendCoolers {void refresh(uint8_t){assert(interruptsEnabled);}}
static uint8_t autotuneIndex=255;
static bool autotuneAbortRequested=false;
static TemperatureController* tempController[NUM_TEMPERATURE_LOOPS]{};
#include "bed-limit.inc"
#include "target.inc"

using namespace Printer;
static void resetJob(){printJob=PrintJob{};printJob.admitPrintMotion();scan=blockAll=inhibited=false;}
static void begin(bool prepared){
    assert(senseOffsetControl.publishStoredLimits(1000,90));
    assert(senseOffsetControl.setThresholdDigits(1200));
    InterruptProtectedBlock lock;
    assert(senseOffsetControl.beginObservationLocked());
    if(prepared)assert(senseOffsetControl.prepareObservationLocked());
}
static void finish(bool beforePrepared,bool revoke){
    // Independent context-owner check; numerical/exit eligibility is supplied
    // true so a missing owner notification cannot be masked by another veto.
    bool accepted;
    {
        InterruptProtectedBlock lock;
        if(!beforePrepared)assert(senseOffsetControl.prepareObservationLocked()==!revoke);
        accepted=senseOffsetControl.takeObservationLocked();
        assert(accepted==!revoke);
        assert(!senseOffsetControl.takeObservationLocked());
    }
    // Supplied numerical proposal. The assertion above independently proves
    // its context authority; the selected public setter writes the live P.
    if(accepted)assert(senseOffsetControl.setThresholdDigits(1500));
    const auto a=senseOffsetControl.limits(),saved=senseOffsetControl.storedLimits();
    assert(a.thresholdDigits==(revoke?1200:1500)&&a.maxMicrometers==90);
    assert(saved.thresholdDigits==1000&&saved.maxMicrometers==90);
}
static void pauseCases(){
    unsigned n=0,revocations=0;
    for(bool prepared:{false,true})for(bool buffered:{false,true})for(bool park:{false,true})
    for(bool oldPaused:{false,true})for(bool scanning:{false,true})for(bool blocked:{false,true})
    for(unsigned phase=0;phase<5;++phase){
        resetJob();pause=PrintPause{};
        if(oldPaused){pause.request(PrintPause::Destination::InPlace);assert(pause.isPaused());}
        if(phase==0)printJob.finishPrintMotion();
        else if(phase==2)assert(printJob.beginCompletion());
        else if(phase==3)assert(printJob.beginStop());
        else if(phase==4)assert(printJob.beginMotionEmergency());
        scan=scanning;blockAll=blocked;
        begin(prepared);
        const bool admitted=!oldPaused&&!scanning&&!blocked&&phase<3;
        const auto retired=queue.count;
        if(buffered)assert(dispatch(park?QueueTask::PauseAndPark:QueueTask::Pause)==1000);
        else pause.request(park?PrintPause::Destination::Park:PrintPause::Destination::InPlace);
        assert(queue.count-retired==unsigned(buffered)&&interruptsEnabled);
        assert(pause.isPaused()==(oldPaused||admitted));
        // Check request admission before cancel: cancel is independently
        // revoking and must not mask a missing accepted-request notification.
        finish(prepared,admitted);
        begin(prepared);
        {InterruptProtectedBlock lock;pause.cancelLocked();}
        assert(!pause.isPaused()&&pause.allowsQueueAdvance());
        finish(prepared,true);++n;revocations+=admitted;
    }
    assert(n==320&&revocations==24);
    std::printf("Task0043 actual pause owner: tools=%d requestCases=%u requestRevoked=%u cancelRevoked=%u PASS\n",NUM_EXTRUDER,n,revocations,n);
}
static void thermalCases(){
    unsigned n=0,revocations=0;
    for(uint8_t channel=0;channel<NUM_TEMPERATURE_LOOPS;++channel){
        const bool bed=channel==NUM_EXTRUDER;
        const float base=bed?60:200,ceiling=bed?110:260;
        TemperatureController t{channel,1,uint16_t(bed?150:260),100,0,1.0f,1.0f,0.0f,100};
        tempController[channel]=&t;
        if(bed)assert(t.setBedEmergencyCutoff(120));
        for(bool prepared:{false,true})for(float old:{0.0f,20.0f,base})
        for(float requested:{0.0f,20.0f,base,base-10,base+10,-1.0f,ceiling+1,std::numeric_limits<float>::quiet_NaN()})
        for(bool denied:{false,true})for(bool calibrated:{false,true})for(bool tuning:{false,true})for(bool terminal:{false,true}){
            resetJob();pause=PrintPause{};autotuneIndex=255;autotuneAbortRequested=false;
            t.tunedSensorType=1;t.tunedPowerLimit=100;
            t.setTargetTemperature(old);assert(t.targetTemperatureC==old);
            t.tempIState=3;t.pidHistoryValid=true;
            // CU057 moved the old per-heater pause drop into PrintPause.
            // Supply a saved reduction and verify the actual notification.
            if(!bed)pause.temperatureRestore_[channel]=1;
            if(!calibrated)t.tunedPowerLimit=0;
            if(tuning)autotuneIndex=channel;
            inhibited=denied;if(terminal)assert(printJob.beginThermalEmergency());
            HAL::dutyClears=0;HAL::lastChannel=255;
            begin(prepared);
            // Independent directed input-domain oracle: the existing owner
            // maps invalid/blocked/untuned active requests to off.
            const bool accepted=requested>=0&&requested<=ceiling&&!denied&&!terminal&&
                (requested<33||(calibrated&&!tuning));
            const float finalTarget=accepted?requested:0;
            const bool passive=finalTarget<33;
            const bool revoke=passive?(old!=0||finalTarget!=0):old!=finalTarget;
            assert(t.setTargetTemperature(requested)==accepted);
            assert(t.targetTemperatureC==finalTarget);
            for(uint8_t i=0;i<NUM_EXTRUDER;++i)
                assert(pause.temperatureRestore_[i]==(i==channel&&!accepted?PrintPause::restoreFailed:0));
            assert(HAL::dutyClears==unsigned(passive||finalTarget<old));
            if(HAL::dutyClears)assert(HAL::lastChannel==channel);
            if(passive){assert(!t.pidHistoryValid&&t.tempIState==0);assert(autotuneAbortRequested==tuning);}
            finish(prepared,revoke);++n;revocations+=revoke;
        }
        // Same endpoint after two accepted target changes must not grant an
        // old numerical proposal, even with no intervening ADC service.
        for(bool prepared:{false,true}){
            resetJob();pause=PrintPause{};autotuneIndex=255;t.tunedSensorType=1;t.tunedPowerLimit=100;
            t.setTargetTemperature(base);begin(prepared);
            t.setTargetTemperature(base+10);t.setTargetTemperature(base);
            assert(t.targetTemperatureC==base);finish(prepared,true);++n;++revocations;
            begin(prepared);t.clearTargetTemperature();assert(!t.targetTemperatureC);finish(prepared,true);++n;++revocations;
        }
        tempController[channel]=nullptr;
    }
    assert(n==772*NUM_TEMPERATURE_LOOPS);
    std::printf("Task0043 actual thermal target owner: tools=%d cases=%u revoked=%u (no thermal/ADC timing claim) PASS\n",NUM_EXTRUDER,n,revocations);
}
int main(){pauseCases();thermalCases();}
