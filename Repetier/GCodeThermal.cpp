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

// Temperature/fan command handlers; control and sensor conversion live in TemperatureControl.cpp and TemperatureSensors.cpp.

#include "Repetier.h"
#include "GCodeCommands.h"
#include "CaseFan.h"

namespace GCodeCommands {

static bool hotendToolAvailable(bool hasTool, uint8_t tool) {
    if (!hasTool || tool < NUM_EXTRUDER)
        return true;
    Com::printFLN(PSTR("Invalid temperature tool T"), tool);
    return false;
}

static bool completeHeatWait(TemperatureController::WaitResult result) {
    if (result == TemperatureController::WaitResult::Reached)
        return true;
    Printer::stopForHeatWaitFault();
    return false;
}

static void noteHeatRequest(const TemperatureController& heater, int32_t requested) {
    if (TemperatureController::isHeatingTarget(requested) && heater.heatingRequested()
        && !Printer::heatingInhibited() && !Printer::blockAll && !Printer::printJob.externalChangesBlocked())
        Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
}

void setHotendTemperature(GCode* com) {
    // Snapshot the command before the motion wait can reenter foreground service.
    const bool hasTarget = com->hasS(), hasTool = com->hasT();
    const int32_t target = hasTarget ? com->S : 0;
    const bool waitRequested = com->hasP();
    const uint8_t tool = hasTool ? com->T : 0;
    if (!hotendToolAvailable(hasTool, tool))
        return;
    if (Printer::isAnyTempsensorDefect()) {
        reportTempsensorAndHeaterErrors();
        return;
    }

    // Non-waiting positive temperature changes take effect immediately.
    // Explicit off requests and requested waits service the motion boundary.
    const bool heaterOff = hasTarget && target == 0;
    if ((waitRequested || heaterOff) && !Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume) && !heaterOff)
        return;

    if (hasTarget) {
        const uint8_t selected = hasTool ? tool : Extruder::current->id;
        Extruder::setTemperatureForExtruder(target, selected);
        noteHeatRequest(extruder[selected].tempControl, target);
    }
}

void reportTemperature(GCode* com) {
    Commands::printTemperatures(com->hasX());
}

void startPartFan(GCode* com) {
    Commands::setFanSpeed(com->hasS() ? (uint8_t)RMath::clamp(com->S, 0, 255) : (uint8_t)255);
}

void stopPartFan() {
    Commands::setFanSpeed(0);
}

void waitForHotend(GCode* com) {
    const bool hasTarget = com->hasS(), hasTool = com->hasT();
    const int32_t target = hasTarget ? com->S : 0;
    const uint8_t tool = hasTool ? com->T : 0;
    if (!hotendToolAvailable(hasTool, tool))
        return;
    if (Printer::isAnyTempsensorDefect()) {
        reportTempsensorAndHeaterErrors();
        return;
    }

    Printer::idleStatus.cancel();
    if (!Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))
        return;

    Extruder* actExtruder = hasTool ? &extruder[tool] : Extruder::current;
    if (hasTarget) {
        Extruder::setTemperatureForExtruder(target, actExtruder->id);
        noteHeatRequest(actExtruder->tempControl, target);
        if (target > 0 && actExtruder->tempControl.targetTemperatureC == 0) {
            completeHeatWait(TemperatureController::WaitResult::Unmet);
            return;
        }
    }

    if (completeHeatWait(actExtruder->tempControl.waitForTargetTemperature(TemperatureController::WaitMode::GCode)))
        Printer::idleStatus.schedule(HAL::timeInMilliseconds());
}

void waitForTemperatures() {
    static_assert(NUM_TEMPERATURE_LOOPS <= 8, "Heater wait participant mask is too small");
    uint8_t participants = 0;
    bool waiting = false;
    const auto observe = [&] {
        const millis_t now = HAL::timeInMilliseconds();
        uint8_t active = 0;
        waiting = false;
        for (uint8_t h = 0; h < NUM_TEMPERATURE_LOOPS; ++h) {
            const auto& heater = *tempController[h];
            if (!heater.heatingRequested()) continue;
            active |= uint8_t(1u << h);
            if (!heater.readingFresh(now) || !heater.withinTargetTolerance(TEMP_TOLERANCE)) waiting = true;
        }
        // An observed participant loss cancels this invocation. Active
        // retargets and newly active heaters join the same fresh ready pass.
        const bool retained = (participants & uint8_t(~active)) == 0;
        participants = active;
        return retained;
    };
    if (Printer::heatingInhibited() || Printer::printJob.commandsBlocked()) return;
    MachineInactivity::WaitOwner activity(Printer::inactivity);
    observe();
    do {
        if (waiting) activity.admit();
        Commands::checkForPeriodicalActions(WaitHeater);
        if (Printer::heatingInhibited() || Printer::printJob.commandsBlocked()) return;
        if (!observe()) {
            completeHeatWait(TemperatureController::WaitResult::Cancelled);
            return;
        }
    } while (waiting);
}

