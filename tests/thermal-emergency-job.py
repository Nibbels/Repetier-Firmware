#!/usr/bin/env python3
"""Replay the actual PrintJob terminal transition and service."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
src=(root/"Repetier/PrintJob.cpp").read_text()
body=src[src.index("void PrintJob::service("):src.index("// Shared foreground admission:")]
code=r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#define PSTR(x) x
#include "PrintJob.h"
namespace ThermalEmergency { void releaseStopReport(){} }
static unsigned effects;
struct InterruptProtectedBlock {};
struct GCodeInput {static void readFromSerial(){++effects;}};
struct PrintLine {
    static bool hasLines(){++effects;return false;}
    static bool directMoveActive(){++effects;return false;}
};
struct Extruder {
    static void setHeatedBedTemperature(int){++effects;}
    static void setTemperatureForAllExtruders(int){++effects;}
};
static void discardScans(){++effects;}
struct Com {static void printFLN(const char*){++effects;}};
struct ExtrusionOutput {
    enum class Inhibit {PrintStop};
    void allow(Inhibit){++effects;}
};
struct Printer {static ExtrusionOutput extrusionOutput;  static void finishPrintStop(){++effects;}};

ExtrusionOutput Printer::extrusionOutput;
// Physical output/tail are separately replayed; here any entry into
// either owner is a forbidden side effect after terminal publication.
void PrintJob::runCompletion(bool){++effects;}
void PrintJob::presentObject(bool){++effects;}
"""
end=r"""
int main(){
    unsigned count=0;
    for(unsigned phase=0;phase<9;++phase)
    for(uint32_t start:{0u,0xfffffff0u})for(bool heatWait:{false,true}){
        PrintJob j;
        if(phase>=1 && phase!=5)j.admitPrintMotion();
        if(phase>=2 && phase<=4)assert(j.beginStop());
        if(phase>=3 && phase<=4)assert(j.finishStop(start));
        if(phase==4)j.service(start+2001);
        if(phase>=5)assert(j.beginCompletion());
        if(phase>=7)assert(j.beginPresentation());
        if(phase==8)assert(j.beginStop());
        // Header-level latch lifetime from each old phase. The actual HeatWait
        // entry's prior-Stop rejection is separately covered by the owner replay.
        if(heatWait)assert(j.beginHeatWaitEmergency());else assert(j.beginThermalEmergency());
        effects=0;
        for(unsigned n=0;n<100;++n){
            assert(j.emergencyLocked()&&j.commandsBlocked()&&!j.isPrinting());
            assert(j.hostCommandsBlocked()&&j.externalChangesBlocked());
            assert(!j.beginHeatWaitEmergency()&&!j.beginTransportEmergency()&&!j.beginDiagnosticStorageEmergency());
            if(heatWait&&n<50)assert(j.heatWaitEmergency()&&!j.thermalEmergency());
            else {assert(!j.beginThermalEmergency());assert(j.thermalEmergency()&&!j.heatWaitEmergency());}
            assert(!j.beginStop()&&!j.finishStop(start+n));
            assert(!j.beginCompletion()&&!j.beginPresentation());
            j.leaveCompletion();
            j.admitPrintMotion();j.finishPrintMotion();
            j.service(start+n*1000);
            j.servicePendingOutput(start+n*1000);
            assert(effects==0);
        }
        ++count;
    }
    // A mechanical stop must not release the print-stop inhibit or start
    // physical presentation, even when the previous job is already waiting.
    PrintJob mechanical;
    mechanical.admitPrintMotion();
    assert(mechanical.beginStop());
    assert(mechanical.finishStop(0));
    mechanical.service(2001);

    effects=0;
    assert(mechanical.beginMechanicalStop());
    mechanical.servicePendingOutput(5000);
    assert(effects==0 && mechanical.commandsBlocked());
    std::printf("Thermal/HeatWait job terminal: %u initial phase/time cases, %u attempted transitions; no output/release, monotonic thermal promotion\n",count,count*100);
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"job.cpp";exe=Path(d)/"job"
    p.write_text("#include <initializer_list>\n"+code+body+end)
    subprocess.run(["c++","-std=c++11","-O2","-I",str(root/"Repetier"),str(p),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
