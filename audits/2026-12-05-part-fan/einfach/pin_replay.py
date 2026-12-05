#!/usr/bin/env python3
"""Replay FanSetup output using the X24 tick from HAL.cpp at acbca7e8."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

hal = Path(sys.argv[1]).read_bytes()
if hashlib.sha256(hal).hexdigest() != '350a4971a164b886dd5f205d32eba317172cc2373a99d9b043c99c6e9b5926f6':
    sys.exit('Expected Repetier/HAL.cpp at acbca7e8a2a9438274995afefa1d8274ec37ad54')
hal = hal.decode()
macro = hal[hal.index('#define pulseDensityModulate'):].split('/**', 1)[0]
tick = hal[hal.index('    if (fanMode == PART_FAN_MODE_PDM)'):].split('/**', 1)[0]
# Each simulated port owns the ISR-local divider, allowing a deterministic reset.
tick = tick.replace('static int counterSpeed15_3Div = 0;', '')
source = r'''
#include "FanSetup.h"
#include <cassert>
#include <cstdio>
#include <set>
#include <vector>
using namespace partfan_simple;
#define WRITE(pin, value) pinHigh = (value)
#define PART_FAN_MODE_PDM 1
MACRO
struct Port {
    bool pinHigh = true; // entry can take over an already energized port
    uint8_t fanMode = 0, fanDivisor = 1, requestedDuty[1] = {};
    uint8_t pwm_count_part_fan = 0, pwm_pos_set[1] = {};
    int counterSpeed15_3Div = 0;
    enum { partFanChannel = 0, fanKickstart = 0, partFanPwmStep = 1, partFanPwmMask = 255 };

    void preview(Carrier mode, uint8_t raw) {
        const auto nextMode = mode == Carrier::Pdm;
        const auto nextDivisor = nextMode ? 1 : static_cast<unsigned>(mode);
        if (nextMode != fanMode || nextDivisor != fanDivisor)
            assert(raw == 0);
        if (!raw) {
            pinHigh = false;
            pwm_count_part_fan = pwm_pos_set[0] = 0;
            counterSpeed15_3Div = 0;
        }
        fanMode = nextMode;
        fanDivisor = nextDivisor;
        requestedDuty[0] = raw;
    }
    void tick() { TICK }
};

int main() {
    const uint8_t ceilings[8] = {255, 135, 254, 137, 130, 140, 144, 255};
    Port p;
    FanSetup<Port> setup(p, ceilings);
    assert(setup.begin(Carrier::Pwm3));
    std::set<std::vector<bool>> midTraces;
    std::set<Carrier> modes;
    do {
        const auto mode = setup.carrier();
        assert(modes.insert(mode).second);
        const uint8_t ceiling = ceilings[static_cast<unsigned>(mode)];
        assert(!p.pinHigh && !p.requestedDuty[0]);
        for (unsigned q : {1u, 32u, 128u, static_cast<unsigned>(ceiling)}) {
            while (setup.level() < q) assert(setup.adjust(1));
            const unsigned period = 256u * p.fanDivisor;
            for (unsigned t = 0; t < period; ++t) p.tick(); // latch new raw duty
            std::vector<bool> trace;
            unsigned high = 0;
            for (unsigned t = 0; t < 2048; ++t) {
                p.tick();
                if (t < period && p.pinHigh) ++high;
                if (q == 128) trace.push_back(p.pinHigh);
            }
            const unsigned highSlots = q == 255 && mode != Carrier::Pdm ? 256 : q;
            assert(high == highSlots * p.fanDivisor);
            if (q == 128) midTraces.insert(trace);
        }
        assert(!setup.adjust(1) && p.requestedDuty[0] == ceiling);
        for (unsigned t = 0; !p.pinHigh && t < 1792; ++t) p.tick();
        assert(p.pinHigh); // leave an energized old mode for the transition
    } while (setup.nextCarrier());
    assert(!p.pinHigh && !p.requestedDuty[0]);
    assert(modes.size() == 8 && midTraces.size() == 8);
    std::puts("PASS: actual HAL tick, 8 distinct mid-level traces, raw 1/32/128 and mode-specific ceilings including PWM/PDM 255, OFF on entry/change/exhaustion");
}
'''
with tempfile.TemporaryDirectory() as work:
    src = Path(work) / 'pins.cpp'
    exe = Path(work) / 'pins'
    src.write_text(source.replace('MACRO', macro).replace('TICK', tick))
    subprocess.run(['g++', '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(Path(__file__).resolve().parent), str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
