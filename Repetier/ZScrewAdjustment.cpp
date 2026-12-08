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
#include "ZScrewAdjustment.h"
#include "ScanProbe.h"
#include "MotionNumericDomain.h"

namespace ZScrewAdjustment {

namespace {
Advice estimate{};
uint8_t measuredSlot = 0, measuredTool = 0;
bool published = false;

bool matchingProfileAndTool() {
    return bedMeshAvailable() && activeBedMeshSlot() == measuredSlot
        && Extruder::current->id == measuredTool;
}

float positivePart(float value) {
    return value > 0.0f ? value : 0.0f;
}
} // namespace

Advice current() {
    // A snapshot, not continuously validated geometry. A slot/tool
    // mismatch or active scan must not display an old setting as current.
    if (!published || Calibration::zOffsetScanRunning()
        || Printer::printJob.emergencyLocked() || !matchingProfileAndTool())
        return {};
    return estimate;
}

void capture(long topSteps, long reliefSteps, uint16_t probeTravelSteps) {
    // Failed/cancelled/save-rejected scans never publish this pending result.
    published = false;
    estimate = {};
    measuredSlot = activeBedMeshSlot();
    measuredTool = Extruder::current->id;

    const auto& hotend = Extruder::current->tempControl;
    const auto& bed = heatedBedController;
    const auto now = HAL::timeInMilliseconds();
    const float hotendC = hotend.currentTemperatureC;
    const float bedC = bed.currentTemperatureC;
    const float umPerStep = Printer::mmPerStep(Z_AXIS) * 1000.0f;
    if (!matchingProfileAndTool() || reliefSteps < 0 || !probeTravelSteps
        || !hotend.readingFresh(now) || !bed.readingFresh(now)
        || !MotionNumericDomain::finite(hotendC) || !MotionNumericDomain::finite(bedC)
        || !MotionNumericDomain::positive(umPerStep))
        return;

    // Legacy illustrative thermal model, not measured physical bounds.
    // The considered temperature interval includes the measured state,
    // a nominal 20 C room and the old reference temperatures. Unknown
    // soak at measurement and at the eventual state can differ by up to
    // the historical 150 um *in this model*, in either direction.
    constexpr float roomC = 20.0f;
    constexpr float referenceBedC = 120.0f;
    constexpr float hotendUmPerC = 0.95f, bedUmPerC = 1.5f;
    constexpr float soakUm = 150.0f, clearanceUm = 50.0f;
    const float expansionUm = positivePart(float(hotend.heaterCutoffC) - hotendC) * hotendUmPerC
        + positivePart(referenceBedC - bedC) * bedUmPerC + soakUm;
    const float contractionUm = positivePart(hotendC - roomC) * hotendUmPerC
        + positivePart(bedC - roomC) * bedUmPerC + soakUm;

    // ScanProbe rejects the boundary before evaluating loaded contact.
    // ZMotion has a separate physical correction bound. Neither bound
    // guarantees that there is enough approach left for a valid DMS fit
    // or for every nominal/direct/dynamic compensation position.
    const uint16_t probeLimit = probeTravelSteps < 32768U ? probeTravelSteps : 32768U;
    const uint16_t loadedReach = probeLimit - 1U;
    const uint16_t correctionReach = Printer::zMotion.minOvertravel();
    const uint16_t reach = loadedReach < correctionReach ? loadedReach : correctionReach;

    // h = signed contact height, s = mechanical screw shift.  The gap
    // at switch zero is s-h. The smallest modeled gap is obtained at
    // the lower bound. Upper bound uses the deepest known profile node
    // and leaves DMS/CMP/unknown geometry reserves unallocated.
    const float lower = ceilf(float(topSteps) * umPerStep + expansionUm + clearanceUm);
    const float upper = floorf((float(topSteps) - float(reliefSteps) + float(reach)) * umPerStep - contractionUm);
    if (!MotionNumericDomain::signedStepFits(lower) || !MotionNumericDomain::signedStepFits(upper))
        return;

    estimate.micrometres = int32_t(lower);
    estimate.upperMicrometres = int32_t(upper);
    estimate.status = estimate.micrometres <= estimate.upperMicrometres
        ? Status::Estimate : Status::NoWindow;
}

void report() {
    published = !Calibration::zOffsetScanRunning() && !Printer::printJob.emergencyLocked()
        && matchingProfileAndTool();
    const Advice result = published ? estimate : Advice{};

    Com::printFLN(PSTR(" "));
    Com::printFLN(PSTR("Z screw:"));
    Com::printSharpLine();
    if (result.status == Status::Unmeasured) {
        Com::printFLN(PSTR("No scan estimate; check mesh, tool and temperature"));
    } else {
        Com::printFLN(PSTR("Last scan; legacy thermal model only"));
        Com::printF(PSTR("Model window [um]: "), result.micrometres);
        Com::printFLN(PSTR(" .. "), result.upperMicrometres);
        if (result.status == Status::NoWindow) {
            Com::printFLN(PSTR("No model fit; check bed relief and travel"));
        } else {
            Com::printF(PSTR("Correction: "), result.micrometres);
            Com::printF(PSTR(" [um] = "), result.millimetres(), 3);
            Com::printFLN(PSTR(" [mm]"));
            Com::printF(PSTR("Turns: "), result.turns(), 3);
            if (result.micrometres > 0)
                Com::printFLN(PSTR(" (+ out/CCW, bed down)"));
            else if (result.micrometres < 0)
                Com::printFLN(PSTR(" (- in/CW, bed up)"));
            else
                Com::printFLN(PSTR(" (zero shift in model)"));
            Com::printFLN(PSTR("Nominal 0.5 mm/turn; verify screw"));
#if MOTHERBOARD == DEVICE_TYPE_RF2000
            Com::printFLN(PSTR("RF2000: check half-turn setting"));
#endif
        }
        Com::printFLN(PSTR("DMS/CMP, shape, tool and thermal reserves unverified"));
        Com::printFLN(PSTR("Check clearance and reach; rescan after adjustment"));
    }
    Com::printSharpLine();
}

} // namespace ZScrewAdjustment
