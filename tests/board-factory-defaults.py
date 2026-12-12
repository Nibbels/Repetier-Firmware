#!/usr/bin/env python3
"""Check frozen non-pin factory defaults through actual BoardConfiguration.h."""
import os
from pathlib import Path
import re
import subprocess

FW = Path(__file__).resolve().parents[1] / "Repetier"

# Independent frozen macro replacement text from 525e7ddf790b0abc4d5d41780214fdf43d783179.
# Task0044 changes the factory Advance on each installed tool to 20 ms.
# Split the oracle into common, model-specific and tool-count-specific parts
# solely to avoid duplication in the fixture. The preprocessor sees the real
# firmware headers, not synthetic substitutes. Exact tokens preserve literal types.
COMMON = {
    "XAXIS_STEPS_PER_MM": "float(4.761875 * (float)RF_MICRO_STEPS_XY)",
    "YAXIS_STEPS_PER_MM": "float(4.761875 * (float)RF_MICRO_STEPS_XY)",
    "ZAXIS_STEPS_PER_MM": "float(80 * fixedZMicrosteps)",
    "EXT0_X_OFFSET_MM": "0.0f",
    "EXT0_Y_OFFSET_MM": "0.0f",
    "EXT0_INVERSE": "false",
    "EXT0_ENABLE_ON": "true",
    "EXT0_MAX_FEEDRATE": "25",
    "EXT0_MAX_START_FEEDRATE": "12",
    "EXT0_MAX_ACCELERATION": "6000",
    "EXT0_ADVANCE_L": "20.0f",
    "EXT0_EXTRUDER_COOLER_SPEED": "255",
    "HEATED_BED_SENSOR_TYPE": "3",
    "HEATED_BED_PID_INTEGRAL_DRIVE_MAX": "80",
    "HEATED_BED_PID_INTEGRAL_DRIVE_MIN": "5",
    "HEATED_BED_PID_MAX": "255",
    "MIN_DEFECT_TEMPERATURE": "-10",
    "MAX_DEFECT_TEMPERATURE": "300",
    "ENDSTOP_X_BACK_MOVE": "5.0f",
    "ENDSTOP_Y_BACK_MOVE": "5.0f",
    "ENDSTOP_Z_BACK_MOVE": "float(Z_ENDSTOP_MAX_HYSTERESIS + Z_ENDSTOP_DRIVE_OVER)",
    "ENDSTOP_X_RETEST_REDUCTION_FACTOR": "20",
    "ENDSTOP_Y_RETEST_REDUCTION_FACTOR": "20",
    "ENDSTOP_Z_RETEST_REDUCTION_FACTOR": "20",
    "MOTOR_CURRENT_MIN": "EXTRUDER_CURRENT_PAUSED",
    "X_ENABLE_ON": "1",
    "Y_ENABLE_ON": "1",
    "Z_ENABLE_ON": "1",
    "INVERT_X_DIR": "true",
    "INVERT_Y_DIR": "false",
    "INVERT_Z_DIR": "false",
    "MOVE_CACHE_LOW": "10",
    "LOW_TICKS_PER_MOVE": "250000"
}

