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

// Tool selection, E calibration and heater target interfaces; regulation and sensor conversion are in TemperatureControl.cpp and TemperatureSensors.cpp.

#include "Repetier.h"
#include "PhysicalEClock.h"
#include "GCodeInput.h"

#include "Eeprom.h"
#include "CaseFan.h"

// Absolute ceiling is independent of the sensor conversion range.
// The separately commissioned bed limit can only lower this ceiling.
constexpr uint16_t bedHeaterCutoffC = TemperatureController::BedAbsoluteCeilingC;

// HAL's heater duty and ADC publication slots must share the same order.
static_assert(Hotend0AdcIndex == 0 && BedAdcIndex == NUM_EXTRUDER,
              "heater ADC/PWM channel order");
#if NUM_EXTRUDER > 1
static_assert(Hotend1AdcIndex == 1, "secondary heater ADC/PWM channel order");
#endif

#if NUM_EXTRUDER > 1
__attribute__((noinline)) int32_t ToolOffsets::steps(uint8_t axis) const {
    return toSteps(mm_[axis], Printer::stepsPerMm(axis));
}

// A configured direct move settles even when an endstop clips one axis.
// Compare its executed displacement with each requested offset before accepting
// the tool geometry. The caller excludes panel actions across this transaction.
static bool moveToolOffset(int32_t dx, int32_t dy, bool toolAlreadySelected) {
    if (!dx && !dy) return true;
    const int32_t origin[] = {Printer::directSteps(X_AXIS), Printer::directSteps(Y_AXIS)};
    Printer::offsetRelativeStepsCoordinates(dx, dy, 0, 0);

    bool complete = true;
    uint8_t failedAxes = 0;
    for (uint8_t axis = X_AXIS; axis <= Y_AXIS; ++axis) {
        const int32_t request = axis == X_AXIS ? dx : dy;
        if (!request) continue;
        const uint32_t travelled = uint32_t(Printer::directSteps(axis)) - uint32_t(origin[axis]);
        if (travelled == uint32_t(request) && Printer::isAxisHomed(axis)) continue;
        complete = false;
        // A refused edit leaves the previous geometry intact. Selecting a
        // new tool changes its origin even when the carriage did not move.
        if (toolAlreadySelected || travelled) failedAxes |= 1U << axis;
    }
    if (failedAxes) {
        Printer::requireToolHoming(failedAxes);
        if (!Printer::blockAll && !Printer::printJob.commandsBlocked()) {
            Com::printErrorFLN(ui_text_home_unknown);
            showError(ui_text_set_origin, ui_text_home_unknown);
        }
    }
    return complete;
}

void ToolOffsets::adjustSecondary(bool yAxis, int8_t increment) {
    if (!EEPROM::settingsReady() || Printer::toolHomingRequired() || !Printer::printJob.isIdle() || Printer::pause.blocksCalibration() ||
        PrintLine::hasLines() || PrintLine::directMoveActive() || isAnyScanRunning() ||
        GCodeInput::flashScriptActive()) return;

    const uint8_t axis = yAxis ? Y_AXIS : X_AXIS;
    float& value = extruder[1].offsetMM.mm_[axis];
    const float next = constrain(value + increment * 0.25f,
                                 yAxis ? -2.0f : 32.0f, yAxis ? 2.0f : 36.0f);
    if (next == value) return;

    UIDisplay::ScopedActionExclusion excludePanel(uid);
    if (Extruder::current == &extruder[1] && Printer::isAxisHomed(axis)) {
        const int32_t shift = extruder[1].offsetMM.steps(axis) - toSteps(next, Printer::stepsPerMm(axis));
        if (!moveToolOffset(yAxis ? 0 : shift, yAxis ? shift : 0, false))
            return;
    }

    // Keep live geometry aligned with the completed physical correction even
    // if this write latches a terminal EEPROM fault. Boot restores passively.
    value = next;
    Printer::updateXYTravelLimits();
    if (EEPROM::settingsReady() && !Printer::printJob.commandsBlocked())
        EEPROM::storeSecondaryToolOffset(yAxis, next);
}
#endif

void Extruder::initHeatedBed() {
    heatedBedController.updateTempControlVars();
} // initHeatedBed


