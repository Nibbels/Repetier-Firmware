#!/usr/bin/env python3
"""Actual in-flight waits/scan aborts must unwind to the emergency scheduler."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
def extract(file,start,end):
    s=(root/"Repetier"/file).read_text()
    a=s.index(start)
    return s[a:s.index(end,a)]

motion=extract("GCodeMotion.cpp","void dwellMilliseconds(","void homeAxes(")
wait_owner=extract("Commands.cpp","void MachineInactivity::WaitOwner::admit()","bool Commands::waitForMotion(")
motors=extract("Printer.h","    static void disableAllSteppersNow() {","} // disableAllSteppersNow") + "}"
bed=extract("HeatBedScan.cpp","void HeatBedScan::abort()","void HeatBedScan::discard()")
offset=extract("ZOffsetScan.cpp","const char* zOffsetScanTitle()","constexpr int zOffsetScanContactPressureDelta")
offset+=extract("ZOffsetScan.cpp","void ZOffsetScan::abort() {","} // namespace")
prelude=r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "Constants.h"
#include "ManualMotion.h"
#include "MachineInactivity.h"
#define PSTR(x) x
#define UI_TEXT_DO_MHIER_BED_SCAN "ZOS"
#define UI_STATUS_UPD(status) ((void)0)
using millis_t=uint32_t;
enum {Processing,Paused};
static bool locked,retreatOnlyFlag,retreatFails;
static uint32_t now;
static unsigned visits,injectAt,disabled,enabled,discards,finished,reloads,scheduled;
static unsigned moveCalls,homeCalls,queueCalls;
static bool jogInvalidated;
static unsigned disabledAxisMask;
static const char ui_text_heat_bed_scan[]="HBS";
namespace Com {
void printErrorFLN(const char*){assert(false && "valid dwell rejected");}
template<class... Args>void printFLN(Args...){assert(!locked);}
template<class... Args>void printF(Args...){assert(!locked);}
}
namespace HAL {uint32_t timeInMilliseconds(){return now;}}
namespace Commands {
enum class MotionWait{QueueAndZ};
enum class PauseWait{Resume};
bool waitForMotion(MotionWait,PauseWait){return !locked;}
void checkForPeriodicalActions(int=Processing){
    now+=1000;
    if(++visits==injectAt)locked=true;
}
}
namespace Printer {
MachineInactivity inactivity;
struct Job{bool mayDisableMotors()const{return !locked;} bool emergencyLocked()const{return locked;} bool isIdle()const{return !locked;}}printJob;
struct Idle{void schedule(uint32_t){assert(!locked);++scheduled;}}idleStatus;
bool debugInfo(){return true;}
void invalidatePanelJog(){assert(!locked);jogInvalidated=true;}
bool areAllSteppersDisabled(){return disabled!=0;}
void lockMovement(){assert(!locked&&jogInvalidated);}
void disableXStepper(){assert(!locked&&jogInvalidated);disabledAxisMask|=1;}
void disableYStepper(){assert(!locked&&jogInvalidated);disabledAxisMask|=2;}
void disableZStepper(){assert(!locked&&jogInvalidated);disabledAxisMask|=4;}
void markAllSteppersDisabled(){assert(disabledAxisMask==7);}
void enableXStepper(){assert(!locked);++enabled;}
void enableYStepper(){assert(!locked);++enabled;}
void enableZStepper(){assert(!locked);++enabled;}
int stepsPerMm(int){return 128;}
float axisHomingFeedrate(int){return 5;}
bool homeAxis(bool,bool,bool){
    assert(!locked);++homeCalls;
    Commands::checkForPeriodicalActions();
    return !locked;
}
bool queueRelativeMMCoordinates(int,int,int,int,float,bool,QueueMoveMode){
    assert(!locked);++queueCalls;
    Commands::checkForPeriodicalActions();
    return !locked;
}
}
namespace Extruder{
void disableAllExtruders(){assert(!locked&&jogInvalidated&&disabledAxisMask==7);++disabled;}
void setHeatedBedTemperature(int){assert(false);}
void setTemperatureForAllExtruders(int){assert(false);}
}
struct ScanSession{
    int takeAbort(){return 1;}
    static bool retreatOnly(int){return retreatOnlyFlag;}
};
namespace DiagnosticHistory {
enum class ScanKind {HeatBed,ZOffset};
void recordScan(int,ScanKind){assert(!locked);}
}
namespace Calibration{
ScanSession scanSession;
template<class T> void showAbortScanReason(T,int){assert(!locked);}
bool moveZ(int steps){
    assert(!locked&&steps==640);++moveCalls;
    Commands::checkForPeriodicalActions();
    return !locked&&!retreatFails;
}
}
namespace BedMesh{
bool reloadActive(){assert(!locked);++reloads;return true;}
void clearWorking(){assert(!locked);}
}
enum class Phase{Aborting};
struct HeatBedScan{
    Phase phase_;
    void abort();
    void finish(){assert(!locked);++finished;}
};
struct ZOffsetScan{
    Phase phase_;
    void abort();
    void discard(){assert(!locked);++discards;}
};
struct GCode{
    int32_t P=10000,S=10;
    bool hasP(){return true;}
    bool hasS(){return true;}
    bool hasX(){return true;}
    bool hasY(){return true;}
    bool hasZ(){return true;}
};
"""
main=r"""
static void reset(unsigned injection,bool retreat=false,uint32_t clock=0){
    locked=false;retreatFails=false;retreatOnlyFlag=retreat;now=clock;
    Printer::inactivity=MachineInactivity{};
    injectAt=injection;
    visits=disabled=enabled=discards=finished=reloads=scheduled=0;
    moveCalls=homeCalls=queueCalls=0;
    jogInvalidated=false;disabledAxisMask=0;
}
int main(){
    GCode c;
    HeatBedScan h;
    ZOffsetScan z;
    for(uint32_t clock:{0u,0xfffff000u}){
        reset(0,false,clock);dwell(&c);assert(visits==11 && !Printer::inactivity.waitActive());
        for(unsigned n=1;n<=11;++n){
            reset(n,false,clock);dwell(&c);assert(locked&&visits==n&&!Printer::inactivity.waitActive());
        }
    }
    reset(0);h.abort();assert(moveCalls==1&&homeCalls==1&&disabled==1&&finished==1&&reloads==1&&scheduled==1);
    reset(0,true);h.abort();assert(moveCalls==1&&homeCalls==0&&disabled==1&&finished==1);
    reset(0);z.abort();assert(moveCalls==1&&!queueCalls&&homeCalls==1&&disabled==1&&discards==1&&!reloads&&scheduled==1);
    reset(0,true);z.abort();assert(moveCalls==1&&homeCalls==0&&disabled==1&&discards==1);
    reset(0);retreatFails=true;z.abort();assert(moveCalls==1&&!queueCalls&&!homeCalls&&disabled==1&&discards==1);
    reset(0);retreatFails=true;h.abort();assert(moveCalls==1&&!homeCalls&&disabled==1&&finished==1);
    for(unsigned n=1;n<=2;++n){
        reset(n);h.abort();assert(locked&&visits==n&&!disabled&&!finished&&!reloads&&!scheduled);
        reset(n);z.abort();assert(locked&&visits==n&&!disabled&&!discards&&!reloads&&!scheduled);
    }
    reset(1,true);h.abort();assert(locked&&!disabled&&!finished&&!scheduled);
    reset(1,true);z.abort();assert(locked&&!disabled&&!discards&&!scheduled);
    std::puts("Emergency unwind: 28 injected faults, no later motor enable/disable or normal scan cleanup");
    std::puts("Healthy dwell and scan abort paths passed");
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"unwind.cpp"
    exe=Path(d)/"unwind"
    p.write_text(prelude+"\nnamespace Printer {\n"+motors+"\n}\n"+wait_owner+"\n"+motion+"\n"+bed+"\n"+offset+"\n"+main)
    for flags in ([],):
        subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                        *flags,"-I",str(root/"Repetier"),str(p),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
