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

// LCD template parsing and field rendering; no menu navigation or setting edits.

#include "Repetier.h"
#include "StepExecutor.h"
#include "ZScrewAdjustment.h"

void UIDisplay::addInt(int16_t value, uint8_t digits, char fillChar) {
    if (col >= UI_COLS)
        return;
    const bool negative = value < 0;
    uint16_t magnitude = static_cast<uint16_t>(value);
    if (negative)
        magnitude = 0U - magnitude;
    uint8_t dig = negative;
    char buf[7]; // Assumes 8-bit chars plus zero byte.
    char* str = &buf[6];
    buf[6] = 0;
    do {
        const uint16_t quotient = magnitude / 10;
        *--str = '0' + (magnitude - 10 * quotient);
        magnitude = quotient;
        dig++;
    } while (magnitude);
    if (negative)
        printCols[col++] = '-';
    if (digits < 6)
        while (dig < digits) {
            *--str = fillChar; //' ';
            dig++;
        }
    while (*str && col < UI_COLS) {
        printCols[col++] = *str;
        str++;
    }

} // addInt

void UIDisplay::addLong(int32_t value, char digits) {
    if (col >= UI_COLS)
        return;
    const bool negative = value < 0;
    uint32_t magnitude = static_cast<uint32_t>(value);
    if (negative)
        magnitude = 0UL - magnitude;
    uint8_t dig = negative;
    char buf[13]; // Assumes 8-bit chars plus zero byte.
    char* str = &buf[12];
    buf[12] = 0;
    do {
        const uint32_t quotient = magnitude / 10;
        *--str = '0' + (magnitude - 10 * quotient);
        magnitude = quotient;
        dig++;
    } while (magnitude);
    if (negative)
        printCols[col++] = '-';
    if (digits <= 11)
        while (dig < digits) {
            *--str = ' ';
            dig++;
        }
    while (*str && col < UI_COLS) {
        printCols[col++] = *str;
        str++;
    }

} // addLong

const float roundingTable[] PROGMEM = { 0.5, 0.05, 0.005, 0.0005, 0.00005 };
void UIDisplay::addFloat(float number, char fixdigits, uint8_t digits) {
    if (col >= UI_COLS)
        return;
    // Handle negative numbers
    if (number < 0.0) {
        printCols[col++] = '-';
        if (col >= UI_COLS)
            return;
        number = -number;
        fixdigits--;
    }

    digits = (digits <= 4 ? digits : 4);
    number += pgm_read_float(&roundingTable[digits]); // for correct rounding

    // The signed 32-bit formatter needs a finite, representable integer part.
    if (!(number < 2147483648.0f)) {
        printCols[col++] = '?';
        return;
    }
    const int32_t int_part = static_cast<int32_t>(number);
    float remainder = number - float(int_part);
    addLong(int_part, fixdigits);
    if (col >= UI_COLS)
        return;

    // Print the decimal point, but only if there are digits beyond
    if (digits > 0) {
        printCols[col++] = '.';
    }

    // Extract digits from the remainder one at a time
    while (col < UI_COLS && digits-- > 0) {
        remainder *= 10.0;
        uint8_t toPrint = uint8_t(remainder);
        printCols[col++] = '0' + toPrint;
        remainder -= toPrint;
    }

} // addFloat

void UIDisplay::addStringP(FSTRINGPARAM(text)) {
    while (col < UI_COLS) {
        uint8_t c = HAL::readFlashByte(text++);
        if (c == 0)
            return;
        printCols[col++] = c;
    }

} // addStringP

FSTRINGVALUE(ui_text_on, UI_TEXT_ON)
FSTRINGVALUE(ui_text_off, UI_TEXT_OFF)
FSTRINGVALUE(ui_text_0, UI_TEXT_0)
FSTRINGVALUE(ui_text_1, UI_TEXT_1)
FSTRINGVALUE(ui_ok, UI_TEXT_OK)
FSTRINGVALUE(ui_fail, UI_TEXT_FAIL)
FSTRINGVALUE(ui_neetfix, UI_TEXT_O_SCAN_NEEDFIX)
FSTRINGVALUE(ui_up, UI_TEXT_UP)
FSTRINGVALUE(ui_down, UI_TEXT_DOWN)
FSTRINGVALUE(ui_text_z_mode_min, UI_TEXT_Z_MODE_MIN)
FSTRINGVALUE(ui_text_z_mode_gcode, UI_TEXT_Z_MODE_GCODE)
FSTRINGVALUE(ui_text_z_compensation_active, UI_TEXT_Z_COMPENSATION_ACTIVE)


