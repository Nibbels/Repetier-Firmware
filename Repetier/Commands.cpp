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

// Foreground command loop, periodic services and waits; GCodeCommands.cpp dispatches command handlers.

#include "Repetier.h"
#include "GCodeInput.h"
#include "DiagnosticHistory.h"
#include "ScanProbe.h"


static bool serviceTransportFailure() {
    GCodeInput::serviceTransportTx();
    if(Printer::printJob.motionEmergencyPending())Printer::finishMotionFault();
    if(!Printer::printJob.emergencyLocked() && GCodeInput::transportFailed())
        Printer::stopForTransportFault();
    return Printer::printJob.emergencyLocked();
}

void Commands::commandLoop() {
    if(serviceTransportFailure()) {
        // Give retained fault output and the actual thermal pass priority
        // over even a continuous stream of incoming rejected commands.
        checkForPeriodicalActions(NotBusy);
        GCodeInput::readFromSerial();
        GCodeInput::popCurrentCommand(); // old admitted work, never execute
        DiagnosticHistory::service();
        return;
    }
    GCodeInput::readFromSerial();
    serviceTransportFailure();

    // Do not start a foreground command that may run for seconds or
    // minutes before returning to the serial receive pump. A canceled or
    // terminal queue must still retire without executing.
    GCode* code = GCodeInput::peekCurrentCommand();
    const bool hostScan = Calibration::zOffsetHostCommandPending();
    const bool blocked = Printer::printJob.commandsBlocked();
    const bool repeatsScan = hostScan && code && !code->hasG() && code->hasM() && code->M == 3900;
    // Keep ordinary commands behind the scan while allowing a repeat at the
    // head of the queue to request cancellation.
    if (!blocked && (GCodeInput::dispatchDeferred() || (hostScan && !repeatsScan))) {
        Commands::checkForPeriodicalActions(hostScan ? Calibrating : Processing);
        return;
    }
    if (code) {
        if (!blocked)
            Commands::executeGCode(code);
        GCodeInput::popCurrentCommand();
        if (Calibration::zOffsetHostCommandPending()) {
            Commands::checkForPeriodicalActions(Calibrating);
            return;
        }
        Commands::checkForPeriodicalActions(Processing); // Check heater and other stuff every n milliseconds
    } else {
        enum FirmwareState state = NotBusy;
        if (Printer::pause.isPaused()) {
            state = Paused;
        }

        Commands::checkForPeriodicalActions(state); // Check heater and other stuff every n milliseconds
    }
    // A canceled command may still have been on the stack during periodic
    // service. Do not start stop-output until that frame and all old
    // admitted commands have retired. A terminal thermal phase never outputs.
    if (!Printer::printJob.emergencyLocked() && !GCodeInput::peekCurrentCommand())
        Printer::printJob.servicePendingOutput(HAL::timeInMilliseconds());
    DiagnosticHistory::service();
} // commandLoop

static void serviceThermalEmergency() {
    // No motion, DMS, idle shutdown, pause or normal UI dispatch. Drain
    // old scheduling flags; a real fresh temperature tick owns progress.
    HAL::takeScanTick();
    HAL::takeCompensationTick();
    HAL::takeFeatureTick();
    if(HAL::takeTemperatureTick()) {
        Extruder::manageTemperatures();
        Lighting::serviceAlarm(HAL::timeInMilliseconds());
        uid.refreshEmergencyPage();
    }
}

