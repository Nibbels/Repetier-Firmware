#!/usr/bin/env python3
"""Archived CU-029 actual-source comparison; pinned, no physical assertions."""
from pathlib import Path
import hashlib
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[4]
BASE = "a705c25efc7f2ccdf2295daa1bd04897d44cbf76"
CANDIDATE = "838aa1c23e047fb695e6f2054cdd79d8ec07ef1b"


def read(ref, path):
    return subprocess.check_output(["git", "show", ref + ":" + path], cwd=ROOT).decode("utf-8")


h = read(BASE, "Repetier/ZScrewAdjustment.h")
old = read(BASE, "Repetier/ZScrewAdjustment.cpp")
new = read(CANDIDATE, "Repetier/ZScrewAdjustment.cpp")
e = read(BASE, "Repetier/Extruder.cpp")
assert old.replace("Extruder::getHeatedBedTemperature()", "heatedBedController.currentTemperatureC") == new
getter = re.search(r"float Extruder::getHeatedBedTemperature\(\) \{\n[\s\S]*?\n\}", e).group()


def body(src, ns):
    return src[src.index("namespace ZScrewAdjustment {"):].replace(
        "namespace ZScrewAdjustment {",
        "namespace " + ns + " {\nusing ZScrewAdjustment::Advice;\nusing ZScrewAdjustment::Status;", 1
    )


source = r'''#include <cstdint>
#include <cstring>
#include <cassert>
#include <cstdio>
#include <cmath>
#include <limits>
#include <string>
#include <vector>
#include <utility>
#define PSTR(x) (x)
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
constexpr int Z_AXIS=2;
static float step;
static int32_t mesh;
namespace Printer { float mmPerStep(int axis){assert(axis==Z_AXIS);return step;} }
int32_t bedMeshHighestZSteps(){return mesh;}
struct Controller {float currentTemperatureC=0,heaterCutoffC=0;bool fresh=false; bool readingFresh() const{return fresh;}};
Controller heatedBedController;
struct Extruder {Controller tempControl;static Extruder* current;static float getHeatedBedTemperature();};
Extruder tool; Extruder* Extruder::current=&tool;
uint32_t bits(float f){uint32_t u;std::memcpy(&u,&f,4);return u;}
namespace Com {
struct Event {std::string kind,text;uint32_t value;int precision;bool operator==(const Event& x)const{return kind==x.kind&&text==x.text&&value==x.value&&precision==x.precision;}};
std::vector<Event> log;
void printFLN(const char* x){log.push_back({"FLN",x,0,-1});}
void printFLN(const char* x,float f,int d=-1){log.push_back({"FLN",x,bits(f),d});}
void printF(const char* x,float f,int d=-1){log.push_back({"F",x,bits(f),d});}
void printF(const char* x){log.push_back({"F",x,0,-1});}
void println(){log.push_back({"NL","",0,-1});}
void printSharpLine(){log.push_back({"Sharp","",0,-1});}
}
''' + getter + "\n" + h.replace("#pragma once\n", "", 1) + "\n" + body(old, "Old") + "\n" + body(new, "New") + r'''
int main(){
    const float inf=std::numeric_limits<float>::infinity(),nan=std::numeric_limits<float>::quiet_NaN();
    const float temp[]={-inf,-20.f,-0.f,0.f,20.f,33.f,60.f,100.f,120.f,150.f,260.f,inf,nan};
    const int32_t meshes[]={-200000,-2500,-400,-80,0,40,400,200000};
    const float steps[]={0.000625f,0.0003125f,0.000125f},cutoffs[]={240.f,260.f};
    unsigned cases=0,unknown=0;
    for(float a:temp)for(float b:temp)for(int32_t m:meshes)for(float s:steps)for(float c:cutoffs)for(unsigned fresh=0;fresh<4;++fresh){
        tool.tempControl.currentTemperatureC=a;tool.tempControl.heaterCutoffC=c;tool.tempControl.fresh=bool(fresh&1);
        heatedBedController.currentTemperatureC=b;heatedBedController.fresh=bool(fresh&2);mesh=m;step=s;
        Com::log.clear();Old::calculate();auto oldLog=std::move(Com::log);auto old=Old::current();
        Com::log.clear();New::calculate();auto result=New::current();
        assert(old.status==result.status&&bits(old.millimetres)==bits(result.millimetres)&&bits(old.turns)==bits(result.turns));
        assert(oldLog==Com::log);
        if(fresh!=3){assert(result.status==ZScrewAdjustment::Status::Unmeasured);assert(Com::log.size()==3&&Com::log.back().text=="Temperature unavailable");++unknown;}
        ++cases;
    }
    std::printf("Board %d / %d tools: %u exact advice and diagnostic-call comparisons PASS (%u stale cases)\n",MOTHERBOARD,NUM_EXTRUDER,cases,unknown);
}
'''
assert hashlib.sha256(source.encode()).hexdigest() == "80e1322e04c81594c563b2c415f09ddba8464b45d7ef77149650ea06401512b5"
with tempfile.TemporaryDirectory(prefix="cu029-compare-") as directory:
    path = Path(directory) / "replay.cpp"
    path.write_text(source)
    exe = path.with_suffix("")
    for board, tools in ((1, 1), (2, 2), (3, 2), (2, 1)):
        subprocess.run(["g++", "-std=c++11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all",
                        f"-DMOTHERBOARD={board}", f"-DNUM_EXTRUDER={tools}",
                        str(path), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