void UIDisplay::parse(const char* txt, bool allowMessageExpansion) {
    int ivalue = 0;
    float fvalue = 0;

    while (col < UI_COLS) {
        char c = pgm_read_byte(txt++);
        if (c == 0)
            break; // finished
        if (c != '%') {
            printCols[col++] = c;
            continue;
        }

        // Keep incomplete firmware fields bounded and printable.
        const char c1 = pgm_read_byte(txt++);
        if (!c1) {
            printCols[col++] = '%';
            break;
        }
        const char c2 = pgm_read_byte(txt++);
        if (!c2) {
            printCols[col++] = '%';
            if (col < UI_COLS)
                printCols[col++] = c1;
            break;
        }
        renderField(c1, c2, allowMessageExpansion, ivalue, fvalue);
    }
    printCols[col] = 0;
} // parse

// Format a complete placeholder. Keep the legacy scratch values for the whole template.
void UIDisplay::renderField(char c1, char c2, bool allowMessageExpansion, int& ivalue, float& fvalue) {
    switch (c1) {
        case '%': {
            if (c2 == '%' && col < UI_COLS)
                printCols[col++] = '%'; // %%% : The % char
            break;
        }
        case 'V': {
            if(c2=='c') {addInt(bedCutoffCandidate_,0);break;}
            using Profile = PreheatProfiles::Profile;
            const bool profileA = c2 == 'b' || c2 == 'e';
            if (profileA || c2 == 'B' || c2 == 'E') {
                const auto temperatures = Printer::preheatProfiles.get(profileA ? Profile::A : Profile::B);
                addInt(c2 == 'b' || c2 == 'B' ? temperatures.bed : temperatures.hotend, 0);
            }
            break;
        }
        case 'a': // Acceleration settings
        {
            const uint8_t axis = (c2 | 0x20) - 'x';
            if (axis <= Z_AXIS) {
                const float acceleration = c2 >= 'x'
                    ? Printer::printAcceleration(axis) : Printer::travelAcceleration(axis);
                addFloat(acceleration, 5, 0);
            } else if (c2 == 'j') {
                addFloat(Printer::xyJerkLimit(), 3, 1);
            } else if (c2 == 'J') {
                addFloat(Printer::zJerkLimit(), 3, 2);
            }
            break;
        }
        case 'H': {
            if (c2 == 'B') {
                const uint8_t slot = activeBedMeshSlot();
                if (slot) addLong(slot, 1);
                else addStringP(ui_text_off);
            }
            break;
        }

        case 'e':
        case 'E':
            renderTemperatureField(c1, c2, fvalue);
            break;

        case 'F': // FAN speed
        {
            if (c2 == 's') { // %Fs : Fan speed in Percent
                addFloat(Printer::getFanSpeed(false) / 2.55f, 3, 1);
            } else if (c2 == 'h') { // %Fh : Fan frequency in Hz/Teiler
                addFloat(15.3f / HAL::partFanDivisor(), 2, 1);
            } else if (c2 == 'm') { // %Fm : Fan modulation type PWM or PDM
                if (HAL::partFanMode() == PART_FAN_MODE_PDM)
                    addStringP(PSTR("PDM"));
                else
                    addStringP(PSTR("PWM"));
            } else if (c2 == 'U') { // %FU : Fan modulation minimum = 1% FanSpeed
                addInt(HAL::partFanMinDuty(), 3);
            } else if (c2 == 'O') { // %FO : Fan modulation maximum = 100% FanSpeed
                addInt(HAL::partFanMaxDuty(), 3);
            }
            if (c2 == 'H') // %FH : Digit Homing to Zero ON/OFF
            {
                addStringP(Printer::strainGauge.zeroingEnabled() ? ui_text_on : ui_text_off);
            }
            if (c2 == 'C') // %FC : Digits force-bend-hotend-down Compensation Z ON/OFF
            {
                addStringP(Printer::digitCompensation.digitZEnabled() ? ui_text_on : ui_text_off);
            }
            break;
        }
        case 'f': {
            const uint8_t axis = (c2 | 0x20) - 'x';
            float value;
            if (axis <= Z_AXIS) {
                value = c2 >= 'x' ? Printer::axisMaxFeedrate(axis)
                                  : Printer::axisHomingFeedrate(axis);
            } else if (c2 == 'e') {
                value = extruder[0].maxFeedrate;
#if NUM_EXTRUDER > 1
            } else if (c2 == 'E') {
                value = extruder[1].maxFeedrate;
#endif
            } else {
                break;
            }
            addFloat(value, 5, 0);
            break;
        }
        case 'i': {
            if (c2 == 's')
                addLong(Printer::inactivity.stepperTimeout() / 1000, 4); // %is : Stepper inactive time in seconds
            else if (c2 == 'p')
                addLong(Printer::inactivity.shutdownTimeout() / 1000, 4); // %ip : Max. inactive time in seconds
            break;
        }
        case 'O': // ops related stuff
        {
#if NUM_EXTRUDER > 1
            if (c2 == 'a') // %Oa : Active Extruder
            {
                if (Extruder::current->id == 0) {
                    addStringP(ui_text_0);
                } else {
                    addStringP(ui_text_1);
                }
            }
#endif // NUM_EXTRUDER>1

#if NUM_EXTRUDER > 1
            if (c2 == 'E') // %OE : Extruder offset X [mm]
            {
                addFloat(extruder[1].offsetMM[X_AXIS], 4, 3);
            }
            if (c2 == 'F') // %OF : Extruder offset Y [mm]
            {
                addFloat(extruder[1].offsetMM[Y_AXIS], 4, 3);
            }
#endif // NUM_EXTRUDER>1

            break;
        }
        case 'h': {
            const uint8_t axis = (c2 | 0x20) - 'x';
            if (axis <= Z_AXIS && col < UI_COLS) {
                const bool homed = axis == Z_AXIS ? Printer::zMotion.isHomed()
                                                  : Printer::isAxisHomed(axis);
                if (c2 >= 'x') {
                    if (homed)
                        printCols[col++] = '*';
                } else {
                    printCols[col++] = homed ? ':' : '?';
                }
            }
            break;
        }
        case 'l': {
            if (c2 == 'o')
                addStringP(AccessoryOutputs::state(AccessoryOutputs::Output::CaseLight) ? ui_text_on : ui_text_off);
            break;
        }

        case 'm': {
            if (c2 == 'Y' && col < UI_COLS) {
                printCols[col++] = confirmation_ ? CHAR_SELECTED : ' ';
            } else if (c2 == 'N' && col < UI_COLS) {
                printCols[col++] = confirmation_ ? ' ' : CHAR_SELECTED;
            } else if (allowMessageExpansion) {
                const void* message;
                switch (c2) {
                case '1': message = messageLine1; break;
                case '2': message = messageLine2; break;
                case '3': message = messageLine3; break;
                case '4': message = messageLine4; break;
                default: return;
                }
                if (message) {
                    col = 0; // Message rows replace the ordinary menu indentation.
                    parse(static_cast<const char*>(message), false);
                }
            }
            break;
        }

        case 'M': {
            uint8_t motor;
            switch (c2) {
            case 'X': motor = X_AXIS; break;
            case 'Y': motor = Y_AXIS; break;
            case 'Z': motor = Z_AXIS; break;
            case '0': motor = E_AXIS; break;
#if NUM_EXTRUDER > 1
            case '1': motor = E_AXIS + 1; break;
#endif
            default: return;
            }
            const uint8_t current = Drv8711::configuredCurrent(motor);
            const uint8_t effective = Drv8711::effectiveCurrent(motor);
            addFloat(effective / 63.0f, 1, 2);
            if (col < UI_COLS)
                printCols[col++] = 'A';
            if (col < UI_COLS)
                printCols[col++] = ' ';
            // Show the editable normal setting beside the effective amperage.
            if (effective != current && col < UI_COLS)
                printCols[col++] = 'P';
            addInt(current, 3);
            break;
        }

        case 'o': {
            if (c2 == 's') {
                for (const char* text = statusMsg; col < UI_COLS && *text; ++text)
                    printCols[col++] = *text;
                break;
            }
            if (c2 == 'f') // %of : flow multiplier
            {
                addInt(100 * Printer::flowMultiplier()
                           * Printer::digitCompensation.extrusionFactor()
                       ,
                       3);
                break;
            }
            if (c2 == 'm') // %om : Speed multiplier
            {
                addInt(Printer::feedrateMultiplier() * Printer::digitCompensation.feedrateFactor(), 3);
                break;
            }
            if (c2 == 'M') // %oM : Printer::requestedFeedrate()
            {
                addInt(Printer::requestedFeedrate(), 3);
                break;
            }
            if (c2 == 'v') // %ov : Active Speed
            {
                addFloat(StepExecutor::nominalFeedrate() * Printer::digitCompensation.feedrateFactor(), 3, 1);
                break;
            }
            if (c2 == 'p') // %op : Is single double or quadstepping?
            {
                addInt(StepExecutor::stepsPerInterrupt(), 1);
                addStringP(PSTR("ST"));

                break;
            }

#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
            if (c2 == 'u') {
                addStringP(AccessoryOutputs::state(AccessoryOutputs::Output::Mains) ? ui_text_on : ui_text_off); // %ou : 230V output on/off
                break;
            }

            if (c2 == 'l') {
                addStringP(AccessoryOutputs::state(AccessoryOutputs::Output::Fet1) ? ui_text_on : ui_text_off); // %ol : FET 1 X42 output on/off
                break;
            }

            if (c2 == 'n') {
                addStringP(AccessoryOutputs::state(AccessoryOutputs::Output::Fet2) ? ui_text_on : ui_text_off); // %on : FET 2 X44 output on/off
                break;
            }
#endif // MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2

            // Extruder output level
            if (c2 >= '0' && c2 <= '9') // %o0..9 : Output level extruder 0..9 is % including %sign
            {
                ivalue = HAL::outputDuty(c2 - '0');
            }

            else if (c2 == 'b') // %ob : Output level heated bed
            {
                ivalue = HAL::outputDuty(heatedBedController.pwmIndex);
            }

            ivalue = (ivalue * 100) / 255;
            addInt(ivalue, 3);
            if (col < UI_COLS)
                printCols[col++] = '%';
            break;
        }
        case 'x':
        case 'y':
        case 'z':
            renderPositionField(c1, c2, fvalue);
            break;

        case 'X':
            renderExtruderField(c1, c2);
            break;

        case 's':
        case 'S':
        case 'p':
            renderCalibrationField(c1, c2);
            break;

        case 'C':
        case 'L':
        case 'w':
            renderCompensationField(c1, c2);
            break;

    }
}