/** \brief Initalizes all extruder.
Updates the pin configuration needed for the extruder and activates extruder 0.
Starts a interrupt based analog input reader, which is used by simple thermistors
for temperature reading.
*/
void Extruder::initExtruder() {
    uint8_t i;
    Extruder::current = &extruder[0];
    Printer::extrusionOutput.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled);




#if defined(EXT0_STEP_PIN) && EXT0_STEP_PIN > -1
    SET_OUTPUT(EXT0_DIR_PIN);
    SET_OUTPUT(EXT0_STEP_PIN);
#endif // defined(EXT0_STEP_PIN) && EXT0_STEP_PIN>-1

#if defined(EXT1_STEP_PIN) && EXT1_STEP_PIN > -1 && NUM_EXTRUDER > 1
    SET_OUTPUT(EXT1_DIR_PIN);
    SET_OUTPUT(EXT1_STEP_PIN);
#endif // defined(EXT1_STEP_PIN) && EXT1_STEP_PIN>-1 && NUM_EXTRUDER>1

    for (i = 0; i < NUM_EXTRUDER; ++i) {
        Extruder* act = &extruder[i];
        ExtruderEnablePins::configure(i);
        act->tempControl.lastTemperatureUpdate = HAL::timeInMilliseconds();
        act->tempControl.updateTempControlVars();
    }
} // initExtruder

bool Extruder::selectExtruderById(uint8_t extruderId, bool waitThroughPause) {
    // Keep panel actions excluded through the XY-offset move as well as
    // the initial E drain. A nested tool switch must not undo the handoff.
    UIDisplay::ScopedActionExclusion exclusion(uid);
    const auto pauseWait = waitThroughPause ? Commands::PauseWait::Resume : Commands::PauseWait::Cancel;
    if (!Commands::waitForMotion(Commands::MotionWait::AllOutputs, pauseWait))
        return false;

#if NUM_EXTRUDER > 1
    if (Printer::toolHomingRequired()) return false;
    if (extruderId >= NUM_EXTRUDER || extruderId == current->id)
        return true;
    // A scan may have started during the drain. Both fit a fixed probe
    // location with the selected nozzle and its observed XY offset.
    if (isAnyScanRunning())
        return false;

    // Correct X and Y on homed axes. Homing positions the other axes later.
    int32_t dx = 0;
    int32_t dy = 0;
    if (Printer::isAxisHomed(X_AXIS))
        dx = current->offsetMM.steps(X_AXIS) - extruder[extruderId].offsetMM.steps(X_AXIS);
    if (Printer::isAxisHomed(Y_AXIS))
        dy = current->offsetMM.steps(Y_AXIS) - extruder[extruderId].offsetMM.steps(Y_AXIS);

    // The requested tool index was checked above. Compute its fixed
    // motor channel before the coherent pointer/inhibit publication.
    static_assert(NUM_EXTRUDER == 2, "fitted extruder channels");
    const uint8_t wakeChannel = extruderId == 0 ? 8U : 16U;
    {
        InterruptProtectedBlock lock;
        current = &extruder[extruderId];
        if (!motorWake.readyFor(wakeChannel))
            Printer::extrusionOutput.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled);
        Printer::extrusionOutput.resetDirection();
        Printer::extrusionOutput.setAdvanceEnabled(current->advanceL != 0);
    }
    applyCurrentSettings();
    if (!moveToolOffset(dx, dy, true) || Printer::blockAll || Printer::printJob.commandsBlocked())
        return false;

    uid.setStatusP(current->id == 0 ? PSTR("Extruder 0") : PSTR("Extruder 1"));
    uid.refreshPage();
#else
    (void)extruderId;
#endif
    return true;
}

