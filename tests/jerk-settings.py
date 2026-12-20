#!/usr/bin/env python3
"""Jerk values stay identical through menu, host edit, reload and derived update.

Real EEPROM session/validation, menu cases, jerk publication, getters and
derived-update body. Unrelated geometry/position publication is modeled.
"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Repetier"

def read(name):
    return (SRC / name).read_text(encoding="utf-8")

def body(s, name):
    start = s.index(name)
    end = s.index("{", start) + 1
    depth = 1
    while depth:
        depth += (s[end] == "{") - (s[end] == "}")
        end += 1
    return s[start:end]

def line(s, marker):
    return next(v.strip() for v in s.splitlines() if marker in v)

p, ph, ui, uh = map(read, ("Printer.cpp", "Printer.h", "UiSettings.cpp", "Ui.h"))
runtime, live = map(read, ("EepromZoneRuntime.cpp", "EepromZoneLive.cpp"))
derived = body(p, "void Printer::updateDerivedParameter()")
derived = derived[derived.index("{")+1:derived.rindex("}")]
menu = ui[ui.index("    case UI_ACTION_MAX_JERK: {"):ui.index("    case UI_ACTION_HOMING_FEEDRATE_X:", ui.index("    case UI_ACTION_MAX_JERK: {"))]
load_case = live[live.index("    case Jerk:", live.index("bool LiveSettings::applyBlock(")):]
load_case = load_case[:load_case.index("    case Acceleration:")]
assert "Printer::updateDerivedParameter();" in body(live, "void LiveSettings::finishMotion()")
assert "if(motionBlock(id))live.finishMotion();" in body(runtime, "bool EEPROM::update(")
assert "Printer::xyJerkLimit()" in menu and "Printer::zJerkLimit()" in menu
assert "direct.stepProfile.vStart = direct.stepProfile.vEnd = direct.stepProfile.vMax = rate;" in read("Motion.cpp")
prefix = r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "Eeprom.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneSession.h"
#include "MotionNumericDomain.h"
using namespace EepromZones;
namespace RMath { using std::min; using std::max; }
#define PSTR(x) x
#define F_CPU 16000000UL
struct Com { static void printFLN(const char*,float) {} };
#include "RMathBounds.h"
struct Device {
    std::array<uint8_t,4096> bytes;
    uint32_t clock=0;
    Device() {bytes.fill(0xff);}
    bool foreground() const {return true;}
    bool ready() const {return true;}
    uint32_t now() const {return clock;}
    uint8_t readReady(uint16_t pos){assert(pos>=Base&&pos<End);return bytes[pos];}
    void updateReady(uint16_t pos,uint8_t v){assert(pos>=Base&&pos<End);bytes[pos]=v;}
    void service(){++clock;}
} dev;
bool busy=false,loaded=true,lastCommitSucceeded=false;
Session<Device> session(){return Session<Device>(dev,busy,configuredProfile());}
bool accept(Result r){return lastCommitSucceeded=r==Result::Ok;}
struct Printer {
    static float maxXYJerk_,maxZJerk_,axisStepsPerMM_[4],axisMMPerSteps_[4],
        maxAccelerationMMPerSquareSecond_[4],maxTravelAccelerationMMPerSquareSecond_[4],
        axisLengthMM_[3];
    static uint32_t maxPrintAccelerationStepsPerSquareSecond_[4],maxTravelAccelerationStepsPerSquareSecond_[4];
    struct Z {void configureTravel(float,float){}};
    struct Planner {void rescaleAxis(uint8_t,float,float){}};
    static Z zMotion;
    static Planner cartesianPlanner;
    static void updateXYTravelLimits(){}
    static void updateDerivedParameter() {
'''
settings = r'''
    }
'''
getters = "\n".join(line(ph, "static " + kind + " " + name + "(")
                    for kind,name in (("float","xyJerkLimit"),("void","setXYJerkLimit"),
                                      ("float","zJerkLimit"),("void","setZJerkLimit")))
state = r'''
};
float Printer::maxXYJerk_=MAX_JERK,Printer::maxZJerk_=MAX_ZJERK;
float Printer::axisStepsPerMM_[4]={XYAXIS_STEPS_PER_MM,XYAXIS_STEPS_PER_MM,ZAXIS_STEPS_PER_MM,280};
float Printer::axisMMPerSteps_[4]={1.0f/XYAXIS_STEPS_PER_MM,1.0f/XYAXIS_STEPS_PER_MM,1.0f/ZAXIS_STEPS_PER_MM,1.0f/280};
float Printer::maxAccelerationMMPerSquareSecond_[4]={1500,1500,100,6000};
float Printer::maxTravelAccelerationMMPerSquareSecond_[4]={1500,1500,100,6000};
float Printer::axisLengthMM_[3]={X_MAX_LENGTH_PRINT,Y_MAX_LENGTH,Z_MAX_LENGTH};
uint32_t Printer::maxPrintAccelerationStepsPerSquareSecond_[4],Printer::maxTravelAccelerationStepsPerSquareSecond_[4];
Printer::Z Printer::zMotion;
Printer::Planner Printer::cartesianPlanner;
'''
# Real typed store path and actual Jerk live publication case. The surrounding
# M206 admission is deliberately idle/cold/acknowledged in this fixture.
store = "\n".join((body(runtime,"bool persist(const Patch* edits,uint8_t count)"),
                  body(runtime,"bool persist(Patch p)"),
                  body(runtime,"void EEPROM::storeAxisJerk(")))
menu_source = "\n".join((line(uh,"constexpr int UI_ACTION_MAX_JERK "),
                         line(uh,"constexpr int UI_ACTION_MAX_ZJERK "),
                         '#include "UiSettingIncrement.h"',
                         "static void edit(int action,int8_t increment) {switch(action){",
                         menu,"}}"))
live_source = "static bool publishJerk(uint8_t id,const uint8_t* data,uint8_t n) {\n" + r'''
    if(!validBlock(id,data,n))return false;
    BlockDecoder d(id,data,n);
    switch(id){
''' + load_case + "default:return false;}\nreturn d.good();}\n"
main = r'''
static float savedJerk(bool z) {
    uint8_t data[MaxPayload];uint32_t alerts=0;
    assert(session().read(Jerk,data,length(Jerk),alerts)==Result::Ok);
    BlockDecoder d(Jerk,data,length(Jerk));
    return d.f32(z?Field::F_MAX_ZJERK:Field::F_MAX_XYJERK);
}
static void show(const char* label) {
    std::printf("%s XY live=%.6f saved=%.6f; Z live=%.6f saved=%.6f\n",
       label,double(Printer::xyJerkLimit()),double(savedJerk(false)),
       double(Printer::zJerkLimit()),double(savedJerk(true)));
}
static void loadJerk() {
    uint8_t data[MaxPayload];uint32_t alerts=0;
    assert(session().read(Jerk,data,length(Jerk),alerts)==Result::Ok);
    assert(publishJerk(Jerk,data,length(Jerk)));
    Printer::updateDerivedParameter();
}
static Result host(Field f,float value) {
    auto admit=[](uint8_t id,uint32_t,const Patch*,uint8_t,float){return id==Jerk||id==Geometry;};
    auto publish=[](uint8_t id,const uint8_t* data,uint8_t n,uint32_t,const Patch*,uint8_t){
        if(id==Jerk) {
            if(!publishJerk(id,data,n))return false;
        }else {
            // Model the real applyBlock Geometry publication of steps/mm.
            BlockDecoder d(id,data,n);
            for(uint8_t a=0;a<3;++a)
                Printer::axisStepsPerMM_[a]=d.f32(a==Z_AXIS?Field::F_ZAXIS_STEPS_PER_MM:Field::F_XYAXIS_STEPS_PER_MM);
            assert(d.good());
        }
        Printer::updateDerivedParameter(); // actual finishMotion delegates here
        return true;
    };
    return session().hostEdit(address(f),3,0,value,admit,publish);
}
static void equalJerk(float xy,float z) {
    assert(savedJerk(false)==xy && Printer::xyJerkLimit()==xy);
    assert(savedJerk(true)==z && Printer::zJerkLimit()==z);
}
int main() {
    FactoryDefaults defaults(1.0f,5);
    Inspection state;
    assert(session().restore(defaults,state)==Result::Ok);
    loadJerk();show("factory-load");equalJerk(float(MAX_JERK),float(MAX_ZJERK));
    edit(UI_ACTION_MAX_ZJERK,-100);
    edit(UI_ACTION_MAX_JERK,-127);
    show("menu-low");assert(lastCommitSucceeded);equalJerk(1.0f,.05f);
    Printer::maxXYJerk_=MAX_JERK;Printer::maxZJerk_=MAX_ZJERK;
    loadJerk();show("reload-menu-low");equalJerk(1.0f,.05f);
    assert(host(Field::F_MAX_ZJERK,.1f)==Result::Ok);
    show("host-0.1");equalJerk(1.0f,.1f);
    assert(host(Field::F_MAX_ZJERK,.05f)==Result::Ok);
    assert(host(Field::F_MAX_ZJERK,0.0f)==Result::Invalid);
    assert(host(Field::F_MAX_ZJERK,2.01f)==Result::Invalid);
    assert(host(Field::F_MAX_ZJERK,NAN)==Result::Invalid);
    assert(host(Field::F_MAX_XYJERK,.99f)==Result::Invalid);
    assert(host(Field::F_MAX_XYJERK,33.31f)==Result::Invalid);
    equalJerk(1.0f,.05f);
    Printer::maxAccelerationMMPerSquareSecond_[Z_AXIS]=5;
    Printer::maxTravelAccelerationMMPerSquareSecond_[Z_AXIS]=5;
    Printer::updateDerivedParameter();show("lower-acceleration");equalJerk(1.0f,.05f);
    loadJerk();show("reload-lower-acceleration");equalJerk(1.0f,.05f);
    Printer::maxAccelerationMMPerSquareSecond_[Z_AXIS]=100;
    Printer::maxTravelAccelerationMMPerSquareSecond_[Z_AXIS]=100;
    assert(host(Field::F_ZAXIS_STEPS_PER_MM,13.0f)==Result::Ok);
    assert(host(Field::F_XYAXIS_STEPS_PER_MM,5.0f)==Result::Ok);
    assert(Printer::axisStepsPerMM_[X_AXIS]==5 && Printer::axisStepsPerMM_[Y_AXIS]==5);
    show("accepted-low-resolution");equalJerk(1.0f,.05f);
    edit(UI_ACTION_MAX_ZJERK,100);
    edit(UI_ACTION_MAX_JERK,127);edit(UI_ACTION_MAX_JERK,127);edit(UI_ACTION_MAX_JERK,127);
    show("menu-upper");equalJerk(33.3f,2.0f);
    loadJerk();equalJerk(33.3f,2.0f);
}
'''
source = "\n".join((prefix,derived,settings,getters,state,store,menu_source,live_source,main))
with tempfile.TemporaryDirectory(prefix="rfx-jerk-audit-") as directory:
    work = Path(directory)
    cpp = work/"audit.cpp"
    cpp.write_text(source,encoding="utf-8")
    for board in ("RF1000","RF2000","RF2000v2","RF2000-X44"):
        flags=["-DMOTHERBOARD=DEVICE_TYPE_"+board.split("-")[0]]
        if board.endswith("X44"):
            flags += ["-DNUM_EXTRUDER=1","-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]
        exe=work/board
        subprocess.run(["c++","-std=c++11","-O0","-Wall","-Wextra","-Werror",
                        "-fsanitize=undefined,bounds","-fno-sanitize-recover=all",
                        "-I",str(SRC),*flags,str(cpp),"-o",str(exe)],check=True)
        print(board,flush=True)
        subprocess.run([str(exe)],check=True,timeout=10)
        print("PASS: live and persistent jerk limits agree",flush=True)
