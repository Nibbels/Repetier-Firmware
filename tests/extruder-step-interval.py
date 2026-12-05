#!/usr/bin/env python3
"""Replay actual foreground calibrated E-period publication and fail-closed admission."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "Repetier" / "Extruder.cpp").read_text(encoding="utf-8")
begin = source.index("    const uint32_t stepInterval = PhysicalEClock::prepareInterval(")
end = source.index("    Extruder::current->tempControl.updateTempControlVars();", begin)
body = r'''
#include <cstdint>
#include <cassert>
#include <cmath>
#include <limits>
#include <cstdio>
#include "PhysicalEClock.h"
enum { E_AXIS=3 };
struct Extruder {
    float maxFeedrate,stepsPerMM;
    static Extruder* current;
    static float motionJerk_;
    static float motionJerk(){return motionJerk_;}
    static void applyCurrentSettings();
};
Extruder tool;
Extruder* Extruder::current=&tool;
float Extruder::motionJerk_=0;
namespace HAL { constexpr uint32_t maxExtruderTimerFrequency(){return 250000;} }
namespace Printer {
    float maximum;
    bool fault;
    struct {uint32_t interval; void setStepInterval(uint32_t t){interval=t;}} extrusionOutput;
    float stepsPerMm(int a){assert(a==E_AXIS);return tool.stepsPerMM;}
    float axisMaxFeedrate(int a){assert(a==E_AXIS);return maximum;}
    void setAxisMaxFeedrate(int a,float f){assert(a==E_AXIS);maximum=f;}
    void latchMotionFault(){fault=true;}
}
void Extruder::applyCurrentSettings() {
''' + source[begin:end] + r'''
}
static void check(float feed,float steps) {
    tool={feed,steps}; Printer::maximum=feed;Printer::fault=false;
    Extruder::motionJerk_=7;Extruder::applyCurrentSettings();
    uint32_t interval=Printer::extrusionOutput.interval;
    double rate=double(feed)*double(steps);
    if (!interval) {
        assert(Printer::maximum==0 && Printer::fault && Extruder::motionJerk()==0);
    } else {
        assert(!Printer::fault && Printer::maximum<=feed && Extruder::motionJerk()==7);
        assert(rate>0 && double(interval)*rate>=250000.0);
    }
}
int main() {
    unsigned cases=0;
    for(unsigned i=1;i<=32768;++i)
        for(float steps : {80.f, 95.f, 280.f, 1024.f, 4096.f}) {
            check(i/1024.f,steps);++cases;
        }
    check(25.f,280.f);assert(Printer::extrusionOutput.interval>=36);
    check(0.001f,280.f);assert(Printer::extrusionOutput.interval>65535);
    for(float bad : {0.f,-1.f,std::numeric_limits<float>::infinity(),
                     std::numeric_limits<float>::quiet_NaN(),1e-38f}) {
        check(bad,280.f);assert(Printer::fault);
        check(25.f,bad);assert(Printer::fault);
    }
    printf("E foreground publication: %u finite calibration pairs, long periods and invalid fail-closed PASS\\n",cases);
}
'''
with tempfile.TemporaryDirectory(prefix="rfx-extruder-interval-") as tmp:
    path=Path(tmp)
    (path/"replay.cpp").write_text("#include <initializer_list>\n"+body, encoding="utf-8")
    subprocess.run([os.environ.get("CXX","c++"), "-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-fsanitize=undefined,float-cast-overflow","-fno-sanitize-recover=all",
                    "-I",str(ROOT/"Repetier"),str(path/"replay.cpp"),"-o",str(path/"replay")],check=True)
    subprocess.run([str(path/"replay")],check=True)
