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
bool bedMeshHasUnsavedChanges() { return workingMesh.hasUnsavedChanges(); }
long bedMeshHighestZSteps() { return workingMesh.highestZSteps(); }
short bedMeshLowestZSteps() { return workingMesh.lowestZSteps(); }
void invalidateBedMeshForReload() { workingMesh.invalidateForReload(); }

#include "BedMeshInterpolation.h"

static long getZMeshDepth(long x, long y) { return workingMesh.depthAt(x, y); }

static __attribute__((noinline)) void discardMeshOffsetTransfer() {
    Printer::zOffset.discardMeshTransfer(Printer::stepsPerMm(Z_AXIS));
}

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
    BedCompensation::Result result{0, 0.0f};
    if (Printer::zMotion.compensationEnabled() && bedMeshAvailable()) {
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
        result.zCorrectionSteps += Printer::zOffset.effectiveSteps();
        if (Printer::digitCompensation.digitZEnabled())
            result.zCorrectionSteps += BedCompensation::digitZSteps(Printer::digitCompensation.filteredDigits(), Printer::stepsPerMm(Z_AXIS));
    }

    const auto ratio = ExtrusionCompensation::prepareRatio(result.extraExtrusionPerStep);
    // Finish quantization before disabling step interrupts.
    asm volatile("" : : "g"(ratio));
    InterruptProtectedBlock lock;
    // A queued M3000 may have run during interpolation.
    if (!Printer::zMotion.compensationEnabled()) return;
    Printer::zMotion.requestCorrection(result.zCorrectionSteps);
    Printer::extrusionCompensation.publishRatio(ratio);
}

void WorkingBedMesh::clearWorking() {
    discardMeshOffsetTransfer();
    memset(cells_, 0, sizeof(cells_));
    lastIndex_[X_AXIS] = lastIndex_[Y_AXIS] = 0;
    highestZSteps_ = 0;
    lowestZSteps_ = 0;
    dirty_ = 0;
}

#include "BedMeshGrid.h"

#include "BedMeshStorage.h"

#include "BedMeshDiagnostics.h"

bool saveActiveBedMesh() { return workingMesh.saveSlot(workingMesh.activeSlot()); }
bool switchActiveHeatBed(char slot) { return workingMesh.selectSlot(slot); }
void prepareZCompensation() { workingMesh.prepareForUse(); }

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
void report(char format) { workingMesh.report(format); }
bool applyThermalOffset(long zSteps) { return workingMesh.alignThermalDepth(zSteps); }
bool saveScannedGrid() { return workingMesh.saveScannedGrid(); }
ZOffsetResult applyZOffset(long offset, long maximumHeight) {
    return workingMesh.applyZOffset(offset, maximumHeight);
}
void finishZOffset() { workingMesh.finishZOffset(); }

} // namespace BedMesh

BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(long nZ, long maximumHeight) {
    BedMesh::ZOffsetResult result{};
    // Uniform Z correction only. Preserve the measured shape.
    for (short x = 1; x <= lastIndex_[X_AXIS]; ++x) {
        for (short y = 1; y <= lastIndex_[Y_AXIS]; ++y) {
            const long newValue = long(cells_[x][y]) + nZ;
            if (newValue > INT16_MAX || newValue < INT16_MIN)
                result.overflow = true;
            if (newValue > 0)
                result.aboveZero = true;
            if (newValue > maximumHeight)
                result.tooHigh = true;
            cells_[x][y] = short(newValue);
        }
    }
    return result;
}

void WorkingBedMesh::finishZOffset() {
    updateExtents();
    dirty_ = 1;
}

#include "BedMeshCommands.h"
