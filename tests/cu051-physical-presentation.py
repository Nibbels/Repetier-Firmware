#!/usr/bin/env python3
"""Actual PrintJob tail/presentation orchestration and physical target math.

Motor/settlement results, thermal cut and UI are injected seams here;
the existing guarded pulse and foreground tests independently exercise
the executor. No hardware, global WCET or complete output qualification.
"""
from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory

FW=Path(__file__).resolve().parents[1]/"Repetier"
source=(FW/"PrintJob.cpp").read_text()
header=(FW/"Motion.h").read_text()
kinds=header[header.index("enum class GuardedStop"):header.index("enum class QueueMoveResult")]
body=source[source.index("PrintJob Printer::printJob;"):]
fixture=r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cmath>
#include <limits>
#include <initializer_list>
#include "PrintJob.h"
namespace ThermalEmergency { void releaseStopReport(){} }
#include "ManualMotion.h"
using std::isfinite;
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
constexpr int Processing=1;
#define PREHEAT_A_HOTEND_C 180
#define TEMP_TOLERANCE 2.f
#define SCRIPT_RETRACT_MM 1
static bool irq, queued, direct, hot, fan, homed, unlocked, disabled, cmp, residual, badSettings, scan, autotune, prime, jog, paused;
static int32_t motor[3], maximum[3];
static float scale[3], rateLimit[3];
static unsigned tailWaits, settleWaits, cuts, bedOff, hotendOff, fanOff, motions, motorOff, errors, allowances, reports, schedules;
static unsigned injection;
struct InterruptProtectedBlock{
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
};
#define PSTR(x) x
#define UI_STATUS_UPD(x) ((void)0)
const char* ui_text_output_object="output";
const char* ui_text_operation_denied="denied";
void showError(const char*,const char*){++errors;}
// This fixture deliberately denies optional E work; the independent
// cu051-hot-retract replay exercises the actual admission and debt wait.
struct TemperatureController{
    static bool autotuneActive(){return autotune;}
    uint8_t sensorType=1;
    float currentTemperatureC=20,targetTemperatureC=0;
    bool isSensorDefect(){return false;}
    bool isSensorDecoupled(){return false;}
    bool readingFresh(uint32_t){return true;}
    bool pidCalibrationValid(){return true;}
    uint16_t effectiveCutoffC(){return 275;}
    uint16_t maximumTargetC(){return 270;}
};
struct Tool{TemperatureController tempControl;};
static Tool tool;
static bool isAnyScanRunning(){return scan;}
void discardScans(){}
namespace Com{
    void printFLN(const char*){++reports;}
    void printErrorFLN(const char* msg){assert(!std::strcmp(msg,"Object output incomplete"));}
}
namespace HAL{
    uint32_t timeInMilliseconds(){return 0;}
    bool heaterLeaseFault(){return false;}
    void revokeAllHeaters(){assert(irq);++cuts;hot=false;}
}
namespace Extruder{
    Tool* current=&tool;
    bool allHeatersCalibrated(){return true;}
    void setHeatedBedTemperature(int t){assert(irq&&!hot&&t==0&&cuts);++bedOff;}
    void setTemperatureForAllExtruders(int t){assert(irq&&!hot&&t==0&&cuts);++hotendOff;}
}
namespace GCodeInput{
    void readFromSerial(){}
    bool peekCurrentCommand(){return false;}
    bool dispatchDeferred(){return false;}
}
struct ExtrusionOutput{
    enum class Inhibit{PrintStop};
    void allow(Inhibit){assert(!irq);++allowances;}
    bool blocked(){return false;}
    bool drain(){assert(false);return false;}
};
namespace Printer{
    extern PrintJob printJob;
    // This physical-output fixture supplies the selected-settings boundary.
    void beginSenseOffsetSelection(){assert(irq&&printJob.presenting());}

