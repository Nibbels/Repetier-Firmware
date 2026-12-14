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

// Semantic internal EEPROM owner. Physical addresses and field widths
// reside exclusively in EepromZoneLayout.h; the lower bank is unowned.
#include <stdint.h>
#include "Drv8711.h"
struct GCode;

class EEPROM {
public:
    static void init();
    // Settings recovery and local heater commissioning.
    static bool settingsReady();
    static bool recoveryPending();
    static bool acknowledgeRecovery();
    static bool commissionBedCutoff(uint8_t cutoff);
    static void showRecovery(bool explicitCheck=false);
    // Static near-flash text; dialog admission compares pointer identity.
    static const char* recoveryDialogTag();
    // Persist selected pressure limits, preserving the unselected saved
    // value (not necessarily the temporary live stop band).
    static bool storePressureLimits(bool stop, int32_t minimum, int32_t maximum, bool saveMinimum, bool saveMaximum);
    static void storeDriveLimit(uint8_t heater, bool maximum, uint8_t value);
    // Semantic persistence entrypoints. Callers never choose addresses.
    static void storeCaseLight(bool on);
    static void storeFet(uint8_t channel,bool on);
    static void storeCaseFanMode(uint8_t mode);
    static void storeScanPoint(uint8_t x,uint8_t y,bool saveX,bool saveY);
    static void storeFanDivisor(uint8_t divisor);
    static void storeFanDuty(bool maximum,uint8_t duty);
#if NUM_EXTRUDER > 1
    static void storeSecondaryToolOffset(bool yAxis, float value);
#endif
    static bool storeInactivity(bool motor,uint8_t quanta);
    static void storeScanLift(float lift);
    static void storeWobblePhase(int8_t phase);
    static void storeWobbleAmplitude(uint8_t component,int16_t amplitude);
    static bool storeMotorCurrent(uint8_t axis,uint8_t current);
    static void storeAxisAcceleration(uint8_t axis,bool travel,float acceleration);
    static void storeAxisJerk(bool z,float jerk);
    static void storeAxisFeedrate(uint8_t axis,bool homing,float feedrate);
    enum class ToolMotionSetting : uint8_t { Steps, Advance, Acceleration, Feedrate, Jerk };
    static constexpr float MaxToolFeedrate = 99.99999f;
    // Caller drains AllOutputs and excludes reentrant panel actions.
    // Validate and commit the complete stored block before field-only live publication.
    static bool storeToolMotion(uint8_t tool,ToolMotionSetting setting,float value);
    static void meshTransferFault();
    // Keep an admitted EEPROM frame intact through STOP on UART loss.
    static bool serviceMeshIO(bool frameActive = false);
    static void storeSenseOffsetSettings(int16_t digits, int16_t micrometers, bool saveDigits, bool saveMaximum);
    static bool storeMicrostepConfiguration(Drv8711::MicrostepGroup group, Drv8711::MicrostepMode mode);
    static void storePreheatProfiles();
    static bool storePidCalibration(uint8_t heater);
    static bool restoreEEPROMSettingsFromConfiguration();
    static void writeSettings();
    // Keep M206's EEPROM buffers out of the shared M-code dispatcher
    // stack frame, including the print completion path through M3079.
    static __attribute__((noinline)) bool update(GCode* com);
}; // EEPROM