void Commands::checkForPeriodicalActions(enum FirmwareState state) {
    if(serviceTransportFailure()) {
        serviceThermalEmergency();
        return;
    }
    // Timer0 COMPB publishes the periodic flags. Only completed thermal
    // control/autotune decisions can renew the watchdog progress permission.
    if (state != NotBusy) {
        GCodeInput::keepAlive(state);
    }
    if(serviceTransportFailure()){serviceThermalEmergency();return;}

    const bool scanTickDue = HAL::takeScanTick();

    if (HAL::takeCompensationTick()) {
        if (!HAL::temperatureTickPending()) {
            const millis_t lastButtonAt = uid.lastButtonTime();
            if (HAL::timeInMilliseconds() - lastButtonAt < 20000)
                uid.slowAction();
        }
        if(serviceTransportFailure()){serviceThermalEmergency();return;}
        recalculateZCompensation();
    }
    if(serviceTransportFailure()){serviceThermalEmergency();return;}

    if (HAL::takeTemperatureTick()) {
        Extruder::manageTemperatures();
        if(serviceTransportFailure()){uid.refreshEmergencyPage();return;}
        if (state == WaitHeater)
            Commands::printTemperatures(); // Selfcontrolling timediff
        if(serviceTransportFailure()){uid.refreshEmergencyPage();return;}
        uid.slowAction();
    }
    if(serviceTransportFailure()){serviceThermalEmergency();return;}

    const millis_t gaugeNow = HAL::timeInMilliseconds();
    Printer::strainGauge.service(gaugeNow, Calibration::scanPressure.conversionMode(gaugeNow));
    if(serviceTransportFailure()){serviceThermalEmergency();return;}

    if (HAL::takeFeatureTick()) {
        loopFeatures();
    }

    if(serviceTransportFailure()){serviceThermalEmergency();return;}
    handleScanWorkTasks(scanTickDue);
    serviceTransportFailure();
} // checkForPeriodicalActions

bool Commands::waitForMotion(MotionWait motion, PauseWait pause) {
    const bool drainOutputs = motion == MotionWait::AllOutputs;
    // The periodic pump can run panel commands. Only one caller may drain Advance.
    static bool drainingOutputs = false;
    if (drainOutputs) {
        if (drainingOutputs)
            return false;
        drainingOutputs = true;
    }

    bool settled = false;
    auto& advance = Printer::extrusionOutput;
    while (!Printer::blockAll && !Printer::printJob.commandsBlocked()) {
        bool paused;
        {
            InterruptProtectedBlock lock;
            paused = Printer::pause.isPaused();
            const bool queueAndZSettled = !PrintLine::hasLines() && !Printer::needsCMPwait();
            if (drainOutputs) {
                if (queueAndZSettled && !paused && !PrintLine::directMoveActive())
                    settled = advance.drain();
                else
                    advance.cancelDrain();
            } else {
                settled = queueAndZSettled;
            }
        }
        if (paused && pause == PauseWait::Cancel) {
            settled = false;
            break;
        }
        if (settled)
            break;
        Commands::checkForPeriodicalActions(drainOutputs && paused ? Paused : Processing);
    }

    if (drainOutputs) {
        // Stop may have taken ownership during the periodic pump. Do
        // not disarm its final single reversed step while unwinding.
        if (!Printer::printJob.stopBraking())
            advance.cancelDrain();
        drainingOutputs = false;
    }
    return settled;
}

void Commands::printCurrentPosition() {
    // Wir zeigen dem Repetier-Host wo wir gerade stehen.
    // Hier ist die reine GCode-Position interessant, sonst würde das Einrechnen des GCode-Origin auch keinen Sinn machen.
    float x = Printer::xyMotion.nominalSteps(X_AXIS) * Printer::mmPerStep(X_AXIS);
    float y = Printer::xyMotion.nominalSteps(Y_AXIS) * Printer::mmPerStep(Y_AXIS);
    // Z bleibt ein Sonderfall. Normalerweise auch hier GCode-Position
    float z = Printer::currentZPositionMM();

    x += Printer::moveTarget.workOffsetMM(X_AXIS);
    y += Printer::moveTarget.workOffsetMM(Y_AXIS);
    z += Printer::moveTarget.workOffsetMM(Z_AXIS);

    Com::printF(Com::tXColon, x, 2);
    Com::printF(Com::tSpaceYColon, y, 2);
    Com::printF(Com::tSpaceZColon, z, 2);
    Com::printFLN(Com::tSpaceEColon, Printer::moveTarget.machineMM(E_AXIS), 2);
} // printCurrentPosition

