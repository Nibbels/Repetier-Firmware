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

// RF2000 and RF2000v2 share the configuration below. Select their factory
// differences here before deriving motion, heater and scan settings.
#if MOTHERBOARD == DEVICE_TYPE_RF2000v2
// Identity and Z endstop
#define UI_PRINTER_NAME "RF2000v2"
#define Z_ENDSTOP_DRIVE_OVER 3.0f
#define Z_ENDSTOP_MAX_HYSTERESIS 0.2f

// Travel limits in mm
#define X_MAX_LENGTH_DUAL 170
#define Y_MAX_LENGTH 290
#define Z_MAX_LENGTH 185

// Extruder and hotend
#define DEFAULT_HOTEND_PROFILE HotendProfiles::v3
#define EXT0_STEPS_PER_MM (8.0 * RF_MICRO_STEPS_E)
#define EXT1_STEPS_PER_MM (8.00 * RF_MICRO_STEPS_E)
#define DEFAULT_HOTEND_SENSOR_TYPE 13
#define EXT1_X_OFFSET_MM 33.6f
#define EXT1_Y_OFFSET_MM 0.0f

// Bed heater PID
#define HEATED_BED_PID_PGAIN 34.0
#define HEATED_BED_PID_IGAIN 0.015
#define HEATED_BED_PID_DGAIN 110.0

// Part fan frequency divisor and raw PWM range (1–255)
#define PART_FAN_DEFAULT_PWM_SPEED_DIVISOR 7
#define PART_FAN_PWM_MIN 90
#define PART_FAN_PWM_MAX 193
#else
// Identity and Z endstop
#define UI_PRINTER_NAME "RF2000"
#define Z_ENDSTOP_DRIVE_OVER 1.3f
#define Z_ENDSTOP_MAX_HYSTERESIS 0.1f

// Travel limits in mm
#define X_MAX_LENGTH_DUAL 180
#define Y_MAX_LENGTH 245
#define Z_MAX_LENGTH 200

// Extruder and hotend
#define DEFAULT_HOTEND_PROFILE HotendProfiles::v2
#define EXT0_STEPS_PER_MM (8.75 * RF_MICRO_STEPS_E)
#define EXT1_STEPS_PER_MM (8.75 * RF_MICRO_STEPS_E)
#define DEFAULT_HOTEND_SENSOR_TYPE 3
#define EXT1_X_OFFSET_MM 33.9f
#define EXT1_Y_OFFSET_MM 0.1f

// Bed heater PID
#define HEATED_BED_PID_PGAIN 53.74
#define HEATED_BED_PID_IGAIN 7.48
#define HEATED_BED_PID_DGAIN 96.52

// Part fan frequency divisor and raw PWM range (1–255)
#define PART_FAN_DEFAULT_PWM_SPEED_DIVISOR 3
#define PART_FAN_PWM_MIN 1
#define PART_FAN_PWM_MAX 160
#endif

#ifndef NUM_EXTRUDER
#define NUM_EXTRUDER 2 // 1 = Single, 2 = Dual
#endif

// Travel limits in mm. EEPROM can override the software limits.
#if NUM_EXTRUDER == 2
#define X_MAX_LENGTH_PRINT X_MAX_LENGTH_DUAL
#else
#define X_MAX_LENGTH_PRINT 230
#endif

// See the Z_ENDSTOP_DRIVE_OVER mechanical damage limits in RF1000.h.
// Temperature offsets at sensor readings of 60, 80, 100, 120, 140 and 160 °C.
#define SENSOR_TEMPERATURE_OFFSETS_C { -2, -4, -6, -8, -10, -10 }

// Sensor type at X35 (NTC 3950 100k by default).
#define RESERVE_ANALOG_SENSOR_TYPE 14

/** \brief Motor Current MAX setting */
#define MOTOR_CURRENT_MAX \
    { 145, 140, 120, 105, 105 } // Values 0-255 (126 = ~2A), order: driver 1 (x), driver 2 (y), driver 3 (z), driver 4 (extruder 1), driver 5 (extruder 2)

/** \brief Motor Current settings at start: Tweak with menu for better silence <-> stability
// The RF2000 has one more stepper and the same 8A-24V power supply as RF1000. We think that this is the reason for lower stepper currents set by conrad renkforce - but dont know.
// I increased MAX a little bit over stock settings, but decreased normal settings to fairly low power and noise. Take that into account when tuning in your steppers according your needs.
*/
#define MOTOR_CURRENT_NORMAL \
    { 110, 110, 105, 90, 90 }

// Default Z lift during print pause (mm).
#define DEFAULT_PAUSE_MM_Z_PRINT 30

// 24 V FET output defaults (1 = on, 0 = off).
#define FET1_DEFAULT_ON 0
#define FET2_DEFAULT_ON 0
// The case fan uses FET3 on X45. Its startup state is set by the fan configuration.
#define FET3_DEFAULT_ON 0

// Existing pin aliases (separate pin-identity cleanup).
/** \brief Analog input pin for measuring hotend temperature */
#define EXT0_TEMPSENSOR_PIN TEMP_0_PIN

/** \brief Which pin enables the heater */
#define EXT0_HEATER_PIN HEATER_0_PIN
#define EXT0_STEP_PIN E0_STEP_PIN
#define EXT0_DIR_PIN E0_DIR_PIN
#define EXT0_ENABLE_PIN E0_ENABLE_PIN
#if NUM_EXTRUDER == 2
/** \brief Analog input pin for measuring hotend temperature */
#define EXT1_TEMPSENSOR_PIN TEMP_1_PIN

/** \brief Which pin enables the heater */
#define EXT1_HEATER_PIN HEATER_1_PIN
#define EXT1_STEP_PIN E1_STEP_PIN
#define EXT1_DIR_PIN E1_DIR_PIN
#define EXT1_ENABLE_PIN E1_ENABLE_PIN
#endif

/** \brief Analog pin of analog sensor to read temperature of heated bed.  */
#define HEATED_BED_SENSOR_PIN TEMP_2_PIN

/** \brief Pin to enable heater for bed. */
#define HEATED_BED_HEATER_PIN HEATER_2_PIN

#include "RFx000Defaults.h"