void UIDisplay::renderTemperatureField(char c1, char c2, float& fvalue) {
    switch (c1) {
        case 'e': // Extruder temperature
        {
            if (Printer::isAnyTempsensorDefect()) {
                uint8_t countDefect = 0;
                uint8_t countDecoupled = 0;
                for (uint8_t controller = 0; controller < NUM_TEMPERATURE_LOOPS; controller++) {
                    TemperatureController* act = tempController[controller];
                    if (act->isSensorDefect()) {
                        countDefect++;
                    }
                    if (act->isSensorDecoupled()) {
                        countDecoupled++;
                    }
                }
                if (countDecoupled > countDefect) {
                    addStringP(PSTR("dec"));
                } else {
                    addStringP(PSTR("def"));
                }
                break;
            }

            const TemperatureController* source = nullptr;
            if (c2 == 'c')
                source = &Extruder::current->tempControl;
            else if (c2 == 'b')
                source = &heatedBedController;
            else if (c2 >= '0' && c2 < '0' + NUM_EXTRUDER)
                source = &extruder[c2 - '0'].tempControl;
            if (source) {
                if (!source->displayReadingFresh()) {
                    addStringP(PSTR(" ? "));
                    break;
                }
                fvalue = source->currentTemperatureC;
            }
            addFloat(fvalue, 3, 0);
            break;
        }
        case 'E': // Target extruder temperature
        {

            if (c2 == 'c') {
                fvalue = Extruder::current->tempControl.targetTemperatureC; // %Ec : Target temperature of current extruder
            } else if (c2 >= '0' && c2 <= '9') {
                fvalue = extruder[c2 - '0'].tempControl.targetTemperatureC; // %E0-9 : Target temperature of extruder 0..9
            }
            else if (c2 == 'b') {
                fvalue = heatedBedController.targetTemperatureC; // %Eb : Target temperature of heated bed
            }
            addFloat(fvalue, 3, 0);
            break;
        }

    }
}

