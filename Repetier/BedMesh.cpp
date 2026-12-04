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

#include "Repetier.h"
#include "BedMesh.h"
#include "BedCompensation.h"
#include "GCodeInput.h"
#include "GCodeCommands.h"
#include "ScanProbe.h"
#include "ExternalEeprom.h"

#include "BedMeshState.h"

namespace {
WorkingBedMesh workingMesh{};
}

uint8_t activeBedMeshSlot() { return workingMesh.activeSlot(); }
bool bedMeshAvailable() { return workingMesh.available(); }
long bedMeshHighestZSteps() { return workingMesh.highestZSteps(); }
short bedMeshLowestZSteps() { return workingMesh.lowestZSteps(); }

#include "BedMeshInterpolation.h"

static long getZMeshDepth(long x, long y) { return workingMesh.depthAt(x, y); }

long getZMeshDepth_CurrentXY(void) {
    // We need the current queue steps here. No Direct, No Offsets.
    // We need to insert where the nozzle is, relative to 0 homing coordinates which are always min endstop because we dropped axis offsets.
    // Because our RF2000 Mesh is 180mm width. That is the center of the bed. left and right are spaces. -> Center buildarea starts at 0 gcode coordinates and thats what we want.
    int32_t x,y;
    {
        InterruptProtectedBlock lock;
        x=Printer::xyMotion.nominalSteps(X_AXIS);
        y=Printer::xyMotion.nominalSteps(Y_AXIS);
    }
    return getZMeshDepth(x,y);
}

long bedMeshFadeEndSteps() {
    const auto& layers = Printer::layers;
    return bedMeshAvailable()
        ? layers.fadeEndSteps(int32_t(bedMeshHighestZSteps()), bedMeshLowestZSteps())
        : layers.fadeStartSteps();
}

void recalculateZCompensation(void) {
    if (!Printer::zMotion.compensationEnabled()) return;
    BedCompensation::Result result{0, 0.0f};
    // A flat fallback also bypasses the measured mesh's Z-zero clearance.
    if (bedMeshAvailable()) {
        int32_t x,y,z;
        {
            InterruptProtectedBlock lock;
            x=Printer::xyMotion.nominalSteps(X_AXIS);
            y=Printer::xyMotion.nominalSteps(Y_AXIS);
            z=Printer::zMotion.nominalStepsLocked();
        }
        const auto& layers = Printer::layers;
        const BedCompensation::Geometry geometry{
            z,
            layers.fadeStartSteps(),
            layers.fadeEndSteps(int32_t(bedMeshHighestZSteps()), bedMeshLowestZSteps()),
            layers.previousLayerSteps(),
            layers.currentLayerSteps(),
            int32_t(bedMeshHighestZSteps()),
        };
        result = BedCompensation::calculate(geometry, [x,y] { return getZMeshDepth(x,y); });
    }
    result.zCorrectionSteps += Printer::zOffset.effectiveSteps();
    if (Printer::digitCompensation.digitZEnabled())
        result.zCorrectionSteps += BedCompensation::digitZSteps(Printer::digitCompensation.filteredDigits(), Printer::stepsPerMm(Z_AXIS));

    const auto ratio = ExtrusionCompensation::prepareRatio(result.extraExtrusionPerStep);
    // Finish quantization before disabling step interrupts.
    asm volatile("" : : "g"(ratio));
    InterruptProtectedBlock lock;
    // Recheck eligibility when publishing the coupled Z and ECMP targets.
    if (!Printer::zMotion.compensationEnabled()) return;
    Printer::zMotion.requestCorrection(result.zCorrectionSteps);
    Printer::extrusionCompensation.publishRatio(ratio);
}

void WorkingBedMesh::clearWorking() {
    memset(cells_, 0, sizeof(cells_));
    lastIndex_[X_AXIS] = lastIndex_[Y_AXIS] = 0;
    highestZSteps_ = 0;
    lowestZSteps_ = 0;
}

#include "BedMeshGrid.h"

#include "BedMeshStorage.h"

#include "BedMeshDiagnostics.h"

bool switchActiveHeatBed(char slot) { return workingMesh.selectSlot(slot); }

namespace BedMesh {

void restoreAtStartup(void (*progress)()) { workingMesh.restoreAtStartup(progress); }
void clearWorking() { workingMesh.clearWorking(); }
bool invalidateAllStored(void (*progress)()) { return workingMesh.invalidateAllStored(progress); }
bool reloadActive() { return workingMesh.reload(); }
void beginScanGrid() { workingMesh.beginScanGrid(); }
void recordScanColumn(uint8_t x, short positionMm) { workingMesh.recordScanColumn(x, positionMm); }
void recordScanPoint(uint8_t x, uint8_t y, short positionMm, short zSteps) {
    workingMesh.recordScanPoint(x, y, positionMm, zSteps);
}
uint8_t maxIndex(uint8_t axis) { return workingMesh.maxIndex(axis); }
short entry(uint8_t x, uint8_t y) { return workingMesh.entry(x, y); }
char prepareWorking() { return workingMesh.prepareGrid(); }
void updateExtents() { workingMesh.updateExtents(); }
bool saveScannedGrid() { return workingMesh.saveScannedGrid(); }
ZOffsetResult applyZOffset(long offset, long maximumHeight) {
    return workingMesh.applyZOffset(offset, maximumHeight);
}

} // namespace BedMesh

BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(long nZ, long maximumHeight) {
    BedMesh::ZOffsetResult result{};
    if (!available()) {
        result.overflow = true;
        return result;
    }
    result.overflow = !shiftFits(nZ);
    if (result.overflow)
        return result;
    const long top = long(highestZSteps_) + nZ;
    result.aboveZero = top > 0;
    result.tooHigh = top > maximumHeight;
    if (!result.tooHigh && nZ)
        shiftDepths(nZ);
    return result;
}

#include "BedMeshCommands.h"
