"""Private actual presentation/completion/Stop composition for selected P.

Finite guarded motor, GPIO, heater-admission and pending E-balance inputs;
no full scheduler, heated retract, FirstLayerTag or hardware claim. The RF1000
pin profile uses supplied diagnostic calibration (XY160/Z1280/E380 steps/mm),
Y244/Z200 mm travel, and a cold 20 C heater below the supplied 180 C retract
threshold. These are explicit fixture premises, not factory geometry.
"""
import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    standard = runpy.run_path(str(tests / "task0043-standard-selection.py"))
    epoch = runpy.run_path(str(tests / "task0043-selection-epoch.py"))
    cmp = runpy.run_path(str(tests / "task0043-cmp-selection.py"))
    job = runpy.run_path(str(tests / "task0043-job-boundary.py"))
    owners = runpy.run_path(str(tests / "task0043-epoch-owners.py"))
    replace, section = shared["replace"], shared["section"]
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    header = epoch["once_per_epoch"](
        standard["single_threshold_header"](read("SenseOffsetControl.h"), shared), replace)
    pieces = cmp["fragments"](fw, header, shared, True)
    # Observe calls to the selected boundary without changing its decision.
    pieces["SenseOffsetControl.h"] = replace(pieces["SenseOffsetControl.h"],
        "    void resetSelection() {\n", "    void resetSelection() {\n        ++selectionResets;\n")
    selected = job["selected_fragments"](
        job["owner_fragments"](fw, replace, section), fw, replace)
    pieces["PrintJob.h"] = selected["PrintJob.h"]
    pieces["job-owner.inc"] = selected["job.inc"]
    pieces["idle.inc"] = selected["idle.inc"]
    printer, printer_cpp, source_job = read("Printer.h"), read("Printer.cpp"), read("PrintJob.cpp")
    reference = owners["fragments"](fw)
    pieces["reference.inc"] = reference["xy-home.inc"] + reference["home-query.inc"]
    pieces["reference.inc"] += section(printer, "    static inline void setHomed(",
                                        "    static INLINE uint8_t isAllSwitchedOff()")
    pieces["reference.inc"] += section(printer, "    static INLINE void setXAxisSteps(",
                                        "    static INLINE const DirectPosition& directPosition(")
    pieces["reference.inc"] += section(printer, "    static inline int32_t softwareEndstopSteps(",
                                        "    static INLINE bool isMinEndstopHit(")
    pieces["reference.inc"] += section(printer, "    static bool toolHomingRequired()",
                                        "    static INLINE uint8_t activeMenuModes()")
    pieces["stepper-disable.inc"] = section(printer, "    static INLINE void disableXStepper()",
                                              "    /** \\brief Enable stepper motor for x direction.")
    pieces["stepper-disable.inc"] += section(printer, "    static INLINE bool areAllSteppersDisabled()",
                                               "    // Both causes are sticky")
    # Keep the already selected Stop hook and append the complete real tail.
    assert selected["stop.inc"].endswith("\n}\n")
    pieces["stop-full.inc"] = selected["stop.inc"][:-3] + section(
        printer_cpp, "\n    // Queue discard prevents any further nominal path steps.",
        "\n#define START_EXTRUDER_CONFIG")
    pieces["retract.inc"] = section(source_job, "// Physical presentation:",
                                      "void PrintJob::runCompletion(")
    run_start = source_job.index("void PrintJob::runCompletion(")
    pieces["presentation.inc"] = source_job[source_job.index("\nnamespace {", run_start):]
    pieces["wait.inc"] = section(read("Commands.cpp"), "void MachineInactivity::WaitOwner::admit()",
                                   "void Commands::printCurrentPosition()")
    pieces["cmp-wait.inc"] = section(printer_cpp, "bool Printer::needsCMPwait(",
                                       "// The thermal caller has already revoked heater duty")
    z_motion = read("ZMotion.cpp")
    pieces["z-correction.inc"] = section(z_motion, "void ZMotion::configureTravel(",
                                           "bool ZMotion::correctionDelaysQueue()")
    pieces["z-correction.inc"] += section(z_motion, "int32_t ZMotion::stepCorrection()",
                                            "bool ZMotion::balanceOpposingCorrection(")
    pieces["guarded-types.inc"] = section(read("Motion.h"), "enum class GuardedStop", "class PrintLine")
    pieces["extruder-disable.inc"] = section(read("Extruder.cpp"), "void Extruder::disableAllExtruders()",
                                               "Extruder* Extruder::current;")
    pieces["e-cleanup.inc"] = section(read("RF.cpp"), "void cleanupEPositions(",
                                       "unsigned char isMovingAllowed(")
    pieces["WobbleCorrection.h"] = replace(read("WobbleCorrection.h"), '#include "Constants.h"\n', "")

    # Reuse the narrow actual CMP fixture, not the broad shared pause replay.
    fixture = (tests / "task0043-cmp-selection.cpp").read_text().split("#ifdef TASK0043_SELECTED_CMP\n", 1)[0]
    fixture = replace(fixture, "#include <cassert>\n", "#include <cassert>\n#include <cmath>\nusing std::isfinite;\n")
    fixture = replace(fixture, "#define EMERGENCY_PAUSE_DIGITS_MAX 11000\n", """#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
#define X_ENABLE_PIN 5
#define Y_ENABLE_PIN 6
#define Z_ENABLE_PIN 7
#define X_ENABLE_ON true
#define Y_ENABLE_ON true
#define Z_ENABLE_ON true
#define FAN_BOARD_PIN -1
#define PREHEAT_A_HOTEND_C 180
#define TEMP_TOLERANCE 2
#define SCRIPT_RETRACT_MM 2
#define _BV(x) (1U << (x))
#define EXTRUDER_OCIE 1
static uint8_t EXTRUDER_TIMSK=0;
static unsigned selectionResets=0;
static bool directionPositive=false,stepHigh=false;
static unsigned correctionPulses=0;
static void recordEnable(unsigned,bool);
static void recordStatus(const char*);
#define UI_TEXT_STEPPER_DISABLED "steppers-disabled"
#define UI_TEXT_OUTPUTTING_OBJECT "outputting"
#define UI_TEXT_STOP_PRINT "stop"
#define UI_STATUS_UPD(text) recordStatus(text)
""")
    fixture = replace(fixture, "    static int read(){return 1;}\n    static void write(bool){}\n    static void low(){}\n    static void high(){}", """    static int read(){return PinNumber==Z_DIR_PIN?directionPositive:1;}
    static void write(bool value){if(PinNumber==Z_DIR_PIN)directionPositive=value;else recordEnable(PinNumber,value);}
    static void low(){assert(PinNumber==Z_STEP_PIN&&stepHigh);stepHigh=false;}
    static void high(){assert(PinNumber==Z_STEP_PIN&&!stepHigh);stepHigh=true;++correctionPulses;}""")
    fixture = replace(fixture, "    void unprotect(){interruptsEnabled=previous;}",
                      "    void unprotect(){interruptsEnabled=previous;}\n    void protect(){interruptsEnabled=false;}")
    fixture = replace(fixture, "#define NUM_EXTRUDER 2", "#define NUM_EXTRUDER 1")
    fixture = replace(fixture, "constexpr uint8_t Z_AXIS=2;", """constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
#include "XYMotion.h"
#include "CartesianPlanner.h"
#include "MoveTarget.h"
#include "WobbleCorrection.h"
#include "ExtrusionPlanner.h"
#include "ExtrusionOutput.h"
#include "MachineInactivity.h"
#include "MotorWake.h"
#include "IdleStatus.h"
#include "ManualMotion.h"
#include "guarded-types.inc"
MotorWake motorWake;
namespace EepromZones {bool machineSettingsReady(){return true;}}
namespace Commands {void printCurrentPosition();}
struct Extruder {
    struct Heater {
        int sensorType=1;float targetTemperatureC=0,currentTemperatureC=20;
        bool isSensorDefect()const{return false;}bool isSensorDecoupled()const{return false;}
        bool readingFresh(uint32_t)const{return true;}bool pidCalibrationValid()const{return true;}
        int maximumTargetC()const{return 260;}int effectiveCutoffC()const{return 260;}
    } tempControl;
    static Extruder* current;
    static bool allHeatersCalibrated(){return true;}
    static void setHeatedBedTemperature(int);
    static void setTemperatureForAllExtruders(int);
    static void disableAllExtruders();
};
namespace HAL {bool heaterLeaseFault(){return false;}uint32_t timeInMilliseconds();}
""")
    fixture = replace(fixture, "    bool allowsSenseOffsetLearning() const{return !paused;}", """    bool allowsSenseOffsetLearning() const{return !paused;}
    bool isPaused()const{return paused;}bool blocksCalibration()const{return paused;}
    void cancel(){assert(interruptsEnabled);paused=false;}
    void discardPendingExtrusion(int16_t discarded){assert(!interruptsEnabled&&!discarded);}""")
    fixture = replace(fixture, "float axisStepsPerMM_[3]={160,160,1280};", """float axisStepsPerMM_[4]={160,160,1280,380};
float axisMMPerSteps_[3]={1.0f/160,1.0f/160,1.0f/1280};
int32_t maxSoftEndstopSteps_[2]={32000,39040};
float maxFeedrate_[3]={150,150,9};
float axisMaxFeedrate(uint8_t axis){assert(axis<3);return maxFeedrate_[axis];}
XYMotion xyMotion;CartesianPlanner cartesianPlanner;MoveTarget moveTarget;
WobbleCorrection wobbleCorrection;ExtrusionPlanner extrusionPlanner;DirectPosition extruderDirect;
ExtrusionOutput extrusionOutput;MachineInactivity inactivity;IdleStatus idleStatus;
static constexpr uint8_t xHomedMask=1,yHomedMask=2,toolHomingShift=2,steppersDisabledMask=1;
static uint8_t xyReferenceFlags=0,flag0=0;
static bool movementUnlocked_=true;
static bool heatingDenied=false;
bool heatingInhibited(){return heatingDenied||printJob.emergencyLocked();}
bool panelJogActive(){return false;}
void invalidatePanelJog();
void offsetRelativeStepsCoordinates(int,int,int,int,DirectMoveMode){assert(false&&"cold retract must not move E");}
void stopForThermalFault(){assert(false);}
void stopPrint();void finishPrintStop();
struct Gauge {bool readDigits(uint32_t,int16_t&)const{assert(false&&"cold retract must short-circuit before DMS");return false;}} strainGauge;
struct Protection {struct Limits {bool exceededBy(int16_t)const{return false;}};Limits stopLimits()const{return {};}} pressureProtection;
""")
    fixture = replace(fixture, "bool areAxisHomed(){return zMotion.isHomed();} // XY held homed in this fixture\n", "")
    fixture = replace(fixture, "bool movementUnlocked(){return unlocked;}\n", "")
    fixture = replace(fixture, "float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return axisStepsPerMM_[axis];}",
                      "float stepsPerMm(uint8_t axis){assert(axis<4);return axisStepsPerMM_[axis];}")
    fixture = replace(fixture, "void disableCMPnow();void enableCMPnow();", "void disableCMPnow();void disableCMPnow(bool);bool needsCMPwait();void enableCMPnow();")
    fixture = replace(fixture, "// Actual homeZAxis prefix calls the real CMP transaction via setHomed.\n// XY admission and physical endstop motion are outside this replay.\nvoid setHomed(int8_t x,int8_t y,int8_t z){assert(x==-1&&y==-1&&z==0);zMotion.setHomed(false);disableCMPnow();}",
                      '#include "reference.inc"\n#include "stepper-disable.inc"')
    fixture = replace(fixture, 'namespace Printer {void beginZHome(){\n#include "home.inc"\n}}\n', "")
    fixture += '\n#include "task0043-cmp-presentation.inc"\n'

    with TemporaryDirectory(prefix="rfx-task0043-presentation-") as temp:
        build = Path(temp)
        (build / "presentation.cpp").write_text(fixture)
        variants = [("selected", dict(pieces), None)]
        zero = dict(pieces)
        zero["service.inc"] = replace(zero["service.inc"],
            "    if (!Printer::zMotion.compensationEnabled()) {\n",
            "    if (!Printer::zMotion.compensationEnabled()) {\n        controller.setThresholdDigits(0);\n")
        variants.append(("old-p-zero-effect", zero, "selected P survives actual presentation context"))
        rearm = dict(pieces)
        rearm["SenseOffsetControl.h"] = replace(rearm["SenseOffsetControl.h"],
            "    void suspendMeasurementLocked() {\n        revokePresetLocked();",
            "    void suspendMeasurementLocked() {\n        if (preset_ == PresetPhase::Applied) preset_ = PresetPhase::Idle;\n        revokePresetLocked();")
        variants.append(("context-rearm", rearm, "consumed presentation cleanup rearmed recognition"))
        for name, inputs, assertion in variants:
            for path, content in inputs.items():
                (build / path).write_text(content)
            exe = build / name
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(tests),
                            "-I", str(fw), str(build / "presentation.cpp"), "-o", str(exe)], check=True, cwd=build)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30, cwd=build)
            if assertion is None:
                assert result.returncode == 0, result.stderr
                print(result.stdout, end="")
            else:
                assert result.returncode == -signal.SIGABRT, (name, result.returncode, result.stderr)
                assert assertion in result.stderr, (name, result.stderr)
        print("Task0043 actual presentation negative controls: 2 compiled P-zero/recognition-rearm regressions rejected PASS")


if __name__ == "__main__":
    main()