void UIDisplay::renderPositionField(char c1, char c2, float& fvalue) {
    switch (c1) {
        case 'x': {
            if (c2 < '0' || c2 > '6')
                break;
            if (Printer::blockAll) {
                addStringP(PSTR(" def"));
                break;
            }
            if (c2 == '0' || c2 == '1') {
                const uint8_t axis = c2 - '0';
                fvalue = Printer::xyMotion.nominalSteps(axis) * Printer::mmPerStep(axis);
            } else if (c2 == '2') {
                fvalue = Printer::currentZPositionMM();
            } else if (c2 == '3' || c2 == '4') {
                const uint8_t axis = c2 - '3';
                // Keep constant addresses inside the getter's IRQ lock. A
                // variable index adds a compiler scaling loop while masked.
                const int32_t steps = axis == X_AXIS ? Printer::directSteps(X_AXIS)
                                                     : Printer::directSteps(Y_AXIS);
                fvalue = steps * Printer::mmPerStep(axis);
            } else if (c2 == '5') {
                // Z-min shows the unit after the main value; other modes show
                // the motor offset with its separate leading space.
                if (Printer::zDisplayMode() == Z_VALUE_MODE_Z_MIN) {
                    addStringP(PSTR("mm"));
                    break;
                }
                fvalue = Printer::zMotion.motorOffsetSteps() * Printer::mmPerStep(Z_AXIS);
                if (col < UI_COLS)
                    printCols[col++] = ' ';
            } else {
                fvalue = Printer::moveTarget.machineMM(E_AXIS);
            }
            // The RF1000 needs the full coordinate and offset on 16 columns.
            // Omit alignment padding there; both models retain two decimals.
            addFloat(fvalue, UI_COLS <= 16 ? 1 : 3, 2);
            break;
        }
        case 'z': // %z0 : Z Offset
        {
            if (c2 == '0') {
                addInt(Printer::zOffset.manualMicrometers(), 4);
            } else if (c2 == 'm') // %zm : Z Scale
            {
                addStringP(Printer::zDisplayMode() == Z_VALUE_MODE_Z_MIN ? ui_text_z_mode_min : ui_text_z_mode_gcode);
            } else if (ZScrewAdjustment::current().status == ZScrewAdjustment::Status::Unmeasured &&
                       (c2 == 's' || c2 == 'S' || c2 == 'D')) {
                addStringP(PSTR("?"));
            } else if (c2 == 's') // %zs : Z-Schraube korrektur mm
            {
                addFloat(ZScrewAdjustment::current().millimetres, 1, 3);
            } else if (c2 == 'S') // %zS : Z-Schraube korrektur Umdrehungen
            {
                addFloat(ZScrewAdjustment::current().turns, 1, 1);
            } else if (c2 == 'F') // %zF : Z-Schraube falsch
            {
                if (ZScrewAdjustment::current().status == ZScrewAdjustment::Status::Ok)
                    addStringP(ui_ok); //ok
                else if (ZScrewAdjustment::current().status == ZScrewAdjustment::Status::BedTooHigh)
                    addStringP(ui_neetfix); // Zu hohes bett
                else
                    addStringP(ui_fail); //fail
            } else if (c2 == 'D')        // %zD : Z-Schraube richtung
            {
                if (ZScrewAdjustment::current().millimetres > 0)
                    addStringP(ui_up);
                else
                    addStringP(ui_down);
            }
            break;
        }
    }
}

