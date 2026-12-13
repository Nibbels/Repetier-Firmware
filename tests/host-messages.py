#!/usr/bin/env python3
"""Byte-exact M360/M119/M114 replay of production handlers and Com formatting.

Only hardware, queue progress and live settings storage are modeled. Use
the real board headers, temperature-limit owner, PrintJob, motion-wait
body, endstop predicates and serial ACK formatter. The pump either
retires the queue or publishes the real PrintJob braking state.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
BOARDS = (
    ("RF1000", ["-DMOTHERBOARD=DEVICE_TYPE_RF1000"], 1, (245, 245, 195), True),
    ("RF2000", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000"], 2, (180, 245, 200), True),
    ("RF2000v2", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000v2"], 2, (170, 290, 185), True),
    ("RF2000-X44", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000", "-DNUM_EXTRUDER=1",
                   "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"], 1, (230, 245, 200), True),
    ("RF1000-X19-cooler", ["-DMOTHERBOARD=DEVICE_TYPE_RF1000",
                          "-DEXT0_EXTRUDER_COOLER_PIN=X19_PIN"], 1, (245, 245, 195), False),
)

def body(source, marker):
    start = source.index(marker)
    brace = source.index("{", start)
    level = 1
    end = brace + 1
    while level:
        level += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]

def line(source, marker):
    return next(s.strip() for s in source.splitlines() if marker in s)

def generated(src, position_test=True):
    def read(name):
        return (src / name).read_text(encoding="utf-8")
    printer, ph = read("Printer.cpp"), read("Printer.h")
    commands, ch = read("Commands.cpp"), read("Commands.h")
    system, th, tc = read("GCodeSystem.cpp"), read("Extruder.h"), read("TemperatureControl.cpp")
    zm, light, serial = read("ZMotion.h"), read("Lighting.cpp"), read("GCodeInput.cpp")
    com = read("Communication.cpp")
    dispatch = read("GCodeCommands.cpp")
    assert "case 119: return reportEndstops();" in dispatch
    position = ""
    if position_test:
        assert "case 114: return reportPosition();" in dispatch
        position = body(commands, "void Commands::printCurrentPosition()")
    assert "case 360: return reportConfiguration();" in dispatch
    assert "case 355: return setCaseLight(com);" in dispatch
    assert "case PanelMessage: return setPanelMessage(com);" in dispatch

    # As in communication-format.py, separate AVR int overloads on the
    # host ABI, and make the AVR unsigned-long literal explicitly uint32_t.
    header = read("Communication.h")
    # Inline this header body into a generated translation unit, not an include.
    assert header.splitlines().count("#pragma once") == 1
    header = header.replace("#pragma once\n", "", 1).replace('#include "HAL.h"\n', '').replace(
        "int value)", "int16_t value)")
    methods = com[com.index("void Com::config("):].replace("int value)", "int16_t value)")
    # config has only one signed overload. Preserve the host's promotion of
    # bool, byte and literal inputs to int; only the print* overload pairs
    # need distinct int16_t/int32_t signatures.
    mapped_config = "config(FSTRINGPARAM(text), int16_t value)"
    native_config = "config(FSTRINGPARAM(text), int value)"
    header = header.replace(mapped_config, native_config)
    methods = methods.replace(mapped_config, native_config)
    # Include only constants referenced by the extracted formatter/handlers.
    # EEPROM-only strings may be declared conditionally per extruder count.
    used = methods + printer[printer.index("#define START_EXTRUDER_CONFIG(i)"):] + system + position
    constants = "\n".join(
        definition for definition in re.findall(r'^FSTRINGVALUE\(Com::t\w+, "(?:[^"\\]|\\.)*"\)', com, re.M)
        if re.search(r"\b" + definition.split("Com::", 1)[1].split(",", 1)[0] + r"\b", used))
    report = (printer[printer.index("#define START_EXTRUDER_CONFIG(i)"):
                      printer.index("void Printer::showConfiguration()")] +
              body(printer, "void Printer::showConfiguration()")).replace(
                  "250000UL", "uint32_t(250000UL)")
    assert report.count("void Printer::showConfiguration()") == 1
    endstops = "\n".join(body(ph, "static " + ("inline" if a == "ZMax" else "INLINE")
                             + " bool is" + a + "EndstopHit()")
                         for a in ("XMin", "XMax", "YMin", "YMax", "ZMin", "ZMax"))
    zpred = "\n".join(body(zm, s) for s in ("static INLINE bool minSwitchHit()",
                       "bool maxEndstopHit()", "INLINE bool atUpperEndstop()",
                       "bool atSoftwareMaximum()"))
    thermal = "\n".join((body(th, "enum : uint16_t { BedAbsoluteCeilingC") + ";",
                        body(th, "uint16_t effectiveCutoffC()"),
                        body(th, "uint16_t maximumTargetC()")))
    lighting = ("namespace Lighting { namespace {\n" + line(light, "constexpr bool hasWhite") +
                "\n#ifdef X43_R_PIN\nconstexpr bool hasRgb = true;\n#else\n"
                "constexpr bool hasRgb = false;\n#endif\n}\n" +
                body(light, "bool available()") + "\n}\n")
    assert "constexpr bool hasRgb = true;" in light and "constexpr bool hasRgb = false;" in light
    getters = "\n".join(body(ph, "static float " + name + "(") for name in (
        "axisLengthMm", "xyJerkLimit", "zJerkLimit", "printAcceleration", "travelAcceleration"))
    # Execute the full current derived-parameter body with modeled travel
    # and coordinate collaborators. The unified energy architecture must
    # preserve the configured jerk values, including after recalculation.
    derived = body(printer, "void Printer::updateDerivedParameter()")
    ack = body(serial, "struct PendingAck") + ";"
    caps = "\n".join((
        "struct UsbSerial {",
        line(read("UsbSerial.h"), "static constexpr uint8_t receiveBufferSize"),
        line(read("UsbSerial.h"), "static constexpr uint8_t receiveCapacity"),
        "static bool tryWriteSpan(const char* p,uint8_t n) { output.append(p,n); return true; } };",
        "struct MoveQueue {" + line(read("MoveQueue.h"), "static constexpr uint8_t capacity") + "};",
        "struct GCodeInput {" + line(read("GCodeInput.h"), "static constexpr uint32_t keepAliveIntervalMs") + "};",
    ))
    prefix = r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <iostream>
#include <string>
#define __AVR_ATmega2560__ 1
#ifdef TEST_HOTEND0_CUTOFF
#include "Configuration.h"
#if MOTHERBOARD == DEVICE_TYPE_RF1000
#include "RF1000.h"
#else
#include "RF2000.h"
#endif
constexpr HotendProfile withTestCutoff(HotendProfile p, uint16_t cutoff) {
    return {cutoff,p.pidDriveMax,p.pidDriveMin,p.pidPGain,p.pidIGain,p.pidDGain,p.pidMax};
}
constexpr HotendProfile testHotend0=withTestCutoff(DEFAULT_HOTEND_PROFILE,TEST_HOTEND0_CUTOFF);
constexpr HotendProfile testHotend1=withTestCutoff(DEFAULT_HOTEND_PROFILE,TEST_HOTEND1_CUTOFF);
#define EXT0_HOTEND_PROFILE testHotend0
#define EXT1_HOTEND_PROFILE testHotend1
#endif
#include "BoardConfiguration.h"
#include "PrintJob.h"
#include "MachineInactivity.h"
#include "BedTemperatureLimit.h"
#include "DecimalDigits.h"
using std::isnan;
using std::isinf;
using fast8_t = uint8_t;
static std::string output;
struct HAL {
    static uint32_t timeInMilliseconds() { return 100; }
    static char readFlashByte(const char* p) { return *p; }
    static void serialWriteByte(char c) { output += c; }
};
#define PROGMEM
#define FSTRINGPARAM(name) const char* name
#define FSTRINGVAR(name) static const char name[];
#define FSTRINGVALUE(name, value) const char name[] = value;
#define PSTR(value) value
#define INLINE inline
#define LOW 0
struct InterruptProtectedBlock { InterruptProtectedBlock() {} ~InterruptProtectedBlock() {} };
static unsigned reads = 0;
static int readPin(int pin) { ++reads; return pin == X_MIN_PIN
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    || pin == Z_MAX_PIN
#endif
    ? LOW : 1; }
namespace Gpio {
template<int Number> struct Pin {
    static bool read() { return readPin(Number); }
};
}
'''
    model = r'''
struct TemperatureController {
    uint8_t pwmIndex;
    const uint16_t heaterCutoffC;
    TemperatureController(uint8_t p,uint16_t c): pwmIndex(p),heaterCutoffC(c) {}
    void clearTargetTemperature() {}
    static BedTemperatureLimit bedLimit_;
    bool setBedEmergencyCutoff(uint8_t);
'''
    model2 = r'''
struct Tool { float maxEJerk,maxFeedrate,maxAcceleration; TemperatureController tempControl; };
static Tool extruder[] = {
    {EXT0_MAX_START_FEEDRATE,EXT0_MAX_FEEDRATE,EXT0_MAX_ACCELERATION,
        {0,EXT0_HOTEND_PROFILE.maxTemperatureC}},
#if NUM_EXTRUDER > 1
    {EXT1_MAX_START_FEEDRATE,EXT1_MAX_FEEDRATE,EXT1_MAX_ACCELERATION,
        {1,EXT1_HOTEND_PROFILE.maxTemperatureC}},
#endif
};
static TemperatureController heatedBedController(NUM_EXTRUDER,TemperatureController::BedAbsoluteCeilingC);
struct ZMotion {
    int32_t motorSteps_=100, maxSteps_=100, nominalSteps_=0;
    int32_t nominalSteps() const { return nominalSteps_; }
    void configureTravel(float, float) {}
'''
    model3 = r'''
};
struct XYMotion {
    struct Snapshot { int32_t x,y; };
    Snapshot nominalSnapshot() const { return {8,16}; }
    int32_t motorSteps(int axis) const { ++reads; return axis==Y_AXIS?100:0; }
};
struct MoveTarget {
    float work[3]={0.5f,-1.0f,0.0f};
    float workOffsetMM(uint8_t axis) const { assert(axis<3);return work[axis]; }
    float machineMM(uint8_t axis) const { assert(axis==E_AXIS);return 7.25f; }
};
struct Advance { bool drain() { return true; } void cancelDrain() {} };
struct Pause { bool isPaused() const { return false; } };
struct PrintLine {
    static bool queued;
    static bool hasLines() { return queued; }
    static bool directMoveActive() { return false; }
};
bool PrintLine::queued=false;
namespace RMath { using std::max; }
struct CartesianPlanner { void rescaleAxis(uint8_t, float, float) {} };
struct Printer {
    static float axisLengthMM_[3], maxAccelerationMMPerSquareSecond_[4],
        maxTravelAccelerationMMPerSquareSecond_[4], axisStepsPerMM_[4],
        axisMMPerSteps_[4], maxXYJerk_, maxZJerk_;
    static uint32_t maxPrintAccelerationStepsPerSquareSecond_[4],
        maxTravelAccelerationStepsPerSquareSecond_[4];
    static CartesianPlanner cartesianPlanner;
    static void updateXYTravelLimits() {}
    static bool blockAll, cmpPending;
    static PrintJob printJob;
    static MachineInactivity inactivity;
    static Advance extrusionOutput;
    static Pause pause;
    static XYMotion xyMotion;
    static ZMotion zMotion;
    static MoveTarget moveTarget;
    static float mmPerStep(uint8_t axis) { return axisMMPerSteps_[axis]; }
    static bool needsCMPwait() { return cmpPending; }
    static int32_t xyMaxSteps(int) { return 100; }
    static void showConfiguration();
    static void updateDerivedParameter();
'''
    model5 = r'''
};
float Printer::axisLengthMM_[3]={X_MAX_LENGTH_PRINT,Y_MAX_LENGTH,Z_MAX_LENGTH};
float Printer::maxAccelerationMMPerSquareSecond_[4]={
    MAX_ACCELERATION_UNITS_PER_SQ_SECOND_X,MAX_ACCELERATION_UNITS_PER_SQ_SECOND_Y,
    MAX_ACCELERATION_UNITS_PER_SQ_SECOND_Z};
float Printer::maxTravelAccelerationMMPerSquareSecond_[4]={
    MAX_TRAVEL_ACCELERATION_UNITS_PER_SQ_SECOND_X,MAX_TRAVEL_ACCELERATION_UNITS_PER_SQ_SECOND_Y,
    MAX_TRAVEL_ACCELERATION_UNITS_PER_SQ_SECOND_Z};
float Printer::axisStepsPerMM_[4]={XYAXIS_STEPS_PER_MM,XYAXIS_STEPS_PER_MM,ZAXIS_STEPS_PER_MM,1};
float Printer::axisMMPerSteps_[4]={1.0f/XYAXIS_STEPS_PER_MM,1.0f/XYAXIS_STEPS_PER_MM,1.0f/ZAXIS_STEPS_PER_MM,1};
uint32_t Printer::maxPrintAccelerationStepsPerSquareSecond_[4];
uint32_t Printer::maxTravelAccelerationStepsPerSquareSecond_[4];
CartesianPlanner Printer::cartesianPlanner;
float Printer::maxXYJerk_=MAX_JERK, Printer::maxZJerk_=MAX_ZJERK;
bool Printer::blockAll=false, Printer::cmpPending=false;
PrintJob Printer::printJob;
MachineInactivity Printer::inactivity;
Advance Printer::extrusionOutput;
Pause Printer::pause;
XYMotion Printer::xyMotion;
ZMotion Printer::zMotion;
MoveTarget Printer::moveTarget;
'''
    command_prefix = r'''
enum FirmwareState { Paused, Processing };
struct Commands {
'''
    model6 = r'''
    static bool waitForMotion(MotionWait,PauseWait);
    static void checkForPeriodicalActions(FirmwareState);
    static void printCurrentPosition();
};
static bool abortWait=false;
static unsigned pumps=0;
void Commands::checkForPeriodicalActions(FirmwareState state) {
    assert(state==Processing);
    assert(Printer::inactivity.waitActive());
    ++pumps;
    if (abortWait) {
        assert(Printer::printJob.beginStop());
        // Braking has not finished, so no separate stop-complete message yet.
    } else {
        PrintLine::queued=false;
        Printer::cmpPending=false;
    }
}
'''
    main = r'''
static void sendAck() {
    PendingAck ack;
    assert(ack.stage(1) && ack.service());
}
static void emit(const char* label) {
    std::cout << "[" << label << "]\n" << output;
    output.clear();
}
int main() {
    Printer::updateDerivedParameter();
    assert(output.empty()); // No obsolete jerk-normalization warning.
    for (uint8_t cutoff : {0,120,150}) {
        assert(heatedBedController.setBedEmergencyCutoff(cutoff));
        sendAck();
        GCodeCommands::reportConfiguration();
        emit(cutoff==0?"M360-uncommissioned":cutoff==120?"M360-120":"M360-150");
    }
    // Distinct live values (not changed macros) prove live report getters.
    Printer::axisLengthMM_[Z_AXIS]=123;
    Printer::maxXYJerk_=19;
    Printer::maxZJerk_=0.28f;
    Printer::maxAccelerationMMPerSquareSecond_[Y_AXIS]=800;
    Printer::updateDerivedParameter();
    assert(output.empty());
    extruder[0].maxFeedrate=31;
    sendAck();
    GCodeCommands::reportConfiguration();
    emit("M360-live");
    for (bool abort : {false,true}) {
        Printer::printJob=PrintJob{};
        Printer::printJob.admitPrintMotion();
        PrintLine::queued=true;
        Printer::cmpPending=true;
        abortWait=abort; pumps=0; reads=0;
        sendAck();
        GCodeCommands::reportEndstops();
        assert(pumps==1 && !Printer::inactivity.waitActive());
        assert(Printer::printJob.commandsBlocked()==abort);
        assert(PrintLine::queued==abort && Printer::cmpPending==abort);
        // The output comparison below proves no report after canceled wait.
        emit(abort?"M119-aborted":"M119-settled");
        if (!abort) assert(reads>0);
    }
#if POSITION_TEST
    // The actual M114 dispatch wrapper and Com formatter must report
    // nominal Z + work offset, irrespective of physical motor deviation.
    Printer::axisMMPerSteps_[X_AXIS]=0.125f;
    Printer::axisMMPerSteps_[Y_AXIS]=0.25f;
    Printer::axisMMPerSteps_[Z_AXIS]=0.0625f;
    unsigned cases=0;
    for(int32_t nominal : {-32,0,160})
        for(int32_t deviation : {-8,0,4})
            for(float work : {-2.0f,0.0f,3.0f}) {
                Printer::zMotion.nominalSteps_=nominal;
                Printer::zMotion.motorSteps_=nominal+deviation;
                Printer::moveTarget.work[Z_AXIS]=work;
                sendAck();
                GCodeCommands::reportPosition();
                char want[96];
                std::snprintf(want,sizeof(want),"ok 1\r\nX:1.50 Y:3.00 Z:%.2f E:7.25\r\n",
                              double(float(nominal)/16.0f+work));
                assert(output==want);
                assert(Printer::zMotion.nominalSteps_==nominal && Printer::zMotion.motorSteps_==nominal+deviation);
                output.clear();++cases;
            }
    assert(cases==27);
#endif
}
'''
    return "\n".join((f"#define POSITION_TEST {int(position_test)}",prefix,header,constants,methods,caps,ack,model,thermal,"};",
        line(tc,"BedTemperatureLimit TemperatureController::bedLimit_"),
        body(tc,"bool TemperatureController::setBedEmergencyCutoff("),
        lighting,model2,zpred,model3,getters,endstops,model5,derived,
        command_prefix,line(ch,"enum class MotionWait"),line(ch,"enum class PauseWait"),model6,
        body(commands,"void MachineInactivity::WaitOwner::admit()"),
        body(commands,"MachineInactivity::WaitOwner::~WaitOwner()"),
        body(commands,"bool Commands::waitForMotion("),report,position,
        "namespace GCodeCommands {",body(system,"void reportConfiguration()"),
        body(system,"void reportPosition()") if position_test else "",
        body(system,"void reportEndstops()"),"}",main))

def expected(board, count, geometry, lights, cutoff, live, baseline, hotend_targets):
    x,y,z = geometry
    if live:
        z = 123
    pairs = [
        ("Baudrate","250000"),("InputBuffer","127"),("NumExtruder",str(count)),
        ("MixingExtruder","0"),("HeatedBed","1"),("Fan","1"),("Fan2","0"),
        ("LCD","0" if baseline else "1"),("SoftwarePowerSwitch","0"),
        ("XHomeDir","-1"),("YHomeDir","-1"),("ZHomeDir","-1"),
        ("XHomePos","0.00"),("YHomePos","0.00"),("ZHomePos","0.00"),
        ("SupportG10G11","0"),("SupportLocalFilamentchange","0"),
        ("CaseLights",str(int(lights and not baseline))),("EEPROM","1"),
        ("PrintlineCache","40"),("JerkXY","19.00" if live else "13.00"),
        ("JerkZ","0.28" if live else "0.30"),("KeepAliveInterval","2000"),
        ("XMin","0"),("YMin","0"),("ZMin","0"),
        ("XMax",f"{x:.2f}"),("YMax",f"{y:.2f}"),("ZMax",f"{z:.2f}"),
        ("XSize",f"{x:.2f}"),("YSize",f"{y:.2f}"),("ZSize",f"{z:.2f}"),
        ("XPrintAccel","1500.00"),("YPrintAccel","800.00" if live else "1500.00"),
        ("ZPrintAccel","100.00"),("XTravelAccel","1500.00"),
        ("YTravelAccel","1500.00"),("ZTravelAccel","100.00"),
        ("PrinterType","Cartesian"),("MaxBedTemp",str(180 if baseline else max(0,cutoff-10))),
    ]
    for i in range(1,count+1):
        for key,value in (("Jerk","12.00"),("MaxSpeed","31.00" if live and i==1 else "25.00"),
                          ("Acceleration","6000.00"),("MaxTemp",str(275 if baseline else hotend_targets[i-1]))):
            pairs.append((f"Extr.{i}:{key}",value))
    return "ok 1\r\n" + "".join(f"Config:{key}:{value}\r\n" for key,value in pairs)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=ROOT/"Repetier")
    parser.add_argument("--baseline",action="store_true",
                        help="verify pre-host-fix output on the unified energy source (legacy floor witness stays pinned in the original audit)")
    args=parser.parse_args()
    with TemporaryDirectory(prefix="rfx-host-messages-") as directory:
        build=Path(directory)
        cpp=build/"replay.cpp"
        cpp.write_text(generated(args.source,position_test=not args.baseline),encoding="utf-8")
        cases = [(board,flags,count,geometry,lights,(270,)*count)
                 for board,flags,count,geometry,lights in BOARDS]
        if not args.baseline:
            # Independent expected capability values. Keep every other byte
            # of the full M360 transcript, and the M119/M114 assertions.
            for name,c0,c1,targets in (("mixed-low-E0",245,275,(240,270)),
                                       ("mixed-low-E1",275,245,(270,240)),
                                       ("higher-profile",290,290,(285,285))):
                board,flags,count,geometry,lights=BOARDS[1]
                cases.append((board+"-"+name,flags+[f"-DTEST_HOTEND0_CUTOFF={c0}",
                              f"-DTEST_HOTEND1_CUTOFF={c1}"],count,geometry,lights,targets))
        for board,flags,count,geometry,lights,hotend_targets in cases:
            exe=build/board
            subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror",
                            "-I",str(args.source),*flags,str(cpp),"-o",str(exe)],check=True)
            data=subprocess.check_output([str(exe)],timeout=10).decode("ascii")
            sections=dict(re.findall(r'^\[([^\]]+)\]\n(.*?)(?=^\[|\Z)',data,re.M|re.S))
            assert len(sections)==6,repr(data)
            for label,cutoff,live in (("M360-uncommissioned",0,False),("M360-120",120,False),
                                     ("M360-150",150,False),("M360-live",150,True)):
                want=expected(board,count,geometry,lights,cutoff,live,args.baseline,hotend_targets)
                assert sections[label]==want,(board,label,repr(sections[label]),repr(want))
            line360="ok 1\r\n"
            endstop="x_min:H soft_x_max:L y_min:L soft_y_max:H z_min:L "
            endstop+=("soft_" if board.startswith("RF1000") else "")+"z_max:H \r\n"
            assert sections["M119-settled"]==line360+endstop,(board,sections["M119-settled"])
            assert sections["M119-aborted"]==line360+(endstop if args.baseline else ""),(
                board,sections["M119-aborted"])
            print(board, "PASS (pre-fix witness)" if args.baseline else "PASS (including 27 M114 position cases)")
            print(data,end="")
if __name__=="__main__":
    main()