void setBedTemperature(GCode* com) {
    if (Printer::isAnyTempsensorDefect()) {
        reportTempsensorAndHeaterErrors();
        return;
    }
    if (com->hasS()) {
        const int32_t target = com->S;
        Extruder::setHeatedBedTemperature(target);
        noteHeatRequest(heatedBedController, target);
    }
}

void waitForBed(GCode* com) {
    const bool hasTarget = com->hasS();
    const int32_t target = hasTarget ? com->S : 0;
    if (Printer::isAnyTempsensorDefect()) {
        reportTempsensorAndHeaterErrors();
        return;
    }
    Printer::idleStatus.cancel();
    if (!Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))
        return;
    if (hasTarget) {
        Extruder::setHeatedBedTemperature(target);
        noteHeatRequest(heatedBedController, target);
        if (target > 0 && heatedBedController.targetTemperatureC == 0) {
            completeHeatWait(TemperatureController::WaitResult::Unmet);
            return;
        }
    }

    if (completeHeatWait(heatedBedController.waitForTargetTemperature(TemperatureController::WaitMode::GCode)))
        Printer::idleStatus.schedule(HAL::timeInMilliseconds() + 5000);
}

void setCaseLight(GCode* com) {
    if(!Lighting::available()) {
        Com::printErrorFLN(PSTR("M355: no light output"));
        return;
    }
    if(com->hasS() && com->S!=0 && com->S!=1) {
        showInvalidSyntax(com->M);
        return;
    }
    const bool on=com->hasS()?com->S!=0:!AccessoryOutputs::state(AccessoryOutputs::Output::CaseLight);
    AccessoryOutputs::set(AccessoryOutputs::Output::CaseLight,on);
    Com::printFLN(PSTR("M355: light "),int(on));
}

#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && X45_IS_CASE_FAN
void turnOnCaseFan() {
    CaseFan::turnOn();
}

void scheduleCaseFanOff(GCode* pCommand) {
    if (pCommand->hasS() && !CaseFan::setOffDelaySeconds(pCommand->S)) {
        showInvalidSyntax(pCommand->M);
        return;
    }

    CaseFan::requestOff(pCommand->hasP());
}
#endif

#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
static void reportFet(bool on, const char* label) {
    Com::printF(label);
    Com::printFLN(on ? PSTR(" on") : PSTR(" off"));
}

static __attribute__((noinline)) void setFetAndReport(AccessoryOutputs::Output output, uint8_t index, bool on, const char* label) {
    AccessoryOutputs::set(output, on);
    reportFet(on, label);
    EEPROM::storeFet(index, AccessoryOutputs::state(output));
}

void setAccessoryFet(GCode* pCommand) {
    if (pCommand->hasP()) {
        if ((pCommand->P == 1 && X42_PIN > -1 && HOTEND_COOLER_USES_PIN(X42_PIN))
            || (pCommand->P == 2 && X44_PIN > -1 && HOTEND_COOLER_USES_PIN(X44_PIN))
            || (pCommand->P == 3 && X45_PIN > -1 && HOTEND_COOLER_USES_PIN(X45_PIN))) {
            Com::printErrorFLN(PSTR("M3300: output used by hotend cooler"));
            return;
        }
        switch (pCommand->P) {
#if FET1_IS_ACCESSORY
        case 1: {
            if (pCommand->hasS()) {
                setFetAndReport(AccessoryOutputs::Output::Fet1, 1, pCommand->S != 0, PSTR("24V X42 FET1"));
            }
            break;
        }
#endif // FET1 accessory output
#if FET2_IS_ACCESSORY
        case 2: {
            if (pCommand->hasS()) {
                setFetAndReport(AccessoryOutputs::Output::Fet2, 2, pCommand->S != 0, PSTR("24V X44 FET2"));
            }
            break;
        }
#endif // FET2 accessory output
#if FET3_IS_ACCESSORY || X45_IS_CASE_FAN
        case 3: {
            if (pCommand->hasS()) {
                const bool on = pCommand->S != 0;
                const char* label = PSTR("24V X45/BoardFan FET3");
#if FET3_IS_ACCESSORY
                setFetAndReport(AccessoryOutputs::Output::Fet3, 3, on, label);
#else
                CaseFan::overrideOutput(on);
                reportFet(on, label);
#endif
            }
            break;
        }
#endif // FET3
        }
    } else {
        showInvalidSyntax(pCommand->M);
    }
}

void setMainsOutput(GCode* pCommand) {
    if (pCommand->hasS()) {
        const bool on = pCommand->S != 0;
        AccessoryOutputs::set(AccessoryOutputs::Output::Mains, on);
        Com::printF(PSTR("230V output ="));
        Com::printFLN(on ? PSTR(" on") : PSTR(" off"));
    } else {
        showInvalidSyntax(pCommand->M);
    }
}
#endif

} // namespace GCodeCommands
