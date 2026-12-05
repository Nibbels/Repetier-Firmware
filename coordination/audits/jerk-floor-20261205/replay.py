#!/usr/bin/env python3
"""Diagnostic (not a desired-behavior regression): actual jerk writers and ramp.

Compile the relevant source on a simulated EEPROM device. Model geometry
publication and the unrelated derived-state work; execute the actual UI jerk
cases, persisted patch, session host edit/load/read, actual jerk-floor math,
safeSpeed, rate quantization, prepared ramp and time-domain speed update.
No linked AVR, GPIO, mechanical or release claims.
"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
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
runtime, live, mp, step, sh, hal = map(read, ("EepromZoneRuntime.cpp", "EepromZoneLive.cpp",
                                               "MotionPlanner.cpp", "StepExecutor.cpp", "StepExecutor.h", "HAL.cpp"))
derived = body(p, "void Printer::updateDerivedParameter()")
derived = derived[derived.index("float accel;"):derived.rindex("}")]
menu = ui[ui.index("    case UI_ACTION_MAX_JERK: {"):ui.index("    case UI_ACTION_HOMING_FEEDRATE_X:", ui.index("    case UI_ACTION_MAX_JERK: {"))]
load_case = live[live.index("    case Jerk:", live.index("bool LiveSettings::applyBlock(")):]
load_case = load_case[:load_case.index("    case Acceleration:")]
assert "Printer::updateDerivedParameter();" in body(live, "void LiveSettings::finishMotion()")
assert "if(motionBlock(id))live.finishMotion();" in body(runtime, "void EEPROM::update(")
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
#include "PreparedDirectProfile.h"
#include "RampArithmetic.h"
using namespace EepromZones;
namespace RMath { using std::min; using std::max; }
#define PSTR(x) x
#define F_CPU 16000000UL
#define FLAG_DECELERATING 4
using speed_t = uint16_t;
struct Com { static void printFLN(const char*,float) {} };
template<class T> T constrain(T x,T lo,T hi) {return std::max(lo,std::min(x,hi));}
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
bool busy=false,loaded=true,lastOk=false;
Session<Device> session(){return Session<Device>(dev,busy,configuredProfile());}
bool accept(Result r){return lastOk=r==Result::Ok;}
struct Printer {
    static float maxXYJerk_,maxZJerk_,axisStepsPerMM_[3],
        maxAccelerationMMPerSquareSecond_[3],maxTravelAccelerationMMPerSquareSecond_[3];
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
float Printer::axisStepsPerMM_[3]={XAXIS_STEPS_PER_MM,YAXIS_STEPS_PER_MM,ZAXIS_STEPS_PER_MM};
float Printer::maxAccelerationMMPerSquareSecond_[3]={1500,1500,100};
float Printer::maxTravelAccelerationMMPerSquareSecond_[3]={1500,1500,100};
'''
# Real typed store path and actual Jerk live publication case. The surrounding
# M206 admission is deliberately idle/cold/acknowledged in this fixture.
store = "\n".join((body(runtime,"bool persist(const Patch* edits,uint8_t count)"),
                  body(runtime,"bool persist(Patch p)"),
                  body(runtime,"void EEPROM::storeAxisJerk(")))
menu_source = "\n".join((line(uh,"#define UI_ACTION_MAX_JERK "),
                         line(uh,"#define UI_ACTION_MAX_ZJERK "),
                         line(ui,"#define INCREMENT_MIN_MAX(a, steps, _min, _max)"),
                         "static void edit(int action,int8_t increment) {switch(action){",
                         menu,"}}"))
live_source = "static bool publishJerk(uint8_t id,const uint8_t* data,uint8_t n) {\n" + r'''
    if(!validBlock(id,data,n))return false;
    BlockDecoder d(id,data,n);
    switch(id){
''' + load_case + "default:return false;}\nreturn d.good();}\n"
motion = r'''
struct PrintLine {
    struct {float speedZ=0,speedE=0;} lookahead;
    struct {uint16_t vMax=0,vStart=0,vEnd=0;uint32_t fAcceleration=0;} stepProfile;
    struct {uint32_t accelSteps=0,decelSteps=0;} guardedRamp;
    int32_t stepsRemaining=1280;
    uint8_t flags=0;
    float fullSpeed=0;
    bool isZMove() const{return true;}
    bool isXOrYMove() const{return false;}
    bool isEMove() const{return false;}
    bool isXYZMove() const{return true;}
};
struct Extruder {static float motionJerk(){return 12;}};
struct MotionPlanner {static float safeSpeed(PrintLine&,int8_t);};
struct StepExecutor {
'''
clock = body(sh, "struct StepClock") + ";"
ramp = r'''
    static speed_t nextStepSpeed(PrintLine&,StepClock&,uint8_t,uint32_t);
};
'''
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
    auto admit=[](uint8_t id,uint32_t,const Patch*,uint8_t){return id==Jerk||id==Geometry;};
    auto publish=[](uint8_t id,const uint8_t* data,uint8_t n,uint32_t,const Patch*,uint8_t){
        if(id==Jerk) {
            if(!publishJerk(id,data,n))return false;
        }else {
            // Model the real applyBlock Geometry publication of steps/mm.
            BlockDecoder d(id,data,n);
            for(uint8_t a=0;a<3;++a)
                Printer::axisStepsPerMM_[a]=d.f32(shifted(Field::F_XAXIS_STEPS_PER_MM,4*a));
            assert(d.good());
        }
        Printer::updateDerivedParameter(); // actual finishMotion delegates here
        return true;
    };
    return session().hostEdit(address(f),3,0,value,admit,publish);
}
static void firstGuarded(const char* label) {
    // M3028 fast approach uses a 5000 step/s request. Pure Z, 1280 steps,
    // a=100 mm/s^2; modeled only as far as the first ramp update.
    using namespace MotionNumericDomain;
    PrintLine m;
    auto& p=m.stepProfile;
    const float s=Printer::axisStepsPerMM_[Z_AXIS];
    const uint32_t a=uint32_t(Printer::maxTravelAccelerationMMPerSquareSecond_[Z_AXIS]*s);
    p.vMax=5000;m.fullSpeed=p.vMax/s;m.lookahead.speedZ=m.fullSpeed;
    p.vStart=p.vEnd=quantizedProfileRate(MotionPlanner::safeSpeed(m,Z_AXIS),1/m.fullSpeed,p.vMax);
    assert(p.vStart>0 && p.vStart<512);
    assert(scaledAcceleration(a,p.fAcceleration));
    // Same prepared ramp lengths as unfittedRampSteps + fitRamps, pure axis.
    uint32_t ramp=(uint32_t(p.vMax)*p.vMax-uint32_t(p.vStart)*p.vStart)/(2*a)+1;
    m.guardedRamp.accelSteps=m.guardedRamp.decelSteps=ramp;
    fitRamps(m.guardedRamp.accelSteps,m.guardedRamp.decelSteps,uint32_t(m.stepsRemaining));
    assert(m.guardedRamp.accelSteps);
    // Actual legacyPeriod below 512 is exact reciprocal. Initial hardware
    // startup uses half this period, nextStepSpeed accounts a whole period.
    uint32_t interval=legacyPeriod(p.vStart);
    StepExecutor::StepClock clock;clock.start(p.vStart);--m.stepsRemaining;
    auto next=StepExecutor::nextStepSpeed(m,clock,1,interval);
    auto root=[](uint32_t e){return floorEnergyRoot(e);};
    auto lim=PreparedDirectProfile::prepare(p.vMax,p.vEnd,a);
    auto energy=PreparedDirectProfile::next(lim,uint32_t(p.vStart)*p.vStart,p.vStart,1280,1,root);
    const uint32_t from=uint32_t(p.vStart)*p.vStart, to=uint32_t(next)*next;
    const double ratio=double(to-from)/double(2*a);
    std::printf("%s: start=%u step/s period=%lu clocks; time-ramp next=%u, distance-energy next=%u; delta energy / (2a)=%.4f\n",
        label,unsigned(p.vStart),(unsigned long)interval,unsigned(next),unsigned(energy.root),ratio);
    assert(energy.root==floorEnergyRoot(from+2*a));
    assert(next>energy.root);
}
int main() {
    FactoryDefaults defaults(1.0f,5,true,false);
    Inspection state;
    assert(session().restore(defaults,state)==Result::Ok);
    loadJerk();show("factory-load");
    assert(savedJerk(true)==float(MAX_ZJERK));
    assert(Printer::zJerkLimit()>.39f && Printer::zJerkLimit()<.40f);
    firstGuarded("factory-floor");
    edit(UI_ACTION_MAX_ZJERK,-100);
    edit(UI_ACTION_MAX_JERK,-127);
    show("menu-low");
    assert(lastOk && savedJerk(true)==.05f && Printer::zJerkLimit()==.05f);
    assert(savedJerk(false)<1.01f && Printer::xyJerkLimit()<1.01f);
    firstGuarded("menu-low");
    loadJerk();show("reload-menu-low");
    assert(Printer::zJerkLimit()>.39f && savedJerk(true)==.05f);
    assert(host(Field::F_MAX_ZJERK,.1f)==Result::Ok);
    show("host-0.1");
    assert(savedJerk(true)==.1f && Printer::zJerkLimit()>.39f);
    assert(host(Field::F_MAX_ZJERK,.05f)==Result::Ok);
    show("host-0.05");
    assert(host(Field::F_MAX_ZJERK,0.0f)==Result::Invalid);
    assert(host(Field::F_MAX_ZJERK,2.01f)==Result::Invalid);
    // Lower both accelerations in live state: the legacy clamp can only
    // increase jerk, cannot recover the stored lower user request.
    Printer::maxAccelerationMMPerSquareSecond_[Z_AXIS]=5;
    Printer::maxTravelAccelerationMMPerSquareSecond_[Z_AXIS]=5;
    Printer::updateDerivedParameter();show("lower-acceleration");
    assert(Printer::zJerkLimit()>.39f);
    loadJerk();show("reload-lower-acceleration");
    assert(Printer::zJerkLimit()>.088f && Printer::zJerkLimit()<.089f);
    Printer::maxAccelerationMMPerSquareSecond_[Z_AXIS]=100;
    Printer::maxTravelAccelerationMMPerSquareSecond_[Z_AXIS]=100;
    // Valid according to the actual persistent geometry domain, not a
    // recommended mechanical calibration. Existing clamp exceeds its own
    // persisted upper limit under these admitted numeric inputs.
    assert(host(Field::F_ZAXIS_STEPS_PER_MM,13.0f)==Result::Ok);
    assert(host(Field::F_XAXIS_STEPS_PER_MM,5.0f)==Result::Ok);
    show("accepted-low-resolution");
    assert(Printer::zJerkLimit()>2.0f && Printer::xyJerkLimit()>33.3f);
}
'''
source = "\n".join((prefix,derived,settings,getters,state,store,menu_source,live_source,
                     motion,clock,ramp,body(mp,"inline float MotionPlanner::safeSpeed("),
                     body(step,"__attribute__((noinline)) speed_t StepExecutor::nextStepSpeed("),
                     body(hal,"constexpr uint32_t interpolatedPeriod("),
                     body(hal,"constexpr uint32_t legacyPeriod("),main))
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
        print("PASS: known baseline defects reproduced",flush=True)
