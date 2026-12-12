#!/usr/bin/env python3
"""Actual terminal motion-stop body: ordering, idempotence and saved I state."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
src=(root/"Repetier/Printer.cpp").read_text()
body=src[src.index("void Printer::stopTerminalMotionLocked()"):src.index("void Printer::stopPrint()")]
assert "Printer::stopForThermalFault();" in (root/"Repetier/HAL.cpp").read_text()
assert "Printer::stopPrint();" not in (root/"Repetier/TemperatureControl.cpp").read_text()

harness=r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include "PrintJob.h"

static bool irq, entryI, heatersOff, motorsEnabled, targetsCleared;
static unsigned revokes, clears;
static unsigned sequence;
struct InterruptProtectedBlock {
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
    void unprotect(){irq=saved;}
};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
static void stage(unsigned n) {
    assert(!irq && heatersOff && motorsEnabled && sequence+1==n);
    sequence=n;
}
namespace PrintLine {
    void abortDirectMoveForEmergency(){stage(5);}
    void discardQueuedMoves(){stage(6);}
}
namespace Printer {
    SenseOffsetControl senseOffsetControl{180};
    PrintJob printJob;
    bool blockAll=false, movementLocked=false;
    void lockMovement(){assert(blockAll);stage(1);movementLocked=true;}
    struct Idle {void cancel(){stage(2);}} idleStatus;
    struct ExtrusionOutput {
        enum class Inhibit { Emergency };
        void inhibit(Inhibit){stage(3);}
    } extrusionOutput;
    struct Pause {void cancelLocked(){assert(!irq);stage(4);}} pause;
    void stopTerminalMotionLocked();
    void discardTerminalMotionLocked();
    void stopForThermalFault();
    void stopForTransportFault();
    void stopForDiagnosticStorageFault();
    void stopForHeatWaitFault();
    enum class ForegroundFault:uint8_t { Transport, DiagnosticStorage, HeatWait };
    void stopForForegroundFault(ForegroundFault reason);
    bool heatingInhibited(){return printJob.emergencyLocked();}
    void latchMotionFault();
    void finishMotionFault();
    void revokeHeaterOutputsLocked(){
        assert(!irq && printJob.nonThermalEmergency() && !heatersOff && sequence==0);
        heatersOff=true;++revokes;
    }
    void clearHeaterTargets(){
        assert(irq==entryI && heatersOff && printJob.emergencyLocked() && sequence==6);
        targetsCleared=true;++clears;
    }
}
using Printer::ExtrusionOutput;
static void discardScans(){
    assert(irq==entryI && sequence==6 && heatersOff && motorsEnabled);
    assert(Printer::printJob.emergencyLocked());
    if(Printer::printJob.nonThermalEmergency())assert(targetsCleared);
    sequence=7;
}
''' + body + r'''
int main(){
    for(bool enabled:{false,true})for(unsigned phase:{0u,1u,2u,3u}){
        Printer::printJob=PrintJob{};
        if(phase>=1)Printer::printJob.admitPrintMotion();
        if(phase>=2)assert(Printer::printJob.beginStop());
        if(phase==3)assert(Printer::printJob.finishStop(2));
        Printer::blockAll=Printer::movementLocked=false;
        irq=entryI=enabled;heatersOff=motorsEnabled=true;sequence=revokes=clears=0;
        Printer::stopForThermalFault();
        assert(sequence==7 && irq==enabled && motorsEnabled);
        assert(Printer::blockAll && Printer::movementLocked);
        assert(Printer::printJob.emergencyLocked() && Printer::printJob.commandsBlocked());
        Printer::stopForThermalFault();
        assert(sequence==7 && irq==enabled && motorsEnabled);
        assert(Printer::printJob.thermalEmergency());
        // Ordinary foreground phase stores cannot erase any terminal cause.
        Printer::printJob.finishPrintMotion();
        Printer::printJob.admitPrintMotion();
        assert(!Printer::printJob.isBusy() && !Printer::printJob.isIdle());
        assert(Printer::printJob.commandsBlocked() && Printer::printJob.thermalEmergency());
        Printer::stopForTransportFault();
        Printer::stopForHeatWaitFault();
        assert(sequence==7 && irq==enabled && !Printer::printJob.transportEmergency());

        Printer::printJob=PrintJob{};
        if(phase>=1)Printer::printJob.admitPrintMotion();
        if(phase>=2)assert(Printer::printJob.beginStop());
        if(phase==3)assert(Printer::printJob.finishStop(2));
        Printer::blockAll=Printer::movementLocked=false;
        irq=entryI=enabled;heatersOff=targetsCleared=false;motorsEnabled=true;
        sequence=revokes=clears=0;
        Printer::stopForTransportFault();
        assert(sequence==7 && irq==enabled && motorsEnabled && heatersOff && targetsCleared);
        assert(revokes==1 && clears==1);
        assert(Printer::blockAll && Printer::movementLocked);
        assert(Printer::printJob.emergencyLocked() && Printer::printJob.commandsBlocked());
        assert(Printer::printJob.transportEmergency());
        Printer::printJob.finishPrintMotion();
        Printer::printJob.admitPrintMotion();
        assert(!Printer::printJob.isBusy() && !Printer::printJob.isIdle());
        assert(Printer::printJob.commandsBlocked() && Printer::printJob.transportEmergency());
        Printer::stopForTransportFault();
        Printer::stopForHeatWaitFault();
        assert(sequence==7 && revokes==1 && clears==1 && irq==enabled);
        Printer::stopForThermalFault();
        assert(Printer::printJob.thermalEmergency() && !Printer::printJob.transportEmergency());
        assert(sequence==7 && revokes==1 && clears==1 && irq==enabled && motorsEnabled);

        Printer::printJob=PrintJob{};
        if(phase>=1)Printer::printJob.admitPrintMotion();
        if(phase>=2)assert(Printer::printJob.beginStop());
        if(phase==3)assert(Printer::printJob.finishStop(2));
        Printer::blockAll=Printer::movementLocked=false;
        irq=entryI=enabled;heatersOff=targetsCleared=false;motorsEnabled=true;
        sequence=revokes=clears=0;
        Printer::stopForHeatWaitFault();
        if(phase>=2) {
            // An existing normal Stop owns its finite brake/drain, not HeatWait.
            assert(!Printer::printJob.emergencyLocked()&&Printer::printJob.commandsBlocked());
            assert(!sequence&&!revokes&&!clears&&!heatersOff&&!targetsCleared&&irq==enabled&&motorsEnabled);
        } else {
            assert(Printer::printJob.heatWaitEmergency()&&Printer::printJob.nonThermalEmergency());
            assert(sequence==7&&revokes==1&&clears==1&&heatersOff&&targetsCleared&&irq==enabled&&motorsEnabled);
            Printer::stopForHeatWaitFault();Printer::stopForTransportFault();Printer::stopForDiagnosticStorageFault();
            Printer::printJob.finishPrintMotion();Printer::printJob.admitPrintMotion();
            assert(Printer::printJob.heatWaitEmergency()&&Printer::printJob.commandsBlocked());
            assert(!Printer::printJob.beginStop()&&!Printer::printJob.beginCompletion()&&!Printer::printJob.beginPresentation());
            Printer::stopForThermalFault();
            assert(Printer::printJob.thermalEmergency()&&!Printer::printJob.heatWaitEmergency());
            assert(sequence==7&&revokes==1&&clears==1&&irq==enabled&&motorsEnabled);
        }

        Printer::printJob=PrintJob{};
        Printer::blockAll=Printer::movementLocked=false;
        irq=entryI=enabled;heatersOff=targetsCleared=false;motorsEnabled=true;
        sequence=revokes=clears=0;
        Printer::latchMotionFault();
        // IRQ-side latch closes outputs; queue and direct slot remain owned
        // by the interrupted foreground transaction until cleanup.
        assert(sequence==3 && irq==enabled && heatersOff && motorsEnabled && !targetsCleared);
        assert(Printer::printJob.motionEmergencyPending() && Printer::printJob.commandsBlocked());
        assert(Printer::printJob.emergencyLocked() && !Printer::printJob.transportEmergency());
        // Old foreground frames may still attempt ordinary phase changes.
        // They cannot clear the independent terminal latch.
        Printer::printJob.finishPrintMotion();
        Printer::printJob.admitPrintMotion();
        assert(!Printer::printJob.beginStop());
        assert(Printer::printJob.motionEmergencyPending() && Printer::printJob.commandsBlocked());
        Printer::latchMotionFault();
        Printer::stopForTransportFault();
        Printer::stopForHeatWaitFault();
        assert(sequence==3 && revokes==1);
        Printer::finishMotionFault();
        assert(sequence==7 && clears==1 && targetsCleared && irq==enabled);
        assert(!Printer::printJob.motionEmergencyPending() && Printer::printJob.nonThermalEmergency());
        Printer::finishMotionFault();
        Printer::stopForThermalFault();
        assert(sequence==7 && clears==1 && Printer::printJob.thermalEmergency());

        // Thermal evidence arriving before deferred motion cleanup wins.
        Printer::printJob=PrintJob{};
        Printer::blockAll=Printer::movementLocked=false;
        irq=entryI=enabled;heatersOff=targetsCleared=false;motorsEnabled=true;
        sequence=revokes=clears=0;
        Printer::latchMotionFault();
        Printer::stopForThermalFault();
        Printer::finishMotionFault();
        assert(sequence==7 && revokes==1 && clears==1 && targetsCleared && irq==enabled);
        assert(Printer::printJob.thermalEmergency() && motorsEnabled);
    }
}
'''
with tempfile.TemporaryDirectory() as d:
    cpp=Path(d)/"test.cpp";exe=Path(d)/"test"
    cpp.write_text(harness)
    subprocess.run(["g++","-std=c++11","-Wall","-Wextra","-Werror",
                    "-I",str(root/"Repetier"),str(cpp),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print("Task0034 common terminal motion stop: four phases, both I states, transport/thermal/HeatWait, prior Stop and promotion PASS")
