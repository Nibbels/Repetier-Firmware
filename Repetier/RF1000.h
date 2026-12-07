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

// RF1000 model-specific factory defaults; common values are included below.
#define UI_PRINTER_NAME "RF1000"

#ifndef NUM_EXTRUDER
#define NUM_EXTRUDER 1 // 1 = Single, 2 = Dual
#endif

/** \brief Specifies the maximal drive over millimeters which the z-endstop can bear without getting damaged or degraded */
/*
Known Limits for Z_ENDSTOP_DRIVE_OVER to avoid when extending value:
Z-EndStop button crash RF1000: ~ >0.8f
Z-EndStop optical button crash RF2000: ~ >1.3f
Crash with Einhausung/Plexiglas backside RFx000: ~ >5.0 .. 6.0f
Crash with backside metal RFx000: ~ >10.0..12.0f
Overflow in Z mesh: >12.7f
*/
#define Z_ENDSTOP_DRIVE_OVER 0.8f //mm
#define Z_ENDSTOP_MAX_HYSTERESIS 0.5f // mm

// Travel limits in mm. EEPROM can override the software limits.
#if NUM_EXTRUDER == 2
#define X_MAX_LENGTH_PRINT 180
#else
#define X_MAX_LENGTH_PRINT 245
#endif
#define Y_MAX_LENGTH 245
#define Z_MAX_LENGTH 195

// Hotend and extruder calibration.
#define DEFAULT_HOTEND_PROFILE HotendProfiles::v2
#define DEFAULT_HOTEND_SENSOR_TYPE 3
#define EXT0_STEPS_PER_MM (8.75 * RF_MICRO_STEPS_E)
#if NUM_EXTRUDER == 2
#define EXT1_X_OFFSET_MM 33.9f
#define EXT1_Y_OFFSET_MM 0.1f
#define EXT1_STEPS_PER_MM (8.75 * RF_MICRO_STEPS_E)
#endif

// Heated-bed PID gains and temperature offsets at 60, 80, 100, 120, 140, 160 °C.
#define HEATED_BED_PID_PGAIN 53.74
#define HEATED_BED_PID_IGAIN 7.48
#define HEATED_BED_PID_DGAIN 96.52
#define SENSOR_TEMPERATURE_OFFSETS_C { 0, 0, 0, 0, 0, 0 }

/** \brief Motor Current MAX setting */
#define MOTOR_CURRENT_MAX \
    { 150, 150, 126, 126, 126 } // Values 0-255 (126 = ~2A), order: driver 1 (x), driver 2 (y), driver 3 (z), driver 4 (extruder 1), driver 5 (reserved)

/** \brief Motor Current settings at start: Tweak with menu for better silence <-> stability
// The RF2000 has one more stepper and the same 8A-24V power supply as RF1000. We think that this is the reason for lower stepper currents set by conrad renkforce - but dont know.
// I increased MAX a little bit over stock settings, but decreased normal settings to fairly low power and noise. Take that into account when tuning in your steppers according your needs.
*/
#define MOTOR_CURRENT_NORMAL \
    { 110, 110, 105, 110, 110 }

// Part-fan carrier and raw PWM range.
/** Part fan PWM divider: 1, 2, 3 or 7; 0 = PDM. */
#define PART_FAN_DEFAULT_PWM_SPEED_DIVISOR 1
/** \brief the following values can be used in order to fine-tune the operating range of the cooler: */
#define PART_FAN_PWM_MIN 1   // raw duty at the smallest positive demand
#define PART_FAN_PWM_MAX 255 // raw duty at 100% demand

// Default Z lift during print pause (mm).
#define DEFAULT_PAUSE_MM_Z_PRINT 10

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
