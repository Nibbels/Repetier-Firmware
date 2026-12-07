#!/usr/bin/env python3
"""Actual-source CU-064 reference state and physical Y-clearance witness.

The baseline deliberately characterizes the known legacy clearance defect.
It is NOT acceptance of the defect: the final candidate must use the
independent calibrated oracle exclusively and require zero mismatches.
This preparation also compiles a test-local proposed owner and exact
calibrated comparison; neither changes the production tree.
GPIO, completed homing and CMP wait are fixture premises; the existing
G28, guarded-drive, Z-motion and panel replays cover their real sequences.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"
HEADER = (FW / "Printer.h").read_text(encoding="utf-8")

def function(signature):
    start = HEADER.index(signature)
    i = HEADER.index("{", start)
    depth = 1
    while depth:
        i += 1
        depth += (HEADER[i] == "{") - (HEADER[i] == "}")
    return HEADER[start:i + 1]

# Extract the real old owner, not a reconstruction of its bit operations.
# When relocating the state, drop only these old declarations and extract
# the same public Printer methods; XYMotion.h is included in full already.
private = "\n".join(
    re.findall(r"^    static constexpr int (?:xHomedMask|yHomedMask) = \d+;", HEADER, re.M))
assert len(private.splitlines()) == 2
private += "\n" + re.search(r"^    static constexpr uint8_t toolHomingShift = \d+;", HEADER, re.M)[0]
assert re.search(r"^    static uint8_t flag0, flag1, flag3;", HEADER, re.M)
private += "\n    static uint8_t flag3;\n" + function("    static void setXYHomed(")

methods = "\n".join(function(x) for x in (
    "    static bool toolHomingRequired()",
    "    static bool movementUnlocked()",
    "    static void allowMovement()",
    "    static void lockMovement()",
    "    static INLINE uint8_t isAxisHomed(",
    "    static inline uint8_t isZHomeSafe()",
    "    static INLINE bool areAxisHomed()",
    "    static inline void setHomed("))
methods += "\n#if NUM_EXTRUDER > 1\n" + function("    static void requireToolHoming(") + "\n#endif\n"

HARNESS = r'''
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "MotionNumericDomain.h"
#define INLINE inline
constexpr bool LOW=false;
static bool irq=true;
struct InterruptProtectedBlock {
    const bool saved=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=saved;}
    void unprotect(){irq=saved;}
};
namespace Gpio {
template<int N> struct Pin {
    static bool read(){return false;}
    static void write(bool){}
    static void high(){}
    static void low(){}
};
}
#include "XYMotion.h"
#include "ZMotion.h"
#include "PrintJob.h"

static bool settings=true, scanning=false;
static int32_t meshTop=0;
static float yScale=YAXIS_STEPS_PER_MM;
static unsigned cmpDisables=0, transitions=0, clearanceCases=0;
static unsigned falseSafe=0, falseUnsafe=0;
static long bedMeshHighestZSteps(){return meshTop;}
static bool heatBedScanRunning(){return scanning;}
namespace EepromZones {
bool machineSettingsReady(){return settings;}
}
class Printer {
#include "private.inc"
    static bool movementUnlocked_;
public:
    static XYMotion xyMotion;
    static ZMotion zMotion;
    static PrintJob printJob;
    static float stepsPerMm(uint8_t axis){assert(axis==Y_AXIS);return yScale;}
    static void disableCMPnow(bool wait){
        // No service/wait under a reference-publication IRQ mask.
        assert(wait && irq);
        ++cmpDisables;
        InterruptProtectedBlock lock;
        zMotion.disableCompensationLocked();
    }
#include "methods.inc"
    static void resetFixture(){
        assert(irq);
        flag3=0;
        xyMotion=XYMotion{};
        zMotion.setHomed(false);
        { InterruptProtectedBlock lock; zMotion.disableCompensationLocked(); }
        printJob=PrintJob{};
        lockMovement();
        cmpDisables=0;
        settings=true;
    }
};
uint8_t Printer::flag3=0;
bool Printer::movementUnlocked_=false;
XYMotion Printer::xyMotion;
ZMotion Printer::zMotion(ZAXIS_STEPS_PER_MM);
PrintJob Printer::printJob;

static void assertHomed(unsigned mask){
    assert(Printer::isAxisHomed(X_AXIS)==(mask&1));
    assert(Printer::isAxisHomed(Y_AXIS)==(mask&2)); // historical mask, not just truth
    assert(bool(Printer::isAxisHomed(Z_AXIS))==bool(mask&4));
    assert(!Printer::isAxisHomed(-1) && !Printer::isAxisHomed(E_AXIS));
    assert(Printer::areAxisHomed()==(mask==7));
}
static void blockCommands(unsigned kind){
    InterruptProtectedBlock lock;
    if(kind==1){Printer::printJob.admitPrintMotion();assert(Printer::printJob.beginStop());}
    if(kind==2)assert(Printer::printJob.beginMotionEmergency());
    if(kind==3)assert(Printer::printJob.beginThermalEmergency());
    if(kind==4)assert(Printer::printJob.beginTransportEmergency());
    assert(Printer::printJob.commandsBlocked()==(kind!=0));
}
static void transitionsReplay(){
    // Independent three-axis state oracle; no production bit-layout calculation.
    for(unsigned old=0;old<8;++old)
    for(unsigned kind=0;kind<5;++kind)
    for(int8_t x : {-1,0,1}) for(int8_t y : {-1,0,1}) for(int8_t z : {-1,0,1}){
        Printer::resetFixture();
        Printer::setHomed(bool(old&1),bool(old&2),bool(old&4));
        Printer::xyMotion.recordSkippedStep(X_AXIS,1);
        Printer::xyMotion.recordSkippedStep(Y_AXIS,-1);
        Printer::zMotion.enableCompensation();
        cmpDisables=0;
        blockCommands(kind);
        Printer::setHomed(x,y,z);
        const int8_t requests[]={x,y,z};
        unsigned expected=0;
        for(unsigned a=0;a<3;++a){
            const bool valid=requests[a]==-1 ? bool(old&(1U<<a)) :
                requests[a]==1 && !kind;
            if(valid) expected|=1U<<a;
        }
        assertHomed(expected);
        assert(Printer::xyMotion.queuedOvertravel(X_AXIS)==
               (x==0 || (x==1 && kind) ? 0 : 1));
        assert(Printer::xyMotion.queuedOvertravel(Y_AXIS)==
               (y==0 || (y==1 && kind) ? 0 : -1));
        assert(cmpDisables==unsigned(expected!=7));
        assert(bool(Printer::zMotion.compensationEnabled())==(expected==7));
        assert(irq);
        ++transitions;
    }
}
static void recoveryReplay(){
#if NUM_EXTRUDER > 1
    for(unsigned affected=1;affected<=3;++affected)
    for(unsigned first=0;first<=1;++first){
        Printer::resetFixture();
        Printer::setHomed(1,1,1);
        Printer::allowMovement();
        assert(Printer::movementUnlocked());
        Printer::xyMotion.recordSkippedStep(X_AXIS,1);
        Printer::xyMotion.recordSkippedStep(Y_AXIS,-1);
        Printer::zMotion.enableCompensation();
        cmpDisables=0;
        Printer::requireToolHoming(affected);
        assertHomed(7&~affected);
        assert(Printer::toolHomingRequired() && !Printer::movementUnlocked());
        assert(cmpDisables==1 && !Printer::zMotion.compensationEnabled());
        assert(Printer::xyMotion.queuedOvertravel(X_AXIS)==(affected&1?0:1));
        assert(Printer::xyMotion.queuedOvertravel(Y_AXIS)==(affected&2?0:-1));
        // Disable/reset of an axis and Z-only homing cannot clear tool debt.
        Printer::setHomed(0,0,0);
        Printer::setHomed(-1,-1,1);
        Printer::allowMovement();
        assert(Printer::toolHomingRequired() && !Printer::movementUnlocked());
        Printer::setHomed(first==0?1:-1,first==1?1:-1,-1);
        const bool stillRequired=bool(affected&~(1U<<first));
        assert(Printer::toolHomingRequired()==stillRequired);
        assert(Printer::movementUnlocked()==!stillRequired);
        Printer::setHomed(first==1?1:-1,first==0?1:-1,-1);
        assertHomed(7);
        assert(!Printer::toolHomingRequired() && Printer::movementUnlocked());
        ++transitions;
        // Repeat from fresh references: an interrupted recovery must not
        // clear debt or publish either affected axis as homed.
        Printer::requireToolHoming(affected);
        blockCommands(2);
        Printer::setHomed(1,1,1);
        assertHomed(0);
        assert(Printer::toolHomingRequired() && !Printer::movementUnlocked());
        ++transitions;
    }
#else
    Printer::resetFixture();
    Printer::setHomed(1,1,1);
    assert(!Printer::toolHomingRequired());
    Printer::allowMovement();
    assert(Printer::movementUnlocked());
    settings=false;
    assert(!Printer::movementUnlocked());
    ++transitions;
#endif
}
static void clearanceReplay(){
    // Expected outcomes use physical motor displacement in double, independent
    // of the production arithmetic and nominal/planner coordinate.
    constexpr bool characterizeLegacy=CU064_LEGACY; // predecessor witness ONLY
    for(float scale : {YAXIS_STEPS_PER_MM/2, YAXIS_STEPS_PER_MM,
                       YAXIS_STEPS_PER_MM*2, 80.0f, 100.0f, 152.125f, 305.25f,
                       152.2f, std::nextafter(152.2f,0.0f),
                       std::nextafter(152.2f,200.0f)}){
        assert(MotionNumericDomain::axisResolution(scale,ACCELERATION_MIN_XY,ACCELERATION_MAX_XY));
        assert(MotionNumericDomain::cartesianGeometry(scale,Y_MAX_LENGTH,0));
        yScale=scale;
        const int32_t limit=int32_t(5.0*double(scale));
        const int32_t factory=int32_t(5.0*double(YAXIS_STEPS_PER_MM));
        for(int32_t motor : {-1,0,limit-1,limit,limit+1,factory-1,factory,factory+1,500,2000,INT32_MIN,INT32_MAX})
        for(int32_t top : {-1,0,1})
        for(bool homed : {false,true})
        for(bool scan : {false,true}){
            Printer::resetFixture();
            scanning=scan;meshTop=top;
            Printer::setHomed(1,homed,0);
            Printer::xyMotion.setMotorSteps(Y_AXIS,motor);
            Printer::xyMotion.setNominalSteps(Y_AXIS,motor<limit?limit+100:0);
            const bool expected=top<=0 || scan || (homed && double(motor)<=5.0*double(scale));
            const bool observed=Printer::isZHomeSafe();
            if(observed&&!expected)++falseSafe;
            if(!observed&&expected)++falseUnsafe;
            if(characterizeLegacy){
                const bool legacy=top<=0 || scan || (homed && motor<=factory);
                assert(observed==legacy);
            }else{
                assert(observed==expected);
            }
            assert(irq);
            ++clearanceCases;
        }
    }
    // Binary32 152.2 is just below decimal 152.2; its product rounds UP.
    volatile float roundedScale=152.2f;
    assert(5.0f*roundedScale==761.0f && 5.0*double(roundedScale)<761.0);
    if(characterizeLegacy) {
        assert(falseSafe && falseUnsafe);
        // A physically admitted 32->16 change: 500 steps is about 6.56 mm.
        yScale=YAXIS_STEPS_PER_MM/2;
        Printer::resetFixture();meshTop=1;scanning=false;
        Printer::setHomed(1,1,0);
        Printer::xyMotion.setMotorSteps(Y_AXIS,500);
        assert(500.0/double(yScale)>5.0 && Printer::isZHomeSafe());
    } else {
        assert(!falseSafe && !falseUnsafe);
    }
    std::printf("CU-064 %s: %u clearance cases, false-safe=%u false-unsafe=%u (%s)\n",
                UI_PRINTER_NAME,clearanceCases,falseSafe,falseUnsafe,
                characterizeLegacy?"LEGACY DEFECT WITNESS":"CALIBRATED ACCEPTANCE");
}
int main(){
    assertHomed(0);
    transitionsReplay();
    recoveryReplay();
    clearanceReplay();
    std::printf("CU-064 %s/%d: %u reference/recovery transitions PASS\n",
                UI_PRINTER_NAME,NUM_EXTRUDER,transitions);
}
'''
def once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)

# Inventory ALL production sources (including preprocessor branches), not
# only the currently built profile. Keep the report in the canonical log.
import hashlib
tokens = re.compile(r"\b(flag3|xHomedMask|yHomedMask|toolHomingShift|setXYHomed|"
                    r"isAxisHomed|areAxisHomed|setHomed|requireToolHoming|"
                    r"toolHomingRequired|isZHomeSafe|clearQueuedOvertravel)\b")
for path in sorted(FW.rglob("*")):
    if path.suffix not in (".h", ".hpp", ".cpp", ".c", ".ino", ".S"):
        continue
    body = path.read_text(encoding="utf-8")
    hits = [(i, line.strip()) for i, line in enumerate(body.splitlines(),1)
            if tokens.search(line)]
    if hits:
        print(path.relative_to(FW), hashlib.sha256(path.read_bytes()).hexdigest())
        for i,line in hits:
            print(f"  {i}: {line}")

# Only test-local substitutions with strict anchors. Production stays untouched
# until the integrator grants the named hunks.
candidate = once(methods,
    "if (isAxisHomed(Y_AXIS) && Printer::xyMotion.motorSteps(Y_AXIS) <= 5 * YAXIS_STEPS_PER_MM)\n"
    "            requiresClearance = false; // Bed moved away from the nozzle.",
    """if (isAxisHomed(Y_AXIS)) {
            const float scale = stepsPerMm(Y_AXIS);
            // Compare y <= 5*scale without rounding the boundary up a step.
            if (float(Printer::xyMotion.motorSteps(Y_AXIS)) - 4.0f * scale <= scale)
                requiresClearance = false; // Bed moved away from the nozzle.
        }""")
xy = (FW / "XYMotion.h").read_text(encoding="utf-8")
owner_xy = once(xy, "private:\n", """    // Reference bits (0/1) and per-axis tool-recovery debt (2/3).
    uint8_t isHomed(uint8_t axis) const { return references_ & (1u << axis); }
    bool toolHomingRequired() const { return (references_ >> 2) != 0; }
    void setHomed(uint8_t axis, bool homed) {
        const uint8_t bit = 1u << axis;
        InterruptProtectedBlock lock;
        if (homed) {
            references_ = (references_ | bit) & ~(bit << 2);
        } else {
            references_ &= ~bit;
            clearQueuedOvertravel(axis);
        }
    }
    void requireToolHoming(uint8_t axes) {
        InterruptProtectedBlock lock;
        references_ = (references_ | (axes << 2)) & ~axes;
        if (axes & 1) clearQueuedOvertravel(0);
        if (axes & 2) clearQueuedOvertravel(1);
    }

