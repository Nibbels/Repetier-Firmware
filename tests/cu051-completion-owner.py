#!/usr/bin/env python3
"""Actual PrintJob completion/Stop transitions; presentation and planner are seams.

This deliberately does not claim an executed park, a GPIO cutoff or a linked
ISR timing proof. It tests the shared phase byte and existing wrap-safe
host-drain owner before wiring the new physical presentation implementation.
"""
from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"
source = (FW / "PrintJob.cpp").read_text()
body = source[source.index("PrintJob Printer::printJob;"):source.index("// Physical presentation:")]
commands = (FW / "Commands.cpp").read_text()
loop = commands[commands.index("void Commands::commandLoop() {"):commands.index("} // commandLoop") + len("} // commandLoop")]
fixture = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include "PrintJob.h"
namespace ThermalEmergency { void releaseStopReport(){} }

static bool irq, queued, direct, settled, hostQueued, hostDeferred;
static bool heatBlocked, scanActive, primeActive, tuneActive, panelActive, pauseActive;
static uint32_t now;
static unsigned reads, finishes, scans, reports, allowances, tails, presentations;
static unsigned action;
static bool incoming, panelPress, panelAccepted, transportFault, emergencyInput, hostScan, deferPanel;
static unsigned dispatched, popped, periodic, history;
static bool diagnosticFault;
struct GCode {};
static GCode command;
static bool expectedPrinting, stoppedPresentation;

struct InterruptProtectedBlock {
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
};
namespace GCodeInput {
    void readFromSerial(){assert(irq);++reads;if(incoming){assert(!hostQueued);hostQueued=true;incoming=false;}}
    GCode* peekCurrentCommand(){return hostQueued?&command:nullptr;}
    bool dispatchDeferred(){return hostDeferred;}
    void serviceEmergencyInput();
    void popCurrentCommand(){if(hostQueued){hostQueued=false;++popped;}}
}
namespace PrintLine {
    bool hasLines(){return queued;}
    bool directMoveActive(){return direct;}
}
struct ExtrusionOutput {
    enum class Inhibit {PrintStop};
    void allow(Inhibit){assert(!irq);++allowances;}
};
namespace Printer {
    extern PrintJob printJob;

    bool heatingInhibited(){return heatBlocked;}
    bool panelJogActive(){return panelActive;}
    struct Start{bool active()const{return primeActive;}}startLine;
    struct Pause{bool blocksCalibration()const{return pauseActive;} bool isPaused()const{return pauseActive;}}pause;
    ExtrusionOutput extrusionOutput;
    // The full output-cut and active-media behavior has separate CU062/066 tests.
    void stopForDiagnosticStorageFault(){
        assert(irq);
        InterruptProtectedBlock lock;
        assert(printJob.beginDiagnosticStorageEmergency());
    }
    void finishPrintStop(){
        assert(irq && printJob.stopBraking());
        ++finishes;
        if(settled){
            InterruptProtectedBlock lock;
            assert(printJob.finishStop(now));
        }
    }
}
#define PSTR(x) x
static bool isAnyScanRunning(){return scanActive;}
struct TemperatureController{static bool autotuneActive(){return tuneActive;}};
const char* ui_text_output_object="output";
const char* ui_text_operation_denied="denied";
void showError(const char*,const char*){}
void discardScans(){assert(irq);++scans;}
namespace Com {
    void printFLN(const char* msg){assert(irq && !std::strcmp(msg,"Stop complete"));++reports;}
}

