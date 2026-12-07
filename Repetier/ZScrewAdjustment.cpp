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

namespace ZScrewAdjustment {

static Advice advice{};
const Advice& current() { return advice; }

void calculate() {
    Com::printFLN(PSTR(" "));
    Com::printFLN(PSTR("Z screw:"));

    if (!Extruder::current->tempControl.readingFresh() || !heatedBedController.readingFresh()) {
        advice = {};
        Com::printFLN(PSTR("Temperature unavailable"));
        return;
    }

    // Start with a fresh Z scan on the same tool. Ideally the printer is
    // initially cold and has just reached its target temperatures.
    // Include a reserve for unknown subsequent heat soak as well as the
    // desired nozzle clearance at the reference hotend and bed temperatures.
    // Thermal model constants; preserve the existing reference assumptions.
    const float maxExtruderTemperatureC = Extruder::current->tempControl.heaterCutoffC;
    constexpr float referenceBedTemperatureC = 120.0f;
    constexpr float bedExpansionUmPerC = 1.5f;
    constexpr float extruderExpansionUmPerC = 0.95f;
    constexpr float additionalExpansionUm = 150.0f;
    constexpr float clearanceReserveUm = 50.0f;

    // Highest signed mesh coordinate, not the physical clearance.
    const float meshMaximumUm = (float)bedMeshHighestZSteps() * Printer::mmPerStep(Z_AXIS) * 1000.0f;

    float extruderTemperatureC = Extruder::current->tempControl.currentTemperatureC;
    if (extruderTemperatureC < 20.0f)
        extruderTemperatureC = 20.0f; // Use room temperature as the minimum reference.

    const float bedTemperatureC = heatedBedController.currentTemperatureC;

    // Extrapolate the measured state to the reference temperatures.
    const float coldMeshMaximumUm = meshMaximumUm
        + (maxExtruderTemperatureC - extruderTemperatureC) * extruderExpansionUmPerC
        + (referenceBedTemperatureC - bedTemperatureC) * bedExpansionUmPerC;
    const float warmMeshMaximumUm = coldMeshMaximumUm + additionalExpansionUm;

    Com::printFLN(PSTR("[um]:"));
    Com::printFLN(PSTR("Mesh max: "), meshMaximumUm);
    Com::printFLN(PSTR("Max E expansion: "), (maxExtruderTemperatureC - extruderTemperatureC) * extruderExpansionUmPerC);
    Com::printFLN(PSTR("Max bed expansion: "), (referenceBedTemperatureC - bedTemperatureC) * bedExpansionUmPerC);
    Com::printFLN(PSTR("Mesh max at Tmax (cold): "), coldMeshMaximumUm);
    Com::printFLN(PSTR("Mesh max at Tmax (warm): "), warmMeshMaximumUm);

    // A cold or partially soaked machine may still expand. Recommend the
    // conservative correction; a fully soaked machine could use up to the
    // additional expansion reserve less clearance (screw in / bed up).
    const float correctionUm = warmMeshMaximumUm + clearanceReserveUm;

    Com::println();
    Com::printSharpLine();
    Com::printF(PSTR("Correction: "), correctionUm, 0);
    Com::printF(PSTR(" [um] = "), correctionUm * 0.001f, 3);
    Com::printFLN(PSTR(" [mm]"));

    advice.millimetres = correctionUm * 0.001f;

    const float screwTurns = correctionUm * 0.002f; // 0.5 mm per turn, input in um.
    Com::printF(PSTR("Turns: "), screwTurns, 1);
    Com::printF(PSTR(" turns = "), screwTurns * 360, 0);
    Com::printF(PSTR(" deg"));

    advice.turns = screwTurns;

    if (screwTurns > 0)
        Com::printFLN(PSTR(" (+ out/CCW, bed down)"));
    else
        Com::printFLN(PSTR(" (- in/CW, bed up)"));

    Com::printFLN(PSTR("Start cold; adjust just heated."));
    advice.status = Status::Ok;
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
    // The RF2000 mechanical minimum is half a turn (0.25 mm).
    // Physical confirmation of the RF2000v2 limit remains open.
    if (-0.5f <= screwTurns && correctionUm < 40.0f) {
        Com::printFLN(PSTR(" (Z screw OK)"));
    } else if (correctionUm >= 40.0f) {
        Com::printFLN(PSTR(" (Bed too high: screw out!)"));
        advice.status = Status::BedTooHigh;
    }
    Com::printFLN(PSTR(" (RF2000: min 0.5 turn=0.25 mm)"));
#else
    if (correctionUm >= 40.0f) {
        Com::printFLN(PSTR(" (Bed too high: screw out!)"));
        advice.status = Status::BedTooHigh;
    }
#endif
    Com::printSharpLine();
}

} // namespace ZScrewAdjustment