MODEL = {
    "RF1000": {
        "UI_PRINTER_NAME": "\"RF1000\"",
        "Z_ENDSTOP_DRIVE_OVER": "0.8f",
        "DEFAULT_HOTEND_PROFILE": "HotendProfiles::v2",
        "DEFAULT_HOTEND_SENSOR_TYPE": "3",
        "Y_MAX_LENGTH": "245",
        "Z_MAX_LENGTH": "195",
        "EXT0_STEPS_PER_MM": "(8.75 * RF_MICRO_STEPS_E)",
        "HEATED_BED_PID_PGAIN": "53.74",
        "HEATED_BED_PID_IGAIN": "7.48",
        "HEATED_BED_PID_DGAIN": "96.52",
        "SENSOR_TEMPERATURE_OFFSETS_C": "{ 0, 0, 0, 0, 0, 0 }",
        "Z_ENDSTOP_MAX_HYSTERESIS": "0.5f",
        "MOTOR_CURRENT_MAX": "{ 150, 150, 126, 126, 126 }",
        "MOTOR_CURRENT_NORMAL": "{ 110, 110, 105, 110, 110 }",
        "PART_FAN_DEFAULT_PWM_SPEED_DIVISOR": "1",
        "PART_FAN_PWM_MIN": "1",
        "PART_FAN_PWM_MAX": "255",
        "DEFAULT_PAUSE_MM_Z_PRINT": "10"
    },
    "RF2000": {
        "UI_PRINTER_NAME": "\"RF2000\"",
        "Z_ENDSTOP_DRIVE_OVER": "1.3f",
        "Z_ENDSTOP_MAX_HYSTERESIS": "0.1f",
        "X_MAX_LENGTH_DUAL": "180",
        "Y_MAX_LENGTH": "245",
        "Z_MAX_LENGTH": "200",
        "DEFAULT_HOTEND_PROFILE": "HotendProfiles::v2",
        "EXT0_STEPS_PER_MM": "(8.75 * RF_MICRO_STEPS_E)",
        "EXT1_STEPS_PER_MM": "(8.75 * RF_MICRO_STEPS_E)",
        "DEFAULT_HOTEND_SENSOR_TYPE": "3",
        "EXT1_X_OFFSET_MM": "33.9f",
        "EXT1_Y_OFFSET_MM": "0.1f",
        "HEATED_BED_PID_PGAIN": "53.74",
        "HEATED_BED_PID_IGAIN": "7.48",
        "HEATED_BED_PID_DGAIN": "96.52",
        "PART_FAN_DEFAULT_PWM_SPEED_DIVISOR": "3",
        "PART_FAN_PWM_MIN": "1",
        "PART_FAN_PWM_MAX": "160",
        "SENSOR_TEMPERATURE_OFFSETS_C": "{ -2, -4, -6, -8, -10, -10 }",
        "RESERVE_ANALOG_SENSOR_TYPE": "14",
        "MOTOR_CURRENT_MAX": "{ 145, 140, 120, 105, 105 }",
        "MOTOR_CURRENT_NORMAL": "{ 110, 110, 105, 90, 90 }",
        "DEFAULT_PAUSE_MM_Z_PRINT": "30",
        "FET1_DEFAULT_ON": "0",
        "FET2_DEFAULT_ON": "0",
        "FET3_DEFAULT_ON": "0"
    },
    "RF2000v2": {
        "UI_PRINTER_NAME": "\"RF2000v2\"",
        "Z_ENDSTOP_DRIVE_OVER": "3.0f",
        "Z_ENDSTOP_MAX_HYSTERESIS": "0.2f",
        "X_MAX_LENGTH_DUAL": "170",
        "Y_MAX_LENGTH": "290",
        "Z_MAX_LENGTH": "185",
        "DEFAULT_HOTEND_PROFILE": "HotendProfiles::v3",
        "EXT0_STEPS_PER_MM": "(8.0 * RF_MICRO_STEPS_E)",
        "EXT1_STEPS_PER_MM": "(8.00 * RF_MICRO_STEPS_E)",
        "DEFAULT_HOTEND_SENSOR_TYPE": "13",
        "EXT1_X_OFFSET_MM": "33.6f",
        "EXT1_Y_OFFSET_MM": "0.0f",
        "HEATED_BED_PID_PGAIN": "34.0",
        "HEATED_BED_PID_IGAIN": "0.015",
        "HEATED_BED_PID_DGAIN": "110.0",
        "PART_FAN_DEFAULT_PWM_SPEED_DIVISOR": "7",
        "PART_FAN_PWM_MIN": "90",
        "PART_FAN_PWM_MAX": "193",
        "SENSOR_TEMPERATURE_OFFSETS_C": "{ -2, -4, -6, -8, -10, -10 }",
        "RESERVE_ANALOG_SENSOR_TYPE": "14",
        "MOTOR_CURRENT_MAX": "{ 145, 140, 120, 105, 105 }",
        "MOTOR_CURRENT_NORMAL": "{ 110, 110, 105, 90, 90 }",
        "DEFAULT_PAUSE_MM_Z_PRINT": "30",
        "FET1_DEFAULT_ON": "0",
        "FET2_DEFAULT_ON": "0",
        "FET3_DEFAULT_ON": "0"
    }
}