void Extruder::applyCurrentSettings() {
    Printer::applyToolMotionSettings(Extruder::current->stepsPerMM,
                                    Extruder::current->maxFeedrate, Extruder::current->maxAcceleration);

    const float minimumESpeed = 1.41 * Extruder::current->maxAcceleration * sqrt(2.0f / (Extruder::current->stepsPerMM * Extruder::current->maxAcceleration));
    // Preserve the established Direct-start minimum without changing the
    // configured field or retaining a previous calibration's higher minimum.
    const float effectiveJerk = minimumESpeed > current->maxEJerk ? minimumESpeed : current->maxEJerk;
    const bool changed = motionJerk_ != effectiveJerk;
    motionJerk_ = effectiveJerk;
    if (effectiveJerk > current->maxEJerk && changed)
        Com::printFLN(PSTR("E jerk effective: "), effectiveJerk);

    Printer::pause.setParkSteps(E_AXIS, long(Printer::stepsPerMm(E_AXIS) * SCRIPT_RETRACT_MM));

    const uint32_t stepInterval = PhysicalEClock::prepareInterval(
        Extruder::current->maxFeedrate, Extruder::current->stepsPerMM);
    Printer::extrusionOutput.setStepInterval(stepInterval);
    if (!stepInterval) {
        // Unrepresentable physical period is not permission to move faster.
        motionJerk_ = 0;
        Printer::setAxisMaxFeedrate(E_AXIS, 0);
        Printer::latchMotionFault();
    } else {
        const float fmax = HAL::maxExtruderTimerFrequency() /
            (float(stepInterval) * Printer::stepsPerMm(E_AXIS));
        if (fmax < Printer::axisMaxFeedrate(E_AXIS))
            Printer::setAxisMaxFeedrate(E_AXIS, fmax);
    }
    Extruder::current->tempControl.updateTempControlVars();
}

bool Extruder::hasActiveHotendTarget() {
    for (uint8_t i = 0; i < NUM_EXTRUDER; ++i)
        if (tempController[i]->targetTemperatureC > 0)
            return true;
    return false;
}

void Extruder::setTemperatureForExtruder(float temperatureInCelsius, uint8_t extr) {
    if (extr >= NUM_EXTRUDER) {
        // do not set the temperature for an extruder which is not present - this attempt could heat up the extruder without any control and could significantly overheat the extruder
        if (temperatureInCelsius > 0)
            Com::printFLN(PSTR("Invalid temperature tool T"), extr);
        return;
    }

    TemperatureController* tc = tempController[extr];
    if (temperatureInCelsius > tc->heaterCutoffC)
        temperatureInCelsius = tc->heaterCutoffC;
    if (temperatureInCelsius < 0)
        temperatureInCelsius = 0;
    if (Printer::heatingInhibited() || tc->isSensorDefect() || tc->isSensorDecoupled())
        temperatureInCelsius = 0;
    if (tc->sensorType == 0)
        temperatureInCelsius = 0;
    tc->setTargetTemperature(temperatureInCelsius);
    temperatureInCelsius = tc->targetTemperatureC;
    tc->updateTempControlVars();

    Com::printF(Com::tTargetExtr, extr, 0);
    Com::printFLN(Com::tColon, temperatureInCelsius, 0);

#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && CASE_FAN_PIN > -1
    CaseFan::updateFromHotendTargets();
#endif // (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && CASE_FAN_PIN > -1

} // setTemperatureForExtruder

void Extruder::setTemperatureForAllExtruders(float temperatureInCelsius) {
    for (uint8_t extrNr = 0; extrNr < NUM_EXTRUDER; extrNr++)
        Extruder::setTemperatureForExtruder(temperatureInCelsius, extrNr);
}

void Extruder::setHeatedBedTemperature(float temperatureInCelsius) {
    const float limit = RMath::min(float(HEATED_BED_MAX_TEMP), float(heatedBedController.maximumTargetC()));
    if (temperatureInCelsius > limit) {
        // A commissioned ceiling can leave no active target in the permitted
        // range. Do not silently downgrade an active request to passive.
        temperatureInCelsius = TemperatureController::isHeatingTarget(temperatureInCelsius)
            && !TemperatureController::isHeatingTarget(limit) ? 0 : limit;
    }
    if (temperatureInCelsius < 0)
        temperatureInCelsius = 0;
    if (Printer::heatingInhibited() || heatedBedController.isSensorDefect() || heatedBedController.isSensorDecoupled())
        temperatureInCelsius = 0;

    if (heatedBedController.targetTemperatureC == temperatureInCelsius) {
        // Autotune holds a zero normal target while driving its own PWM.
        // An explicit off command must still revoke duty and cancel that tune.
        if (!TemperatureController::isHeatingTarget(temperatureInCelsius))
            heatedBedController.setTargetTemperature(temperatureInCelsius);
        return; // don't flood log with messages if killed
    }

    heatedBedController.setTargetTemperature(temperatureInCelsius);

    Com::printFLN(Com::tTargetBedColon, heatedBedController.targetTemperatureC, 0);
} // setHeatedBedTemperature

