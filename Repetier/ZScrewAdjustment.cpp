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

    /*IDEAL ist es, wenn mand den Drucker "kalt" und frisch aufgeheizt einstellt.*/

    // Gerade eben muss ein Z-Scan die Mesh korrigiert haben.
    // Der Extruder darf sich seither nicht verändert (T0 -> T1) und nicht abgekühlt haben
    // Dann wird pro °C des aktiven Extruders ~0.001mm Längung angenommen.
    // Dann wird pro °C des Heizbettes ~0.0015mm Längung angenommen.

    // Wegen der unbekannten Nachlängung werden 0.15mm Puffer auf Z=0 angestrebt.
    // Einfach so: wird ein Puffer von 0.05 angestrebt. Die ideale Mesh-Verschiebung wird auf 260°C Hotend / 120°C Bett, was ein Extremwert darstellen soll auf -0.05mm angepeilt.

    // Thermal model constants; preserve the existing reference assumptions.
    const float maxExtruderTemperatureC = Extruder::current->tempControl.heaterCutoffC;
    constexpr float referenceBedTemperatureC = 120.0f;
    constexpr float bedExpansionUmPerC = 1.5f;
    constexpr float extruderExpansionUmPerC = 0.95f;
    constexpr float additionalExpansionUm = 150.0f;
    constexpr float clearanceReserveUm = 50.0f;

    //Ist-Abstand.
    const float meshMaximumUm = (float)bedMeshHighestZSteps() * Printer::mmPerStep(Z_AXIS) * 1000.0f;

    float extruderTemperatureC = Extruder::current->tempControl.currentTemperatureC;
    if (extruderTemperatureC < 20.0f)
        extruderTemperatureC = 20.0f; // Wenn zu kalt oder undefiniert dann Standardbedingungen annehmen.

    const float bedTemperatureC = Extruder::getHeatedBedTemperature();

    // Umrechnung des aktuellen Zustandes auf die heißesten Werte:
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

    //z.B. -200 <-- um diesen Wert dürfte man korrigieren, wenn der Drucker zum Messzeitpunkt voll durchgewärmt wäre. Weiß er aber nicht!
    // Ein vorgewärmter Drucker justiert das Heizbett eher auf -0.2, ein kalter Drucker justiert es eher auf -0.05 bei Spitzentemperaturen. Beides ist ok.
    //z.B.  -50 <-- diesen Wert darf man in jedem Fall korrigieren.
    const float correctionUm = (warmMeshMaximumUm + clearanceReserveUm);

    /*
    Wenn ich den Test mit einem bereits warmen Drucker mache, plane ich unnötig eine Sicherheit ein, die ich nur einrechne, weil der Drucker aktuell kalt sein könnte.
    Also warmer Drucker: Bett weiter hoch justieren, also Schraube weiter rein, also Drehsinn Minus.
    */
    // |+0-|..Puffer..|.......Nachdehnung........|Kalt-Soll-Einstellung|
    // |+0-|..Puffer..|Warm-Soll-Einstellung|

    /* TIPP: -> Schraube bis additionalExpansionUm ~ 150um weiter runter(=Bett weiter hoch =Drehsinn Minus) empfehlen, wenn der Drucker aktuell "mehr druchgewärmt" wäre. */

    Com::println();
    Com::printSharpLine();
    Com::printF(PSTR("Correction: "), correctionUm, 0);
    Com::printF(PSTR(" [um] = "), correctionUm * 0.001f, 3);
    Com::printFLN(PSTR(" [mm]"));

    // Meldung:
    advice.millimetres = correctionUm * 0.001f;

    const float screwTurns = correctionUm * 0.002f; //[Sollkorrektur in mm] geteilt durch [Gewinde: 0.5 mm/Umdrehung] -> Sollkorrektur / 1000 / 0.5
    Com::printF(PSTR("Turns: "), screwTurns, 1);
    Com::printF(PSTR(" turns = "), screwTurns * 360, 0);
    Com::printF(PSTR(" deg"));

    // Meldung:
    advice.turns = screwTurns;

    if (screwTurns > 0)
        Com::printFLN(PSTR(" (+ out/CCW, bed down)")); // Bett wird nach unten justiert
    else
        Com::printFLN(PSTR(" (- in/CW, bed up)")); // Bett wird nach oben justiert

    Com::printFLN(PSTR("Start cold; adjust just heated."));
    advice.status = Status::Ok;                                                             // Neg -> Mesh negativ -> ok. ausser, wenn:
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2        // TODO: Prüfen ob das beim RF2000v2 stimmen wird.
    if (-0.5f <= screwTurns && correctionUm < 40.0f /* [um] */) { // < 0.25mm = 0.5Umdrehungen ist mit dem RF2000 nicht machbar.
        Com::printFLN(PSTR(" (Z screw OK)"));                           // Das ist die Änderung in M3-Regelgewinde-Z-Schrauben-Umdrehungen
        // Meldung:
        advice.status = Status::Ok;                                                                        //neg
    } else if (correctionUm >= 40.0f /* [um] */) {                                            // Dann bin ich rechnerisch um Z = 0 (50um mit 10um toleranz, die ich fordere.)
                                                                                                   // Eine korrektur von mehr als +40um heißt, ich bin gerade vermutlich im Z>0
        Com::printFLN(PSTR(" (Bed too high: screw out!)")); // Das ist die Änderung in M3-Regelgewinde-Z-Schrauben-Umdrehungen
        // Meldung:
        advice.status = Status::BedTooHigh; //pos
    }
    Com::printFLN(PSTR(" (RF2000: min 0.5 turn=0.25 mm)")); // Das ist die Änderung in M3-Regelgewinde-Z-Schrauben-Umdrehungen
#else                                                                                                        //if MOTHERBOARD == DEVICE_TYPE_RF1000
    if (correctionUm >= 40.0f /* [um] */) { // Dann bin ich rechnerisch um Z = 0 (50um mit 10um toleranz, die ich fordere.)
        // Eine korrektur von mehr als +40um heißt, ich bin gerade vermutlich im Z>0
        Com::printFLN(PSTR(" (Bed too high: screw out!)")); // Das ist die Änderung in M3-Regelgewinde-Z-Schrauben-Umdrehungen
        // Meldung:
        advice.status = Status::BedTooHigh; //pos
    }
#endif
    Com::printSharpLine();
}

} // namespace ZScrewAdjustment
