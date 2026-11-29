"""Check the actual packing block, using AVR-width integer types.

The manual threshold was retired. Verify every interval in the former
wide positive domain (40..5001), now against the one actual fixed
production fallback; guard/Z/direct bypass and long-period cases remain.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
source = (root / "Repetier" / "StepExecutor.cpp").read_text()
start = source.index("    // Packing keeps the legacy threshold")
end = source.index("    // A guarded switch or scan move gets one final settled validation", start)
block = source[start:end]
header = (root / "Repetier" / "StepExecutor.h").read_text()
threshold = int(re.search(r"legacyPackingIntervalTicks\s*=\s*(\d+)", header)[1])
assert threshold == 3300
assert "packingInterval_" not in header and "setPackingInterval" not in header
harness = r"""
#include <cstdint>
#include <cstdio>
#include <cassert>
static constexpr uint16_t legacyPackingIntervalTicks = """ + str(threshold) + r""";

static uint32_t pack(uint32_t interval, uint8_t& stepsPerTimerCall, bool guarded = false, bool zPrimary = false, bool forQueue = true) {
""" + block + r"""
    return interval;
}
int main() {
    unsigned long count = 0;
    constexpr uint16_t threshold=legacyPackingIntervalTicks;
    {
        for (uint32_t single = 40; single <= 5001; ++single) {
            uint8_t pulses = 0;
            uint32_t result = pack(single, pulses);
            uint32_t n = single >= threshold ? 1 : (threshold + single - 1) / single;
            assert(n <= 127 && pulses == n && result == single * n);
            ++count;
            assert(pack(single, pulses, true) == single && pulses == 1);
            ++count;
            assert(pack(single, pulses, false, true) == single && pulses == 1);
            ++count;
        }
        for (uint32_t single : {65535u, 65536u, 1600000u, 0x3fffffu, UINT32_MAX}) {
            uint8_t pulses = 0;
            uint32_t result = pack(single, pulses);
            assert(pulses == 1 && result == single);
            ++count;
            assert(pack(single, pulses, true) == single && pulses == 1);
            ++count;
            assert(pack(single, pulses, false, true) == single && pulses == 1);
            ++count;
        }
    }
    // Direct slot may not change the suspended queue's grouping.
    for (uint32_t single=40;single<=5001;++single) {
        uint8_t group=7;
        assert(pack(single,group,true,false,false)==single && group==7);
    }
    std::printf("Packing: %lu exact group/interval comparisons passed\n", count);
}
"""
harness = "#include <initializer_list>\n" + harness
with TemporaryDirectory() as tmp:
    src = Path(tmp) / "packing.cpp"
    exe = Path(tmp) / "packing"
    src.write_text(harness)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", str(src), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
