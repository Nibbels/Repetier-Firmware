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

void setHotendTemperatureWithParameters(bool hasTarget, int32_t target, bool waitRequested, bool hasTool, uint8_t tool) {
    if (Printer::isAnyTempsensorDefect()) {
        reportTempsensorAndHeaterErrors();
        return;
    }
    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());

    // TODO man müsste das in den Movecache legen!
    const bool heaterOff = hasTarget && target == 0;
    if ((waitRequested || heaterOff) && !Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume) && !heaterOff)
        return;

    if (hasTarget)
        Extruder::setTemperatureForExtruder(target, hasTool ? tool : Extruder::current->id);
}

void setHotendTemperature(GCode* com) {
    const bool hasTarget = com->hasS(), hasTool = com->hasT();
    setHotendTemperatureWithParameters(hasTarget, hasTarget ? com->S : 0, com->hasP(),
                                       hasTool, hasTool ? com->T : 0);
}

void reportTemperature(GCode* com) {
    Commands::printTemperatures(com->hasX());
}

void startPartFan(GCode* com) {
    Commands::setFanSpeed(com->hasS() ? (uint8_t)constrain(com->S, 0, 255) : (uint8_t)255);
}

void stopPartFan() {
    Commands::setFanSpeed(0);
}

void waitForHotendWithParameters(bool hasTarget, int32_t target, bool hasTool, uint8_t tool) {
    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    if (Printer::isAnyTempsensorDefect()) {
        reportTempsensorAndHeaterErrors();
        return;
    }

    Printer::idleStatus.cancel();
    if (!Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))
        return;

    Extruder* actExtruder = Extruder::current;
    if (hasTool && tool < NUM_EXTRUDER)
        actExtruder = &extruder[tool];
    if (hasTarget) {
        Extruder::setTemperatureForExtruder(target, actExtruder->id);
        if (target > 0 && actExtruder->tempControl.targetTemperatureC == 0) {
            Printer::idleStatus.schedule(HAL::timeInMilliseconds());
            return;
        }
    }

    if (fabs(actExtruder->tempControl.targetTemperatureC - actExtruder->tempControl.currentTemperatureC) < TEMP_TOLERANCE) {
        return;
    }

    millis_t currentTime = HAL::timeInMilliseconds();
    bool isTempReached;
    bool dirRising = true;     // random init
    float settarget = -1;      // random init in °C

    do {
        Commands::checkForPeriodicalActions(WaitHeater);

        // Anpassung an die neue Situation falls der Bediener am Display-Menü des Druckers während Aufheizzeit was umstellt.
        if (settarget != actExtruder->tempControl.targetTemperatureC) {
            settarget = actExtruder->tempControl.targetTemperatureC; // In °C
            dirRising = (actExtruder->tempControl.targetTemperatureC > actExtruder->tempControl.currentTemperatureC);
            if (dirRising) {
                UI_STATUS_UPD(UI_TEXT_HEATING_EXTRUDER);
            } else {
                UI_STATUS_UPD(UI_TEXT_COOLING_DOWN);
            }
        }

        isTempReached = fabs(actExtruder->tempControl.targetTemperatureC - actExtruder->tempControl.currentTemperatureC) < TEMP_TOLERANCE;

        if (!dirRising) {
            if (actExtruder->tempControl.currentTemperatureC <= MAX_ROOM_TEMPERATURE) {
                break;
                // Never wait longer than reaching lowest allowed temperature.
                // This might still be a long-run-bug if you have heated chamber/hot summer and wrong settings in MAX_ROOM_TEMPERATURE!
            }
        }
        if (abs(HAL::timeInMilliseconds() - currentTime) > 300000) {
            /* Aufheizen dauert nie länger als 5 Minuten */
            break;
        }
        if (Printer::isAnyTempsensorDefect()) {
            /* Temp sensor decoupled oder defekt? abort. */
            break;
        }
    } while (!isTempReached);


    Printer::idleStatus.schedule(HAL::timeInMilliseconds());
}

void waitForHotend(GCode* com) {
    const bool hasTarget = com->hasS(), hasTool = com->hasT();
    waitForHotendWithParameters(hasTarget, hasTarget ? com->S : 0, hasTool, hasTool ? com->T : 0);
}

void waitForTemperatures() {
    {
        bool allReached = false;
        while (!allReached && !Printer::heatingInhibited()) {
            allReached = true;
            Commands::checkForPeriodicalActions(WaitHeater);

            for (uint8_t h = 0; h < NUM_TEMPERATURE_LOOPS; h++) {
                TemperatureController* act = tempController[h];
                if (act->targetTemperatureC > MAX_ROOM_TEMPERATURE && fabs(act->targetTemperatureC - act->currentTemperatureC) > TEMP_TOLERANCE) {
                    allReached = false;
                }
            }
        }
    }
}