void UIDisplay::renderExtruderField(char c1, char c2) {
    switch (c1) {
        case 'X': // Extruder related
        {
            if (c2 == 'm' || c2 == 'M' || c2 == 'D' || c2 == 'S') {
                const bool menuHeater = menuLevel == 4
                    && menuPos[menuLevel - 1] < NUM_TEMPERATURE_LOOPS;
                const TemperatureController* controller = menuHeater
                    ? tempController[menuPos[menuLevel - 1]] : &Extruder::current->tempControl;
                if (c2 == 'm') {
                    const int minimum = controller->pidDriveMin;
                    // The selected-heater menu intentionally displays a signed limit.
                    addInt(menuHeater ? -minimum : minimum, 3);
                } else if (c2 == 'M') {
                    addInt(controller->pidDriveMax, 3);
                } else if (c2 == 'D') {
                    addInt(controller->pidMax * 100 / 255, 3);
                } else if (menuHeater) {
                    addInt(controller->sensorType, 2);
                    switch (controller->sensorType) {
                    case 1: addStringP(PSTR(UI_TEXT_SENSOR_1)); break;
                    case 3: addStringP(PSTR(UI_TEXT_SENSOR_3)); break;
                    case 4: addStringP(PSTR(UI_TEXT_SENSOR_4)); break;
                    case 8: addStringP(PSTR(UI_TEXT_SENSOR_8)); break;
                    case 13: addStringP(PSTR(UI_TEXT_SENSOR_13)); break;
                    }
                } else {
                    addInt(controller->sensorType, 3);
                }
            } else if (c2 == 'b') // %Xb : E0 Advance L value
            {
                addFloat(extruder[0].advanceL, 3, 0);
            }
#if NUM_EXTRUDER > 1
            else if (c2 == 'c') // %Xc : E1 Advance L value
            {
                addFloat(extruder[1].advanceL, 3, 0);
            }
#endif

            else if (c2 == 'f') // %Xf : Extruder 0 Acceleration
            {
                addFloat(extruder[0].maxAcceleration, 5, 0);
            }
#if NUM_EXTRUDER > 1
            else if (c2 == 'F') // %XF : Extruder 1 Acceleration
            {
                addFloat(extruder[1].maxAcceleration, 5, 0);
            }
#endif                          //NUM_EXTRUDER>1
            else if (c2 == 'h') // %Xh : Extruder 0 maxEJerk
            {
                addFloat(extruder[0].maxEJerk, 5, 0);
            }
#if NUM_EXTRUDER > 1
            else if (c2 == 'H') // %XH : Extruder 1 maxEJerk
            {
                addFloat(extruder[1].maxEJerk, 5, 0);
            }
#endif //NUM_EXTRUDER>1

            else if (c2 == 'E') // %XE : Extruder Stepper Microsteps
            {
                addInt(drv8711ModeValue_2_MicroSteps(Drv8711::microstepMode(E_AXIS)), 3);
            }
            else if (c2 == 'x') // %Xx : XY Stepper Microsteps
            {
                addInt(drv8711ModeValue_2_MicroSteps(Drv8711::microstepMode(X_AXIS)), 3);
            }
            break;
        }
    }
}