// These seams record arbitration, not actual RX, motion or terminal timing.
namespace GCodeInput {
    void serviceEmergencyInput(){if(emergencyInput)Printer::printJob.beginThermalEmergency();}
}
static bool serviceTransportFailure(){
    if(transportFault && !Printer::printJob.emergencyLocked())Printer::printJob.beginTransportEmergency();
    return Printer::printJob.emergencyLocked();
}
static bool deferHostForPanel(GCode*){return deferPanel;}
namespace Calibration {bool zOffsetHostCommandPending(){return hostScan;}}
namespace HAL {uint32_t timeInMilliseconds(){return now;}}
namespace DiagnosticHistory {
    // This completion-owner fixture never admits an active diagnostic media lease.
    bool activeUnit(){return false;}
    bool takeStorageFault(){const bool fault=diagnosticFault;diagnosticFault=false;return fault;}
    void service(bool terminalSettled=false){
        if(terminalSettled)assert(Printer::printJob.emergencyLocked());
        ++history;
    }
}
static void serviceDiagnosticUnit(bool){assert(false && "active media covered by CU062/066 replays");}
enum FirmwareState{NotBusy,Calibrating,Processing,Paused};
namespace Commands {
    void commandLoop();
    void executeGCode(GCode* code){assert(code==&command&&!Printer::printJob.outputRequested());++dispatched;}
    void checkForPeriodicalActions(FirmwareState){
        ++periodic;
        if(panelPress){panelPress=false;panelAccepted=Printer::printJob.requestPresentation();}
    }
}

