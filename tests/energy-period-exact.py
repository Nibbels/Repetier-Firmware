#!/usr/bin/env python3
"""Exhaust all 65536 integer periods through the actual shared dispatcher."""
from pathlib import Path
import tempfile,subprocess
root=Path(__file__).resolve().parents[1]
src=(root/"Repetier/StepExecutor.cpp").read_text()
sig="static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d) {"
start=src.index(sig)
end=src.index("\n}",start)+2
cpp=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include "ExactQueuedPeriod.h"
#include "PreparedDirectProfile.h"
'''+src[start:end]+r'''
int main(){
    for(uint32_t d=0;d<=65535;++d)
        assert(queuedEnergyPeriod(uint16_t(d))==(d?(32000000UL+d-1)/d:0));
    std::puts("65536 exact shared distance-energy period values PASS");
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"period.cpp"; p.write_text(cpp)
    exe=Path(d)/"period"
    subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-I",str(root/"Repetier"),str(p),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
