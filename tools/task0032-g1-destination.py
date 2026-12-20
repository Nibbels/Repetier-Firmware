#!/usr/bin/env python3
"""Compare reference and candidate Printer.cpp using the reference headers."""
from pathlib import Path
import subprocess
import sys
import tempfile

reference, candidate = map(Path, sys.argv[1:])
repo = reference.parent


def checked(path, name):
    text = path.read_text()
    start = text.index("bool Printer::prepareDestinationSteps(")
    end = text.index("\n}", start) + 2
    return text[start:end].replace("Printer::prepareDestinationSteps", name, 1)


preamble = r'''
#include <stdio.h>
#include <initializer_list>
#include "MotionNumericDomain.h"
#include "MoveTarget.h"
#include "DirectPosition.h"
#include "Constants.h"
using MotionNumericDomain::bits;
MoveTarget moveTarget;
WobbleCorrection wobbleCorrection;
float axisMMPerSteps_[3], axisStepsPerMM_[3], directMM;
float getDirectMM(uint8_t) { return directMM; }
int32_t softwareEndstopSteps(uint8_t) { return 1000; }
struct { int32_t lastQueuedSteps(uint8_t) const { return 123; } } cartesianPlanner;
'''
cases = r'''
int main() {
    unsigned total=0, accepted=0;
    for (unsigned axis=0; axis<3; ++axis)
    for (unsigned mask=0; mask<4; ++mask)
    for (float offset : {0.f,-0.f,0.0625f,-0.0625f,FLT_MAX,INFINITY,NAN})
    for (float direct : {0.f,-0.f,0.25f,-0.25f,FLT_MAX,INFINITY,NAN})
    for (float scale : {0.01f,0.f,FLT_MAX,NAN})
    for (float mm : {0.f,-0.f,0.005f,1.f,9.85f,nextafterf(10.1f,0.f),10.1f,
                     nextafterf(10.1f,INFINITY),11.f,FLT_MAX,-FLT_MAX,INFINITY,NAN})
    for (float rem : {0.f,-0.f,1.e-7f,NAN})
    for (int jog : {0,1,2}) {
        directMM=direct;
        axisMMPerSteps_[axis]=scale;
        axisStepsPerMM_[axis]=100;
        moveTarget.setMachineMM(axis,jog==1 ? mm : 1.f);
        if(axis<2) wobbleCorrection.offsetMM_[axis]=jog==2 ? -0.01f : 0.f;
        MoveTarget a;
        if(jog) a.addJogMM(axis,0.f);
        a.setRelativeMM(axis,{mm,rem});
        MoveTarget b=a;
        // Seed retained offsets independently of active axes and profile.
        WobbleCorrection x;
        x.activeAxes_=mask;
        x.offsetMM_[0]=x.offsetMM_[1]=0.125f;
        if(axis<2) x.offsetMM_[axis]=offset;
        auto y=x;
        int32_t i=42, j=42;
        bool ok=reference(axis,a,x,i), other=candidate(axis,b,y,j);
        ++total;
        accepted+=ok;
        bool same=(ok==other && i==j && x.activeAxes_==y.activeAxes_);
        for(unsigned n=0;n<4;++n) {
            same &= bits(a.machineMM(n))==bits(b.machineMM(n))
                 && bits(a.remainderMM(n))==bits(b.remainderMM(n))
                 && a.hasJogReference(n)==b.hasJogReference(n);
            if(n<2) same &= bits(x.offsetMM(n))==bits(y.offsetMM(n));
        }
        if(!same) {
            printf("Mismatch axis=%u mask=%u offset=%a direct=%a scale=%a mm=%a remainder=%a jog=%d: %d/%d vs %d/%d\n",
                   axis,mask,offset,direct,scale,mm,rem,jog,ok,i,other,j);
            return 1;
        }
    }
    printf("%u cases matched (%u accepted, %u rejected)\n",total,accepted,total-accepted);
}
'''
# Expose the test copy's state to seed the offset independently of the profile.
wobble = (repo / "WobbleCorrection.h").read_text().replace("#pragma once", "").replace("private:", "public:")
source = (preamble.replace("using MotionNumericDomain", wobble + "\nusing MotionNumericDomain")
          + checked(reference, "reference") + "\n" + checked(candidate, "candidate") + cases)
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / "check"
    for mode in ("host", "binary32 limit"):
        print(mode, flush=True)
        if mode != "host":
            source = source.replace("double limit", "float limit").replace("endstop + 0.1;", "endstop + 0.1f;")
        subprocess.run(["g++", "-std=c++14", "-O2", "-ffp-contract=off", "-I", repo,
                        "-x", "c++", "-", "-o", exe], input=source, text=True, check=True)
        subprocess.run([exe], check=True)
