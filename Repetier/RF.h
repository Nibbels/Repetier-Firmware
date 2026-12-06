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
#include "Lighting.h"
#include "Drv8711.h"

// ##########################################################################################
// ##   X/Y/Z movements
// ##########################################################################################
// The planner retains the G-code target in MoveTarget and the rounded
// endpoint in CartesianPlanner. The executor advances nominal steps in XYMotion and
// zMotion.nominalSteps(). Each direct position tracks its own displacement.
// ZMotion also accounts for scan travel, applied correction and actual pulses.

// Factory scan margins in mm. X depends on the installed tool count.
constexpr int heatBedScanXStartMm = NUM_EXTRUDER == 2 ? 0 : 15;
constexpr int heatBedScanXEndMm = NUM_EXTRUDER == 2 ? 0 : 5;
constexpr int heatBedScanYStartMm = 30;
constexpr int heatBedScanYEndMm = 5;
// Fixed XY spacing for both scan traversal and working-mesh capacity.
constexpr int heatBedScanStepMm = 20;
// Factory scan span plus coordinate headers and both edge-padding cells.
#define COMPENSATION_MESH_MAX_X long((X_MAX_LENGTH_PRINT - heatBedScanXStartMm - heatBedScanXEndMm) / heatBedScanStepMm + 4)
#define COMPENSATION_MESH_MAX_Y long((Y_MAX_LENGTH - heatBedScanYStartMm - heatBedScanYEndMm) / heatBedScanStepMm + 4)
#define COMPENSATION_MESH_SIZE long(COMPENSATION_MESH_MAX_X * COMPENSATION_MESH_MAX_Y * 2 + EEPROM_OFFSET_MESH_START) // [bytes]


float scanStartLiftMm();
void setScanStartLiftMm(float liftMm);

extern void initRF(void);

extern void startHeatBedScan();
extern bool heatBedScanRunning();
extern bool isAnyScanRunning();
extern void discardScans();
extern void handleScanWorkTasks(bool tickDue);
void startZOScan(bool fromHost = false);
ZOffsetScanPoint zOffsetScanPoint();
void restoreZOffsetScanPoint(ZOffsetScanPoint point);

// Menüumschalter für Z-Step-Höhe

extern long getZMeshDepth_CurrentXY(void);

extern bool switchActiveHeatBed(char newActiveHeatBed);
uint8_t activeBedMeshSlot();
bool bedMeshAvailable();
long bedMeshHighestZSteps();
short bedMeshLowestZSteps();
long bedMeshFadeEndSteps();

extern short readAveragePressure(short* pnAveragePressure);


extern void recalculateZCompensation(void);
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

