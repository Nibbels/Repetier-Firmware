#!/usr/bin/env python3
"""CU-028: actual source identities, GPIO routing and E wake admission.

Default is the unchanged baseline contract. --candidate explicitly
checks the proposed single-identity representation. Switch the canonical
default only in the approved production commit. No candidate-dependent expected results.
GPIO/wake stubs observe calls, not physical pulse widths or linked timing;
those remain the separate canonical four-image gates.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def section(src, begin, end):
    a = src.index(begin)
    b = src.index(end, a) + len(end)
    return src[a:b] + "\n"


def program(fw, baseline):
    header = (fw / "Extruder.h").read_text()
    source = (fw / "Extruder.cpp").read_text()
    hal_header = (fw / "HAL.h").read_text()
    hal_source = (fw / "HAL.cpp").read_text()
    enable = (fw / "ExtruderEnablePins.h").read_text()
    step = (fw / "StepExecutor.cpp").read_text()
    # The class and factory initializers are the actual source, not a second
    # hand-written Extruder or TemperatureController.
    classes = section(header, "constexpr int TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL",
                      "}; // Extruder\n")
    loops = next(l for l in header.splitlines() if l.startswith("#define NUM_TEMPERATURE_LOOPS "))
    initializers = source[source.index("Extruder extruder[NUM_EXTRUDER] = {"):]
    cutoff = section(source, "constexpr uint16_t bedHeaterCutoffC", ";")
    adc_enum = section(hal_header, "enum TemperatureAdcIndex", "};")
    adc_table = section(hal_source, "const uint8_t temperatureAdcChannels[TemperatureAdcCount]", "};")
    enable_pins = enable[enable.index("namespace ExtruderEnablePins {"):]
    wake = step[step.index("inline bool StepExecutor::enableSteppers("):
                step.index("inline void StepExecutor::adjustDirections(")]
    prefix = r'''
#include <stdint.h>
#include <math.h>
#include <float.h>
#include <string.h>
#include <cassert>
#include <cstdio>
#include <type_traits>
#define __AVR_ATmega2560__ 1
#define INLINE inline
#define PROGMEM
#include "BoardConfiguration.h"
#include "BedTemperatureLimit.h"
#include "PidPower.h"
#include "ThermalEmergency.h"
using millis_t = uint32_t;
struct Trace {
    unsigned count=0;
    int pin=-1;
    int kind=0;
    bool level=false;
    void record(int p,int k,bool l) {
        assert(count++ == 0);
        pin=p; kind=k; level=l;
    }
} trace;
namespace Gpio {
    template<int P> struct Pin {
        static void write(bool value) { trace.record(P,2,value); }
        static void setOutput() { trace.record(P,3,false); }
    };
}
struct HAL {
    static uint32_t timeInMilliseconds();
    class HeaterSample;
    template<int P> static void stepWithCount(volatile int16_t& pending,int16_t remaining) {
        trace.record(P,1,true); pending=remaining;
    }
};
'''
    motion = (fw / "Motion.h").read_text()
    wake_prefix = section(motion, "constexpr int FLAG_JOIN_EXTRUDING", "enum DirectMovePhase").removesuffix("enum DirectMovePhase\n") + r'''
struct PrintLine {
    uint8_t axes;
    bool extruding;
    struct { uint8_t advanceL; } stepProfile;
    uint8_t joinFlags;
    bool isXMove() const { return axes&1; }
    bool isYMove() const { return axes&2; }
    bool isZMove() const { return axes&4; }
    bool isEMove() const { return extruding; }
};
struct InterruptProtectedBlock { InterruptProtectedBlock() {} ~InterruptProtectedBlock() {} };
static unsigned wakeCalls,allowCalls;
static uint8_t wakeMask;
static bool wakeReady;
struct ExtrusionOutput {
    enum class Inhibit { MotorsDisabled };
    void allow(Inhibit why) { assert(why==Inhibit::MotorsDisabled); ++allowCalls; }
};
namespace Printer {
    bool injectedFault, emergency;
    struct { bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked() const { return emergency; } } printJob;
    ExtrusionOutput extrusionOutput;
}
struct StepExecutor {
    static bool enableSteppers(PrintLine&);
    static bool ensureMotorsReady(uint8_t requested) {
        ++wakeCalls; wakeMask=requested;
        return wakeReady && !Printer::injectedFault && !Printer::emergency;
    }
};
'''
    oracle = r'''
Extruder* Extruder::current = &extruder[0];
static uint8_t identity(const Extruder& tool) { return IDENTITY; }
static_assert(std::is_standard_layout<Extruder>::value, "standard layout");
static_assert(std::is_trivially_copyable<Extruder>::value, "no nontrivial copy");
static_assert(std::is_const<decltype(TemperatureController::pwmIndex)>::value, "immutable heater identity");
static_assert(NUM_EXTRUDER==EXPECTED_COUNT,"board tool count");
// Independent literal pin/slot map, not computed from toolId or the GPIO macros.
static constexpr int steps[2]={26,36}, dirs[2]={28,34}, enables[2]={24,30};
static constexpr uint8_t physicalAdc[2]={13,14};
static void checkPins(Extruder& tool,uint8_t expected) {
    Extruder::current=&tool;
    const bool routed = NUM_EXTRUDER==1 || expected<2;
    const unsigned slot = NUM_EXTRUDER==1 ? 0 : expected;
    volatile int16_t pending=17;
    trace=Trace{};
    Extruder::timedStep(pending,-3);
    assert(pending==-3);
    assert(trace.count==unsigned(routed));
    if(routed) assert(trace.kind==1 && trace.pin==steps[slot]);
    for(unsigned dir=0;dir<256;++dir) {
        trace=Trace{};
        Extruder::setDirection(uint8_t(dir));
        assert(trace.count==unsigned(routed));
        if(routed) assert(trace.kind==2 && trace.pin==dirs[slot] &&
                          trace.level==(slot==0 ? dir!=0 : dir==0));
    }
    trace=Trace{};
    Extruder::assertEnable();
    assert(trace.count==unsigned(routed));
    if(routed) assert(trace.kind==2 && trace.pin==enables[slot] && trace.level);
}
int main() {
    for(uint8_t t=0;t<NUM_EXTRUDER;++t) {
        Extruder& e=extruder[t];
        assert(identity(e)==t && e.tempControl.pwmIndex==t && e.tempControl.adcIndex()==t);
        assert(tempController[t]==&e.tempControl);
        assert(temperatureAdcChannels[e.tempControl.adcIndex()]==physicalAdc[t]);
        checkPins(e,t);
    }
    assert(tempController[NUM_EXTRUDER]==&heatedBedController);
    assert(heatedBedController.pwmIndex==NUM_EXTRUDER);
    assert(heatedBedController.adcIndex()==NUM_EXTRUDER);
    assert(temperatureAdcChannels[NUM_EXTRUDER]==15);
    for(uint8_t a=0;a<NUM_TEMPERATURE_LOOPS;++a)
        for(uint8_t b=a+1;b<NUM_TEMPERATURE_LOOPS;++b)
            assert(tempController[a]!=tempController[b]);
#if EXPECT_CHAMBER
    assert(TemperatureAdcCount==NUM_EXTRUDER+2);
    assert(ChamberAdcIndex==NUM_EXTRUDER+1);
    assert(temperatureAdcChannels[ChamberAdcIndex]==12);
#else
    assert(TemperatureAdcCount==NUM_EXTRUDER+1);
#endif
    // Invalid identities are synthetic objects, never a cast-away-const write.
    // The single-tool direct helpers intentionally use E0 unconditionally;
    // admission must still reject invalid identities before any E wake.
    unsigned cases=0;
    for(unsigned value=0;value<256;++value) {
        uint8_t idx=uint8_t(value);
        Extruder test{SYNTHETIC_ID {0.f,0.f},1.f,1.f,1.f,1.f,0.f,
                      {idx,3,275,120,30,1.f,1.f,1.f,255}};
        assert(identity(test)==idx);
        checkPins(test,idx);
        for(unsigned axes=0;axes<8;++axes)
            for(unsigned drive=0;drive<16;++drive)
                for(unsigned state=0;state<8;++state) {
                    // Base step, pressure gain, ordinary host, positive E intent.
                    const uint8_t flags=((drive&4) ? 128 : 0) | ((drive&8) ? 8 : 0);
                    PrintLine move{uint8_t(axes),bool(drive&1),{uint8_t((drive>>1)&1)},flags};
                    const bool wantsE=(drive&3) || (drive&12)==12;
                    wakeReady=state&1; Printer::injectedFault=state&2; Printer::emergency=state&4;
                    wakeCalls=allowCalls=0; wakeMask=255;
                    const bool invalid=wantsE && value>=NUM_EXTRUDER;
                    const bool result=!invalid && wakeReady && !Printer::injectedFault && !Printer::emergency;
                    const unsigned wanted=axes | (wantsE ? (value==0 ? 8 : 16) : 0);
                    assert(StepExecutor::enableSteppers(move)==result);
                    assert(wakeCalls==unsigned(!invalid));
                    if(!invalid) assert(wakeMask==wanted);
                    assert(allowCalls==unsigned(result && wantsE));
                    ++cases;
                }
    }
    printf("identity/GPIO/ADC/bed/wake: %u exhaustive wake cases PASS\n",cases);
}
'''
    oracle = oracle.replace("IDENTITY", "tool.id" if baseline else "tool.toolId()")
    oracle = oracle.replace("SYNTHETIC_ID", "idx," if baseline else "")
    return prefix + loops + "\n" + adc_enum + adc_table + enable_pins + classes + cutoff + initializers + wake_prefix + wake + oracle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    fw = args.source.resolve() / "Repetier"
    baseline = not args.candidate
    body = program(fw, baseline)
    variants = [
        ("RF1000", 1, 0, []),
        ("RF1000", 2, 0, ["-DNUM_EXTRUDER=2"]),
        ("RF2000", 2, 1, []),
        ("RF2000v2", 2, 1, []),
        ("RF2000", 1, 1, ["-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]),
        ("RF2000v2", 1, 1, ["-DNUM_EXTRUDER=1"]),
        ("RF2000v2", 2, 1, ["-DEXT0_HOTEND_PROFILE=HotendProfiles::v1",
                          "-DEXT1_HOTEND_PROFILE=HotendProfiles::v2",
                          "-DEXT0_TEMPSENSOR_TYPE=8", "-DEXT1_TEMPSENSOR_TYPE=3"]),
    ]
    with tempfile.TemporaryDirectory(prefix="cu028-identity-") as directory:
        for board, count, chamber, extra in variants:
            path = Path(directory) / "replay"
            flags = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                     "-fsanitize=undefined", "-fno-sanitize-recover=all",
                     "-I", str(fw), "-DMOTHERBOARD=DEVICE_TYPE_" + board,
                     "-DEXPECTED_COUNT=" + str(count), "-DEXPECT_CHAMBER=" + str(chamber),
                     *extra, "-x", "c++", "-", "-o", str(path)]
            subprocess.run(flags, input=body, text=True, check=True)
            print(board, count, extra, "baseline" if baseline else "candidate", flush=True)
            subprocess.run([str(path)], check=True)


if __name__ == "__main__":
    main()
