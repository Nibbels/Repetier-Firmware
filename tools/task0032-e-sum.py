"""One signed E remainder, exact normal completion and motor-off control.

Compile the common #2943 implementation. Mock only registers, fault state
and a valid, powered extruder. No AVR timing, mechanics or fault claim.
"""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
ARCHIVE = 'e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870'

STUB = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#define INLINE inline
#define _BV(x) (1U<<(x))
constexpr int EXTRUDER_OCIE=1, OCF0A=1;
uint8_t EXTRUDER_TIMSK,EXTRUDER_OCR,TCNT0,TIFR0;
bool heaterLeaseFailed;
struct InterruptProtectedBlock {};
namespace Printer {struct {bool machineFaulted(){return false;}} printJob;}
namespace Extruder {
    int direction, net, edges;
    void setDirection(bool positive){direction=positive?1:-1;}
    void timedStep(volatile int16_t &p, int16_t next){
        assert(direction && p-next==direction);
        p=next;net+=direction;++edges;
    }
}
#include "PhysicalEClock.h"
#include "ExtrusionOutput.h"
"""

TEST = r"""
using namespace Extruder;
struct Trial {
    ExtrusionOutput out;
    int nominal=0;
    Trial(int scale){
        EXTRUDER_TIMSK=0; TCNT0=245; EXTRUDER_OCR=250;
        direction=net=edges=0;
        out.setAdvanceEnabled(true);
        out.setStepInterval(PhysicalEClock::prepareInterval(25,scale));
    }
    void balance(){
        // All nominal and ECMP steps booked once. Lead is reversible.
        assert(nominal==net+out.nominalBalanceLocked());
    }
    void serve(){
        for (int i=0; EXTRUDER_TIMSK; ++i){
            assert(i<256);
            out.serviceTimerCompare();
            balance();
        }
    }
    void base(int n){
        assert(n && n>=-2 && n<=2 && out.canAcceptBaseSteps(n>0));
        nominal+=n;
        out.addSteps(n);
        balance();
    }
    void idle(){
        for(int i=0;i<80;i++){out.onIdleTick();balance();}
        serve();
        assert(out.nominalBalanceLocked()==out.pendingSteps());
        assert(nominal-net>=-1 && nominal-net<=1);
    }
    void finish(){
        out.drain();
        balance();
        serve();
        assert(out.drain() && net==nominal && out.pendingSteps()==0);
        const int before=edges;
        assert(out.drain()); serve();
        assert(edges==before);
        out.cancelDrain();
    }
    void tail(){
        out.postponeRelaxation();
        base(2);serve();
        out.setLeadSteps(1);balance();serve();
        idle();
        assert(out.pendingSteps()==-1 && net==nominal+1);
    }
};

int main(){
    for(int scale: {256,280}){
        Trial repeat(scale);
        for(int i=0;i<4096;i++) repeat.tail();
        assert(repeat.nominal==8192 && net==8193);
        repeat.finish();
        assert(net==8192);
        Trial offset(scale);
        offset.tail();
        int mark=edges;
        offset.base(1);offset.serve();
        assert(edges==mark && !offset.out.pendingSteps());
        offset.finish();
        Trial reverse(scale);
        reverse.tail();
        mark=edges;
        reverse.base(-1);reverse.serve();
        assert(edges==mark+2 && direction==-1);
        reverse.finish();
        Trial mixed(scale);
        uint32_t seed=123;
        for(int i=0;i<100000;i++){
            seed=1664525u*seed+1013904223u;
            mixed.out.postponeRelaxation();
            const int n=1+int(seed>>31);
            mixed.base(seed&16 ? n : -n);
            mixed.out.trackLead((seed>>8)%(31u<<16));
            mixed.balance();
            if(seed&2) mixed.serve();
            mixed.idle();
            if(i%257==0) mixed.finish();
        }
        mixed.finish();
        // Direct motor inhibition explicitly discards debt. Do not
        // mistake a later empty balance for a successful settlement.
        Trial cut(scale);
        cut.tail();
        assert(cut.out.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled)==-1);
        assert(cut.out.pendingSteps()==0 && net==cut.nominal+1);
        printf("E_SUM scale=%d repeated=4096 before=8193 after=8192 mixed=100000 direct_inhibit_discard=-1\n", scale);
    }
}
"""


def run(path):
    assert sha256(path.read_bytes()).hexdigest() == ARCHIVE
    with ZipFile(path) as z, tempfile.TemporaryDirectory() as work:
        def source(name):
            body, = {z.read(b+'/build/sketch/'+name).decode().split('\n',1)[1] for b in BOARDS}
            return body
        for h in ('PhysicalEClock.h','ExtrusionOutput.h'):
            (Path(work)/h).write_text(source(h))
        hal = source('HAL.cpp')
        impl = hal[hal.index('namespace {\nconstexpr uint8_t advanceCompareGuard'):
                   hal.index('// Inline the direction path')]
        all_outputs = 'Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume)'
        motion = source('GCodeMotion.cpp')
        assert 'void finishMotion() {\n    '+all_outputs in motion
        assert all_outputs in motion.split('void configureStepperShutdown(')[1].split('void setFeedrateMultiplier(')[0]
        assert all_outputs in source('PrintJob.cpp').split('void PrintJob::runCompletion(')[1].split('if (beginPresentation())')[0]
        assert 'settled = advance.drain();' in source('Commands.cpp')
        assert 'Printer::inactivity.stepperTimeoutExpired(now)' in source('RF.cpp')
        assert 'Extruder::disableAllExtruders();' in source('Printer.h')
        assert 'discarded = Printer::extrusionOutput.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled)' in source('Extruder.cpp')
        subprocess.run(['g++','-std=c++17','-O2','-include','initializer_list',
                        '-x','c++','-','-o','test'],cwd=work,input=STUB+impl+TEST,text=True,check=True)
        subprocess.run(['./test'],cwd=work,check=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    run(Path(sys.argv[1]))
