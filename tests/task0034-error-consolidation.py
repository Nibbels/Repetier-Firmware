#!/usr/bin/env python3
"""Replay actual candidate scan presentation and shared panel homing admission."""
from pathlib import Path
import subprocess
import tempfile
import re

root=Path(__file__).resolve().parents[1]
firmware=root/"Repetier"
probe=(firmware/"ScanProbe.cpp").read_text()
ui=(firmware/"UiActions.cpp").read_text()
rf=(firmware/"RF.cpp").read_text()
admit=rf[rf.index("bool isHomingAllowed("):rf.index("bool hardwareTypeMatches(")]
# Whole production tree: only the declaration, definition, and the three
# current host/panel call sites may use this narrow admission API.
uses={str(p.relative_to(firmware)): len(re.findall(r"\bisHomingAllowed\s*\(",p.read_text()))
      for p in firmware.rglob("*") if p.is_file() and p.suffix in (".h",".hpp",".cpp",".c",".ino",".inc")}
assert {p:n for p,n in uses.items() if n}=={"MotionSafety.h":1,"RF.cpp":1,"GCodeMotion.cpp":2,"UiActions.cpp":1}, uses
render=probe[probe.index("void showAbortScanReason("):probe.index("\nbool moveZ(",probe.index("void showAbortScanReason("))]
home=ui[ui.index("    case UI_ACTION_HOME_ALL:"):ui.index("    case UI_ACTION_LIGHTS_ONOFF:")]
assert render.count("showError(")==1
assert home.count("showError(")==1 and home.count("Printer::homeAxesAndEnableCompensation(")==1
# Compile the exact production function/dispatch body. Keep independent
# golden texts for old cases to detect unintended presentation drift.
source=r"""
#include "CalibrationScan.h"
#include "MotionSafety.h"
#include <cassert>
#include <cstring>
#include <cstdio>
#include <initializer_list>
#define PSTR(x) (x)
#define PROGMEM
#define pgm_read_word(p) (*(p))
#define UI_TEXT_FAIL "Fail"
#define UI_TEXT_SCAN_ABORTED "Scan aborted"
static unsigned messages;
static const char* head;
static const char* line1;
static const char* line2;
void showError(const char* a,const char* b=nullptr,const char* c=nullptr){
    ++messages;head=a;line1=b;line2=c;
}
"""+render+r"""
enum {UI_ACTION_HOME_ALL=23,UI_ACTION_HOME_X=97,UI_ACTION_HOME_Y=54,UI_ACTION_HOME_Z=18};
const char* ui_text_home="Home";
const char* ui_text_operation_denied="Operation denied";
bool busy,debug,allowed,scan;
unsigned serial,scanSerial,admission,scanChecks,exits,homes,axes;
struct PrintLine { static bool hasLines(){return busy;} };
struct Printer {
    static bool debugErrors(){return debug;}
    static void homeAxesAndEnableCompensation(bool x,bool y,bool z){++homes;axes=unsigned(x)|unsigned(y)*2|unsigned(z)*4;}
};
struct Com {
    static constexpr int tPrintingIsInProcessError=1;
    static void printFLN(int n){assert(n==1);++serial;}
    static void printFLN(const char* msg){assert(std::strcmp(msg,"G28: homing blocked during bed scan")==0);++scanSerial;}
};
namespace EEPROM { bool settingsReady(){++admission;return allowed;} }
bool isAnyScanRunning(){++scanChecks;return scan;}
"""+admit+r"""
void exitmenu(){++exits;}
void dispatch(int action){switch(action){
"""+home+r"""
default:assert(false);
}}
void check(ScanAbort reason,const char* first,const char* second=nullptr){
    unsigned before=messages;
    showAbortScanReason("HBS",reason);
    assert(messages==before+1&&std::strcmp(head,"HBS")==0);
    assert(std::strcmp(line1,first)==0&&std::strlen(line1)<=16);
    if(second)assert(line2&&std::strcmp(line2,second)==0&&std::strlen(line2)<=16);
    else assert(!line2);
}
int main(){
    check(ScanAbort::None,"Fail");
    check(ScanAbort::Canceled,"Scan aborted");
    check(ScanAbort::StartPressure,"Bad start force");
    check(ScanAbort::IdlePressure,"Bad idle force");
    check(ScanAbort::AveragePressure,"Bad force signal");
    check(ScanAbort::AboveStart,"Z above start");
    check(ScanAbort::StepDeltaOutOfRange,"Probe travel","limit");
    check(ScanAbort::MeshDimensions,"Invalid Mesh","Dimensions");
    check(ScanAbort::UnevenBed,"Uneven bed");
    check(ScanAbort::MinEndstop,"Min Endstop");
    check(ScanAbort::MaxEndstop,"Max Endstop");
    check(ScanAbort::MaxCompensation,"Reached limit","max compensation");
    check(ScanAbort::EndstopProtection,"Reached endstop","protection limit");
    check(ScanAbort::MissingMesh,"Missing or","Invalid Mesh");
    check(ScanAbort::MeshOverflow,"Correction would","overflow mesh");
    check(ScanAbort::MeshHeight,"Bed too high","Check Z screw");
    check(ScanAbort::DmsUnavailable,"DMS read failed");
    check(ScanAbort::DmsOverload,"DMS overload");
    check(ScanAbort::HeaterTargetRejected,"Bed target","not admitted");
    check(ScanAbort::HeaterTargetChanged,"Bed target","changed");
    check(ScanAbort::PositioningFailed,"XY move failed");
    check(ScanAbort::Drift,"Relax or wait","DMS keeps moving");
    check(ScanAbort(255),"Fail");
    const int actions[]={UI_ACTION_HOME_ALL,UI_ACTION_HOME_X,UI_ACTION_HOME_Y,UI_ACTION_HOME_Z};
    const unsigned masks[]={7,1,2,4};
    unsigned cases=0;
    // Direct API truth table includes the silent serial variant; LCD remains
    // independent of that flag and settings rejection precedes scan lookup.
    for(bool ready:{false,true})for(bool scanning:{false,true})for(bool log:{false,true}) {
        allowed=ready;scan=scanning;
        messages=scanSerial=admission=scanChecks=0;
        assert(isHomingAllowed(log)==(ready&&!scanning));
        assert(admission==1&&scanChecks==unsigned(ready));
        assert(messages==unsigned(ready&&scanning));
        assert(scanSerial==unsigned(ready&&scanning&&log));
        if(messages)assert(std::strcmp(head,"Home")==0&&std::strcmp(line1,"Operation denied")==0&&!line2);
    }
    for(unsigned a=0;a<4;++a)
        for(unsigned b=0;b<2;++b)for(unsigned d=0;d<2;++d)for(unsigned h=0;h<2;++h)for(unsigned s=0;s<2;++s){
            busy=b;debug=d;allowed=h;scan=s;
            messages=serial=scanSerial=admission=scanChecks=exits=homes=axes=0;
            dispatch(actions[a]);
            assert(messages==unsigned(b||(!b&&h&&s))&&serial==b);
            assert(scanSerial==unsigned(!b&&h&&s));
            assert(admission==unsigned(!b)&&scanChecks==unsigned(!b&&h));
            assert(exits==unsigned(!b&&h&&!s)&&homes==exits);
            assert(axes==(!b&&h&&!s?masks[a]:0));
            if(messages)assert(std::strcmp(head,"Home")==0&&std::strcmp(line1,"Operation denied")==0&&!line2);
            ++cases;
        }
    assert(cases==64);
    std::printf("Error consolidation: 23 exact scan displays, 8 admission truth-table cases, %u panel homing admission/axis cases PASS\n",cases);
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"error.cpp";exe=Path(d)/"error"
    p.write_text(source)
    subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-I",str(firmware),str(p),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)

