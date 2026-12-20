"""Reproduce the difference between normal settlement and motor inhibition.

Extract the actual idle, time-out, motor-off and Advance sources on #2943.
Healthy, warm, empty queue. Inject the settled XYZ state and an unpaused
panel. No cycle simulation, pin observation, or automatic firmware action.
"""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile
from hashlib import sha256

base = runpy.run_path(str(Path(__file__).with_name('task0032-e-sum.py')))

MOCK = r"""
#include "MachineInactivity.h"
#include "IdleStatus.h"
using millis_t = uint32_t;
struct HAL { static uint32_t now; static uint32_t timeInMilliseconds(){return now;}
             static bool outputDuty(int){return false;} };
uint32_t HAL::now;
constexpr int NUM_TEMPERATURE_LOOPS=1+NUM_EXTRUDER;
struct TemperatureController {
    static bool autotuneActive(){return false;}
    int targetTemperatureC;
};
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
struct PrintLine {
    static bool hasLines(){return false;}
    static bool directMoveActive(){return false;}
};
bool isAnyScanRunning(){return false;}
void showIdle(){}
int cleanup=0,discard=0;
void cleanupEPositions(){++cleanup;}
struct ExtruderEnablePins {static void write(int,bool enabled){assert(!enabled);}};
struct Commands {static void setFanSpeed(uint8_t n){assert(!n);}};
struct {void beforeDisable(int){}} motorWake;
namespace Extruder {
    void setHeatedBedTemperature(int){assert(false);}
    void setTemperatureForExtruder(int,int){assert(false);}
    void disableAllExtruders();
}
#define UI_STATUS_UPD(x) ((void)0)
namespace Printer {
    MachineInactivity inactivity;
    IdleStatus idleStatus;
    ExtrusionOutput extrusionOutput;
    struct {
        bool isPaused(){return false;}
        bool blocksCalibration(){return false;}
        void discardPendingExtrusion(int n){discard+=n;}
    } pause;
    struct {void revokeObservationLocked(){}} senseOffsetControl;
    struct {bool active(){return false;}} startLine;
    bool heatingInhibited(){return false;}
    bool off=false;
    bool areAllSteppersDisabled(){return off;}
    void markAllSteppersDisabled(){off=true;}
    void lockMovement(){}
    void invalidatePanelJog(){}
    void disableXStepper(){}
    void disableYStepper(){}
    void disableZStepper(){}
}
"""

CASE = r"""
void panelOff(){
    @PANEL@
}
int main(int argc, char** argv){
    using namespace Printer;
    using namespace Extruder;
    assert(argc==3);
    const bool settled=argv[1][0]=='1', panel=argv[1][1]=='1';
    assert(inactivity.setStepperTimeoutSeconds(2));
    printJob.admitPrintMotion();
    extrusionOutput.setAdvanceEnabled(true);
    const int ticks=argv[2][0]=='4'?40:36;
    extrusionOutput.setStepInterval(ticks);
    auto service=[] {
        for(int i=0; EXTRUDER_TIMSK; ++i) {
            assert(i<20);
            Printer::extrusionOutput.serviceTimerCompare();
        }
    };
    extrusionOutput.addSteps(2);
    extrusionOutput.setLeadSteps(1);
    service();
    assert(net==3);
    idleStatus.schedule(0);
    extrusionOutput.postponeRelaxation();
    for(int i=0;i<80;i++) extrusionOutput.onIdleTick();
    service();
    assert(extrusionOutput.pendingSteps()==-1 && !EXTRUDER_TIMSK);
    if(settled){
        assert(!extrusionOutput.drain());service();
        assert(extrusionOutput.drain());extrusionOutput.cancelDrain();
    }
    for(HAL::now=0; HAL::now<=2500; ++HAL::now){
        handleStartStandby(HAL::now);
        assert(!off);
    }
    assert(printJob.isIdle() && !cleanup && !discard);
    if(panel) panelOff();
    else handleStartStandby(HAL::now);
    assert(off && cleanup==1 && !extrusionOutput.pendingSteps());
    assert(discard==(settled?0:-1) && net==(settled?2:3));
    printf("E_OFF tools=%d ticks=%d panel=%d settled=%d target=2 net=%d discarded=%d\n",
           NUM_EXTRUDER,ticks,panel,settled,net,discard);
}
"""


def run(path):
    assert sha256(path.read_bytes()).hexdigest() == base['ARCHIVE']
    with ZipFile(path) as z, tempfile.TemporaryDirectory() as work:
        def source(name):
            body, = {z.read(b+'/build/sketch/'+name).decode().split('\n',1)[1]
                     for b in base['BOARDS']}
            return body

        def block(name, start, end):
            text = source(name)
            a = text.index(start)
            return text[a:text.index(end, a)]

        for name in ('MachineInactivity.h','IdleStatus.h','PrintJob.h',
                     'PhysicalEClock.h','ExtrusionOutput.h'):
            (Path(work)/name).write_text(source(name))
        stub = base['STUB'].replace('namespace Printer {struct {bool machineFaulted(){return false;}} printJob;}',
                                    '#include "PrintJob.h"\nnamespace Printer {PrintJob printJob;}')
        impl = block('HAL.cpp','namespace {\nconstexpr uint8_t advanceCompareGuard','// Inline the direction path')
        timer = source('IdleStatus.cpp')
        off = block('Printer.h','static void disableAllSteppersNow()',' // disableAllSteppersNow')
        ex = block('Extruder.cpp','void Extruder::disableAllExtruders()', ' // disableAllExtruders')
        standby = block('RF.cpp','void handleStartStandby(', 'static __attribute__((noinline)) void servicePrintFeatures')
        panel = block('UiActions.cpp','case UI_ACTION_DISABLE_STEPPER: {','break;').split('{',1)[1]
        assert 'Printer::idleStatus.schedule(HAL::timeInMilliseconds());' in source('StepExecutor.cpp')
        code = '\n'.join((stub,impl,MOCK,timer[timer.index('void IdleStatus::schedule'):],
                          'namespace Printer {',off,'}',ex,standby,CASE.replace('@PANEL@',panel)))
        for count in (1, 2):
            subprocess.run(['g++','-std=c++17','-O2',f'-DNUM_EXTRUDER={count}',
                            '-x','c++','-','-o','test'],cwd=work,input=code,text=True,check=True)
            for case in ('00','10','01','11'):
                for ticks in ('36','40'):
                    subprocess.run(['./test',case,ticks],cwd=work,check=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    run(Path(sys.argv[1]))
