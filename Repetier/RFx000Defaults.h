/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

#pragma once

// Factory defaults common to RF1000, RF2000 and RF2000v2.
// Include after the model establishes NUM_EXTRUDER and its mechanical limits.
// Keep independent axis and tool settings independent.

static_assert(NUM_EXTRUDER == 1 || NUM_EXTRUDER == 2,
              "RFx000 firmware supports one or two extruders");

// Shared drive geometry. EEPROM calibration may override steps/mm.
#define XAXIS_STEPS_PER_MM float(4.761875 * (float)RF_MICRO_STEPS_XY)
#define YAXIS_STEPS_PER_MM float(4.761875 * (float)RF_MICRO_STEPS_XY)
#define ZAXIS_STEPS_PER_MM float(80 * fixedZMicrosteps)

// Extruder 0 is the tool-coordinate origin.
#define EXT0_X_OFFSET_MM 0.0f
#define EXT0_Y_OFFSET_MM 0.0f

// Extruder 0: direction, active-high enable, and factory motion defaults.
// Feedrates are in mm/s, acceleration in mm/s². EEPROM can override
// the motion settings and linear advance. Start at 20 ms until calibrated
// for the filament and feed system. A saved 0 keeps linear advance off.
// Cooler speed uses the 0–255 PWM scale.
#define EXT0_INVERSE false
#define EXT0_ENABLE_ON true
#define EXT0_MAX_FEEDRATE 25
#define EXT0_MAX_START_FEEDRATE 12
#define EXT0_MAX_ACCELERATION 6000
#define EXT0_ADVANCE_L 20.0f
#define EXT0_EXTRUDER_COOLER_SPEED 255

#if NUM_EXTRUDER == 2
// Extruder 1: the corresponding independent tool defaults.
#define EXT1_INVERSE true
#define EXT1_ENABLE_ON true
#define EXT1_MAX_FEEDRATE 25
#define EXT1_MAX_START_FEEDRATE 12
#define EXT1_MAX_ACCELERATION 6000
#define EXT1_ADVANCE_L 20.0f
#define EXT1_EXTRUDER_COOLER_SPEED 255
#endif // NUM_EXTRUDER == 2

// Heated-bed factory limits, sensor type and PID integral/output PWM bounds.
// The model files retain their individual PID gains and sensor offsets.
#define HEATED_BED_SENSOR_TYPE 3
#define HEATED_BED_PID_INTEGRAL_DRIVE_MAX 80
#define HEATED_BED_PID_INTEGRAL_DRIVE_MIN 5
#define HEATED_BED_PID_MAX 255

// Extreme temperatures used to detect defective thermistors (°C).
#define MIN_DEFECT_TEMPERATURE -10
#define MAX_DEFECT_TEMPERATURE 300

// Homing: back off in mm before the slower precision retest.
// Z retreat is derived from the model's permissible drive-over and hysteresis.
// The retest factors divide the respective homing speeds.
#define ENDSTOP_X_BACK_MOVE 5.0f
#define ENDSTOP_Y_BACK_MOVE 5.0f
#define ENDSTOP_Z_BACK_MOVE float(Z_ENDSTOP_MAX_HYSTERESIS + Z_ENDSTOP_DRIVE_OVER)
#define ENDSTOP_X_RETEST_REDUCTION_FACTOR 20
#define ENDSTOP_Y_RETEST_REDUCTION_FACTOR 20
#define ENDSTOP_Z_RETEST_REDUCTION_FACTOR 20

// Paused-extruder current also defines the minimum configured motor current.
#define MOTOR_CURRENT_MIN EXTRUDER_CURRENT_PAUSED

// Shared electrical enable levels and axis directions.
#define X_ENABLE_ON 1
#define Y_ENABLE_ON 1
#define Z_ENABLE_ON 1
#define INVERT_X_DIR true
#define INVERT_Y_DIR false
#define INVERT_Z_DIR false

// Low-occupancy motion-queue pacing (segments and CPU clocks).
#define MOVE_CACHE_LOW 10
#define LOW_TICKS_PER_MOVE 250000
