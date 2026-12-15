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
#include "TemperatureAdcDomain.h"
#include "GCodeInput.h"
#include "DiagnosticHistory.h"
#include "ScanProbe.h"

// A host command retains its FIFO slot for the full execution, including
// nested heater, queue and homing waits that also service the panel.
bool Commands::panelJogEntryAllowed() {
    return !Printer::printJob.externalChangesBlocked() &&
           (Printer::pause.isSettled() || !GCodeInput::peekCurrentCommand());
}

static bool deferHostForPanel(GCode* code) {
    const bool pauseOwner = Printer::pause.blocksCalibration();
    if (!pauseOwner && !uid.maintenanceOpen() && !Printer::panelJogActive())
        return false;
    // These reports are immediate and read-only. Never pass a blocked
    // command in the FIFO to reach a report behind it.
    if (!code->hasG() && code->hasM() &&
        (code->M == 105 || code->M == 114 || code->M == 115))
        return false;
    // A paused print retains its FIFO through return. An idle panel extrusion
    // releases its foreground owner after the final physical E pulse.
    if (pauseOwner)
        return true;
    if (uid.maintenanceOpen())
        uid.leaveMaintenanceForHost();
    return Printer::panelJogActive();
}

static bool serviceTransportFailure() {
    GCodeInput::serviceTransportTx();
    if(Printer::printJob.motionEmergencyPending())Printer::finishMotionFault();
    if(!Printer::printJob.emergencyLocked() && GCodeInput::transportFailed())
        Printer::stopForTransportFault();
    return Printer::printJob.emergencyLocked();
}

static void serviceThermalEmergency();

// Only the outer loop may hold a diagnostic media unit across visits. The
// unrestricted periodic scheduler can dispatch UI/panel/scan work, including
// another synchronous EEPROM owner. Never enter it with this lease active.
static void serviceDiagnosticUnit(bool terminal) {
    if (terminal) {
        serviceThermalEmergency();
        GCodeInput::readFromSerial();
    } else {
        GCodeInput::readFromSerial();
        GCodeInput::serviceEmergencyInput();
        terminal=serviceTransportFailure();
        if (!terminal) {
            Commands::serviceTemperatureTick();
            terminal=serviceTransportFailure();
        }
        if (!terminal) {
            if (!Printer::heatingInhibited() && !Printer::printJob.machineFaulted()) {
                if (HAL::takeCompensationTick()) recalculateZCompensation();
                Commands::serviceStrainGauge();
            }
            terminal=serviceTransportFailure();
        }
        // Normal LCD output (including reset delays), UI, feature and scan
        // dispatch are deferred only until the protected unit settles.
        if(terminal)serviceThermalEmergency();
    }
    if (terminal) {
        GCodeInput::popCurrentCommand(); // terminal queue, never execute
    }
    DiagnosticHistory::continueActive();
}

