// Exercise the exact proposed RF standby body with modeled output owners.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "MachineInactivity-heat.h"
using millis_t = uint32_t;
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
#define MOTHERBOARD DEVICE_TYPE_RF2000
#define X45_IS_CASE_FAN 1
static uint32_t clockMs;
static bool queued, direct, jobBusy, paused, inhibited, tuning, disabled, deferred, terminal;
static unsigned offCalls, motorCalls, fanCalls, coolerCalls;
static bool homed, partFan, accessory, cooling, fullOffLatch, injectFault;
struct TemperatureController {
    float targetTemperatureC;
    uint8_t duty;
    static bool autotuneActive(){return tuning;}
};
static TemperatureController heaters[NUM_EXTRUDER+1];
static TemperatureController& heatedBedController=heaters[NUM_EXTRUDER];
static TemperatureController* tempController[NUM_EXTRUDER+1];
namespace HAL {
uint32_t timeInMilliseconds(){return clockMs;}
uint8_t outputDuty(uint8_t h){return heaters[h].duty;}
}
struct Extruder {
    static void setTemperatureForExtruder(float t,uint8_t tool){
        assert(t==0 && tool<NUM_EXTRUDER);++offCalls;heaters[tool]={t,0};
        if(injectFault){inhibited=terminal=true;for(auto& h:heaters)h={0,0};}
    }
    static void setHeatedBedTemperature(float t){assert(t==0);++offCalls;heatedBedController={t,0};}
};
struct IdleStatus { enum class Transition {Deferred,None,Ready}; Transition poll(uint32_t){return deferred?Transition::Deferred:Transition::None;} };
namespace Printer {
MachineInactivity inactivity(0);
struct {bool isPaused(){return paused;}bool blocksCalibration(){return paused;}} pause;
struct {bool active(){return false;}} startLine;
struct {bool isBusy(){return jobBusy;} bool emergencyLocked(){return terminal;} void finishPrintMotion(){}} printJob;
IdleStatus idleStatus;
bool heatingInhibited(){return inhibited;}
void setAllSwitchedOff(bool b){fullOffLatch=b;}
bool areAllSteppersDisabled(){return disabled;}
void disableAllSteppersNow(){++motorCalls;disabled=true;homed=false;}
}
namespace PrintLine {bool hasLines(){return queued;}bool directMoveActive(){return direct;}}
namespace CaseFan {void service(){++coolerCalls;}}
namespace Commands {void setFanSpeed(uint8_t v){assert(v==0);++fanCalls;partFan=false;}}
void showIdle(){}
#include "standby-heat.inc"

int main(){
    for(unsigned i=0;i<NUM_EXTRUDER+1;++i)tempController[i]=&heaters[i];
    unsigned scenarios=0;
    for(uint32_t origin:{0u,UINT32_MAX-400000u})
    for(uint32_t motor:{0u,600000u,1800000u,3600000u})
    for(uint8_t heat:{uint8_t(0),uint8_t(15),uint8_t(30),uint8_t(180)})
    for(unsigned activity=0;activity<9;++activity)
    for(unsigned mask=0;mask<(1u<<(NUM_EXTRUDER+1));++mask){
        Printer::inactivity=MachineInactivity(motor);
        assert(Printer::inactivity.setHeatTimeoutQuanta(heat));
        Printer::inactivity.recordActivity(origin);
        disabled=inhibited=tuning=deferred=fullOffLatch=injectFault=terminal=false;
        queued=activity==1;direct=activity==2;jobBusy=activity==3;paused=activity==4;
        tuning=activity==5;inhibited=activity==6;deferred=activity==7;terminal=activity==8;
        homed=partFan=accessory=cooling=true;offCalls=motorCalls=fanCalls=coolerCalls=0;
        for(unsigned i=0;i<NUM_EXTRUDER+1;++i)heaters[i]=(mask&(1u<<i))?TemperatureController{float(50+i*50),17}:TemperatureController{0,0};
        unsigned expectHeatCalls=0,expectMotorCalls=0;
        for(uint32_t elapsed:{0u,600000u,600001u,1800000u,1800001u,3600000u,3600001u,21600000u,21600001u}){
            clockMs=origin+elapsed;
            const bool busy=activity>=1&&activity<=4;
            const bool visit=!busy&&!deferred&&!terminal;
            if(visit&&heat&&!tuning&&!inhibited&&elapsed>uint32_t(heat)*120000u){
                for(auto& h:heaters)expectHeatCalls+=h.targetTemperatureC!=0||h.duty!=0;
            }
            if(visit&&motor&&!disabled&&elapsed>motor)++expectMotorCalls;
            handleStartStandby(clockMs);
            assert(offCalls==expectHeatCalls && motorCalls==expectMotorCalls && fanCalls==expectMotorCalls);
            assert(homed==(expectMotorCalls==0) && partFan==(expectMotorCalls==0));
            assert(accessory&&cooling);
            // No repeat output calls at same timestamp.
            handleStartStandby(clockMs);
            assert(offCalls==expectHeatCalls && motorCalls==expectMotorCalls);
            if(visit&&heat&&!tuning&&!inhibited&&elapsed>uint32_t(heat)*120000u)
                for(const auto& h:heaters)assert(h.targetTemperatureC==0&&h.duty==0);
        }
        ++scenarios;
    }
    // Model an accepted explicit UI/host heating request after long inactivity.
    queued=direct=jobBusy=paused=tuning=inhibited=deferred=disabled=terminal=false;
    Printer::inactivity=MachineInactivity(0);assert(Printer::inactivity.setHeatTimeoutQuanta(15));
    for(auto& h:heaters)h={0,0};
    clockMs=4000000;Printer::inactivity.recordActivity(clockMs);heaters[0]={180,17};offCalls=0;
    handleStartStandby(clockMs);assert(offCalls==0);
    clockMs+=1800000;handleStartStandby(clockMs);assert(offCalls==0);
    ++clockMs;handleStartStandby(clockMs);assert(offCalls==1);handleStartStandby(clockMs);assert(offCalls==1);
    // Target zero but stale nonzero requested duty is revoked (not autotune).
    heaters[0]={0,17};handleStartStandby(clockMs);assert(offCalls==2&&heaters[0].duty==0);
    // A nested terminal fault clears all targets/duties before later normal calls.
    for(auto& h:heaters)h={180,17};
    injectFault=true;offCalls=motorCalls=fanCalls=0;
    Printer::inactivity.setStepperTimeout(600000);
    handleStartStandby(clockMs);
    assert(inhibited&&terminal&&offCalls==1&&motorCalls==0&&fanCalls==0);
    for(auto& h:heaters)assert(h.duty==0);
    printf("CU053: %u actor scenarios (%d tools), 9 timed visits + repeats, fresh heat/zero-target duty/fault model PASS\n",scenarios,NUM_EXTRUDER);
}
