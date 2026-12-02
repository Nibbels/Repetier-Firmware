#!/usr/bin/env python3
"""Verify the actual uniform ZOS mesh shift and its overflow/height flags."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "Repetier/BedMesh.cpp").read_text()
start = src.index("BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(")
end = src.index("void WorkingBedMesh::finishZOffset()", start)
program = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "BedMesh.h"
enum { X_AXIS, Y_AXIS };
enum { EEPROM_FORMAT = 8, EEPROM_SECTOR_SIZE = 4096,
       COMPENSATION_MESH_MAX_X = 32, COMPENSATION_MESH_MAX_Y = 32 };
#include "BedMeshState.h"
""" + src[start:end] + r"""
int main() {
    unsigned cases = 0;
    for (int nx : {2,3,7,13,26,31})
        for (int ny : {2,3,6,14,29,31})
            for (long dz : {-65535L,-32768L,-23L,-1L,0L,1L,23L,32767L,65535L}) {
                WorkingBedMesh mesh{};
                for (int x=1;x<=nx;++x)
                    for (int y=1;y<=ny;++y)
                        mesh.recordScanPoint(x,y,y,int16_t((x*313+y*127)%65536-32768));
                const auto result=mesh.applyZOffset(dz,-100);
                bool overflow=false, above=false, high=false;
                for (int x=1;x<=nx;++x)
                    for (int y=1;y<=ny;++y) {
                        const long expected=(x*313+y*127)%65536-32768+dz;
                        overflow |= expected>32767 || expected<-32768;
                        above |= expected>0;
                        high |= expected>-100;
                        assert(mesh.entry(x,y)==int16_t(expected));
                        if (!result.overflow && x>1)
                            assert(mesh.entry(x,y)-mesh.entry(x-1,y)==313);
                    }
                assert(result.overflow==overflow && result.aboveZero==above && result.tooHigh==high);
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