float Extruder::getHeatedBedTemperature() {
    return heatedBedController.currentTemperatureC;
} // getHeatedBedTemperature

void Extruder::disableAllExtruders() {
    {
        InterruptProtectedBlock lock;
        motorWake.beforeDisable(0x18);
        const int16_t discarded = Printer::extrusionOutput.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled);
        Printer::pause.discardPendingExtrusion(discarded);
        for (uint8_t i = 0; i < NUM_EXTRUDER; ++i) {
            ExtruderEnablePins::write(i, false);

        }
    }

    cleanupEPositions();
} // disableAllExtruders

Extruder* Extruder::current;
float Extruder::motionJerk_ = 0;

Extruder extruder[NUM_EXTRUDER] = {
    { 0,
      { EXT0_X_OFFSET_MM, EXT0_Y_OFFSET_MM },
      EXT0_STEPS_PER_MM,
      EXT0_MAX_FEEDRATE,
      EXT0_MAX_ACCELERATION,
      EXT0_MAX_START_FEEDRATE,
      EXT0_ADVANCE_L,
      {
          0, EXT0_TEMPSENSOR_TYPE, EXT0_HOTEND_PROFILE.maxTemperatureC, 0, 0, 0,
          0,
          0,
          EXT0_HOTEND_PROFILE.pidDriveMax,
          EXT0_HOTEND_PROFILE.pidDriveMin,
          EXT0_HOTEND_PROFILE.pidPGain,
          EXT0_HOTEND_PROFILE.pidIGain,
          EXT0_HOTEND_PROFILE.pidDGain,
          EXT0_HOTEND_PROFILE.pidMax,
          0,
          0,
          0,
          0, 0,
          0,
          0,
          0,
          0 //uint8_t paused
      }
    }

#if NUM_EXTRUDER > 1
    ,
    { 1,
      { EXT1_X_OFFSET_MM, EXT1_Y_OFFSET_MM },
      EXT1_STEPS_PER_MM,
      EXT1_MAX_FEEDRATE,
      EXT1_MAX_ACCELERATION,
      EXT1_MAX_START_FEEDRATE,
      EXT1_ADVANCE_L,
      {
          1, EXT1_TEMPSENSOR_TYPE, EXT1_HOTEND_PROFILE.maxTemperatureC, 0, 0, 0,
          0,
          0,
          EXT1_HOTEND_PROFILE.pidDriveMax,
          EXT1_HOTEND_PROFILE.pidDriveMin,
          EXT1_HOTEND_PROFILE.pidPGain,
          EXT1_HOTEND_PROFILE.pidIGain,
          EXT1_HOTEND_PROFILE.pidDGain,
          EXT1_HOTEND_PROFILE.pidMax,
          0,
          0,
          0,
          0, 0,
          0,
          0,
          0,
          0 //uint8_t paused
      }
    }
#endif // NUM_EXTRUDER>1
};

TemperatureController heatedBedController = {
    NUM_EXTRUDER, HEATED_BED_SENSOR_TYPE, bedHeaterCutoffC, 0, 0, 0,
    0,
    0,
    HEATED_BED_PID_INTEGRAL_DRIVE_MAX,
    HEATED_BED_PID_INTEGRAL_DRIVE_MIN,
    HEATED_BED_PID_PGAIN,
    HEATED_BED_PID_IGAIN,
    HEATED_BED_PID_DGAIN,
    HEATED_BED_PID_MAX,
    0,
    0,
    0,
    0, 0,
    0,
    0,
    0,
    0 //uint8_t paused
};

TemperatureController* tempController[NUM_TEMPERATURE_LOOPS] = {
    &extruder[0].tempControl

#if NUM_EXTRUDER > 1
    ,
    &extruder[1].tempControl
#endif // NUM_EXTRUDER>1

    ,
    &heatedBedController
};