void Commands::printTemperatures(bool showRaw) {
    static millis_t lastTemperatureSignal = 0;
    millis_t now = HAL::timeInMilliseconds();
    if ((now - lastTemperatureSignal) > 1000) {
        lastTemperatureSignal = now;

        Com::printF(Com::tTColon, Extruder::current->tempControl.currentTemperatureC, 1);
        Com::printF(Com::tSpaceSlash, Extruder::current->tempControl.targetTemperatureC, 0);
        // Show output of autotune when tuning!
        Com::printF(Com::tSpaceAtColon, (HAL::outputDuty(Extruder::current->id)));

        Com::printF(Com::tSpaceBColon, Extruder::getHeatedBedTemperature(), 1);
        Com::printF(Com::tSpaceSlash, heatedBedController.targetTemperatureC, 0);

        if (showRaw) {
            Com::printF(Com::tSpaceRaw, (int)NUM_EXTRUDER);
            Com::printF(Com::tColon, (1023 << (2 - ANALOG_REDUCE_BITS)) - heatedBedController.currentTemperature);
        }
        Com::printF(Com::tSpaceBAtColon, (HAL::outputDuty(heatedBedController.pwmIndex))); // Show output of autotune when tuning!

#if NUM_EXTRUDER > 1
        for (uint8_t i = 0; i < NUM_EXTRUDER; i++) {
            Com::printF(Com::tSpaceT, (int)i);
            Com::printF(Com::tColon, extruder[i].tempControl.currentTemperatureC, 1);
            Com::printF(Com::tSpaceSlash, extruder[i].tempControl.targetTemperatureC, 0);

            Com::printF(Com::tSpaceAt, (int)i);
            Com::printF(Com::tColon, HAL::outputDuty(extruder[i].tempControl.pwmIndex)); // Show output of autotune when tuning!

            if (showRaw) {
                Com::printF(Com::tSpaceRaw, (int)i);
                Com::printF(Com::tColon, (1023 << (2 - ANALOG_REDUCE_BITS)) - extruder[i].tempControl.currentTemperature);
            }
        }
#endif // NUM_EXTRUDER

#ifdef X35_ADC_CHANNEL
        // Act as heated chamber ambient temperature for Repetier-Server 0.86.2+ ---> Letter C
        const float chamberTemperature = readOptionalSensorTemperature();
        Com::printF(Com::tSpaceChamber);
        Com::printF(Com::tColon, chamberTemperature, 1); //temp
        Com::printF(Com::tSpaceSlash, 0, 0);                   // ziel-temp
        Com::printF(Com::tSpaceCAtColon, 0);                   // leistung
#endif // X35_ADC_CHANNEL

        Com::printF(Com::tSpace);
        Com::printF(Com::tF);
        Com::printF(Com::tColon, (int)Printer::strainGauge.lastKnownDigits()); //Kraft
        Com::printF(Com::tSpaceSlash, (int)Printer::strainGauge.effectiveZeroOffset());
        Com::printF(Com::tSpaceAtColon, 0); // Ziel ^^, nein ich halte mich nur an die PWM-Syntax
        Com::println();
    }
} // printTemperatures

void Commands::changeFeedrateMultiply(int factor) {
    factor = constrain(factor, 25, 500);
    Printer::setFeedrateMultiplier(factor);

    Com::printFLN(Com::tSpeedMultiply, factor);
} // changeFeedrateMultiply

void Commands::changeFlowrateMultiply(int32_t percent) {
    // M221 and the panel share one integer-percent ingress. Clamp before
    // narrowing and report the published value, not the rejected request.
    const int admitted = constrain(percent, 33, 300);
    Printer::setFlowMultiplier(admitted / 100.0f);
    Com::printFLN(Com::tFlowMultiply, admitted);
} // changeFlowrateMultiply

void Commands::setFanSpeed(uint8_t speed, bool recalc) {
    if (HAL::partFanSpeed() == speed && !recalc)
        return;

    Printer::setMenuMode(MENU_MODE_FAN_RUNNING, speed > 0);
    // Repetier-Host rounds a reported value of 1 down to zero percent.
    Com::printFLN(Com::tFanspeed, speed == 1 ? 2 : speed);
    HAL::setPartFanSpeed(speed);
}

void Commands::adjustFanFrequency(uint8_t speed_divisor = PART_FAN_DEFAULT_PWM_SPEED_DIVISOR) {
    HAL::setPartFanDivisor(speed_divisor);
}

void Commands::adjustFanMode(uint8_t output_mode) {
    HAL::setPartFanMode(output_mode);
    Printer::setMenuMode(MENU_MODE_FAN_MODE_PDM, HAL::partFanMode() == PART_FAN_MODE_PDM);
}

void Commands::emergencyStop() {
    // Timer1 can now latch a terminal motion fault asynchronously. The
    // guard and reset admission must be a single interrupt transaction.
    InterruptProtectedBlock lock;
    if(Printer::printJob.emergencyLocked())return;
    HAL::resetHardware(); //RF2000 / RF1000!
} // emergencyStop