void setBedTemperature(GCode* com) {
    if (Printer::isAnyTempsensorDefect()) {
        reportTempsensorAndHeaterErrors();
        return;
    }
    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    if (com->hasS())
        Extruder::setHeatedBedTemperature(com->S);
}

void waitForBed(GCode* com) {
    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    if (Printer::isAnyTempsensorDefect()) {
        reportTempsensorAndHeaterErrors();
        return;
    }
    Printer::idleStatus.cancel();
    if (!Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))
        return;
    if (com->hasS()) {
        Extruder::setHeatedBedTemperature(com->S);
        if (com->S > 0 && heatedBedController.targetTemperatureC == 0) {
            Printer::idleStatus.schedule(HAL::timeInMilliseconds());
            return;
        }
    }

    bool dirRising = true; // random init
    float settarget = -1;  // random init in °C

    while (fabs(heatedBedController.currentTemperatureC - heatedBedController.targetTemperatureC) > TEMP_TOLERANCE) {
        // Init und Anpassung an die neue Situation falls der Bediener am Display-Menü des Druckers während Aufheizzeit was umstellt.
        if (settarget != heatedBedController.targetTemperatureC) {
            settarget = heatedBedController.targetTemperatureC; // In °C
            dirRising = (heatedBedController.targetTemperatureC > heatedBedController.currentTemperatureC);
            if (dirRising) {
                UI_STATUS_UPD(UI_TEXT_HEATING_BED);
            } else {
                UI_STATUS_UPD(UI_TEXT_COOLING_DOWN);
            }
        }

        Commands::checkForPeriodicalActions(WaitHeater);
        if (!dirRising && heatedBedController.currentTemperatureC <= MAX_ROOM_TEMPERATURE)
            break;
        if (Printer::isAnyTempsensorDefect())
            break;
    }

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

#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && CASE_FAN_PIN > -1
void turnOnCaseFan() {
    CaseFan::turnOn();
}

void scheduleCaseFanOff(GCode* pCommand) {
    if (pCommand->hasS()) {
        const auto seconds = pCommand->S;
        if (seconds < 0 || static_cast<uint32_t>(seconds) > UINT32_MAX / 1000UL) {
            showInvalidSyntax(pCommand->M);
            return;
        }
        CaseFan::setOffDelay(static_cast<uint32_t>(seconds) * 1000UL);
    }

    CaseFan::requestOff(pCommand->hasP());
}
#endif

#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
static __attribute__((noinline)) void setFetAndReport(AccessoryOutputs::Output output, uint8_t index, bool on, const char* label) {
    AccessoryOutputs::set(output, on);
    Com::printF(label);
    Com::printFLN(on ? PSTR(" on") : PSTR(" off"));
    EEPROM::storeFet(index, AccessoryOutputs::state(output));
}

void setAccessoryFet(GCode* pCommand) {
    if (pCommand->hasP()) {
        if ((pCommand->P == 1 && FET1 > -1 && HOTEND_COOLER_USES_PIN(FET1))
            || (pCommand->P == 2 && FET2 > -1 && HOTEND_COOLER_USES_PIN(FET2))) {
            Com::printErrorFLN(PSTR("M3300: output used by hotend cooler"));
            return;
        }
        switch (pCommand->P) {
#if FET1 > -1 && !HOTEND_COOLER_USES_PIN(FET1)
        case 1: {
            if (pCommand->hasS()) {
                setFetAndReport(AccessoryOutputs::Output::Fet1, 1, pCommand->S != 0, PSTR("24V X42 FET1"));
            }
            break;
        }
#endif // FET1 accessory output
#if FET2 > -1 && !HOTEND_COOLER_USES_PIN(FET2)
        case 2: {
            if (pCommand->hasS()) {
                setFetAndReport(AccessoryOutputs::Output::Fet2, 2, pCommand->S != 0, PSTR("24V X44 FET2"));
            }
            break;
        }
#endif // FET2 accessory output
#if FET3 > -1
        case 3: {
            if (pCommand->hasS()) {
                setFetAndReport(AccessoryOutputs::Output::Fet3, 3, pCommand->S != 0, PSTR("24V X45/BoardFan FET3"));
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

#ifdef X35_ADC_CHANNEL
void readOptionalTemperature() {
    //Com::printFLN( PSTR( "M3941 TempReader starting ..." ) );
    const float chamberTemperature = readOptionalSensorTemperature();
    Com::printFLN(PSTR("Opt Temp: "), chamberTemperature, 2);
    //Com::printFLN( PSTR( "M3941 Ended!" ) );
}
#endif

} // namespace GCodeCommands
