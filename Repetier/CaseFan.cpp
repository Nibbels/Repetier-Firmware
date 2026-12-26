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

#include "HAL.h"
#include "Extruder.h"
#include "CaseFan.h"

#include "AccessoryOutputs.h"
#include "MotorWake.h"

namespace CaseFan {

bool coolingRequested() {
    // Includes holding torque and the wake interval. A queued move alone
    // has not yet asserted the driver's SLEEPn input.
    if (motorWake.awakeMask()) return true;
    const millis_t now = HAL::timeInMilliseconds();
    for (uint8_t i = 0; i < NUM_TEMPERATURE_LOOPS; ++i) {
        const auto* heater = tempController[i];
        // An unknown reading (including NaN) cannot establish a cold machine.
        if (heater->sensorType && (!heater->displayReadingFresh(now)
            || !(heater->currentTemperatureC <= CASE_FAN_ON_TEMPERATURE))) return true;
    }
    return false;
}

#if X45_IS_CASE_FAN
namespace {
Mode selected = Mode::Auto;
}

Mode mode() { return selected; }
void restoreMode(Mode mode) { selected = mode; }
#endif

void service() {
    const bool cooling = coolingRequested();
    AccessoryOutputs::applyAuto(cooling);
#if X45_IS_CASE_FAN
    // Only the case fan has a forced-on override when explicitly off.
    const bool on = ThermalEmergency::faultLedger().active() || selected == Mode::On
        || (selected == Mode::Auto && cooling);
    Gpio::Pin<X45_PIN>::write(on);
#endif
}

#if X45_IS_CASE_FAN
void setMode(Mode mode) {
    restoreMode(mode);
    service();
}

void initialize() {
    Gpio::Pin<X45_PIN>::setOutput();
    service();
}

void cutForReset() {
    Gpio::Pin<X45_PIN>::low();
}
#endif
} // namespace CaseFan
