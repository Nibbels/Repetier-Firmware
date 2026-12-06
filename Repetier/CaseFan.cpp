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

#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && X45_IS_CASE_FAN
namespace CaseFan {

namespace {
millis_t offDelayMs = CASE_FAN_OFF_DELAY;
millis_t offStartedAtMs = 0;
bool offPending = false;
bool automaticOnInhibited = false;

void requestOn() {
    offPending = false;
    Gpio::Pin<X45_PIN>::high();
}
}

void initialize() {
    Gpio::Pin<X45_PIN>::setOutput();
    Gpio::Pin<X45_PIN>::low();
}

// M3300 P3 changes only this output. Pending automatic transitions keep their deadline.
void overrideOutput(bool on) {
    Gpio::Pin<X45_PIN>::write(on || ThermalEmergency::faultLedger().active());
}

void cutForReset() {
    // The terminal reset owner has stopped the PWM and motion timers.
    Gpio::Pin<X45_PIN>::low();
}

void turnOn() {
    automaticOnInhibited = false;
    requestOn();
}

bool requestOff(bool inhibitAutomatic) {
    if (inhibitAutomatic)
        automaticOnInhibited = true;
    offPending = offDelayMs != 0;
    if (offPending) {
        offStartedAtMs = HAL::timeInMilliseconds();
    } else {
        overrideOutput(false);
    }
    return offPending;
}

void setOffDelay(uint32_t delayMs) { offDelayMs = delayMs; }
uint32_t offDelay() { return offDelayMs; }

void updateFromHotendTargets() {
    // An in-flight autotune may unwind after the emergency pass. Its
    // zeroed targets must not schedule an immediate case-fan shutdown.
    if(ThermalEmergency::faultLedger().active()) {
        turnOn();
        return;
    }
    if (automaticOnInhibited)
        return;
    for (uint8_t i = 0; i < NUM_EXTRUDER; ++i) {
        if (tempController[i]->targetTemperatureC > CASE_FAN_ON_TEMPERATURE) {
            requestOn();
            return;
        }
    }
    // Cold target updates must not restart an already running cooldown.
    if (!offPending)
        requestOff(false);
}

void service() {
    if (!offPending || HAL::timeInMilliseconds() - offStartedAtMs <= offDelayMs)
        return;
    offPending = false;
    overrideOutput(false);
}

} // namespace CaseFan
#endif