// No actual motion or heater behavior is substituted in the phase owner.
// The two yet-to-be-wired foreground bodies supply explicit settlement,
// reentry and failure injections. All phase decisions below are real.
void PrintJob::runCompletion(bool){
    assert(!stoppedPresentation && irq && finishing() && completionActive() && isBusy());
    assert(isPrinting()==expectedPrinting && !isIdle() && !commandsBlocked() && !hostCommandsBlocked());
    assert(externalChangesBlocked()!=expectedPrinting);
    ++tails;
    assert(!beginCompletion() && !requestPresentation());
    finishPrintMotion(); admitPrintMotion();
    assert(finishing() && isPrinting()==expectedPrinting);
    if(action==1){
        leaveCompletion(); // canceled before entering presentation
        return;
    }
    if(action==2){
        assert(beginStop());
        assert(stopBraking() && commandsBlocked());
        assert(!beginPresentation());
        leaveCompletion(); // stale foreground unwind cannot erase Stop
        assert(stopBraking());
        return;
    }
    if(action==3){
        assert(beginMotionEmergency());
        assert(!beginPresentation());
        leaveCompletion();
        assert(motionEmergencyPending() && commandsBlocked());
        return;
    }
    assert(beginPresentation() && presenting() && !isPrinting() && !isIdle());
    presentObject(true);
}
void PrintJob::presentObject(bool showerrors){
    assert(irq && presenting() && completionActive() && isBusy() && !commandsBlocked());
    assert(!isIdle() && !isPrinting() && !beginPresentation() && !beginCompletion());
    assert(showerrors!=stoppedPresentation);
    // No false actuator block: only the post-Stop owner drains host input.
    assert(hostCommandsBlocked()==stoppedPresentation && externalChangesBlocked());
    ++presentations;
    if(action==4){
        // Already-started output must not turn into a second automatic park.
        assert(beginStop());
        assert(commandsBlocked() && hostCommandsBlocked() && !presenting() && !beginStop());
        assert(stopBraking()!=stoppedPresentation);
        leaveCompletion(); // physical owner has now settled and unwound
        assert(isIdle()==stoppedPresentation);
        return;
    }
    if(action==6){
        assert(stoppedPresentation && beginStop() && commandsBlocked() && !stopBraking());
        assert(beginThermalEmergency());
        leaveCompletion();
        assert(thermalEmergency() && commandsBlocked() && !isIdle());
        return;
    }
    if(action==5){
        assert(beginTransportEmergency());
        leaveCompletion();
        assert(transportEmergency() && commandsBlocked());
        return;
    }
    leaveCompletion();
    assert(isIdle() && !completionActive() && !hostCommandsBlocked());
}
"""
checks = r"""
static void reset(){
    Printer::printJob=PrintJob{};

    irq=true;queued=direct=settled=hostQueued=hostDeferred=false;now=0;
    heatBlocked=scanActive=primeActive=tuneActive=panelActive=pauseActive=false;
    incoming=panelPress=panelAccepted=transportFault=emergencyInput=hostScan=deferPanel=false;
    diagnosticFault=false;
    dispatched=popped=periodic=history=0;
    reads=finishes=scans=reports=allowances=tails=presentations=0;
    action=0;expectedPrinting=stoppedPresentation=false;
}
static void service(uint32_t t){
    now=t;Printer::printJob.service(t);assert(irq);
}
static void pending(uint32_t t){
    Printer::printJob.servicePendingOutput(t);assert(irq);
}
static void stopDrain(uint32_t finish,bool restart,bool cancelStopped,unsigned mode){
    auto& j=Printer::printJob;
    assert(j.stopBraking() && j.commandsBlocked() && j.hostCommandsBlocked());
    const unsigned before=presentations;
    for(uint32_t delta:{0u,1u,2000u,2001u,0x7fffffffu,0xffffffffu}){
        service(finish+delta);pending(finish+delta);
        assert(j.stopBraking()&&!reports&&presentations==before);
    }
    settled=true;service(finish);settled=false;
    assert(j.isBusy() && j.commandsBlocked() && j.hostCommandsBlocked() && !j.stopBraking());
    for(uint32_t delta:{0u,1999u,2000u}){
        service(finish+delta);pending(finish+delta);
        assert(j.isBusy()&&!reports&&presentations==before);
    }
    uint32_t reportTime=finish+2001u;
    if(mode){
        queued=mode==1;direct=mode==2;
        service(reportTime);assert(j.isBusy()&&!reports);
        queued=direct=false;service(reportTime+2000u);
        assert(j.isBusy()&&!reports);reportTime+=2001u;
    }
    service(reportTime);
    assert(!j.isBusy()&&j.commandsBlocked()&&j.hostCommandsBlocked()&&reports==1&&scans==1);
    service(reportTime+1001u);pending(reportTime+1000u);
    assert(!allowances&&presentations==before);
    const PrintJob healthy=j;assert(j.beginMechanicalStop());pending(reportTime+1001u);
    assert(!allowances&&presentations==before);
    j=healthy;action=cancelStopped?4:0;stoppedPresentation=true;
    pending(reportTime+1001u);pending(reportTime+1002u);
    assert(j.isIdle()&&!j.hostCommandsBlocked()&&!j.externalChangesBlocked()&&allowances==1&&reports==1);
    assert(presentations==before+unsigned(restart));
    assert(!j.completionActive());
}
int main(){
    unsigned count=0;
    auto& j=Printer::printJob;
    for(bool printing:{false,true})for(unsigned scenario=0;scenario<6;++scenario){
        reset();expectedPrinting=printing;action=scenario;
        if(printing)j.admitPrintMotion();
        j.finishAndPresent();
        assert(tails==1);
        switch(scenario){
        case 0:assert(presentations==1&&j.isIdle());break;
        case 1:assert(!presentations&&j.isPrinting()==printing&&j.isIdle()!=printing);break;
        case 2:assert(!presentations&&j.stopBraking());stopDrain(0,printing,false,0);break;
        case 3:assert(!presentations&&j.motionEmergencyPending());break;
        case 4:assert(presentations==1&&j.stopBraking());stopDrain(0,false,false,0);break;
        case 5:assert(presentations==1&&j.transportEmergency());break;
        }
        ++count;
    }
    // Every existing physical/host owner independently denies idle panel
    // admission without changing the state or starting any output.
    reset(); assert(j.beginMechanicalStop());
    assert(!j.requestPresentation()&&j.isIdle()&&!tails&&!presentations);++count;
    for(bool* blocker:{&queued,&direct,&hostQueued,&hostDeferred,
                       &heatBlocked,&scanActive,&primeActive,&tuneActive,&panelActive,&pauseActive}){
        reset();*blocker=true;
        assert(!j.requestPresentation()&&j.isIdle()&&!tails&&!presentations);
        *blocker=false;
        assert(j.requestPresentation()&&j.outputRequested());
        ++count;
    }
    // Idle panel request has no print-tail/pressure ownership before the
    // outer loop consumes it. Reentry and a second menu request are refused.
    for(unsigned scenario=0;scenario<6;++scenario){
        reset();action=scenario;
        assert(j.requestPresentation()&&j.outputRequested()&&j.isBusy());
        assert(!j.isIdle()&&!j.isPrinting()&&j.externalChangesBlocked()&&!j.beginCompletion()&&!j.requestPresentation());
        service(0);assert(!tails&&!presentations&&j.outputRequested());
        const PrintJob healthy=j;assert(j.beginMechanicalStop());pending(0);assert(!tails&&j.outputRequested());
        j=healthy;pending(0);assert(tails==1);
        if(scenario==2||scenario==4)stopDrain(0,false,false,0);
        else if(scenario==3||scenario==5)assert(j.emergencyLocked());
        else assert(j.isIdle());
        ++count;
    }
    // Stop can be confirmed after a panel request but before outer-loop
    // arbitration. It must cancel that reservation rather than ignore it
    // and subsequently start the very output move that was stopped.
    for(uint32_t finish:{0u,1u,2000u,0x7fffffffu,0x80000000u,0xfffff800u,0xffffffffu})
        for(unsigned mode=0;mode<3;++mode){
            reset();assert(j.requestPresentation()&&j.outputRequested());
            {InterruptProtectedBlock lock;assert(j.beginStop());}
            assert(!j.outputRequested()&&j.stopBraking()&&j.hostCommandsBlocked());
            assert(!j.beginStop()&&!j.requestPresentation());
            pending(finish);assert(!tails&&!presentations);
            stopDrain(finish,false,false,mode);
            assert(!tails&&!presentations&&j.isIdle());++count;
        }
    // Retain every original delay, queue/direct reset and terminal boundary
    // through wrap; compare first Stop, Stop in tail and Stop in presentation.
    for(uint32_t finish:{0u,1u,2000u,0x7fffffffu,0x80000000u,0xfffff800u,0xffffffffu})
        for(unsigned mode=0;mode<3;++mode)
        for(unsigned origin=0;origin<3;++origin)
        for(bool cancel:{false,true}){
            reset();j.admitPrintMotion();
            if(origin)assert(j.beginCompletion());
            if(origin==2)assert(j.beginPresentation());
            assert(j.beginStop());j.leaveCompletion();assert(j.stopBraking());
            stopDrain(finish,origin!=2,cancel,mode);++count;
        }
    for(unsigned scenario:{5u,6u}){
        reset();j.admitPrintMotion();assert(j.beginStop()&&j.finishStop(0));
        service(2001);assert(j.commandsBlocked()&&reports==1);
        stoppedPresentation=true;action=scenario;pending(3002);
        assert(presentations==1&&allowances==1&&j.emergencyLocked()&&j.commandsBlocked());
        const unsigned oldReports=reports;
        service(9000);pending(9000);
        assert(reports==oldReports&&presentations==1&&allowances==1);
        ++count;
    }
    // Independent terminal latch supersedes the tail, brake, drain and
    // delayed output states. Auto-presentation terminal cases run above.
    for(unsigned origin=0;origin<11;++origin)for(unsigned fault=0;fault<3;++fault){
        reset();
        if(origin>=1 && origin!=2 && origin!=3)j.admitPrintMotion();
        if(origin==2)assert(j.requestPresentation());
        if(origin==3||origin==4||origin==5||origin>=7)assert(j.beginCompletion());
        if(origin==5||origin==7||origin==10)assert(j.beginPresentation());
        if(origin>=6){
            assert(j.beginStop());
            if(origin==8||origin>=9)assert(j.finishStop(0));
            if(origin>=9)service(2001);
        }
        if(fault==0){assert(j.beginMotionEmergency());assert(j.finishMotionEmergency());}
        if(fault==1)assert(j.beginTransportEmergency());
        if(fault==2)assert(j.beginThermalEmergency());
        const unsigned oldReads=reads,oldReports=reports,oldAllow=allowances,oldTails=tails,oldParks=presentations;
        for(unsigned i=0;i<5;++i){
            j.leaveCompletion();j.finishPrintMotion();j.admitPrintMotion();
            assert(!j.beginCompletion()&&!j.beginPresentation()&&!j.beginStop()&&!j.requestPresentation());
            j.finishAndPresent();service(5000+i);pending(5000+i);
            assert(j.emergencyLocked()&&j.commandsBlocked()&&j.hostCommandsBlocked()&&!j.isIdle()&&!j.isBusy());
            assert(reads==oldReads&&reports==oldReports&&allowances==oldAllow&&tails==oldTails&&presentations==oldParks);
        }
        ++count;
    }
    // Actual outer command loop: a key reserves during the periodic frame,
    // then a newly received command remains queued behind local output.
    reset();panelPress=true;Commands::commandLoop();
    assert(panelAccepted&&j.outputRequested()&&!tails&&!presentations&&!dispatched&&history==1);
    incoming=true;Commands::commandLoop();
    assert(j.isIdle()&&tails==1&&presentations==1&&hostQueued&&!dispatched&&!popped&&history==2);
    Commands::commandLoop();assert(dispatched==1&&popped==1&&!hostQueued&&history==3);++count;
    // Recovery/host scan deferral remains authoritative before outer output.
    for(bool* blocker:{&hostDeferred,&hostScan}){
        reset();assert(j.requestPresentation());*blocker=true;incoming=true;
        Commands::commandLoop();assert(j.outputRequested()&&hostQueued&&!tails&&!dispatched&&history==0);
        *blocker=false;Commands::commandLoop();assert(j.isIdle()&&hostQueued&&presentations==1&&!dispatched&&history==1);
        Commands::commandLoop();assert(dispatched==1&&!hostQueued&&history==2);++count;
    }
    // A key inside a deferred host frame cannot cut ahead of that frame.
    reset();hostQueued=deferPanel=panelPress=true;Commands::commandLoop();
    assert(!panelAccepted&&j.isIdle()&&hostQueued&&!dispatched&&!tails);++count;
    // Admission after an executed host frame retires is allowed, but deferred.
    reset();hostQueued=panelPress=true;Commands::commandLoop();
    assert(dispatched==1&&popped==1&&panelAccepted&&j.outputRequested()&&!tails);
    Commands::commandLoop();assert(j.isIdle()&&presentations==1);++count;
    // Terminal admission before or during the outer receiver pump dominates.
    for(bool* fault:{&transportFault,&emergencyInput}){
        reset();assert(j.requestPresentation());hostQueued=true;*fault=true;
        Commands::commandLoop();assert(j.emergencyLocked()&&!tails&&!presentations&&!dispatched&&!hostQueued&&history==1);++count;
    }
    // An outer storage-fault notification also supersedes reserved presentation.
    reset();assert(j.requestPresentation());hostQueued=diagnosticFault=true;
    Commands::commandLoop();
    assert(j.diagnosticStorageEmergency()&&!diagnosticFault&&!tails&&!presentations&&!dispatched&&!hostQueued&&history==1);
    Commands::commandLoop();
    assert(j.diagnosticStorageEmergency()&&!tails&&!presentations&&!dispatched&&history==2);++count;
    // Ordinary Stop still waits for the canceled FIFO to retire.
    reset();j.admitPrintMotion();assert(j.beginStop()&&j.finishStop(0));service(2001);
    now=3002;hostQueued=true;stoppedPresentation=true;Commands::commandLoop();
    assert(j.isIdle()&&presentations==1&&!dispatched&&popped==1&&!hostQueued);++count;
    std::printf("CU-051 actual completion phase owner: %u lifecycle/terminal cases PASS\n",count);
}
"""
with TemporaryDirectory(prefix="rfx-completion-owner-") as directory:
    build=Path(directory)
    source=build/"test.cpp"
    executable=build/"test"
    source.write_text(fixture+"\n"+body+"\n"+loop+"\n"+checks)
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(FW),
                    str(source),"-o",str(executable)],check=True)
    subprocess.run([str(executable)],check=True)
