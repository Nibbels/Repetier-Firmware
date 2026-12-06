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

// RF-specific integration declarations, panel action IDs and accessory interfaces; not the owner of all RF services.

#pragma once

#include "HAL.h"
#include "GCode.h"
#include "QueueTask.h"

#include "CalibrationScan.h"
#include "ScanSettings.h"
#include "ScanGeometry.h"
#include "BedMesh.h"
#include "Lighting.h"
#include "Drv8711.h"

// ##########################################################################################
// ##   X/Y/Z movements
// ##########################################################################################
// The planner retains the G-code target in MoveTarget and the rounded
// endpoint in CartesianPlanner. The executor advances nominal steps in XYMotion and
// zMotion.nominalSteps(). Each direct position tracks its own displacement.
// ZMotion also accounts for scan travel, applied correction and actual pulses.

extern void initRF(void);

extern void loopFeatures(void);
void updateDigitCompensation(int16_t digits);
void handleStrainGaugeFeatures(millis_t now);
extern void outputObject(bool showerrors = true);

namespace AccessoryOutputs {
enum class Output : uint8_t {
    CaseLight, Mains, Fet1, Fet2,
#if FET3_IS_ACCESSORY
    Fet3,
#endif
};
// Keep EEPROM staging distinct from GPIO application; raw char values preserve the ABI.
char state(Output output);
void stage(Output output, char value);
void apply(Output output);
void set(Output output, char value);
void toggle(Output output);
void initializeBoardOutputs();
void cutForReset();
void initializeCaseLight();
} // namespace AccessoryOutputs

extern void queueTask(QueueTask task);

extern void cleanupEPositions(void);


extern unsigned char isMovingAllowed(const char* pszCommand, char outputLog = 1);
extern unsigned char isHomingAllowed(GCode* com, char outputLog = 1);

bool hardwareTypeMatches();
enum class StopReason : char { ZMin = 1, ZBlock = 2 };
void doEmergencyStop(StopReason reason);

