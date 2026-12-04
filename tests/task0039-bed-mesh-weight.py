#!/usr/bin/env python3
"""Replay actual mesh offset function and compare old binary32 weighting."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "Repetier/BedMesh.cpp").read_text()
start = src.index("BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(")
end = src.index("void WorkingBedMesh::finishZOffset()", start)
program = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include "BedMesh.h"
enum { X_AXIS, Y_AXIS };
enum { EEPROM_FORMAT = 9, EEPROM_SECTOR_SIZE = 4096,
       COMPENSATION_MESH_MAX_X = 32, COMPENSATION_MESH_MAX_Y = 32 };
#include "BedMeshState.h"
namespace RMath { using std::max; }
static unsigned long rootCalls;
static float countedRoot(float x) { ++rootCalls; return sqrtf(x); }
#define sqrtf countedRoot
""" + src[start:end] + r"""
#undef sqrtf
static float oldWeight(int x, int y, int nx, int ny) {
    const float dx = sqrtf(float(x*x) / float(nx*nx));
    const float dy = sqrtf(float(y*y) / float(ny*ny));
    return std::max(0.0f, std::min(1.0f, 1.0f-sqrtf(dx*dx+dy*dy)));
}
static float newWeight(int x, int y, int nx, int ny) {
    return std::max(0.0f, std::min(1.0f,
        1.0f-sqrtf(float(x*x)/float(nx*nx)+float(y*y)/float(ny*ny))));
}
int main() {
    // All possible normalized absolute index differences for dimensions
    // 2..31 (includes every supported mesh), regardless of chosen anchor.
    float maxError=0;
    unsigned long count=0;
    for(int nx=1;nx<=29;++nx)
        for(int ny=1;ny<=29;++ny)
            for(int x=0;x<=nx+1;++x)
                for(int y=0;y<=ny+1;++y) {
                    const float old=oldWeight(x,y,nx,ny), now=newWeight(x,y,nx,ny);
                    maxError=std::max(maxError,fabsf(old-now));
                    assert(fabsf(old-now)<=2e-7f);
                    ++count;
                }
    // Actual source: every cell, both signs, exact uniform shift and
    // one-step maximum quantization difference in weighted mode.
    // Flags must describe the actual candidate values (not the reference
    // value when the two round to neighboring Z steps).
    unsigned cases=0, changed=0;
    unsigned long totalRoots=0, oldRoots=0;
    for(int nx : {2,3,7,13,26,31})
        for(int ny : {2,3,6,14,29,31})
            for(int ax : {1,(nx+1)/2,nx})
                for(int ay : {1,(ny+1)/2,ny})
                    for(long dz : {-65535L,-32768L,-23L,-1L,0L,1L,23L,32767L,65535L})
                        for(float g : {0.0f,0.01f,0.5f,0.99f,1.0f}) {
                            WorkingBedMesh mesh{};
                            for(int x=1;x<=nx;++x)
                                for(int y=1;y<=ny;++y)
                                    mesh.recordScanPoint(x, y, y, int16_t((x*313+y*127)%65536-32768));
                            rootCalls=0;
                            const auto result=mesh.applyZOffset(dz,{uint8_t(ax),uint8_t(ay)},g,-100);
                            unsigned expectedRoots=0;
                            bool overflow=false, above=false, high=false;
                            for(int x=1;x<=nx;++x)
                                for(int y=1;y<=ny;++y) {
                                    const long initial=(x*313+y*127)%65536-32768;
                                    const float old=oldWeight(ax-x,ay-y,std::max(1,nx-2),std::max(1,ny-2));
                                    const float now=newWeight(ax-x,ay-y,std::max(1,nx-2),std::max(1,ny-2));
                                    const float dx=float((ax-x)*(ax-x))/float(std::max(1,nx-2)*std::max(1,nx-2));
                                    const float dy=float((ay-y)*(ay-y))/float(std::max(1,ny-2)*std::max(1,ny-2));
                                    expectedRoots+=g!=0.0f && dx+dy<1.0f;
                                    const long expected=initial+long(g*now*float(dz)+(1.0f-g)*float(dz));
                                    const long baseline=initial+long(g*old*float(dz)+(1.0f-g)*float(dz));
                                    assert(std::labs(expected-baseline)<=(g==0.0f?0:1));
                                    changed+=expected!=baseline;
                                    assert(mesh.entry(x, y)==int16_t(expected));
                                    overflow|=expected>32767 || expected<-32768;
                                    above|=expected>0;
                                    high|=expected>-100;
                                }
                            assert(result.overflow==overflow && result.aboveZero==above && result.tooHigh==high);
                            assert(rootCalls==expectedRoots);
                            oldRoots+=g!=0.0f ? nx*ny : 0;
                            totalRoots+=rootCalls;
                            ++cases;
                        }
    assert(totalRoots<oldRoots);
    std::printf("Mesh weighting: %lu distance combinations, %u actual-source cases, max weight difference %.9g, changed cells %u; roots %lu -> %lu\n",count,cases,double(maxError),changed,oldRoots,totalRoots);
}
"""
with TemporaryDirectory(prefix="rfx-mesh-weight-") as directory:
    src = Path(directory) / "test.cpp"
    exe = Path(directory) / "test"
    src.write_text(program)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-ffp-contract=off",
                    "-I", str(ROOT / "Repetier"), str(src), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
