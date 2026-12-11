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

// Keep this development start version until updating a published stable release.
#define REPETIER_VERSION "2.04.00"
#define UI_VERSION_STRING "V " REPETIER_VERSION


// ##########################################################################################
// ##    basic definitions
// ##########################################################################################

#define DEVICE_TYPE_RF1000 13
#define DEVICE_TYPE_RF2000 14
#define DEVICE_TYPE_RF2000v2 15

constexpr int X_AXIS = 0;
constexpr int Y_AXIS = 1;
constexpr int Z_AXIS = 2;
constexpr int E_AXIS = 3;

constexpr unsigned fixedZMicrosteps = 16;

// Nominal request shared by scan travel and M3028 guarded calibration.
// This is the historical 100+100 us request, not the STEP pulse width or a CPU limit.
// The actual planner, travel limits and guarded executor still own admission.
constexpr unsigned guardedCalibrationNominalRate = 5000;