TOOLS = {
    "RF1000:1": {
        "NUM_EXTRUDER": "1",
        "X_MAX_LENGTH_PRINT": "245"
    },
    "RF1000:2": {
        "NUM_EXTRUDER": "2",
        "X_MAX_LENGTH_PRINT": "180",
        "EXT1_X_OFFSET_MM": "33.9f",
        "EXT1_Y_OFFSET_MM": "0.1f",
        "EXT1_STEPS_PER_MM": "(8.75 * RF_MICRO_STEPS_E)",
        "EXT1_INVERSE": "true",
        "EXT1_ENABLE_ON": "true",
        "EXT1_MAX_FEEDRATE": "25",
        "EXT1_MAX_START_FEEDRATE": "12",
        "EXT1_MAX_ACCELERATION": "6000",
        "EXT1_ADVANCE_L": "20.0f",
        "EXT1_EXTRUDER_COOLER_SPEED": "255"
    },
    "RF2000:1": {
        "NUM_EXTRUDER": "1",
        "X_MAX_LENGTH_PRINT": "230"
    },
    "RF2000:2": {
        "NUM_EXTRUDER": "2",
        "X_MAX_LENGTH_PRINT": "X_MAX_LENGTH_DUAL",
        "EXT1_INVERSE": "true",
        "EXT1_ENABLE_ON": "true",
        "EXT1_MAX_FEEDRATE": "25",
        "EXT1_MAX_START_FEEDRATE": "12",
        "EXT1_MAX_ACCELERATION": "6000",
        "EXT1_ADVANCE_L": "20.0f",
        "EXT1_EXTRUDER_COOLER_SPEED": "255"
    },
    "RF2000v2:1": {
        "NUM_EXTRUDER": "1",
        "X_MAX_LENGTH_PRINT": "230"
    },
    "RF2000v2:2": {
        "NUM_EXTRUDER": "2",
        "X_MAX_LENGTH_PRINT": "X_MAX_LENGTH_DUAL",
        "EXT1_INVERSE": "true",
        "EXT1_ENABLE_ON": "true",
        "EXT1_MAX_FEEDRATE": "25",
        "EXT1_MAX_START_FEEDRATE": "12",
        "EXT1_MAX_ACCELERATION": "6000",
        "EXT1_ADVANCE_L": "20.0f",
        "EXT1_EXTRUDER_COOLER_SPEED": "255"
    }
}

def main():
    variants = (
        ("RF1000", 1, []),
        ("RF1000", 2, ["-DNUM_EXTRUDER=2"]),
        ("RF2000", 2, []),
        ("RF2000", 1, ["-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]),
        ("RF2000v2", 2, []),
        ("RF2000v2", 1, ["-DNUM_EXTRUDER=1"]),
    )
    known = set(COMMON)
    for group in (*MODEL.values(), *TOOLS.values()):
        known.update(group)
    source = '#define __AVR_ATmega2560__ 1\n#include "BoardConfiguration.h"\n'
    for model, tools, extras in variants:
        flags = [os.environ.get("CXX", "c++"), "-std=c++11", "-I", str(FW),
                 "-DMOTHERBOARD=DEVICE_TYPE_" + model, *extras, "-x", "c++"]
        result = subprocess.run([*flags, "-E", "-dM", "-"], input=source, text=True,
                                stdout=subprocess.PIPE, check=True).stdout
        actual = {name: " ".join(value.split())
                  for name, value in re.findall(r"^#define (\w+) (.+)$", result, re.M)
                  if name in known}
        expected = {**COMMON, **MODEL[model], **TOOLS[f"{model}:{tools}"]}
        differences = {k: (expected.get(k), actual.get(k))
                       for k in known if expected.get(k) != actual.get(k)}
        assert not differences, (model, tools, differences)
        subprocess.run([*flags, "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-"],
                       input=source, text=True, check=True)
        print(f"{model} / {tools} tool(s): {len(expected)} exact factory definitions PASS")

if __name__ == "__main__":
    main()