    ExtrusionOutput extrusionOutput;
    bool heatingInhibited(){return badSettings || printJob.emergencyLocked();}
    bool panelJogActive(){return jog;}
    bool movementUnlocked(){return unlocked;}
    bool areAxisHomed(){return homed;}
    bool areAllSteppersDisabled(){return disabled;}
    struct Start{bool active()const{return prime;}}startLine;
    struct Pause{bool blocksCalibration()const{return paused;}}pause;
    struct Idle{void cancel(){}void schedule(uint32_t){++schedules;}}idleStatus;
    struct Z{
        bool correctionCleared()const{return !residual;}
        bool compensationEnabled()const{return cmp;}
        int32_t motorSteps()const{return motor[Z_AXIS];}
    }zMotion;
    struct XY{int32_t motorSteps(uint8_t a)const{return motor[a];}}xyMotion;
    int32_t softwareEndstopSteps(uint8_t axis){return maximum[axis];}
    float stepsPerMm(uint8_t axis){return axis==E_AXIS?280.f:scale[axis];}
    struct Gauge{bool readDigits(uint32_t,int16_t&){assert(false);return false;}}strainGauge;
    struct Pressure{struct Limits{bool exceededBy(int16_t){return false;}};Limits stopLimits(){return {};}}pressureProtection;
    void offsetRelativeStepsCoordinates(int32_t,int32_t,int32_t,int32_t,DirectMoveMode){assert(false);}
    float axisMaxFeedrate(uint8_t axis){return rateLimit[axis];}
    void disableCMPnow(){assert(irq);cmp=false;}
    void disableAllSteppersNow(){
        assert(irq&&printJob.presenting()&&!hot&&!fan&&homed&&!cmp&&!residual);
        assert(motor[Z_AXIS]==maximum[Z_AXIS]);
        const int32_t expect=maximum[Y_AXIS]-int32_t(std::ceil(20.0*double(scale[Y_AXIS])));
        assert(motor[Y_AXIS]==expect);
        ++motorOff;disabled=true;homed=false;
    }
    void finishPrintStop(){assert(false);}
}
namespace Commands{
    enum class MotionWait{AllOutputs};
    enum class PauseWait{Resume,Cancel};
    bool waitForMotion(MotionWait m,PauseWait p){
        assert(irq&&m==MotionWait::AllOutputs);
        if(p==PauseWait::Resume){
            assert(Printer::printJob.finishing());++tailWaits;
            if(injection==1){assert(Printer::printJob.beginStop());return false;}
            if(injection==2){assert(Printer::printJob.beginThermalEmergency());return false;}
            queued=direct=false;
        }else{
            assert(Printer::printJob.presenting()&&!cmp&&!hot);++settleWaits;
            if(injection==3){assert(Printer::printJob.beginStop());return false;}
            if(injection==4){homed=false;}
            if(injection==5){residual=true;}
        }
        return true;
    }
    void checkForPeriodicalActions(int){assert(false);}
    void setFanSpeed(uint8_t speed){assert(irq&&speed==0&&!hot);fan=false;++fanOff;}
}
struct PrintLine{
    static bool hasLines(){return queued;}
    static bool directMoveActive(){return direct;}
    static void stopDirectMove(){assert(false);}
    static GuardedMoveResult runGuardedMoveTo(uint8_t axis,int32_t target,uint16_t rate,
                                               GuardedStop stop,GuardedMoveOwner owner){
        assert(irq&&Printer::printJob.presenting()&&homed&&!cmp&&!residual&&!hot&&!fan);
        assert(!queued&&!direct&&rate&&stop==GuardedStop::Distance&&owner==GuardedMoveOwner::Presentation);
        ++motions;
        const bool z=axis==Z_AXIS;
        assert((z&&motions==1)||(!z&&axis==Y_AXIS&&motions==2&&motor[Z_AXIS]==maximum[Z_AXIS]));
        if((injection==6&&z)||(injection==11&&!z))
            return {GuardedMoveStatus::Denied,motor[axis]};
        if((injection==7&&z)||(injection==12&&!z))
            return {GuardedMoveStatus::Limit,motor[axis]};
        if((injection==8&&z)||(injection==13&&!z)){
            assert(Printer::printJob.beginStop());
            return {GuardedMoveStatus::Cancelled,motor[axis]};
        }
        if((injection==9&&z)||(injection==14&&!z)){
            assert(Printer::printJob.beginTransportEmergency());
            return {GuardedMoveStatus::Cancelled,motor[axis]};
        }
        if((injection==10&&z)||(injection==15&&!z)){
            // A false positive result is insufficient: actual motor endpoint
            // must agree independently before the next axis or motor-off.
            return {GuardedMoveStatus::PositionReached,target};
        }
        motor[axis]=target;
        if(injection==16&&!z)motor[Z_AXIS]--;
        if(injection==17&&!z)cmp=true;
        return {GuardedMoveStatus::PositionReached,target};
    }
};
"""
checks=r"""
static void reset(){
    Printer::printJob=PrintJob{};
    irq=true;queued=direct=false;hot=fan=homed=unlocked=true;disabled=false;
    cmp=true;residual=badSettings=scan=autotune=prime=jog=paused=false;
    for(unsigned a=0;a<3;++a){motor[a]=1000;maximum[a]=40000;scale[a]=160;rateLimit[a]=80;}
    maximum[Z_AXIS]=800000;scale[Z_AXIS]=4000;rateLimit[Z_AXIS]=9;
    tailWaits=settleWaits=cuts=bedOff=hotendOff=fanOff=motions=motorOff=errors=allowances=reports=schedules=0;injection=0;
}
int main(){
    auto& j=Printer::printJob;
    unsigned scenarios=0;
    for(bool printing:{false,true})for(unsigned scenario=0;scenario<=17;++scenario){
        reset();injection=scenario;
        if(printing){j.admitPrintMotion();queued=true;}
        j.finishAndPresent();
        assert(tailWaits==1&&irq);
        if(scenario==0)assert(motorOff==1&&motions==2&&cuts==1&&bedOff==1&&hotendOff==1&&fanOff==1&&j.isIdle());
        else{
            assert(!motorOff);
            if(scenario<=2)assert(!cuts&&!motions);
            else assert(cuts==1&&bedOff==1&&hotendOff==1&&fanOff==1&&!hot&&!fan);
            if(scenario>=3&&scenario<=5)assert(!motions);
            if(scenario>=6&&scenario<=10)assert(motions==1);
            if(scenario>=11)assert(motions==2);
            if(scenario==1||scenario==3||scenario==8||scenario==13)assert(j.stopBraking()&&j.commandsBlocked());
            if(scenario==2||scenario==9||scenario==14)assert(j.emergencyLocked());
        }
        ++scenarios;
    }
    for(unsigned reason=0;reason<10;++reason){
        reset();
        switch(reason){
        case 0:scan=true;break;case 1:autotune=true;break;case 2:badSettings=true;break;
        case 3:prime=true;break;case 4:jog=true;break;case 5:paused=true;break;
        case 6:homed=false;break;case 7:unlocked=false;break;
        case 8:maximum[Y_AXIS]=100;break;case 9:rateLimit[Z_AXIS]=0;break;
        }
        j.finishAndPresent();
        assert(!motions&&!motorOff&&errors==1&&j.isIdle());
        assert(cuts==unsigned(reason>=6));
        ++scenarios;
    }
    reset();homed=false;disabled=true;j.finishAndPresent();j.finishAndPresent();
    assert(cuts==2&&!motions&&!motorOff&&!errors&&j.isIdle());++scenarios;
    reset();motor[Y_AXIS]=40000; // currently beyond the permitted output position
    j.finishAndPresent();assert(motorOff==1&&motions==2);++scenarios;
    reset();motor[Z_AXIS]=maximum[Z_AXIS];motor[Y_AXIS]=maximum[Y_AXIS]-3200;
    j.finishAndPresent();assert(motorOff==1&&motions==2);++scenarios;
    // The menu request defers its physical work to the outer loop.
    reset();assert(j.requestPresentation());assert(!tailWaits&&!motions);
    j.servicePendingOutput(0);assert(tailWaits==1&&motorOff==1&&j.isIdle());++scenarios;
    // Ordinary Stop's automatic output starts only after its old delay.
    reset();j.admitPrintMotion();assert(j.beginStop()&&j.finishStop(0));
    j.service(2001);j.servicePendingOutput(3001);assert(!motions&&!allowances);
    j.servicePendingOutput(3002);assert(motorOff==1&&motions==2&&allowances==1&&reports==1&&!tailWaits);++scenarios;

    // Independent binary64 calculation: every finite binary32 * 20 is
    // exact in double, so ceil is an independent rational oracle.
    reset();uint32_t x=0x51984af3;
    unsigned arithmetic=0;
    for(unsigned i=0;i<400000;++i){
        x^=x<<13;x^=x>>17;x^=x<<5;
        uint32_t bits=0x40800000u+x%(0x49200000u-0x40800000u);
        std::memcpy(&scale[Y_AXIS],&bits,4);
        const int32_t reserve=int32_t(std::ceil(20.0*double(scale[Y_AXIS])));
        int32_t target;
        maximum[Y_AXIS]=reserve-1;assert(!outputYTarget(target));
        maximum[Y_AXIS]=reserve;assert(outputYTarget(target)&&target==0);
        maximum[Y_AXIS]=reserve+123;assert(outputYTarget(target)&&target==123);
        ++arithmetic;
    }
    scale[Y_AXIS]=70.05f;maximum[Y_AXIS]=1401;int32_t target;
    assert(!outputYTarget(target));maximum[Y_AXIS]=1402;assert(outputYTarget(target)&&target==0);
    for(float invalid:{0.0f,-1.0f,3.999f,655360.0f,std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}){
        scale[Y_AXIS]=invalid;assert(!outputYTarget(target));
    }
    std::printf("CU-051 actual physical presentation: %u sequence/admission cases and %u binary32 scale comparisons PASS\n",scenarios,arithmetic);
}
"""
with TemporaryDirectory(prefix="rfx-presentation-") as directory:
    build=Path(directory)
    source=build/"test.cpp"
    executable=build/"test"
    source.write_text("#include <stdint.h>\n"+kinds+"\n"+fixture+"\n"+body+"\n"+checks)
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(FW),
                    str(source),"-o",str(executable)],check=True)
    subprocess.run([str(executable)],check=True)
