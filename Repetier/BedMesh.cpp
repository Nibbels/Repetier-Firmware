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
uint8_t storedMaxIndex(uint8_t axis) { return workingMesh.storedMaxIndex(axis); }
short entry(uint8_t x, uint8_t y) { return workingMesh.entry(x, y); }
char prepareWorking() { return workingMesh.prepareGrid(); }
void updateExtents() { workingMesh.updateExtents(); }
void report(char format) { workingMesh.report(format); }
bool applyThermalOffset(long zSteps) { return workingMesh.alignThermalDepth(zSteps); }
bool saveScannedGrid() { return workingMesh.saveScannedGrid(); }
ZOffsetResult applyZOffset(long offset, ZOffsetScanPoint point, float gradient, long maximumHeight) {
    return workingMesh.applyZOffset(offset, point, gradient, maximumHeight);
}
void finishZOffset() { workingMesh.finishZOffset(); }
ScanAbort applyTilt(const TiltMeasurements& m, float toleranceSteps,
                    long maximumHeight, bool& aboveZero) {
    return workingMesh.applyTilt(m, toleranceSteps, maximumHeight, aboveZero);
}

} // namespace BedMesh

BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(long nZ, ZOffsetScanPoint point, float gradient, long maximumHeight) {
    BedMesh::ZOffsetResult result{};
    // A pure offset shifts every cell equally. Keep the historical
    // float-to-step conversion, but never evaluate distances in this mode.
    const bool weighted = gradient != 0.0f;
    const float correction = float(nZ);
    const long uniform = weighted ? 0 : long(correction);
    const int xIntervals = RMath::max(1, lastIndex_[X_AXIS] - 2);
    const int yIntervals = RMath::max(1, lastIndex_[Y_AXIS] - 2);
    const float xNorm = xIntervals * xIntervals;
    const float yNorm = yIntervals * yIntervals;

    for (short x = 1; x <= lastIndex_[X_AXIS]; x++) {
        const float dx2 = weighted ? (point.x - x) * (point.x - x) / xNorm : 0.0f;
        for (short y = 1; y <= lastIndex_[Y_AXIS]; y++) {
            long weighted_nZ = uniform;
            if (weighted) {
                const float dy2 = (point.y - y) * (point.y - y) / yNorm;
                // sqrt(sqrt(dx2)^2 + sqrt(dy2)^2) = sqrt(dx2 + dy2).
                // Avoid two redundant roots and two squares; only the
                // floating-point rounding can differ from the old formula.
                const float squared = dx2 + dy2;
                // Nonnegative finite squared distances from the validated
                // mesh indices. Beyond radius one the old weight was
                // clamped to zero anyway; do not calculate that root.
                const float xy_weight = squared >= 1.0f ? 0.0f : 1.0f - sqrtf(squared);
                weighted_nZ = long(gradient * xy_weight * correction + (1.0f - gradient) * correction);
            }
            const long newValue = long(cells_[x][y]) + weighted_nZ;
            if (newValue > 32767 || newValue < -32768)
                result.overflow = true;
            if (newValue > 0)
                result.aboveZero = true; // Darf nicht positiv werden. //darf nicht über limit sein.
            if (newValue > maximumHeight)
                result.tooHigh = true; // Darf nicht positiv werden. //darf nicht über limit sein.
            cells_[x][y] = (short)newValue;
        }
    }
    return result;
}

void WorkingBedMesh::finishZOffset() {
    updateExtents();
    dirty_ = 1;
}

// Fit one affine correction, not a series of local deformations.
// For a rectangle the orthogonal corner contrasts give both slopes,
// the average gives the centre offset. The independent centre observation
// and the corner twist reject nonplanar/inconsistent changes.
ScanAbort WorkingBedMesh::applyTilt(const BedMesh::TiltMeasurements& m, float toleranceSteps,
                                    long maximumHeight, bool& aboveZero) {
    aboveZero = false;
    if (!available() || m.x1 <= m.x0 || m.y1 <= m.y0 ||
        !(toleranceSteps > 0.0f && toleranceSteps <= 32767.0f))
        return ScanAbort::MeshDimensions;
    for (uint8_t i = 0; i < 5; ++i)
        if (m.residual[i] < -65535L || m.residual[i] > 65535L)
            return ScanAbort::MeshOverflow;
    const float a = m.residual[0], b = m.residual[1],
                c = m.residual[2], d = m.residual[3];
    const float centre = (a + b + c + d) * 0.25f;
    if (fabsf((a + c - b - d) * 0.25f) > toleranceSteps ||
        fabsf(float(m.residual[4]) - centre) > toleranceSteps)
        return ScanAbort::UnevenBed;
    const float sx = (b + c - a - d) * 0.5f / (float(m.x1) - m.x0);
    const float sy = (c + d - a - b) * 0.5f / (float(m.y1) - m.y0);
    const float cx = (float(m.x0) + m.x1) * 0.5f;
    const float cy = (float(m.y0) + m.y1) * 0.5f;

    // Validate every cell before modifying any of them. The identical
    // second pass commits the correction, including the padded boundary.
    // No motion or reentrant foreground calls between the passes.
    for (uint8_t pass = 0; pass < 2; ++pass) {
        for (uint8_t x = 1; x <= lastIndex_[X_AXIS]; ++x) {
            const float column = centre + sx * (float(cells_[x][0]) - cx);
            for (uint8_t y = 1; y <= lastIndex_[Y_AXIS]; ++y) {
                const float delta = column + sy * (float(cells_[0][y]) - cy);
                if (!(delta >= -65535.0f && delta <= 65535.0f))
                    return ScanAbort::MeshOverflow;
                const long value = long(cells_[x][y]) + lroundf(delta);
                if (value < -32768L || value > 32767L)
                    return ScanAbort::MeshOverflow;
                if (value > maximumHeight)
                    return ScanAbort::MeshHeight;
                if (value > 0)
                    aboveZero = true;
                if (pass)
                    cells_[x][y] = short(value);
            }
        }
    }
    finishZOffset();
    return ScanAbort::None;
}

#include "BedMeshCommands.h"
