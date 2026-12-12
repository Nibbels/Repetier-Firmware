#!/usr/bin/env python3
"""Verify M115 identification and preprocessing independence of migrated constants.

Exercise actual reportFirmware, actual FSTRINGVALUE definitions and board headers.
The static check catches a conditional silently becoming zero when a numeric
macro is replaced by a C++ constant; it does not prescribe a blanket style.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"

def read(name):
    return (FW / name).read_text(encoding="utf-8")

def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]

def tokens(text):
    return set(re.findall(r"\b[A-Za-z_]\w*\b", text))

def without_comments_and_literals(text):
    pattern = r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    return re.sub(pattern, lambda m: " " + "\n" * m[0].count("\n"), text)

def preprocessing():
    names = {"X_AXIS", "Y_AXIS", "Z_AXIS", "E_AXIS", "MENU_MODE_PAUSED",
             "MENU_MODE_PRINTING",
             "fastApproachMm", "fastRetreatMm", "slowRetreatMm",
             "channelCount", "defaultLiftMm", "defaultIndex", "maxManualMicrometers",
             "guardedCalibrationNominalRate", "menuAutoReturnDelayMs", "heatBedScanStepMm"}
    for header in ("Ui.h", "Extruder.h"):
        names.update(re.findall(
            r"^constexpr int ((?:UI_ACTION_|UI_MENU_TYPE_|TEMPERATURE_CONTROLLER_FLAG_)\w+|UI_FLAG_SLOW_ACTION_RUNNING) = \d+;",
            read(header), re.M))
    names.update(re.findall(r"^constexpr int ((?:FLAG_|FOR_)\w+) = \w+;", read("Motion.h"), re.M))
    printer_private = section(read("Printer.h"), "class Printer {", "\npublic:")
    names.update(re.findall(r"^    static constexpr int (\w+Mask) = \d+;", printer_private, re.M))
    aliases, conditionals, stringized = {}, [], []
    retired = {"UI_TEXT_EXTRUDER1_ADD", "UI_TEXT_EXTRUDER1_REMOVED", "HEAT_BED_SCAN_DOWN_FAST_MM",
               "heatBedScanDownFastMm", "heatBedScanUpFastMm", "heatBedScanDownSlowMm",
               "DRV8711_NUM_CHANNELS", "defaultHeatBedScanLiftMm", "defaultZOffsetScanIndex",
               "maxManualZOffsetMicrometers", "heatBedScanMinStepMm",
               "XYZ_STEPPER_HIGH_DELAY", "XYZ_STEPPER_LOW_DELAY",
               "PRINTER_FLAG0_STEPPER_DISABLED", "PRINTER_FLAG0_LEGACY_SIMULATION_REJECTED", "PRINTER_FLAG0_TEMPSENSOR_DEFECT",
               "PRINTER_FLAG1_ALLSWITCHEDOFF", "PRINTER_FLAG1_UI_ERROR_MESSAGE",
               "PRINTER_FLAG3_X_HOMED", "PRINTER_FLAG3_Y_HOMED",
               "PRINTER_FLAG0_MANUAL_MOVE_MODE", "PRINTER_FLAG0_LARGE_MACHINE", "PRINTER_FLAG1_ANIMATION",
               "isLargeMachine", "setLargeMachine", "isAnimation", "setAnimation", "toggleAnimation",
               "isManualMoveMode", "setManualMoveMode", "EEPROM_DELAY",
               "EEPROM_OFFSET_SECTOR_FORMAT", "EEPROM_OFFSET_DIMENSION_X", "EEPROM_OFFSET_DIMENSION_Y",
               "EEPROM_OFFSET_MESH_START", "EEPROM_SECTOR_SIZE", "EEPROM_MAX_HEAT_BED_SECTORS",
               "EEPROM_OFFSET_HEADER_FORMAT", "EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MESH", "EEPROM_FORMAT",
               "COMPENSATION_MESH_SIZE", "TYPE_EEPROM_OFFSET_HEADER_FORMAT",
               "TYPE_EEPROM_OFFSET_BOARD_TYPE", "TYPE_EEPROM_FORMAT"}
    retired.update({"drv8711ModeValue_2_MicroSteps", "drv8711MicroSteps_2_ModeValue", "drv8711Init"})
    # Owner-private UI and DMS sampling constants must not become macros again.
    names.update({"statusPageRedrawMs", "keyDebounceMs", "keyFirstRepeatMs",
                  "keyRepeatReductionMs", "keyMinRepeatMs", "sampleIntervalMs",
                  "pauseSampleIntervalMs", "pauseSampleCount", "stopSampleIntervalMs", "stopSampleCount"})
    retired.update({"UI_PAGES_DURATION", "UI_KEY_BOUNCETIME", "UI_KEY_FIRST_REPEAT",
                    "UI_KEY_REDUCE_REPEAT", "UI_KEY_MIN_REPEAT", "SENSIBLE_PRESSURE_INTERVAL",
                    "EMERGENCY_PAUSE_INTERVAL", "EMERGENCY_PAUSE_CHECKS",
                    "EMERGENCY_STOP_INTERVAL", "EMERGENCY_STOP_CHECKS"})
    retired.update({"SECONDS_TO_TICKS", "LIMIT_INTERVAL", "MAX_RAM", "flag8_t", "ufast8_t", "prog_char",
                    "SPEED_MIN_MILLIS", "SPEED_MAX_MILLIS", "SPEED_MAGNIFICATION",
                    "OUT_P_I", "OUT_P_I_LN", "OUT_P_L", "OUT_P_L_LN", "OUT_P_F", "OUT_P_F_LN",
                    "OUT_P_FX", "OUT_P_FX_LN", "OUT_P", "OUT_P_LN", "OUT_ERROR_P", "OUT_ERROR_P_LN",
                    "OUT", "OUT_LN"})
    for path in sorted(FW.rglob("*")):
        if path.suffix not in (".h", ".hpp", ".cpp", ".c", ".S", ".ino", ".inc"):
            continue
        code = without_comments_and_literals(path.read_text(encoding="utf-8").replace("\\\n", " "))
        assert not tokens(code) & retired, (path, tokens(code) & retired)
        for line in code.splitlines():
            match = re.match(r"\s*#\s*define\s+(\w+)(.*)", line)
            if match:
                name, body = match.groups()
                aliases.setdefault(name, set()).update(tokens(body))
                # Only tokens adjacent to ## or following a stringizing #
                # are preprocessing operands; unrelated C++ expressions are not.
                pasted = set(re.findall(r"\b(\w+)\s*##|##\s*(\w+)\b", body))
                operands = {token for pair in pasted for token in pair if token}
                operands.update(re.findall(r"(?<!#)#(?!#)\s*(\w+)", body))
                if operands:
                    stringized.append((path, line, operands))
            elif re.match(r"\s*#\s*(?:if|elif|ifdef|ifndef)\b", line):
                conditionals.append((path, line, tokens(line)))
            for call in re.finditer(r"\b(?:xstr|str)\s*\(([^()]*)\)", line):
                stringized.append((path, line, tokens(call[1])))
    names.update(re.findall(r"^constexpr int (\w+)\{", read("Configuration.h"), re.M))
    # A conditional/stringizing consumer of an alias is just as unsafe as a
    # direct consumer of the migrated numeric macro.
    dependent = set(names)
    while True:
        new = {name for name, uses in aliases.items() if uses & dependent} - dependent
        if not new:
            break
        dependent.update(new)
    for path, line, used in conditionals + stringized:
        assert not used & dependent, (path, line, used & dependent)
    print(f"Typed constant preprocessing independence: {len(names)} C++ names, {len(conditionals)} conditional directives PASS")

def identification():
    com = read("Communication.cpp")
    report = read("GCodeSystem.cpp")
    dispatch = read("GCodeCommands.cpp")
    assert "case 115: return reportFirmware();" in dispatch
    # Extract the actual identity definition with its URL guard, and the
    # actual motor-current labels including the conditional E1 definition.
    # Do not depend on unrelated adjacent flash strings.
    firmware = re.search(
        r"^#ifndef FIRMWARE_URL\n.*?^FSTRINGVALUE\(Com::tFirmware,[^\n]*\)\n",
        com, re.M | re.S)[0]
    current = re.search(
        r"^FSTRINGVALUE\(Com::tEPRPrinter_STEPPER_X,.*?^#endif[^\n]*\n",
        com, re.M | re.S)[0]
    report = section(report, "void reportFirmware() {", "void setPanelMessage(")
    stub = r'''
#include <cassert>
#include <cstring>
#include <string>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "UiLang.h"
#include "ScanSettings.h"
#include "CalibrationScan.h"
#include "ZOffset.h"
#include "Drv8711.h"
static std::string output;
struct Com {
    static const char tFirmware[], tEPRPrinter_STEPPER_X[],
        tEPRPrinter_STEPPER_Y[], tEPRPrinter_STEPPER_Z[],
        tEPRPrinter_STEPPER_E0[], tEPRPrinter_STEPPER_E1[];
    static void printFLN(const char* text) { output = std::string(text) + "\r\n"; }
};
#define FSTRINGVALUE(name, value) const char name[] = value;
'''
    # Frozen independent value contract; aliases must evaluate to the same
    # int masks and owners, not merely have the same declaration spelling.
    flags = {
        "FLAG_WARMUP": 1, "FLAG_NOMINAL": 2, "FLAG_DECELERATING": 4,
        "FLAG_QUEUE_TASK": 8, "FLAG_ABORT_AT_ENDSTOPS": 16,
        "FLAG_GUARDED_STOP_MASK": 96, "FLAG_BLOCKED": 128,
        "FLAG_REPEAT": 32, "FLAG_REPEAT_DONE": 64,
        "FLAG_SCAN_PATH": 8, "FLAG_MECHANICAL_RETREAT": 128, "FLAG_SCAN_REFERENCE_REQUIRED": 2,
        "FLAG_JOIN_EXTRUDING": 8, "FLAG_JOIN_RETRACTING": 16,
        "FLAG_JOIN_STEP_PROFILE_READY": 1, "FLAG_JOIN_END_FIXED": 2, "FLAG_JOIN_START_FIXED": 4,
        "FLAG_JOIN_GRID": 64, "FLAG_JOIN_HOST": 128,
        "FOR_DIRECT": 0, "FOR_QUEUE": 1,
    }
    printer_flags = {
        "steppersDisabledMask": 1, "legacySimulationRejectedMask": 2,
        "tempSensorDefectMask": 4,
        "allSwitchedOffMask": 8, "uiErrorMessageMask": 16,
        "xHomedMask": 1, "yHomedMask": 2,
    }
    declarations = "\n".join(
        line for line in read("Motion.h").splitlines()
        if re.match(r"^constexpr int (?:FLAG_|FOR_)\w+ = ", line))
    assert set(re.findall(r"^constexpr int (\w+) = ", declarations, re.M)) == set(flags)
    printer = read("Printer.h")
    printer_private = section(printer, "class Printer {", "\npublic:")
    mask_declarations = re.findall(r"^    static constexpr int \w+Mask = \d+;", printer_private, re.M)
    assert len(mask_declarations) == len(printer_flags)
    assert set(re.findall(r"static constexpr int (\w+) = ", "\n".join(mask_declarations))) == set(printer_flags)
    assert set(re.findall(r"^\s*(?:static )?constexpr int (\w+Mask) = ", printer, re.M)) == set(printer_flags)
    stub += "\n" + declarations + "\n#include <type_traits>\n"
    stub += "\n".join(f'static_assert({name} == {value} && '
                      f'std::is_same<decltype({name}), const int>::value, "{name}");'
                      for name, value in flags.items()) + "\n"
    # Evaluate the real private declarations in class scope, not as globals.
    stub += "\nclass PrinterMaskContract {\n" + "\n".join(mask_declarations) + "\n"
    stub += "\n".join(f'    static_assert({name} == {value} && '
                      f'std::is_same<decltype({name}), const int>::value, "{name}");'
                      for name, value in printer_flags.items()) + "\n};\n"
    main = r'''
int main() {
    // Independent owner contract: development commits do not bump the version.
    assert(std::strcmp(REPETIER_VERSION, "2.04.00")==0);
    assert(std::strcmp(UI_VERSION_STRING, "V 2.04.00")==0);
    GCodeCommands::reportFirmware();
    const std::string expected = "FIRMWARE_NAME:Repetier_" REPETIER_VERSION
        " COMPILED:" __DATE__ " FIRMWARE_URL:" EXPECTED_URL
        " PROTOCOL_VERSION:1.0 MACHINE_TYPE:" EXPECTED_MODEL
        " EXTRUDER_COUNT:" EXPECTED_TOOLS " REPETIER_PROTOCOL:3\r\n";
    assert(output == expected);
    assert(std::strcmp(Com::tEPRPrinter_STEPPER_X, "X motor current [2A=126]")==0);
    assert(std::strcmp(Com::tEPRPrinter_STEPPER_Y, "Y motor current [2A=126]")==0);
    assert(std::strcmp(Com::tEPRPrinter_STEPPER_Z, "Z motor current [2A=126]")==0);
    assert(std::strcmp(Com::tEPRPrinter_STEPPER_E0, "E0 motor current [2A=126]")==0);
#if NUM_EXTRUDER > 1
    assert(std::strcmp(Com::tEPRPrinter_STEPPER_E1, "E1 motor current [2A=126]")==0);
#endif
    static_assert(X_AXIS == 0 && Y_AXIS == 1 && Z_AXIS == 2 && E_AXIS == 3, "axis indices");
    static_assert(MENU_MODE_PAUSED == 4 && MENU_MODE_PRINTING == 16, "menu IDs");
    static_assert(guardedCalibrationNominalRate == 5000 && guardedCalibrationNominalRate / 20 == 250,
                  "preserve nominal scan / homing repeatability requests");
    static_assert(ScanSettings::defaultLiftMm == 1.0f &&
                  ZOffsetScanPoint::defaultIndex == 5 &&
                  ZOffset::maxManualMicrometers == 10000 &&
                  Drv8711::channelCount == 5, "unchanged factory and manual limits");
    static_assert(sizeof("MicrostepsXY:") - 1 + 3 == 16, "minimum LCD width");
    assert(std::strcmp(UI_TEXT_MICRO_STEPS_XY, "MicrostepsXY:%Xx")==0);
    assert(std::strcmp(UI_TEXT_MICRO_STEPS_E, "Microsteps E:%XE")==0);
    assert(std::strcmp(UI_ACTION_TEXT_YES, "%mYYes")==0);
    assert(std::strcmp(UI_ACTION_TEXT_NO, "%mNNo")==0);
}
'''
    boards = (
        ("RF1000", "RF1000", 1, []),
        ("RF2000", "RF2000", 2, []),
        ("RF2000v2", "RF2000v2", 2, []),
        ("RF2000-X44", "RF2000", 1, ["-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]),
    )
    with TemporaryDirectory(prefix="rfx-identification-") as directory:
        work = Path(directory)
        cpp = work / "identity.cpp"
        cpp.write_text(stub + firmware + current + "\nnamespace GCodeCommands {\n" + report + "}\n" + main)
        for name, model, tools, extras in boards:
            urls = ("https://github.com/Nibbels/Repetier-Firmware",)
            if name == "RF1000":
                urls += ("https://example.invalid/custom-firmware",)
            for url in urls:
                flags = [f"-DMOTHERBOARD=DEVICE_TYPE_{model}", *extras,
                         f'-DEXPECTED_URL="{url}"', f'-DEXPECTED_MODEL="{model}"',
                         f'-DEXPECTED_TOOLS="{tools}"']
                if url != "https://github.com/Nibbels/Repetier-Firmware":
                    flags.append(f'-DFIRMWARE_URL="{url}"')
                exe = work / "identity"
                subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                                "-Wall", "-Wextra", "-Werror", "-I", str(FW),
                                *flags, str(cpp), "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True, timeout=10)
                print(f"{name}: M115 model, URL and EPR labels PASS ({url})")

if __name__ == "__main__":
    preprocessing()
    identification()