void UIDisplay::renderCalibrationField(char c1, char c2) {
    switch (c1) {
        case 's': // Endstop positions
        {
            if (c2 == 'x') // %sx : State of x min endstop
            {
                addStringP(Printer::isXMinEndstopHit() ? ui_text_on : ui_text_off);
            }
            if (c2 == 'y') // %sy : State of y min endstop
                addStringP(Printer::isYMinEndstopHit() ? ui_text_on : ui_text_off);

            if (c2 == 'z') // %sz : State of z min endstop
            {
                addStringP(Printer::isZMinEndstopHit() ? ui_text_on : ui_text_off);
            }
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
            if (c2 == 'Z') // %sZ : State of the actual z max endstop
                addStringP(Printer::isZMaxEndstopHit() ? ui_text_on : ui_text_off);
#endif
            if (c2 == 'C') // %sC : State of the z compensation
            {
                if (Printer::zMotion.compensationEnabled()) {
                    addStringP(ui_text_z_compensation_active);
                }

            }

            if (c2 == 'S') // %sS : State of the sensible offset
            {
                if (Printer::zMotion.compensationEnabled()) {
                    addInt(Printer::zOffset.senseMicrometers(), 4);
                } else {
                    addInt(0, 4);
                }
            }

            if (c2 == 'M') // %sM : State of the sensible offset
            {
                const int16_t threshold = Printer::senseOffsetControl.limits().thresholdDigits;
                if (Printer::zMotion.compensationEnabled() && threshold > 0) {
                    if (Printer::senseOffsetControl.inLearningRange() && Printer::pause.allowsQueueAdvance())
                        addStringP(PSTR("^"));
                    else
                        addStringP(PSTR("@"));
                    addInt(threshold, 5);
                } else {
                    addStringP(ui_text_off);
                }
            }
            if (c2 == 'm') // %sm : State of the sensible pressure in eeprom
            {
                addInt(Printer::senseOffsetControl.storedLimits().thresholdDigits, 5);
            }
            if (c2 == 'o') // %so : State of the sensible pressure maxoffset in eeprom
            {
                addInt(Printer::senseOffsetControl.storedLimits().maxMicrometers, 5);
            }
            if (c2 == 'a') // %sa : State of the sensible pressure autostarter
            {
                addStringP(Printer::senseOffsetControl.autoStart() ? ui_text_on : ui_text_off);
            }

            if (c2 == '1') // %s1 : current value of the strain gauge
            {
                int16_t digits;
                if (Printer::strainGauge.readDigits(HAL::timeInMilliseconds(), digits))
                    addInt(digits, 5);
                else
                    addStringP(PSTR("-----"));
            }

            if (c2 == 'k') // %sk : Positioning coordinate system for XY (move by gode or directoffset)
            {
                if (Printer::manualMotion.coordinateSystem() == KOSYS_GCODE) {
                    addStringP(PSTR(UI_TEXT_MOVE_MODE_GCODE));
                } else /* if (Printer::manualMotion.coordinateSystem() == KOSYS_DIRECTOFFSET) */ {
                    addStringP(PSTR(UI_TEXT_MOVE_MODE_OFFSET));
                }
            }

            if (c2 == 'K') // %sK : Feedrate source config for direct positioning moves
            {
                if (Printer::manualMotion.feedrateSource() == FEEDRATE_DIRECTCONFIG) {
                    addStringP(PSTR(UI_TEXT_MOVE_FEEDRATE_STANDARD));
                } else /* if (Printer::manualMotion.feedrateSource() == FEEDRATE_GCODE) */ {
                    addStringP(PSTR(UI_TEXT_MOVE_MODE_GCODE));
                }
            }

            if (c2 == 'f') // %sf : Feedrate for menu postition xy
            {
                if (Printer::manualMotion.feedrateSource() == FEEDRATE_DIRECTCONFIG) {
                    addInt(STANDARD_POSITION_FEEDRATE_XY, 3);
                } else /* if (Printer::manualMotion.feedrateSource() == FEEDRATE_GCODE) */ {
                    addInt(Printer::requestedFeedrate(), 3);
                }
                addStringP(PSTR("mm/s"));
            }
            if (c2 == 'F') // %sF : Feedrate for menu postition z
            {
                if (Printer::manualMotion.feedrateSource() == FEEDRATE_GCODE && Printer::requestedFeedrate() <= STANDARD_POSITION_FEEDRATE_Z) {
                    addInt(Printer::requestedFeedrate(), 3);
                } else {
                    addInt(STANDARD_POSITION_FEEDRATE_Z, 3);
                }
                addStringP(PSTR("mm/s"));
            }

            break;
        }
        case 'S': {
            if (c2 == '0')
                addFloat(extruder[0].stepsPerMM, 3, 0); // %S0 : Steps per mm extruder0
#if NUM_EXTRUDER > 1
            else if (c2 == '1')
                addFloat(extruder[1].stepsPerMM, 3, 0); // %S1 : Steps per mm extruder1
#endif
            else if (c2 == 'z')
                addFloat(Printer::manualMotion.steps(Z_AXIS) * Printer::mmPerStep(Z_AXIS) * 1000.0f, 4, 1); // %Sz : Mikrometer per Z-Single_Step (Z_Axis)
            else if (c2 == 's')
                addFloat(scanStartLiftMm(), 1, 1); // %Ss : active current value of defaultHeatBedScanLiftMm
            break;
        }
        case 'p': {
            if (c2 >= 'x' && c2 <= 'z') {
                const uint8_t axis = c2 - 'x';
                const bool paused = Printer::pause.isPaused();
                const uint8_t mode = Printer::manualMotion.mode(axis);
                if (axis == Z_AXIS && paused) {
                    addStringP(PSTR(UI_TEXT_MOVE_MODE_SINGLE_MOVE));
                } else {
                    switch (mode) {
                    case MOVE_MODE_SINGLE_STEPS:
                        addFloat(Printer::manualMotion.steps(axis) * Printer::mmPerStep(axis) * 1000.0f,
                                 1, axis == Z_AXIS ? 1 : 0);
                        addStringP(PSTR(" um"));
                        break;
                    case MOVE_MODE_1_MM: addStringP(PSTR(UI_TEXT_MOVE_MODE_1_MM)); break;
                    case MOVE_MODE_10_MM: addStringP(PSTR(UI_TEXT_MOVE_MODE_10_MM)); break;
                    case MOVE_MODE_50_MM: addStringP(PSTR(UI_TEXT_MOVE_MODE_50_MM)); break;
                    case MOVE_MODE_SINGLE_MOVE: addStringP(PSTR(UI_TEXT_MOVE_MODE_SINGLE_MOVE)); break;
                    }
                }
                const bool offset = axis == Z_AXIS || mode == MOVE_MODE_SINGLE_MOVE
                    || Printer::manualMotion.coordinateSystem() == KOSYS_DIRECTOFFSET || paused;
#if UI_COLS <= 16
                addStringP(PSTR(" "));
#else
                addStringP(PSTR(" ("));
#endif
                addStringP(offset ? PSTR(UI_TEXT_MOVE_MODE_OFFSET) : PSTR(UI_TEXT_MOVE_MODE_GCODE));
#if UI_COLS > 16
                addStringP(PSTR(")"));
#endif
                break;
            }
            if (c2 == 'l') // Emergency pause minimum in DMS digits.
            {
                addLong(Printer::pressureProtection.pauseLimits().minimum, 6);
                break;
            }
            if (c2 == 'h') // Emergency pause maximum in DMS digits.
            {
                addLong(Printer::pressureProtection.pauseLimits().maximum, 6);
                break;
            }
            if (c2 == 'L') // Z stop and extrusion inhibit minimum in DMS digits.
            {
                addLong(Printer::pressureProtection.stopLimits().minimum, 6);
                break;
            }
            if (c2 == 'H') // Z stop and extrusion inhibit maximum in DMS digits.
            {
                addLong(Printer::pressureProtection.stopLimits().maximum, 6);
                break;
            }
            break;
        }
    }
}

