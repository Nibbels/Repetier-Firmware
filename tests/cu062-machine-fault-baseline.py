#!/usr/bin/env python3
"""CU-062 predecessor characterization, not the desired new fault contract.

Compile actual current orchestration/predicates with mocked actuator, serial
and EEPROM boundaries. The old broad retreat/reset permissions and delayed
explicit heater revoke are witnessed, not prescribed. Replace these old
expectations with the independent target contract before production integration.
No physical STEP/GPIO, EEPROM timing, or linked IRQ latency claim.
"""
from pathlib import Path
import re
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
fw=root/"Repetier"

def span(name, start, end):
    text=(fw/name).read_text()
    i=text.index(start)
    return text[i:text.index(end,i)]

retreat=span("Motion.cpp","const auto cancelled = [emergencyRetreat] {",
             "\n    if (cancelled())")
mechanical=span("RF.cpp","void doEmergencyStop(","} // doEmergencyStop")+"}\n"
settings=span("EepromZoneRuntime.cpp","void revokeOutputs()","bool persist(const Patch*")
settings_ready=span("EepromZoneRuntime.cpp","bool EEPROM::settingsReady()","namespace EepromZones")
reset=span("Commands.cpp","void Commands::emergencyStop()","} // emergencyStop")+"}\n"
terminal=span("Printer.cpp","void Printer::stopTerminalMotionLocked()","void Printer::finishPrintStop()")
job="void PrintJob::service("+(fw/"PrintJob.cpp").read_text().split("void PrintJob::service(",1)[1]
harness=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "PrintJob.h"
#define PSTR(x) x
#define UI_STATUS(x) do {} while(0)
enum {X_AXIS,Y_AXIS,Z_AXIS,E_AXIS};
enum class StopReason {ZMin,ZBlock};
enum class Result {Ok,TransportFault};
static bool irq,heaterDuty,thermalFlag,queued,direct,paused,idle,unlocked,inhibited;
static bool loaded,outputsAdmitted,lastOk,settingsFaultLatched;
static unsigned targets,showCalls,retreatRequests,retreatAccepted,shutdowns,resets,outputs;
static unsigned settingMessages,revokes,discardCalls;
static bool atFirstDiagnosticPowered;
enum class Inject {None,BeforeRetreat,DuringRetreat};
static Inject injection;
static char ui_text_emergency_stop[]="stop";
struct InterruptProtectedBlock {
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
    void unprotect(){irq=saved;}
};
namespace Printer {
    PrintJob printJob;
    volatile char blockAll=0;
    void lockMovement(){unlocked=false;}
    struct Pause {
        void cancelLocked(){assert(!irq);paused=false;}
        void cancel(){paused=false;}
    } pause;
    struct Idle {void cancel(){assert(!irq);idle=false;}} idleStatus;
    struct EOutput {
        enum class Inhibit {Emergency,PrintStop};
        void inhibit(Inhibit){assert(!irq);inhibited=true;}
        void allow(Inhibit){assert(!irq);inhibited=false;}
    } extrusionOutput;
    void stopDirectAxis(uint8_t axis){assert(!irq);targets &= ~(1u<<axis);}
    float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return 100;}
    bool isAnyTempsensorDefect(){return thermalFlag;}
    void revokeHeaterOutputsLocked(){assert(!irq);heaterDuty=false;++revokes;}
    void clearHeaterTargets(){heaterDuty=false;}
    void stopTerminalMotionLocked();
    void discardTerminalMotionLocked();
    void stopForThermalFault();
    void stopForTransportFault();
    void latchMotionFault();
    void finishMotionFault();
    void stopPrint();
    // Model only stationary completion. Existing stop-tail/terminal-stop
    // independently cover the real planner cleanup.
    void finishPrintStop(){if(printJob.stopBraking())assert(printJob.finishStop(0));}
    void switchEverythingOff(){assert(!thermalFlag);heaterDuty=false;++shutdowns;}
}
using ExtrusionOutput=Printer::EOutput;
struct PrintLine {
    static bool hasLines(){return queued;}
    static bool directMoveActive(){return direct;}
    static void stopDirectMove(){assert(!irq);direct=false;}
    static void abortDirectMoveForEmergency(){assert(!irq);direct=false;}
    static void discardQueuedMoves(){assert(!irq);queued=false;++discardCalls;}
};
namespace Calibration {
    struct Scan {bool aborting(){return false;}} scanSession;
}
static bool isAnyScanRunning(){return true;}
static void discardScans(){}
namespace Com {
    void printF(const char*){}
    void printFLN(const char*){}
    void printFLN(const char*,int){}
    void printErrorFLN(const char*){++settingMessages;}
}
struct Temp {
    void setTargetTemperature(int v){assert(v==0);heaterDuty=false;}
    bool setBedEmergencyCutoff(int v){assert(v==0);return true;}
};
static Temp controllers[NUM_TEMPERATURE_LOOPS],heatedBedController;
static Temp* tempController[NUM_TEMPERATURE_LOOPS];
struct EEPROM {static bool settingsReady();};
struct Commands {static void emergencyStop();};
namespace HAL {void resetHardwareLocked(){assert(!irq);++resets;}}
struct GCodeInput {static void readFromSerial(){}};
struct Extruder {
    static void setHeatedBedTemperature(int v){assert(v==0);heaterDuty=false;}
    static void setTemperatureForAllExtruders(int v){assert(v==0);heaterDuty=false;}
};
static void outputObject(bool){++outputs;}
static bool retreatAllowed(bool emergencyRetreat) {
'''
harness+=retreat+"\n    return !cancelled();\n}\n"
harness+=r'''
static void promoteThermal() {
    // Mock the pre-existing independent thermal confirm/revoke boundary;
    // actual terminal transition/cleanup below is extracted, not simulated.
    {InterruptProtectedBlock lock;thermalFlag=true;Printer::revokeHeaterOutputsLocked();}
    Printer::stopForThermalFault();
}
static void showError(void*) {
    assert(Printer::blockAll && !queued && !direct && !targets && !paused && !idle && inhibited);
    if(!showCalls++)atFirstDiagnosticPowered=heaterDuty;
    if(injection==Inject::BeforeRetreat)promoteThermal();
}
namespace Calibration {
    bool moveZ(int32_t steps,bool emergencyRetreat){
        assert(steps==500 && emergencyRetreat);
        ++retreatRequests;
        if(!retreatAllowed(true))return false;
        ++retreatAccepted;
        if(injection==Inject::DuringRetreat){
            promoteThermal();
            assert(!retreatAllowed(true));
            return false;
        }
        return true;
    }
}
'''
harness+=terminal+mechanical+settings+settings_ready+reset+job
harness+=r'''
static void prepare(unsigned phase,bool enabled){
    irq=enabled;
    Printer::printJob=PrintJob{};
    Printer::blockAll=0;
    queued=direct=paused=idle=false;
    thermalFlag=false;heaterDuty=false;
    unlocked=true;inhibited=false;
    loaded=outputsAdmitted=lastOk=true;
    settingsFaultLatched=false;
    for(unsigned h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]=&controllers[h];
    if(phase>=1)Printer::printJob.admitPrintMotion();
    if(phase>=2)assert(Printer::printJob.beginStop());
    if(phase>=3)assert(Printer::printJob.finishStop(0));
    if(phase>=4)Printer::printJob.service(2001);
    heaterDuty=true;
    targets=15;
    showCalls=retreatRequests=retreatAccepted=shutdowns=resets=outputs=0;
    settingMessages=revokes=discardCalls=0;
    atFirstDiagnosticPowered=false;
    injection=Inject::None;
}
static void checkClosedOutput(){
    assert(!EEPROM::settingsReady());
    Printer::printJob.servicePendingOutput(10000);
    assert(!outputs);
}
int main(){
    unsigned count=0;
    for(bool enabled:{false,true})
    for(unsigned phase=0;phase<5;++phase){
        prepare(phase,enabled);
        assert(!retreatAllowed(true));
        Commands::emergencyStop();
        assert(resets==1 && irq==enabled);
        ++count;

        prepare(phase,enabled);
        failSettings(Result::TransportFault);
        assert(!heaterDuty && settingsFaultLatched && !loaded && !lastOk);
        assert(!Printer::printJob.emergencyLocked() && Printer::blockAll);
        // No actual settings retreat caller; the predicate alone accepts
        // the indistinguishable bit.
        assert(retreatAllowed(true));
        assert(!retreatAllowed(false));
        checkClosedOutput();
        failSettings(Result::TransportFault);
        assert(settingMessages==1 && !accept(Result::Ok));
        Commands::emergencyStop();
        assert(resets==1 && irq==enabled);
        promoteThermal();
        assert(settingsFaultLatched && !retreatAllowed(true));
        Commands::emergencyStop();
        assert(resets==1 && irq==enabled);
        ++count;

        for(auto inject:{Inject::None,Inject::BeforeRetreat,Inject::DuringRetreat}){
            prepare(phase,enabled);
            queued=direct=paused=idle=true;
            injection=inject;
            doEmergencyStop(StopReason::ZBlock);
            // Old mechanical entry calls no synchronous heater revoke
            // before the first diagnostic boundary.
            assert(atFirstDiagnosticPowered);
            assert(showCalls==1 && retreatRequests==1 && !heaterDuty);
            assert(retreatAccepted==unsigned(inject!=Inject::BeforeRetreat));
            assert(shutdowns==unsigned(inject==Inject::None));
            checkClosedOutput();
            assert(retreatAllowed(true)==(inject==Inject::None));
            doEmergencyStop(StopReason::ZBlock);
            assert(showCalls==1 && retreatRequests==1);
            Commands::emergencyStop();
            assert(resets==unsigned(inject==Inject::None) && irq==enabled);
            ++count;
        }

        for(unsigned cause=0;cause<4;++cause){
            prepare(phase,enabled);
            if(cause==0)Printer::latchMotionFault();
            if(cause==1){Printer::latchMotionFault();Printer::finishMotionFault();}
            if(cause==2)Printer::stopForTransportFault();
            if(cause==3)promoteThermal();
            assert(!heaterDuty && Printer::printJob.emergencyLocked() && Printer::blockAll);
            assert(!retreatAllowed(true) && !retreatAllowed(false));
            checkClosedOutput();
            Commands::emergencyStop();
            assert(!resets && irq==enabled);
            promoteThermal();
            assert(Printer::printJob.thermalEmergency() && !retreatAllowed(true));
            ++count;
        }
    }
    std::printf("%u predecessor cases PASS (%d heater channels)\n",count,NUM_TEMPERATURE_LOOPS);
}
'''
with tempfile.TemporaryDirectory() as work:
    cpp=Path(work)/"cu062.cpp"
    binary=Path(work)/"cu062"
    cpp.write_text(harness)
    for channels in (2,3):
        subprocess.run(["g++","-std=c++11","-O2","-Wall","-Wextra",
                        "-DNUM_TEMPERATURE_LOOPS="+str(channels),
                        "-I",str(fw),str(cpp),"-o",str(binary)],check=True)
        subprocess.run([str(binary)],check=True)

# Whole tracked-tree lexical inventory; comments and fixture text are
# candidates, not a proof of live use/dead code or board-specific execution.
tracked=subprocess.check_output(["git","-C",str(root),"ls-files","-z"],text=True).split("\0")
pattern=re.compile(r"\b(?:blockAll|emergencyLocked|thermalEmergency|transportEmergency|"
                   r"motionEmergencyPending|nonThermalEmergency|beginMotionEmergency|"
                   r"finishMotionEmergency|beginTransportEmergency|beginThermalEmergency|"
                   r"settingsFaultLatched|tempSensorDefectMask|doEmergencyStop|"
                   r"mechanicalRetreatActive|emergencyStop|latchOutputInhibit)\b")
for prefix in ("Repetier/","tests/","tools/"):
    files=[root/p for p in tracked if p.startswith(prefix) and
           Path(p).suffix in (".h",".hpp",".c",".cpp",".ino",".py",".inc")]
    matches=0
    for path in files:
        found=[(i,line.strip()) for i,line in enumerate(path.read_text(errors="replace").splitlines(),1)
               if pattern.search(line)]
        if not found:continue
        matches+=1
        print(f"{path.relative_to(root)}: {len(found)} candidate lines")
        if prefix=="Repetier/":
            for i,line in found: print(f"  {i}: {line}")
    print(f"{prefix}: {matches}/{len(files)} tracked files with lexical candidates")
