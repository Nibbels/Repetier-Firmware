#!/usr/bin/env python3
"""Replay mechanical stop ordering using actual RF.cpp orchestration.

Mocks individual heater-channel revocation and hardware/thermal service;
executes actual HAL all-heater fanout and checks the Timer1 entry fence.
Not a physical retreat or nested IRQ timing proof.
"""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
src=(root/"Repetier/RF.cpp").read_text()
body=src[src.index("void doEmergencyStop("):src.index("} // doEmergencyStop")+1]
hal=(root/"Repetier/HAL.cpp").read_text()
vector=hal[hal.index("ISR(TIMER1_COMPA_vect)"):hal.index("} // ISR(TIMER1_COMPA_vect)")]
assert vector.index("if (Printer::printJob.machineFaulted() && !(Printer::printJob.retreatActive() && PrintLine::mechanicalRetreatActive()))") < min(vector.index("uint32_t remaining = stepperWait;"), vector.index("StepExecutor::suspendQueuedEnergy()"), vector.index("StepExecutor::serviceCorrectionBetweenSlots()"), vector.index("StepExecutor::performDirectMove()"), vector.index("StepExecutor::performQueueMove()"))
assert vector.index("if(Printer::printJob.emergencyLocked())") < vector.index("if (Printer::printJob.machineFaulted() && !(Printer::printJob.retreatActive() && PrintLine::mechanicalRetreatActive()))")
revoke=hal[hal.index("void HAL::revokeAllHeaters() {"):hal.index("\nvoid HAL::setHeaterDuty(")]
harness=r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include <string>
#include "MotionSafety.h"
#define PSTR(x) x
enum {X_AXIS,Y_AXIS,Z_AXIS,E_AXIS};
static bool irq,queued,direct,paused,idle,unlocked,inhibited,thermal,activePrint,injectThermal;
static unsigned targets,retreats,shutdowns,stopCalls;
static unsigned heaterDuty,heaterReservations,revokedChannels;
static constexpr unsigned allHeaters=(1u<<(NUM_EXTRUDER+1))-1;
static char ui_text_emergency_stop[]="stop";
struct InterruptProtectedBlock{
    bool previous=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=previous;}
};
namespace Printer {
bool injectedFault;
struct {
    bool beginMechanicalStop(){if(injectedFault)return false;injectedFault=true;return true;}
    bool mechanicalDone()const{return injectedFault&&!thermal;}
    bool emergencyLocked()const{return thermal;}
} printJob;
void lockMovement(){assert(!irq);unlocked=false;}
struct {void cancelLocked(){assert(!irq);paused=false;}} pause;
struct {void cancel(){assert(!irq);idle=false;}} idleStatus;
struct ExtrusionOutput {
    enum class Inhibit {Emergency};
    void inhibit(Inhibit){assert(!irq);inhibited=true;}
} extrusionOutput;
void stopDirectAxis(uint8_t axis){assert(!irq);targets &= ~(1u<<axis);}
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return 100;}
void stopPrint(){assert(injectedFault && !queued && !direct);++stopCalls;if(activePrint)activePrint=false;}
void switchEverythingOff(){assert(!thermal && !queued && !direct && !targets);++shutdowns;}
}
using ExtrusionOutput=Printer::ExtrusionOutput;
struct HAL {static void revokeAllHeaters();};
static void revokeHeaterLocked(uint8_t channel) {
    assert(!irq && Printer::injectedFault && channel<=NUM_EXTRUDER);
    const unsigned bit=1u<<channel;
    assert(!(revokedChannels & bit));
    revokedChannels |= bit;
    heaterDuty &= ~bit;
    heaterReservations &= ~bit;
}
static void checkHeaterRevocation() {
    assert(revokedChannels==allHeaters && !heaterDuty && !heaterReservations);
}
struct PrintLine {
    static void abortDirectMoveForEmergency(){assert(!irq);direct=false;}
    static void discardQueuedMoves(){assert(!irq);queued=false;}
};
void showError(const char*){
    assert(Printer::injectedFault && !queued && !direct && !targets);
    checkHeaterRevocation();
}
namespace Com {
std::string report;
void printF(const char* text){checkHeaterRevocation();report+=text;}
void printFLN(const char* text){printF(text);report+="\r\n";}
}
namespace Calibration {
bool moveZ(int32_t steps,bool emergency){
    assert(emergency && steps==500 && Printer::injectedFault && !queued && !direct && !paused && !idle && !unlocked && inhibited && !targets);
    checkHeaterRevocation();
    if(thermal)return false;
    ++retreats;
    if(injectThermal)thermal=true;
    return !thermal;
}
}
''' + revoke + body + r'''
int main(){
    for(unsigned grantMask=0;grantMask<=allHeaters;++grantMask)
    for(bool enabled:{false,true})
        for(bool printing:{false,true})
            for(bool priorThermal:{false,true})
                for(bool duringThermal:{false,true})
                    for(bool initiallyPaused:{false,true}){
                        irq=enabled; queued=direct=idle=unlocked=true;paused=initiallyPaused;
                        Com::report.clear();
                        inhibited=false;targets=15;retreats=shutdowns=stopCalls=0;
                        activePrint=printing;thermal=priorThermal;injectThermal=duringThermal;
                        Printer::injectedFault=false;
                        heaterDuty=grantMask;heaterReservations=allHeaters;revokedChannels=0;
                        doEmergencyStop();
                        assert(Com::report=="Emergency stop: motion locked (Z-Block)\r\n");
                        assert(Printer::injectedFault && !queued && !direct && !paused && !idle && !unlocked && inhibited && !targets);
                        assert(retreats==unsigned(!priorThermal));
                        assert(shutdowns==unsigned(!priorThermal&&!duringThermal));
                        assert(irq==enabled && stopCalls==1);
                        checkHeaterRevocation();
                        doEmergencyStop();
                        assert(Com::report=="Emergency stop: motion locked (Z-Block)\r\n");
                        assert(irq==enabled && stopCalls==1 && retreats==unsigned(!priorThermal));
                        checkHeaterRevocation();
                    }
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"stop.cpp";exe=Path(d)/"stop"
    p.write_text(harness)
    for tools in (1,2):
        subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                        "-I",str(root/"Repetier"),"-DNUM_EXTRUDER="+str(tools),str(p),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
print("Mechanical emergency: 384 phase/thermal/IRQ/grant cases PASS; all heater channels revoked before diagnostics/retreat; Timer1 fence before dispatch")
