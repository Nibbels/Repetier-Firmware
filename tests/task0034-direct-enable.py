#!/usr/bin/env python3
"""Prepared direct motion yields while waiting for nonblocking driver readiness."""
from pathlib import Path
import subprocess
import tempfile

SRC=Path(__file__).resolve().parents[1]/'Repetier'
stepper=(SRC/'StepExecutor.cpp').read_text()
hal=(SRC/'HAL.cpp').read_text()
start=stepper.index('long StepExecutor::performDirectMove()')
body=stepper[start:stepper.index('} // performDirectMove',start)+1]
vector=hal[hal.index('ISR(TIMER1_COMPA_vect)'):hal.index('} // ISR(TIMER1_COMPA_vect)')]
assert vector.index('cbi(TIMSK1, OCIE1A); // prevent retrigger') < vector.index('StepExecutor::performDirectMove()')
source=r'''
#include <cassert>
#include <initializer_list>
#include <cstdint>
using speed_t = uint16_t;
constexpr uint8_t FLAG_GUARDED_STOP_MASK=96, FLAG_SCAN_PATH=8;
struct ZMotion {static void setDirection(bool){assert(false);}};
constexpr int DIRECT_PREPARING=1,DIRECT_PREPARED=2,DIRECT_PREPARED_STOPPABLE=3,
              DIRECT_RUNNING=4,DIRECT_RUNNING_STOPPABLE=5,DIRECT_PREPARED_CANCELLED=10,FOR_DIRECT=0;
static bool irq=false, timer1Masked=true;
struct InterruptProtectedBlock {
    bool previous=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=previous;}
};
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX=11000;
#include "SenseOffsetControl.h"
static unsigned enabled=0, directions=0, advance=0, pulses=0, ticks=0;
namespace HAL {
    void allowInterrupts() { assert(timer1Masked); irq=true; }
    void forbidInterrupts() { irq=false; }
    uint32_t CPUDivU2(speed_t speed) { assert(speed); return 16000000UL/speed; }
}
struct Printer {
    static SenseOffsetControl senseOffsetControl;
    static constexpr bool injectedFault=false;
    struct Job {bool machineFaulted() const { return injectedFault; } bool commandsBlocked() const {return false;}};
    static Job printJob;
    static bool isAxisHomed(uint8_t){return true;}
    static bool zReady;
    static bool zStepperEnabled(){return zReady;}
    static struct ZState {bool compensationEnabled() const {return false;} bool correctionCleared() const {return true;}} zMotion;
};
Printer::Job Printer::printJob;
SenseOffsetControl Printer::senseOffsetControl{180};
bool Printer::zReady=false;
Printer::ZState Printer::zMotion;
struct PrintLine {
    static PrintLine direct;
    int task=0, primaryAxis=0, delta[1]={88}, stepsRemaining=120;
    uint8_t flags=0;
    bool isZPositiveMove() const { return false; }
    struct { int vStart=42; } stepProfile;
    struct { bool valid=true; uint32_t plateauTicks=16000000UL/42; } directProfile;
    float fullSpeed=60;
    static bool directMovePreparing(int phase) { return phase==DIRECT_PREPARING; }
};
PrintLine PrintLine::direct;
struct StepExecutor {
    enum class DirectionOwner { None, Direct };
    static DirectionOwner directionOwner;
    static int directPrimarySteps;
    struct Error { void start(int n) { assert(n==88); } };
    struct Clock { uint32_t ticks=0; int peak=42; void start(int n) { assert(n==42); } };
    static Error stepErrors[1];
    static Clock stepClocks[1];
    static float nominalFeedrate_;
    static uint32_t stepIntervalTicks, guardedIntervalTicks;
    static uint8_t stepsPerTimerCall;
    static constexpr uint16_t minimumStepIntervalTicks=512;
    static bool enableSteppers(PrintLine& d) {
        assert(!irq && timer1Masked);
        assert(d.task==DIRECT_PREPARED || d.task==DIRECT_PREPARED_STOPPABLE);
        ++enabled;
        // Time advances between ISR invocations, never in the readiness call.
        return ticks>=27;
    }
    static void finishMove(PrintLine& d,bool queued){assert(!queued);d.task=0;}
    static uint32_t armDirectStep(PrintLine& d){assert(irq && timer1Masked && d.directProfile.valid);return 1234;}
    static void adjustDirections(PrintLine&) { assert(!irq); ++directions; }
    static void updateAdvanceSteps(PrintLine&,int n) { assert(n==42); ++advance; }
    template<int owner> static long performMove(PrintLine*) { static_assert(owner==FOR_DIRECT,"owner"); ++pulses; return 123; }
    static long performDirectMove();
};
StepExecutor::DirectionOwner StepExecutor::directionOwner=DirectionOwner::None;
int StepExecutor::directPrimarySteps=0;
StepExecutor::Error StepExecutor::stepErrors[1];
StepExecutor::Clock StepExecutor::stepClocks[1];
float StepExecutor::nominalFeedrate_=0;
uint32_t StepExecutor::stepIntervalTicks=10000;
uint32_t StepExecutor::guardedIntervalTicks=10000;
uint8_t StepExecutor::stepsPerTimerCall=4;
''' + body + r'''
static void settle(int task) {
    for(ticks=0;ticks<27;++ticks) {
        assert(StepExecutor::performDirectMove()==2000);
        assert(!irq && timer1Masked && !directions && !advance && !pulses);
        assert(PrintLine::direct.task==task);

    }
}
int main() {
    for (int task : {DIRECT_PREPARED,DIRECT_PREPARED_STOPPABLE}) {
        irq=false; enabled=directions=advance=pulses=ticks=0;
        PrintLine::direct=PrintLine(); PrintLine::direct.task=task;
        StepExecutor::directionOwner=StepExecutor::DirectionOwner::None;
        settle(task);
        assert(StepExecutor::performDirectMove()==1234);
        assert(irq && timer1Masked && enabled==28 && directions==1 && advance==0 && !pulses && ticks==27);
        assert(StepExecutor::directPrimarySteps==88 && StepExecutor::nominalFeedrate_==60);
        assert(PrintLine::direct.stepsRemaining==120);
        irq=false;
        assert(StepExecutor::performDirectMove()==123 && enabled==28 && pulses==1);
    }
    // Release before readiness: no driver activation or pulse after cancellation.
    irq=false; enabled=directions=advance=pulses=ticks=0;
    PrintLine::direct=PrintLine(); PrintLine::direct.task=DIRECT_PREPARED_STOPPABLE;
    for(ticks=0;ticks<5;++ticks)assert(StepExecutor::performDirectMove()==2000);
    PrintLine::direct.task=DIRECT_PREPARED_CANCELLED;
    assert(StepExecutor::performDirectMove()==1000);
    assert(PrintLine::direct.task==0 && enabled==5 && !directions && !advance && !pulses);
    for (uint8_t flags : {uint8_t(32),uint8_t(64),uint8_t(96)}) {
        irq=false; enabled=directions=advance=pulses=ticks=0;
        PrintLine::direct=PrintLine(); PrintLine::direct.task=DIRECT_PREPARED;
        PrintLine::direct.flags=flags;
        StepExecutor::stepIntervalTicks=10000;
        StepExecutor::stepsPerTimerCall=4;
        settle(DIRECT_PREPARED);
        assert(StepExecutor::performDirectMove()==1234);
        assert(advance==0 && irq);
        assert(StepExecutor::stepsPerTimerCall==4 && !pulses && ticks==27);
        assert(StepExecutor::stepIntervalTicks==10000);
        assert(StepExecutor::guardedIntervalTicks==1234);
        assert(StepExecutor::performDirectMove()==123 && enabled==28 && pulses==1);
    }
    // A scan consumes its already prepared fixed period and must never
    // wake a driver. A lost settled-driver reference is denied.
    for (bool ready : {false,true}) {
        irq=false; enabled=directions=advance=pulses=ticks=0;
        Printer::zReady=ready;
        PrintLine::direct=PrintLine(); PrintLine::direct.task=DIRECT_PREPARED;
        PrintLine::direct.flags=FLAG_SCAN_PATH|FLAG_GUARDED_STOP_MASK;
        assert(StepExecutor::performDirectMove()==(ready?long((16000000UL/42)/2):1000));
        assert(!enabled && !directions && !pulses);
        assert(advance==unsigned(ready));
        assert(PrintLine::direct.task==(ready?DIRECT_RUNNING:0));
    }
    PrintLine::direct.task=DIRECT_PREPARING;
    assert(StepExecutor::performDirectMove()==2000 && !enabled && !pulses);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    cpp=Path(tmp)/'test.cpp';exe=Path(tmp)/'test'
    cpp.write_text(source)
    subprocess.run(['g++','-std=c++11','-Wall','-Wextra','-Werror','-I',str(SRC),str(cpp),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print('Task0032 direct driver readiness: PASS (yield, prepared release and guarded single-step startup)')
