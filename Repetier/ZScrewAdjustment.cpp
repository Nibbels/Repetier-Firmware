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

namespace ZScrewAdjustment {

namespace {
Advice estimate{};
uint8_t measuredSlot = 0, measuredTool = 0;
bool published = false;

bool matchingProfileAndTool() {
    return bedMeshAvailable() && activeBedMeshSlot() == measuredSlot
        && Extruder::current->id == measuredTool;
}

// The existing profile resolution domain is 1..65536 steps/mm.
// A binary32 um/step in that domain is exactly representable in Q30.
// Temperature inputs below that resolution are enclosed, not rounded inward.
constexpr int64_t fixedUnit = INT64_C(1) << 30;
constexpr int64_t numeratorPerUm = 20 * fixedUnit;
struct FixedBounds { int64_t lo, hi; };

FixedBounds fixedBounds(float value) {
    // The admitted values fit in int32_t before scaling. Subtracting
    // their exactly representable integral part gives the exact binary32
    // fraction (zero integral part or Sterbenz's lemma). Scale only that
    // fraction, keeping both float-to-integer conversions within int32_t.
    const int32_t whole = int32_t(value);
    const float scaled = (value - float(whole)) * float(fixedUnit);
    const int32_t fraction = int32_t(scaled);
    const int64_t truncated = int64_t(whole) * fixedUnit + fraction;
    const float back = float(fraction);
    return {truncated - (back > scaled), truncated + (back < scaled)};
}

int64_t positivePart(int64_t value) {
    return value > 0 ? value : 0;
}

int32_t wholeMicrometres(int64_t numerator, bool up) {
    // 20 * 2^30 = 5 * 2^32. Divide the high word of the magnitude
    // by five; the low word contributes only to the nonzero remainder.
    // This avoids general 64-bit division/modulo in the linked image.
    const bool negative = numerator < 0;
    const uint64_t magnitude = negative ? uint64_t(-numerator) : uint64_t(numerator);
    const uint32_t high = uint32_t(magnitude >> 32);
    const uint32_t quotient = high / 5U;
    const bool fraction = high != quotient * 5U || uint32_t(magnitude) != 0;
    const int32_t rounded = int32_t(quotient + (fraction && (up != negative)));
    return negative ? -rounded : rounded;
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
    // Representation only: the completed fit is signed16 and local
    // relative depth is in [0, relief], with an unsigned16 profile relief.
    // The existing profile scale domain bounds the fixed-point product.
    // +/-65536 C is an arithmetic input bound, not a heater limit.
    // Ordered comparisons reject nonfinite readings as well.
    if (!matchingProfileAndTool() || reliefSteps < 0 || reliefSteps > UINT16_MAX
        || topSteps < INT16_MIN || topSteps > long(INT16_MAX) + reliefSteps
        || !probeTravelSteps || !hotend.readingFresh(now) || !bed.readingFresh(now)
        || !(hotendC >= -65536.0f && hotendC <= 65536.0f)
        || !(bedC >= -65536.0f && bedC <= 65536.0f)
        || !(umPerStep >= 1000.0f / 65536.0f && umPerStep <= 1000.0f))
        return;

    // Legacy illustrative thermal model, not measured physical bounds.
    // The considered temperature interval includes the measured state,
    // a nominal 20 C room and the old reference temperatures. Unknown
    // soak at measurement and at the eventual state can differ by up to
    // the historical 150 um *in this model*, in either direction.
    constexpr int64_t roomC = 20 * fixedUnit;
    constexpr int64_t referenceBedC = 120 * fixedUnit;
    // Exact legacy decimal coefficients 19/20 and 30/20. Accumulate in
    // twentieths of Q30 um before a single directed integer conversion.
    constexpr int64_t soak = 150 * numeratorPerUm;
    constexpr int64_t clearance = 50 * numeratorPerUm;
    const auto hotendFixed = fixedBounds(hotendC);
    const auto bedFixed = fixedBounds(bedC);
    const int64_t expansion = 19 * positivePart(hotend.heaterCutoffC * fixedUnit - hotendFixed.lo)
        + 30 * positivePart(referenceBedC - bedFixed.lo) + soak;
    const int64_t contraction = 19 * positivePart(hotendFixed.hi - roomC)
        + 30 * positivePart(bedFixed.hi - roomC) + soak;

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
    // Roundoff at a whole-um boundary must not turn a mathematically
    // empty discrete window into a one-point estimate. The guarded
    // |geometry| <= 98303 steps and scale <= 1000 um/step give a total
    // numerator magnitude < 2^61, including the thermal terms.
    const int64_t scaledStep = fixedBounds(umPerStep).lo;
    const int64_t lower = int64_t(topSteps) * scaledStep * 20 + expansion + clearance;
    const int64_t upper = (int64_t(topSteps) - reliefSteps + reach) * scaledStep * 20 - contraction;
    estimate.micrometres = wholeMicrometres(lower, true);
    estimate.upperMicrometres = wholeMicrometres(upper, false);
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