void UIDisplay::renderCompensationField(char c1, char c2) {
    switch (c1) {
        case 'C': {
            if (c2 == 'U') // %CU : digit flow lower limit
            {
                addInt(Printer::digitCompensation.flowProfile().minDigits, 5);
            } else if (c2 == 'O') // %CO : digit flow higher limit
            {
                addInt(Printer::digitCompensation.flowProfile().maxDigits, 5);
            } else if (c2 == 'F') // %CF : digit flow flowrate
            {
                addInt(Printer::digitCompensation.flowProfile().extrusionPercent, 3);
            } else if (c2 == 'E')                                 // %CE : digit flow feedrate
            {
                addInt(Printer::digitCompensation.flowProfile().speedPercent, 3);
            }
            break;
        }
        case 'L': {
            const auto& layers = Printer::layers;
            if (c2 == 'C') // %LC : Current Layer (Queue)
            {
                addFloat(layers.currentLayerSteps() * Printer::mmPerStep(Z_AXIS), 3, 2);
                break;
            } else if (c2 == 'H') // %LH : Layer Height
            {
                addFloat((layers.currentLayerSteps() - layers.previousLayerSteps()) * Printer::mmPerStep(Z_AXIS), 1, 2);
                break;
            } else if (c2 == 'P') // %LP : ECMP %
            {
                addFloat(Printer::extrusionCompensation.ratio() * 100, 1, 2);
                break;
            } else if (c2 == 'm') // %Lm : Fade start
            {
                addFloat(layers.fadeStartSteps() * Printer::mmPerStep(Z_AXIS), 1, 2);
                break;
            } else if (c2 == 'M') // %LM : Fade end
            {
                addFloat(bedMeshFadeEndSteps() * Printer::mmPerStep(Z_AXIS), 2, 2);
                break;
            }
            break;
        }
        case 'w': //wobblefix
        {
            if (c2 == 'x') // %wx : current wobblefix offset in x [um] (Bauchtanz)
            {
                addInt(Printer::wobbleCorrection.offsetMM(X_AXIS) * 1000, 4);
                break;
            } else if (c2 == 'y') // %wy : current wobblefix offset in y [um] (Bauchtanz)
            {
                addInt(Printer::wobbleCorrection.offsetMM(Y_AXIS) * 1000, 4);
                break;
            }

            else if (c2 == 'a') // %wa : current wobblefix amplitude for X
            {
                addInt(Printer::wobbleCorrection.profile().xMicrometers, 4);
                break;
            } else if (c2 == 'b') // %wb : current wobblefix amplitude for Y(x_0)
            {
                addInt(Printer::wobbleCorrection.profile().yAtXMinMicrometers, 4);
                break;
            } else if (c2 == 'c') // %wc : current wobblefix amplitude for Y(x_245)
            {
                addInt(Printer::wobbleCorrection.profile().yAtXMaxMicrometers, 4);
                break;
            } else if (c2 == 'P') // %wP : current wobblefix phase for YX-wobble (Bauchtanz)
            {
                addInt(long(float(Printer::wobbleCorrection.profile().phase) * 1.8f), 4);
                break;
            }

            break;
        }
    }
}

void UIDisplay::setStatusP(PGM_P txt, bool error) {
    if (!error && Printer::isUIErrorMessage()) {
        return;
    }

    uint8_t i = 0;
    while (i < UI_COLS) {
        uint8_t c = pgm_read_byte(txt++);
        if (!c)
            break;
        statusMsg[i++] = c;
    }
    statusMsg[i] = 0;
    if (error)
        Printer::setUIErrorMessage(true);

} // setStatusP

void UIDisplay::setStatus(char* txt, bool error) {
    if (!error && Printer::isUIErrorMessage())
        return;

    uint8_t i = 0;
    while (*txt && i < UI_COLS)
        statusMsg[i++] = *txt++;
    statusMsg[i] = 0;

    if (error)
        Printer::setUIErrorMessage(true);

} // setStatus