void Commands::commandLoop() {
    bool terminal=serviceTransportFailure();
    if(DiagnosticHistory::activeUnit()) {
        serviceDiagnosticUnit(terminal);
        return; // even if the unit completed in this visit
    }
    // Backend is already disabled and its lease settled. Consume the one
    // notification before invoking the separately owned CU062 stop entry.
    if(DiagnosticHistory::takeStorageFault() && !terminal) {
        Printer::stopForDiagnosticStorageFault(); // CU062 seam, not defined here
        terminal=Printer::printJob.emergencyLocked();
    }
    if(terminal) {
        // Give retained fault output and the actual thermal pass priority
        // over even a continuous stream of incoming rejected commands.
        checkForPeriodicalActions(NotBusy);
        GCodeInput::readFromSerial();
        GCodeInput::popCurrentCommand(); // old admitted work, never execute
        DiagnosticHistory::service(true);
        return;
    }
    GCodeInput::readFromSerial();
    GCodeInput::serviceEmergencyInput();
    serviceTransportFailure();

    // Do not start a foreground command that may run for seconds or
    // minutes before returning to the serial receive pump. A canceled or
    // terminal queue must still retire without executing.
    const bool hostScan = Calibration::zOffsetHostCommandPending();
    const bool blocked = Printer::printJob.commandsBlocked();
    // Keep queued commands in order until the host-started scan ends.
    if (!blocked && (hostScan || GCodeInput::dispatchDeferred())) {
        Commands::checkForPeriodicalActions(hostScan ? Calibrating : Processing);
        return;
    }
    // A panel output request was admitted only with an empty host FIFO.
    // Its outer UI frame has now returned. Newly received commands stay
    // queued behind this local operation, not discarded or run first.
    if (!blocked && Printer::printJob.outputRequested()) {
        Printer::printJob.servicePendingOutput(HAL::timeInMilliseconds());
        DiagnosticHistory::service();
        return;
    }
    GCode* code = GCodeInput::peekCurrentCommand();
    if (code) {
        if (!blocked && deferHostForPanel(code)) {
            Commands::checkForPeriodicalActions(Printer::pause.isPaused() ? Paused : Processing);
            return;
        }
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
    // admitted commands have retired. Idle panel output starts at the
    // next outer-loop arbitration above (including host recovery checks).
    if (!Printer::printJob.emergencyLocked() && !Printer::printJob.outputRequested() &&
        !GCodeInput::peekCurrentCommand())
        Printer::printJob.servicePendingOutput(HAL::timeInMilliseconds());
    DiagnosticHistory::service();
} // commandLoop

// Shared by the command loop and non-dispatching foreground waits.
bool Commands::serviceTemperatureTick() {
    if (!HAL::takeTemperatureTick())
        return false;
    Extruder::manageTemperatures();
    return true;
}

void Commands::serviceStrainGauge() {
    const millis_t now = HAL::timeInMilliseconds();
    const auto mode = Calibration::scanPressure.conversionMode(now);
    // Timer1 may publish a terminal fault during the preceding foreground work.
    if (Printer::printJob.emergencyLocked()) return;
    const auto before = beginSenseOffsetService(now);
    const uint8_t events = Printer::strainGauge.service(now, mode);
    finishSenseOffsetService(before, now, events);
}

static void serviceThermalEmergency() {
    // No motion, DMS, idle shutdown, pause or normal UI dispatch. Drain
    // old scheduling flags; a real fresh temperature tick owns progress.
    HAL::takeScanTick();
    HAL::takeCompensationTick();
    HAL::takeFeatureTick();
    if (Commands::serviceTemperatureTick()) {
        Lighting::serviceAlarm(HAL::timeInMilliseconds());
        uid.refreshEmergencyPage();
    }
    uid.serviceDisplay();
    Printer::strainGauge.settleTerminalTransfer(); // CU062 caller seam, pending review
}

void Commands::checkForPeriodicalActions(enum FirmwareState state) {
    if(serviceTransportFailure()) {
        serviceThermalEmergency();
        return;
    }
    GCodeInput::serviceEmergencyInput();
    // Prime and completion retain their outer owner during nested waits.
    // Service the normal receiver without dispatching its FIFO: ordinary
    // completion preserves subsequent commands; post-Stop output drains.
    // Capacity, borrowed-text and replay/backpressure stay receiver-owned.
    if (Printer::startLine.active() || Printer::printJob.completionActive())
        GCodeInput::readFromSerial();
    // Timer0 COMPB publishes the periodic flags. Only completed thermal
    // control/autotune decisions can renew the watchdog progress permission.
    if (state != NotBusy) {
        GCodeInput::keepAlive(state);
    }
    if(serviceTransportFailure()){serviceThermalEmergency();return;}

    const bool scanTickDue = HAL::takeScanTick();
    if (Printer::panelJogActive())
        Printer::servicePanelJog();

    if (HAL::takeCompensationTick()) {
        if (!HAL::temperatureTickPending()) {
            if (uid.needsFastKeyService(HAL::timeInMilliseconds()))
                uid.slowAction();
        }
        if(serviceTransportFailure()){serviceThermalEmergency();return;}
        recalculateZCompensation();
    }
    if(serviceTransportFailure()){serviceThermalEmergency();return;}

    const bool regulated = serviceTemperatureTick();
    if (regulated && serviceTransportFailure()) {uid.refreshEmergencyPage();return;}
    // Only the empty, unpaused outer loop reaches NotBusy. After the
    // temperature check, share one bounded receive visit between the
    // thermal and scan ticks. Never dispatch here or consume a second tick.
    if (state == NotBusy && (regulated || (scanTickDue && !HAL::temperatureTickPending()))
        && HAL::serialByteAvailable()) {
        GCodeInput::readFromSerial();
        GCodeInput::serviceEmergencyInput();
    }
    if (regulated) {
        if (state == WaitHeater)
            Commands::printTemperatures(); // Selfcontrolling timediff
        if(serviceTransportFailure()){uid.refreshEmergencyPage();return;}
        uid.slowAction();
    }
    if(serviceTransportFailure()){serviceThermalEmergency();return;}

    serviceStrainGauge();
    uid.serviceDisplay();
    if(serviceTransportFailure()){serviceThermalEmergency();return;}

    if (HAL::takeFeatureTick()) {
        loopFeatures();
    }

    if(serviceTransportFailure()){serviceThermalEmergency();return;}
    handleScanWorkTasks(scanTickDue);
    serviceTransportFailure();
} // checkForPeriodicalActions

void MachineInactivity::WaitOwner::admit() {
    if (owner_.waitActive_) return;
    owner_.waitActive_ = true;
    owns_ = true;
    owner_.recordActivity(HAL::timeInMilliseconds());
}

MachineInactivity::WaitOwner::~WaitOwner() {
    if (!owns_) return;
    owner_.recordActivity(HAL::timeInMilliseconds());
    owner_.waitActive_ = false;
}

bool Commands::waitForMotion(MotionWait motion, PauseWait pause) {
    const bool drainOutputs = motion == MotionWait::AllOutputs;
    // The periodic pump can run panel commands. Only one caller may drain Advance.
    static bool drainingOutputs = false;
    if (drainOutputs) {
        if (drainingOutputs)
            return false;
        drainingOutputs = true;
    }

    MachineInactivity::WaitOwner activity(Printer::inactivity);
    bool settled = false;
    auto& advance = Printer::extrusionOutput;
    while (!Printer::printJob.machineFaulted() && !Printer::printJob.commandsBlocked()) {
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
        activity.admit();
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
    // Report executed nominal coordinates in the G-code work coordinate system.
    const auto xy = Printer::xyMotion.nominalSnapshot();
    float x = xy.x * Printer::mmPerStep(X_AXIS);
    float y = xy.y * Printer::mmPerStep(Y_AXIS);
    float z = Printer::zMotion.nominalSteps() * Printer::mmPerStep(Z_AXIS);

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

        const TemperatureController& current = Extruder::current->tempControl;
        if (current.displayReadingFresh(now)) {
            Com::printF(Com::tTColon, current.currentTemperatureC, 1);
            Com::printF(Com::tSpaceSlash, current.targetTemperatureC, 0);
        }
        // Duty remains meaningful even when the channel has no current measurement.
        Com::printF(Com::tSpaceAtColon, HAL::outputDuty(current.pwmIndex));

        // Preserve the host's historical inverted raw diagnostic scale (4092 - ADC).
        if (heatedBedController.displayReadingFresh(now)) {
            Com::printF(Com::tSpaceBColon, heatedBedController.currentTemperatureC, 1);
            Com::printF(Com::tSpaceSlash, heatedBedController.targetTemperatureC, 0);
            if (showRaw) {
                Com::printF(Com::tSpaceRaw, (int)NUM_EXTRUDER);
                Com::printF(Com::tColon, TemperatureAdcDomain::RailMax - heatedBedController.currentTemperature);
            }
        }
        Com::printF(Com::tSpaceBAtColon, HAL::outputDuty(heatedBedController.pwmIndex));

#if NUM_EXTRUDER > 1
        for (uint8_t i = 0; i < NUM_EXTRUDER; i++) {
            const TemperatureController& tool = extruder[i].tempControl;
            const bool fresh = tool.displayReadingFresh(now);
            if (fresh) {
                Com::printF(Com::tSpaceT, (int)i);
                Com::printF(Com::tColon, tool.currentTemperatureC, 1);
                Com::printF(Com::tSpaceSlash, tool.targetTemperatureC, 0);
            }
            Com::printF(Com::tSpaceAt, (int)i);
            Com::printF(Com::tColon, HAL::outputDuty(tool.pwmIndex));

            if (showRaw && fresh) {
                Com::printF(Com::tSpaceRaw, (int)i);
                Com::printF(Com::tColon, TemperatureAdcDomain::RailMax - tool.currentTemperature);
            }
        }
#endif // NUM_EXTRUDER > 1

#ifdef X35_ADC_CHANNEL
        float chamberTemperature;
        if (readOptionalSensorTemperature(chamberTemperature)) {
            Com::printF(Com::tSpaceChamber);
            Com::printF(Com::tColon, chamberTemperature, 1);
            Com::printF(Com::tSpaceSlash, 0, 0);
            Com::printF(Com::tSpaceCAtColon, 0);
        }
#endif // X35_ADC_CHANNEL

        int16_t digits;
        if (Printer::strainGauge.readDigits(HAL::timeInMilliseconds(), digits)) {
            Com::printF(Com::tSpace);
            Com::printF(Com::tF);
            Com::printF(Com::tColon, (int)digits);
            Com::printF(Com::tSpaceSlash, (int)Printer::strainGauge.effectiveZeroOffset());
            Com::printF(Com::tSpaceAtColon, 0);
        }
        Com::println();
    }
} // printTemperatures

void Commands::changeFeedrateMultiply(int32_t percent) {
    // M220 S is signed 32-bit; clamp before narrowing to the AVR int.
    const int admitted = static_cast<int>(RMath::clamp(percent, 25, 500));
    Printer::setFeedrateMultiplier(admitted);

    Com::printFLN(Com::tSpeedMultiply, admitted);
} // changeFeedrateMultiply

void Commands::changeFlowrateMultiply(int32_t percent) {
    // M221 and the panel share one integer-percent ingress. Clamp before
    // narrowing and report the published value, not the rejected request.
    const int admitted = RMath::clamp(percent, 33, 300);
    Printer::setFlowMultiplier(admitted / 100.0f);
    Com::printFLN(Com::tFlowMultiply, admitted);
} // changeFlowrateMultiply

void Commands::setFanSpeed(uint8_t speed) {
    if (HAL::partFanSpeed() == speed)
        return;

    // Publish before a potentially delayed serial report.
    HAL::setPartFanSpeed(speed);
    // Repetier-Host rounds a reported value of 1 down to zero percent.
    Com::printFLN(Com::tFanspeed, speed == 1 ? 2 : speed);
}

void Commands::emergencyStop() {
    // Timer1 can now latch a terminal motion fault asynchronously. The
    // guard and reset admission must be a single interrupt transaction.
    InterruptProtectedBlock lock;
    if(Printer::printJob.emergencyLocked())return;
    HAL::resetHardwareLocked();
} // emergencyStop


