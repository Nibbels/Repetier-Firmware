#!/usr/bin/env python3
"""Actual optional presentation retract; E executor and sensor publications are seams.

Checks cooperative budget, admission and ordinary cancellation, not physical
pulses, a hard global latency bound or material-specific melt temperature.
"""
from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory

fw=Path(__file__).resolve().parents[1]/"Repetier"
s=(fw/"PrintJob.cpp").read_text()
common=s[s.index("static bool completionAdmitted() {"):s.index("bool PrintJob::requestPresentation()")]
# In the full production source the common predicate is immediately before
# requestPresentation. Do not copy the other owner/dispatch methods here.
entry=s[s.index("void PrintJob::finishAndPresent()"):s.index("// Physical presentation:")]
start=s.index("namespace {\n// The optional firmware retract")
body=s[start:s.index("namespace {\n// Exact ceil",start)]
fixture=r'''
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <limits>
#include <initializer_list>
#include "PrintJob.h"
#include "ManualMotion.h"
#define EMERGENCY_PAUSE_DIGITS_MIN (-12000)
#define EMERGENCY_PAUSE_DIGITS_MAX 12000
#define EMERGENCY_STOP_DIGITS_MIN (-12000)
#define EMERGENCY_STOP_DIGITS_MAX 12000
#include "PressureProtection.h"
#define PREHEAT_A_HOTEND_C 180
#define TEMP_TOLERANCE 2.0f
#define SCRIPT_RETRACT_MM 1
constexpr int E_AXIS=3,Processing=1;
static bool irq,queued,direct,scan,tune,prime,jog,paused,homed,unlocked,disabled,heatBlocked,leaseFault,outputBlocked,calibrated;
static bool sensorFresh,sensorFault,sensorDecoupled,pidOK,dmsFresh,allowStart,waitOK;
static unsigned issued,pumps,brakes,drains,parks,errors,tailWaits;
static unsigned injection,settleAt,debtUntil;
static uint32_t clockMs,stepMs;
static int32_t requested;
static int16_t digits;
static float scale;
struct InterruptProtectedBlock{
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
};
struct TemperatureController{
    uint8_t sensorType=1;
    float currentTemperatureC=200,targetTemperatureC=200;
    bool isSensorDefect(){return sensorFault;}
    bool isSensorDecoupled(){return sensorDecoupled;}
    bool readingFresh(uint32_t now){assert(irq && now==clockMs);return sensorFresh;}
    bool pidCalibrationValid(){return pidOK;}
    uint16_t effectiveCutoffC(){return 275;}
    uint16_t maximumTargetC(){return 270;}
    static bool autotuneActive(){return tune;}
};
struct Tool{TemperatureController tempControl;};
static Tool tool;
namespace Extruder{
    Tool* current=&tool;
    bool allHeatersCalibrated(){assert(irq);return calibrated;}
}
namespace HAL{
    uint32_t timeInMilliseconds(){return clockMs;}
    bool heaterLeaseFault(){return leaseFault;}
}
static bool isAnyScanRunning(){return scan;}
namespace Printer{
    PrintJob printJob;
    // The full P/minimum lifecycle is checked by task0043-job-boundary.
    void beginSenseOffsetSelection(){assert(irq&&printJob.presenting());}

    bool heatingInhibited(){return heatBlocked;}
    bool panelJogActive(){return jog;}
    bool areAxisHomed(){return homed;}
    bool movementUnlocked(){return unlocked;}
    bool areAllSteppersDisabled(){return disabled;}
    struct Start{bool active(){return prime;}}startLine;
    struct Pause{bool blocksCalibration(){return paused;}}pause;
    struct Idle{void cancel(){}}idleStatus;
    struct Gauge{bool readDigits(uint32_t now,int16_t& d){assert(irq&&now==clockMs);d=digits;return dmsFresh;}}strainGauge;
    PressureProtection pressureProtection;
    struct Output{
        bool blocked(){return outputBlocked;}
        bool drain(){assert(!irq&&!direct);++drains;return pumps>=debtUntil;}
    }extrusionOutput;
    float stepsPerMm(int a){assert(a==E_AXIS);return scale;}
    void offsetRelativeStepsCoordinates(int32_t x,int32_t y,int32_t z,int32_t e,DirectMoveMode mode){
        assert(irq&&printJob.presenting()&&!queued&&!direct&&!x&&!y&&!z&&e<0&&mode==DirectMoveMode::DeferredExtrusion);
        ++issued;requested=e;direct=allowStart;
    }
}
namespace PrintLine{
    bool hasLines(){return queued;}
    bool directMoveActive(){return direct;}
    void stopDirectMove(){assert(!irq&&direct);++brakes;}
}
namespace Commands{
    enum class MotionWait{AllOutputs};enum class PauseWait{Resume};
    bool waitForMotion(MotionWait m,PauseWait p){assert(irq&&m==MotionWait::AllOutputs&&p==PauseWait::Resume);++tailWaits;return waitOK;}
    void checkForPeriodicalActions(int state){
        assert(irq&&state==Processing);++pumps;clockMs+=stepMs;
        if(pumps==settleAt)direct=false;
        if(pumps==1)switch(injection){
        case 1:sensorFresh=false;break;
        case 2:dmsFresh=false;break;
        case 3:outputBlocked=true;break;
        case 4:leaseFault=true;break;
        case 5:tool.tempControl.currentTemperatureC=179;break;
        case 6:digits=12001;break;
        case 7:assert(Printer::printJob.beginStop());break;
        case 8:assert(Printer::printJob.beginThermalEmergency());break;
        case 9:homed=false;break;
        default:break;
        }
        assert(pumps<1000);
    }
}
const char* ui_text_output_object="output",*ui_text_operation_denied="denied";
void showError(const char*,const char*){++errors;}
void PrintJob::presentObject(bool){++parks;}
'''
checks=r'''
static void reset(bool presenting=true){
    Printer::printJob=PrintJob{};
    irq=homed=unlocked=calibrated=sensorFresh=pidOK=dmsFresh=allowStart=waitOK=true;
    queued=direct=scan=tune=prime=jog=paused=disabled=heatBlocked=leaseFault=outputBlocked=sensorFault=sensorDecoupled=false;
    issued=pumps=brakes=drains=parks=errors=tailWaits=injection=0;
    settleAt=2;debtUntil=3;clockMs=0;stepMs=10;requested=0;digits=0;scale=280;
    tool.tempControl=TemperatureController{};
    Printer::pressureProtection.setStopLimits({-12000,12000});
    assert(Printer::printJob.beginCompletion());
    if(presenting)assert(Printer::printJob.beginPresentation());
}
static void noRetract(){retractForPresentation();assert(irq&&!issued&&!pumps&&!brakes&&!drains);}
int main(){
    unsigned n=0;
    reset();assert(Printer::printJob.beginMechanicalStop());noRetract();++n;
    for(bool* p:{&queued,&direct,&scan,&tune,&prime,&jog,&paused,&disabled,&heatBlocked,&leaseFault,&outputBlocked,&sensorFault,&sensorDecoupled}){
        reset();*p=true;noRetract();++n;
    }
    for(bool* p:{&homed,&unlocked,&calibrated,&sensorFresh,&pidOK,&dmsFresh}){
        reset();*p=false;noRetract();++n;
    }
    reset(false);noRetract();++n;
    reset();tool.tempControl.sensorType=0;noRetract();++n;
    for(float v:{0.f,-1.f,0.499f,65535.5f,1.e20f,std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity()}){
        reset();scale=v;noRetract();++n;
    }
    for(float temp:{-1.f,179.99f,197.99f,275.f,300.f,std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity()}){
        reset();tool.tempControl.currentTemperatureC=temp;noRetract();++n;
    }
    for(float t:{-1.f,271.f,-std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity()}){
        reset();tool.tempControl.targetTemperatureC=t;noRetract();++n;
    }
    for(int16_t d:{int16_t(-12001),int16_t(12001),int16_t(-32768),int16_t(32767)}){
        reset();digits=d;noRetract();++n;
    }
    for(float v:{0.5f,1.49f,1.5f,280.f,65535.49f})for(int16_t d:{int16_t(-12000),int16_t(12000)}){
        reset();scale=v;digits=d;tool.tempControl.currentTemperatureC=198;
        retractForPresentation();assert(issued==1&&requested==-int32_t(std::round(double(v)))&&pumps==3&&drains==2&&!brakes&&irq);++n;
    }
    // Residual hot nozzle with heater target already zero: do not reheat.
    reset();tool.tempControl.targetTemperatureC=0;tool.tempControl.currentTemperatureC=180;
    retractForPresentation();assert(issued==1&&pumps==3&&tool.tempControl.targetTemperatureC==0);++n;
    for(unsigned fail=1;fail<=9;++fail){
        reset();settleAt=999;injection=fail;retractForPresentation();
        assert(issued==1&&pumps==1&&irq&&brakes==unsigned(fail!=7&&fail!=8));++n;
    }
    for(uint32_t start:{0u,0xffffff80u})for(unsigned step:{1u,10u,249u,250u,251u}){
        reset();clockMs=start;stepMs=step;settleAt=999;debtUntil=999;
        retractForPresentation();assert(issued==1&&brakes==1&&pumps==(250+step-1)/step&&uint32_t(clockMs-start)>=250&&irq);++n;
    }
    reset();allowStart=false;debtUntil=0;retractForPresentation();assert(issued==1&&!pumps&&!brakes&&drains==1);++n;
    reset();settleAt=1;debtUntil=999;retractForPresentation();assert(issued==1&&pumps==25&&!brakes&&drains==24);++n;
    // The actual common normal-completion path invokes retract only after
    // settling its tail; refused optional admission still reaches cutoff/park.
    reset(false);Printer::printJob=PrintJob{};Printer::printJob.finishAndPresent();assert(tailWaits==1&&issued==1&&parks==1);++n;
    reset(false);Printer::printJob=PrintJob{};sensorFresh=false;Printer::printJob.finishAndPresent();assert(tailWaits==1&&!issued&&parks==1);++n;
    reset(false);Printer::printJob=PrintJob{};waitOK=false;Printer::printJob.finishAndPresent();assert(tailWaits==1&&!issued&&!parks);++n;
    printf("CU-051 actual optional hot retract: %u admission/cancellation cases PASS\n",n);
}
'''
with TemporaryDirectory(prefix="rfx-cu051-hot-retract-") as temp:
    build=Path(temp)
    cpp=build/"test.cpp";exe=build/"test"
    cpp.write_text(fixture+"\n"+common+"\n"+entry+"\n"+body+"\n"+checks)
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(fw),str(cpp),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
