#!/usr/bin/env python3
"""Replay actual M3028 admission and the Z correction clearance predicate."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
rf=(root/'Repetier/RF.cpp').read_text()
admission=rf[rf.index('bool isHomingAllowed('):rf.index('bool hardwareTypeMatches(')]
motion=(root/'Repetier/GCodeMotion.cpp').read_text()
z=(root/'Repetier/ZMotion.h').read_text()
worker=motion[motion.index('void testHomingRepeatability('):motion.index('void requestPrintPause(')]
predicate=z[z.index('    bool correctionCleared() const {'):z.index('    static INLINE bool minSwitchHit()')]
harness=r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include <cstring>
#include "MotionSafety.h"
#define PSTR(x) x
enum {X_AXIS,Y_AXIS,Z_AXIS};
static bool irq,settings,scan,idle,paused,queued,direct,blocked,comp;
static unsigned error,axes,serial,display;
struct InterruptProtectedBlock {
    bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
};
struct ZMotion {
    int32_t correctionTarget_=0,appliedCorrection_=0;
    bool compensationEnabled() const { return comp; }
''' + predicate + r'''
};
struct GCode {
    unsigned mask;
    bool hasNoXYZ(){return !mask;}
    bool hasX(){return mask&1;}
    bool hasY(){return mask&2;}
    bool hasZ(){return mask&4;}
};
namespace EEPROM { bool settingsReady(){return settings;} }
bool isAnyScanRunning(){return scan;}
const char* ui_text_home="Home";
const char* ui_text_operation_denied="Operation denied";
void showError(const char* a,const char* b){assert(!std::strcmp(a,"Home")&&!std::strcmp(b,"Operation denied"));++display;}
namespace Com {
    void printErrorFLN(const char*){++error;}
    void printFLN(const char* msg){assert(!std::strcmp(msg,"G28: homing blocked during bed scan"));++serial;}
}
''' + admission + r'''
namespace PrintLine {
    bool hasLines(){return queued;}
    bool directMoveActive(){return direct;}
}
namespace Printer {
    bool injectedFault=false;
    struct Job {bool machineFaulted() { return injectedFault; } bool isIdle(){return idle;}} printJob;
    struct Pause {bool blocksCalibration(){return paused;}} pause;
    ZMotion zMotion;

    void disableCMPnow(bool wait){assert(wait);comp=false;zMotion.correctionTarget_=0;}
    void enableCMPnow(){comp=true;}
    void checkHome(int axis){assert(!comp&&zMotion.correctionCleared());axes|=1u<<axis;}
}
''' + worker + r'''
int main(){
    unsigned count=0;
    for(bool enabled:{false,true})
        for(bool scanning:{false,true})
        for(unsigned state=0;state<128;++state)
            for(int32_t target:{-100,0,100})
                for(int32_t applied:{-100,0,100})
                    for(unsigned mask=0;mask<8;++mask){
                        irq=enabled;settings=state&1;scan=scanning;idle=state&2;paused=state&4;
                        queued=state&8;direct=state&16;blocked=state&32;comp=state&64;
                        Printer::injectedFault=blocked;
                        Printer::zMotion.correctionTarget_=target;
                        Printer::zMotion.appliedCorrection_=applied;
                        error=axes=serial=display=0;
                        const bool allowed=settings&&!scan;
                        GCode c{mask};
                        testHomingRepeatability(&c);
                        bool ready=idle&&!paused&&!queued&&!direct&&!blocked;
                        bool cleared=(applied==0);
                        assert(axes==(allowed&&ready&&cleared?mask:0));
                        assert(error==unsigned(allowed&&(!ready||(mask&&!cleared))));
                        assert(serial==unsigned(settings&&scan)&&display==serial);
                        assert(comp==(allowed&&ready&&mask ? true : bool(state&64)));
                        assert(irq==enabled);
                        ++count;
                    }
    assert(count==36864);
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'admission.cpp'; exe=Path(d)/'admission'
    p.write_text(harness)
    subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-I',str(root/'Repetier'),str(p),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print('Task0034 M3028 admission: 36864 axis/state/scan/IRQ combinations and exact admission diagnostics PASS')