private:
""")
owner_xy = once(owner_xy, "    volatile int16_t skippedSteps_[2] = {};",
                "    volatile int16_t skippedSteps_[2] = {};\n    volatile uint8_t references_ = 0;")
owner = once(candidate, "return (flag3 >> toolHomingShift) != 0;",
             "return xyMotion.toolHomingRequired();")
owner = once(owner, "return (flag3 & xHomedMask);", "return xyMotion.isHomed(X_AXIS);")
owner = once(owner, "return (flag3 & yHomedMask);", "return xyMotion.isHomed(Y_AXIS);")
owner = once(owner, "setXYHomed(xHomedMask, x);", "xyMotion.setHomed(X_AXIS, x);")
owner = once(owner, "setXYHomed(yHomedMask, y);", "xyMotion.setHomed(Y_AXIS, y);")
owner = once(owner, """        if (x == false)
            xyMotion.clearQueuedOvertravel(X_AXIS);
        if (y == false)
            xyMotion.clearQueuedOvertravel(Y_AXIS);
""", "")
owner = once(owner, """        flag3 |= axes << toolHomingShift;
        setHomed(axes & xHomedMask ? 0 : -1,
                 axes & yHomedMask ? 0 : -1, -1);""",
    """        xyMotion.requireToolHoming(axes);
        if (!areAxisHomed())
            disableCMPnow(true);""")
owner_harness = once(HARNESS, "        flag3=0;\n", "")
owner_harness = once(owner_harness, "uint8_t Printer::flag3=0;\n", "")

with TemporaryDirectory(prefix="cu064-reference-") as directory:
    work = Path(directory)
    profiles = [
        (model, count, [])
        for model in ("RF1000", "RF2000", "RF2000v2")
        for count in (1, 2)
    ] + [("RF2000", 1, ["-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"])]
    for label, body, bits, xy_body, harness, legacy in (
            ("ACTUAL predecessor", methods, private, xy, HARNESS, 1),
            ("TEST-LOCAL clearance candidate", candidate, private, xy, HARNESS, 0),
            ("TEST-LOCAL owner + clearance candidate", owner, "", owner_xy, owner_harness, 0)):
        print(label, flush=True)
        (work / "private.inc").write_text(bits)
        (work / "methods.inc").write_text(body)
        (work / "XYMotion.h").write_text(xy_body)
        (work / "replay.cpp").write_text(harness)
        for model, count, extra in profiles:
            exe = work / "replay"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", "-I", str(FW),
                            "-DMOTHERBOARD=DEVICE_TYPE_" + model,
                            f"-DNUM_EXTRUDER={count}", f"-DCU064_LEGACY={legacy}", *extra,
                            str(work / "replay.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=20)
