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
#include "ScanProbe.h"
#include "GCodeCommands.h"

namespace {
constexpr int heatBedScanStepMm = 20;

// Probe travel in mm: approach is negative, retreat is positive.
constexpr float fastApproachMm = -0.02f;
// RF2000 (also X44) uses the smaller factory fast retreat.
constexpr float fastRetreatMm = MOTHERBOARD == DEVICE_TYPE_RF2000 ? 0.1f : 0.2f;
constexpr float slowRetreatMm = 0.004f;

ScanSettings scanSettings(ScanSettings::defaultLiftMm);
}

float scanStartLiftMm() { return scanSettings.startLiftMm; }
void setScanStartLiftMm(float liftMm) { scanSettings.startLiftMm = liftMm; }

const ScanSettings& Calibration::probeSettings() { return scanSettings; }

short Calibration::fastApproachStepsAt(float stepsPerMm) {
    return short(stepsPerMm * fastApproachMm);
}

void Calibration::refreshScanGeometry() {
    scanSettings.x.startSteps = long(Printer::stepsPerMm(X_AXIS) * heatBedScanXStartMm);
    scanSettings.x.strideSteps = long(Printer::stepsPerMm(X_AXIS) * heatBedScanStepMm);
    scanSettings.x.maxPositionSteps = long((Printer::axisLengthMm(X_AXIS) - heatBedScanXEndMm) * Printer::stepsPerMm(X_AXIS));

    scanSettings.y.startSteps = long(Printer::stepsPerMm(Y_AXIS) * heatBedScanYStartMm);
    scanSettings.y.strideSteps = long(Printer::stepsPerMm(Y_AXIS) * heatBedScanStepMm);
    scanSettings.y.maxPositionSteps = long((Printer::axisLengthMm(Y_AXIS) - heatBedScanYEndMm) * Printer::stepsPerMm(Y_AXIS));

    const float zStepsPerMm = Printer::stepsPerMm(Z_AXIS);
    scanSettings.fastApproachSteps = fastApproachStepsAt(zStepsPerMm);
    scanSettings.fastRetreatSteps = short(zStepsPerMm * fastRetreatMm);
    scanSettings.slowRetreatSteps = short(zStepsPerMm * slowRetreatMm);
    // The calibrated overtravel can exceed INT16_MAX. The probe also limits
    // contact coordinates to the signed mesh domain before approaching.
    scanSettings.maxTravelSteps = uint16_t(Z_ENDSTOP_DRIVE_OVER * zStepsPerMm);
}
