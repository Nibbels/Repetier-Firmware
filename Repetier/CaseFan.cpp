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
enum class OffState : uint8_t { Idle, FirstHalf, SecondHalf };
OffState offState = OffState::Idle;
constexpr millis_t halfClockRange = 0x80000000UL;
bool automaticOnInhibited = false;

void requestOn() {
    offState = OffState::Idle;
    Gpio::Pin<X45_PIN>::high();
}
}

bool enabled() {
    return !automaticOnInhibited;
}

void restoreEnabled(bool on) {
    automaticOnInhibited = !on;
}

void initialize() {
    offState = OffState::Idle;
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

void setEnabled(bool on) {
    if (on) {
        turnOn();
    } else {
        automaticOnInhibited = true;
        offState = OffState::Idle;
        overrideOutput(false);
    }
}

void requestOff(bool inhibitAutomatic) {
    if (inhibitAutomatic)
        automaticOnInhibited = true;
    if (offDelayMs != 0) {
        offStartedAtMs = HAL::timeInMilliseconds();
        offState = OffState::FirstHalf;
    } else {
        offState = OffState::Idle;
        overrideOutput(false);
    }
}

bool setOffDelaySeconds(int32_t seconds) {
    if (seconds < 0 || uint32_t(seconds) > UINT32_MAX / 1000UL)
        return false;
    offDelayMs = uint32_t(seconds) * 1000UL;
    return true;
}

void updateFromHotendTargets() {
    // An in-flight autotune may unwind after the emergency pass. Its
    // zeroed targets must not schedule an immediate case-fan shutdown.
    if(ThermalEmergency::faultLedger().active()) {
        requestOn();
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
    if (offState == OffState::Idle)
        requestOff(false);
}

void service() {
    if (offState == OffState::Idle)
        return;
    const millis_t elapsed = HAL::timeInMilliseconds() - offStartedAtMs;
    // With at least one poll per half clock range, returning to the first
    // half after observing the second proves the elapsed clock has wrapped.
    // This also catches a poll that missed the last few milliseconds of a
    // near-full-range delay. Keep the existing strict expiry boundary.
    if (elapsed > offDelayMs ||
        (offState == OffState::SecondHalf && elapsed < halfClockRange)) {
        offState = OffState::Idle;
        overrideOutput(false);
    } else if (elapsed >= halfClockRange) {
        offState = OffState::SecondHalf;
    }
}

} // namespace CaseFan
#endif
