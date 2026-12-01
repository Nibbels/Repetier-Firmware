#!/usr/bin/env python3
"""Compare actual generic refit to a full-width independent arithmetic oracle."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
src=(root/"Repetier/motion.cpp").read_text()
body=src[src.index("void PrintLine::fitRampToRemainingSteps("):src.index("/** \\brief Check if move is new.")]
harness=r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include "MotionNumericDomain.h"
namespace RMath { using std::min; }
struct PrintLine {
    int32_t stepsRemaining;
    struct {uint32_t accelSteps,decelSteps;} stepProfile;
    void fitRampToRemainingSteps();
};
''' + body + r'''
static unsigned long cases;
static void check(uint32_t a,uint32_t d,int32_t remaining,bool refit){
    PrintLine p{remaining,{a,d}}, expected=p;
    if(remaining>32){
        expected.stepsRemaining=32;
        // Independently compute the exact excess and the feasible interval
        // for its acceleration share; round toward preserving braking.
        if(refit && uint64_t(a)+d>32){
            const uint64_t excess=uint64_t(a)+d-32;
            const uint64_t lo=excess>d?excess-d:0;
            const uint64_t hi=std::min<uint64_t>(a,excess);
            const uint64_t ra=std::max(lo,std::min(hi,(excess+1)/2));
            expected.stepProfile.accelSteps=a-ra;
            expected.stepProfile.decelSteps=d-(excess-ra);
        }
    }
    if(p.stepsRemaining>32){
        p.stepsRemaining=32;
        if(refit)p.fitRampToRemainingSteps();
    }
    assert(p.stepsRemaining==expected.stepsRemaining);
    assert(p.stepProfile.accelSteps==expected.stepProfile.accelSteps);
    assert(p.stepProfile.decelSteps==expected.stepProfile.decelSteps);
    if(refit && remaining>32) assert(uint64_t(p.stepProfile.accelSteps)+p.stepProfile.decelSteps==std::min<uint64_t>(uint64_t(a)+d,32));
    ++cases;
}
int main(){
    for(uint32_t a=0;a<512;++a)
        for(uint32_t d=0;d<512;++d)
            for(int32_t remaining:{0,31,32,33,1024})
                for(bool refit:{false,true})check(a,d,remaining,refit);
    for(uint32_t a=0;a<1000000;++a)check(a,a,1000000,true);
    const uint32_t boundary[]={0,15,16,17,31,32,33,0x3ffffffeUL,0x3fffffffUL,
                               0x40000000UL,0x7fffffffUL,0x80000000UL,0xbfffffffUL,0xc0000000UL,0xffffffffUL};
    for(uint32_t a:boundary)for(uint32_t d:boundary)for(bool refit:{false,true})check(a,d,33,refit);
    assert(cases==3621890);
}
'''
with tempfile.TemporaryDirectory() as d:
    cpp=Path(d)/"test.cpp";exe=Path(d)/"test"
    cpp.write_text(harness)
    subprocess.run(["g++","-std=c++11","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(root/"Repetier"),str(cpp),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print("Task0034 direct stop ramp: 3621890 symmetric/asymmetric and boundary comparisons PASS")
