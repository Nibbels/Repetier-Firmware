#!/usr/bin/env python3
"""Verify the actual uniform ZOS mesh shift and its overflow/height flags."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "Repetier/BedMeshStorage.h").read_text()
start = src.index("BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(")
end = src.index("bool WorkingBedMesh::selectSlot(", start)
grid = (ROOT / "Repetier/BedMeshGrid.h").read_text()
helpers = grid[grid.index("void WorkingBedMesh::normalizeRawGrid()"):]
program = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "BedMesh.h"
#include "ZOffset.h"
enum { X_AXIS, Y_AXIS, Z_AXIS };
namespace Printer {
ZOffset zOffset;
float stepsPerMm(uint8_t) { return 1280.0f; }
}
// The synthetic square also fits a real format-10 sector. 27*27-1
// words use 1456 of the 1472 payload bytes, above every shipping grid.
enum { COMPENSATION_MESH_MAX_X = 27, COMPENSATION_MESH_MAX_Y = 27 };
#include "BedMeshState.h"
""" + helpers + src[start:end] + r"""
bool WorkingBedMesh::saveProfileOffset(const BedMeshProfile::Offset& offset,int16_t sense) {
    int32_t steps;
    assert(referenceFits(offset.referenceFine,steps));
    assert(Printer::zOffset.setPersistentOffset(offset,sense,1280));
    referenceZSteps_=int16_t(steps);
    return true;
}
int main() {
    unsigned cases = 0;
    for (int nx : {2,3,7,13,25,26})
        for (int ny : {2,3,6,14,25,26})
            for (long dz : {-65535L,-32768L,-23L,-1L,0L,1L,23L,32767L,65535L}) {
                WorkingBedMesh mesh{};
                for (int x=1;x<=nx;++x)
                    for (int y=1;y<=ny;++y)
                        mesh.recordScanPoint(x,y,y,int16_t((x*313+y*127)%65536-32768));
                mesh.normalizeRawGrid();
                mesh.publishVerifiedGeometry(1);
                int32_t fine;
                assert(BedMeshProfile::stepsToFine(mesh.highestZSteps(),1280,fine));
                assert(Printer::zOffset.setPersistentOffset({fine,0},0,1280));
                const long measured=mesh.highestZSteps()+dz;
                uint16_t shape[COMPENSATION_MESH_MAX_X*COMPENSATION_MESH_MAX_Y-1];
                const unsigned words=nx+ny+nx*ny;
                for (unsigned i=0;i<words;++i) shape[i]=mesh.profileWord(i);
                const uint16_t relief=mesh.reliefSteps();
                const auto result=mesh.applyZOffset(measured,100,-100);
                assert(mesh.reliefSteps()==relief);
                for (unsigned i=0;i<words;++i) assert(mesh.profileWord(i)==shape[i]);
                bool overflow=false, above=false, high=false;
                for (int x=1;x<=nx;++x)
                    for (int y=1;y<=ny;++y) {
                        const long expected=(x*313+y*127)%65536-32768+dz;
                        overflow |= expected>=32767 || expected<-32768;
                        above |= expected>0;
                        high |= expected>-100;
                    }
                assert(result.overflow==overflow);
                if (!overflow)
                    assert(result.aboveZero==above && result.tooHigh==high);
                for (int x=1;x<=nx;++x)
                    for (int y=1;y<=ny;++y) {
                        const long old=(x*313+y*127)%65536-32768;
                        assert(mesh.entry(x,y)==old+(overflow || high ? 0 : dz));
                    }
                ++cases;
            }
    std::printf("Uniform mesh shift: %u actual-source cases passed\n",cases);
}
"""
with TemporaryDirectory(prefix="rfx-mesh-uniform-") as directory:
    src = Path(directory) / "test.cpp"
    exe = Path(directory) / "test"
    src.write_text(program)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-I", str(ROOT / "Repetier"),
                    str(src), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
