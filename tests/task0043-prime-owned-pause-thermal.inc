// Compose the actual pause and target owners from the existing independent
// preflight, without introducing another collector or preset state.
// Timing, pressure plant, PWM, motion waits and thermal readings are fixtures.
#include <float.h>
#include <math.h>
#include <string.h>
#define MAX_ROOM_TEMPERATURE 33
#define DECOUPLING_TEST_MAX_HOLD_VARIANCE 20
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#define UI_STATUS_UPD(x) ((void)0)
#include "PrintPause.h"
#include "QueueTask.h"
#include "BedTemperatureLimit.h"
#include "PidPower.h"
namespace Printer {
PrintPause pause;
bool heatingInhibited(){return printJob.emergencyLocked();}
}
#include "pause-thermal-owner.inc"
static TemperatureController primeHotend0{0,1,260,100,0,1.0f,1.0f,0.0f,100};
#if NUM_EXTRUDER > 1
static TemperatureController primeHotend1{1,1,260,100,0,1.0f,1.0f,0.0f,100};
#endif
static TemperatureController primeBed{NUM_EXTRUDER,1,150,100,0,1.0f,1.0f,0.0f,100};
static void resetPauseThermal(){
    assert(!Printer::startLine.active()&&interruptsEnabled);
    Printer::pause=PrintPause{};
    queue.count=0;autotuneIndex=255;autotuneAbortRequested=false;
    tempController[0]=&primeHotend0;
#if NUM_EXTRUDER > 1
    tempController[1]=&primeHotend1;
#endif
    tempController[NUM_EXTRUDER]=&primeBed;
    assert(primeBed.setBedEmergencyCutoff(120));
    for(unsigned n=0;n<NUM_TEMPERATURE_LOOPS;++n){
        auto& t=*tempController[n];
        t.tunedSensorType=1;t.tunedPowerLimit=100;
        const float target=n==NUM_EXTRUDER?60:200;
        t.setTargetTemperature(target);
        assert(t.targetTemperatureC==target);
    }
    HAL::dutyClears=0;HAL::lastChannel=255;
}
static void pauseCycle(bool buffered,bool park,bool admitted){
    const auto retired=queue.count;
    assert(!Printer::pause.isPaused());
    if(buffered)assert(dispatch(park?QueueTask::PauseAndPark:QueueTask::Pause)==1000);
    else Printer::pause.request(park?PrintPause::Destination::Park:PrintPause::Destination::InPlace);
    assert(interruptsEnabled&&queue.count-retired==unsigned(buffered));
    assert(Printer::pause.isPaused()==admitted);
    // Consume the existing reset bit and cancel before any further ADC
    // service. The automatic preset's independent revocation must stick.
    const auto sample=Printer::pause.beginSenseOffsetSample();
    assert(sample.wasPaused==admitted&&sample.resetWindow==admitted);
    {InterruptProtectedBlock lock;Printer::pause.cancelLocked();}
    const auto after=Printer::pause.beginSenseOffsetSample();
    assert(!after.wasPaused&&!after.resetWindow&&Printer::pause.allowsSenseOffsetLearning());
}
static void targetSame(TemperatureController& t,float initial){
    assert(t.targetTemperatureC==initial);
    t.setTargetTemperature(initial);
    assert(t.targetTemperatureC==initial);
}
static void targetABA(TemperatureController& t,float initial,float intermediate){
    assert(t.targetTemperatureC==initial);
    t.setTargetTemperature(intermediate);
    assert(t.targetTemperatureC==intermediate);
    t.setTargetTemperature(initial);
    assert(t.targetTemperatureC==initial);
}
static const WriterEvent pauseThermalEvents[]={
    {"pause-direct",+[]{pauseCycle(false,false,true);},true},
    {"pause-buffered",+[]{pauseCycle(true,true,true);},true},
    {"pause-scan-denied",+[]{scan=true;pauseCycle(false,true,false);scan=false;},false},
    {"pause-block-denied",+[]{Printer::blockAll=true;pauseCycle(true,false,false);Printer::blockAll=false;},false},
    {"hotend-same",+[]{targetSame(primeHotend0,200);},false},
    {"hotend-ABA",+[]{targetABA(primeHotend0,200,210);},true},
    {"bed-same",+[]{targetSame(primeBed,60);},false},
    {"bed-ABA",+[]{targetABA(primeBed,60,70);},true},
    {"hotend-clear",+[]{assert(primeHotend0.targetTemperatureC==200);primeHotend0.clearTargetTemperature();assert(!primeHotend0.targetTemperatureC);primeHotend0.setTargetTemperature(200);assert(primeHotend0.targetTemperatureC==200);},true},
    {"hotend-passive",+[]{targetABA(primeHotend0,200,20);},true},
    {"hotend-invalid",+[]{assert(primeHotend0.targetTemperatureC==200);primeHotend0.setTargetTemperature(261);assert(!primeHotend0.targetTemperatureC);primeHotend0.setTargetTemperature(200);assert(primeHotend0.targetTemperatureC==200);},true},
#if NUM_EXTRUDER > 1
    {"second-hotend-same",+[]{targetSame(primeHotend1,200);},false},
    {"second-hotend-ABA",+[]{targetABA(primeHotend1,200,210);},true},
#endif
};
static constexpr unsigned pauseThermalCases=NUM_EXTRUDER==1?11:13;
static constexpr unsigned pauseThermalControls=NUM_EXTRUDER==1?4:5;
static_assert(sizeof(pauseThermalEvents)/sizeof(pauseThermalEvents[0])==pauseThermalCases,"event inventory");
