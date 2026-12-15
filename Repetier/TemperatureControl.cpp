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

// Temperature regulation, thermal fault latching, heater waits and autotune; ADC conversion is separate.

#include "CaseFan.h"
#include "Repetier.h"
#include "TemperatureReading.h"
#include "HotendCoolers.h"
#include "GCodeInput.h"
#include "ThermalEmergencyReport.h"
#include "ThermalRelayProfile.h"
#include "UsbSerial.h"

static uint8_t autotuneIndex = 255;
bool TemperatureController::autotuneActive(){return autotuneIndex!=255;}
static bool autotuneAbortRequested = false;
static float autotuneTemperatureLimit;
static uint8_t autotuneSensorType, autotunePowerLimit;
static float autotuneTargetC;
static uint8_t autotuneMethod;

static bool validTemperatureSample(bool supported, float temperature) {
    return supported && temperature >= MIN_DEFECT_TEMPERATURE && temperature <= MAX_DEFECT_TEMPERATURE;
}

static void stopAllHeaters() {
    for (uint8_t controller = 0; controller < NUM_TEMPERATURE_LOOPS; controller++)
        tempController[controller]->clearTargetTemperature();
}

namespace {
// Foreground-only metadata for currentTemperatureC. Publishing the converter's
// original ADC timestamp keeps newer raw samples from renewing an old result.
enum class ReadingState : uint8_t { Invalid, DisplayOnly, Control };
struct ControllerReading {
    uint32_t publishedAt;
    ReadingState state;
};
ControllerReading controllerReadings[NUM_TEMPERATURE_LOOPS];
}

bool TemperatureController::sampleForControl(HAL::HeaterSample* sample,
                                            ThermalEmergency::SensorObservation& observation) {
    ControllerReading& reading = controllerReadings[pwmIndex];
    // configureSensor invalidates the raw/converted pair even on a switch back.
    const bool supported = updateCurrentTemperature(sample, &observation, reading.state == ReadingState::Control);
    const bool valid = validTemperatureSample(supported, currentTemperatureC);
    // Conversion work can outlive the OLD converted reading. Test its age
    // before replacing its timestamp: a new result must not conceal a gap.
    const uint32_t now = HAL::timeInMilliseconds();
    if (this == &Extruder::current->tempControl
        && (reading.state == ReadingState::Invalid || now - reading.publishedAt > TemperatureReading::displayMaxAgeMs
            || !valid || !observation.rawKnown || now - observation.publishedAt > TemperatureReading::displayMaxAgeMs
            || !sensorType || !pidCalibrationValid() || !heatingRequested() || !withinTargetTolerance(TEMP_TOLERANCE)
            || isSensorDefect() || isSensorDecoupled() || targetTemperatureC > maximumTargetC() || currentTemperatureC >= effectiveCutoffC())) {
        InterruptProtectedBlock lock;
        Printer::senseOffsetControl.revokeObservationLocked();
    }
    reading.state = valid && observation.rawKnown && sensorType ? ReadingState::Control : ReadingState::Invalid;
    reading.publishedAt = observation.publishedAt;
    return valid;
}

void TemperatureController::configureSensor(uint8_t type) {
    invalidatePidCalibration();
    controllerReadings[pwmIndex].state = ReadingState::Invalid;
    sensorType = type;
}

bool TemperatureController::cachedReadingFresh(uint32_t now, bool forDisplay) const {
    ControllerReading& reading = controllerReadings[pwmIndex];
    if (reading.state == ReadingState::Invalid)
        return false;
    const uint32_t age = now - reading.publishedAt;
    if (age > TemperatureReading::displayMaxAgeMs) {
        reading.state = ReadingState::Invalid;
        return false;
    }
    if (age > TemperatureReading::controlMaxAgeMs)
        reading.state = ReadingState::DisplayOnly;
    return forDisplay || reading.state == ReadingState::Control;
}

uint16_t TemperatureController::displayReadingValidFor(uint32_t now) const {
    if (!cachedReadingFresh(now, true))
        return 0;
    return static_cast<uint16_t>(TemperatureReading::displayMaxAgeMs + 1U
        - uint32_t(now - controllerReadings[pwmIndex].publishedAt));
}

void Printer::clearHeaterTargets() { stopAllHeaters(); }

void Printer::revokeHeaterOutputsLocked() {
        senseOffsetControl.revokeObservationLocked();
        extrusionOutput.inhibit(ExtrusionOutput::Inhibit::SafetyLock);
        // Revoke every physical heater output before releasing the safety lock.
        // Target and controller cleanup below may run with interrupts enabled.
        HAL::revokeAllHeaters();
}

void Printer::latchOutputInhibit(bool thermalFault) {
    {
        InterruptProtectedBlock lock;
        flag0 |= thermalFault ? tempSensorDefectMask : legacySimulationRejectedMask;
        revokeHeaterOutputsLocked();
        if (thermalFault) HotendCoolers::forceFull();
    }
    stopAllHeaters();
}

namespace ThermalEmergency {
namespace {
Ledger<NUM_TEMPERATURE_LOOPS> ledger;
ReportCursor<NUM_TEMPERATURE_LOOPS> report;
CancellationCursor cancellation;
bool liveRequested=false,replayRequestedOnce=false;
uint32_t lastLiveReport=0,lastReplayRequest=0;
uint8_t liveChannel=0;
// Preserve the start of a contiguous invalid-sample episode across the
// existing debounce. No normal valid-sample copies or history allocation.
// Raw ADC and freshness come from the SAME conversion; do not pretend
// that a converted invalid value or software PWM is a valid measurement
// of temperature or actual electrical power.
struct InvalidEpisode {
    uint32_t started;
    float target;
    uint16_t raw;
    uint8_t admitted, sensor, limit;
    Cause cause;
    bool rawKnown, active;
};
InvalidEpisode invalid[NUM_TEMPERATURE_LOOPS]{};
}
const Ledger<NUM_TEMPERATURE_LOOPS>& faultLedger() { return ledger; }

// Single foreground producer. Terminal promotion retains the last
// accepted line, even when the ordinary bounded TX wait has failed.
bool reportPrintStop() {
    struct NormalStop {
        bool tryWriteSpan(const char* bytes, uint8_t count) {
            return !Printer::printJob.emergencyLocked() && !UsbSerial::transportFailed()
                && UsbSerial::writeStopLine(bytes, count);
        }
    } sink;
    for (uint8_t i=0; i<2; ++i)
        if (cancellation.service(true,sink)!=ReportProgress::Sent) return false;
    ReportLine status;
    status.text(PSTR("USB print stopped."));
    return status.finish() && sink.tryWriteSpan(status.data(),status.size());
}

void releaseStopReport() { cancellation.reset(); }

static Evidence capture(const TemperatureController& act, millis_t now) {
    Evidence e{};
    e.uptimeMs=now;
    e.targetC=act.targetTemperatureC;
    e.admittedDuty=HAL::outputDuty(act.pwmIndex);
    e.sensorType=act.sensorType;
    e.powerLimit=act.pidMax;
    e.valid=Evidence::Uptime|Evidence::Target|Evidence::Admitted|Evidence::SensorType|Evidence::PowerLimit;
    e.measuredC=act.currentTemperatureC;e.valid|=Evidence::Measured;
    return e;
}
// Called only after the offending output was revoked. Duty is the
// pre-revoke software value, sampled by the caller immediately before.
static void observeInvalid(uint8_t channel, const TemperatureController& act, uint8_t priorDuty,
                           const SensorObservation& observation) {
    auto& p=invalid[channel];
    if(!p.active) {
        p.started=HAL::timeInMilliseconds();
        p.target=act.targetTemperatureC;
        p.admitted=priorDuty;
        p.sensor=act.sensorType;
        p.limit=act.pidMax;
        p.raw=observation.raw;p.rawKnown=observation.rawKnown;p.cause=observation.invalidCause;
        p.active=true;
    }
}
static Evidence invalidEvidence(uint8_t channel) {
    const auto& p=invalid[channel];
    Evidence e{};
    if(p.active) {
        e.uptimeMs=p.started;e.targetC=p.target;e.admittedDuty=p.admitted;
        e.sensorType=p.sensor;e.powerLimit=p.limit;
        e.valid=Evidence::Uptime|Evidence::Target|Evidence::Admitted|Evidence::SensorType|Evidence::PowerLimit;
        if(p.rawKnown) {e.rawAdc=p.raw;e.valid|=Evidence::Raw;}
    }
    return e;
}
// Snapshot is supplied by the caller. Revoke/latch before copying to
// persistent-in-this-session diagnostic storage; no formatting here.
static bool confirm(uint8_t channel, Cause cause, const Evidence& e) {
    const bool first=!Printer::isAnyTempsensorDefect();
    if(first) Printer::latchOutputInhibit(true);
    if (cause==Cause::SharedFaultCount) ledger.recordSharedFault(e);
    else ledger.record(channel,cause,e);
    return first;
}
// The existing absolute measured cutoff is independent of learned
// profiles and the RELATIVE autotune overshoot envelope. A fresh,
// supported, plausible reading above the absolute limit is a terminal
// thermal fault even with a zero setpoint. Invalid/rail/stale readings
// retain their separate sensor-fault cause, not a fictional temperature.
static bool checkAbsoluteCutoff(uint8_t channel, TemperatureController& act,
                                bool sampleValid, const SensorObservation& observation) {
    if(!sampleValid||!act.sensorType||!observation.rawKnown||
       !(act.currentTemperatureC>act.effectiveCutoffC()))return false;
    auto e=capture(act,HAL::timeInMilliseconds());
    observation.apply(e);
    e.threshold=float(act.effectiveCutoffC());
    e.deltaC=act.currentTemperatureC-e.threshold;
    e.valid|=Evidence::Threshold|Evidence::Delta;
    if(channel==autotuneIndex) {
        e.targetC=autotuneTargetC;
        e.profile=autotuneMethod;
        e.valid|=Evidence::Profile;
    }
    const bool first=confirm(channel,Cause::OverTemperature,e);
    autotuneAbortRequested=true;
    if(first) {
        Printer::stopForThermalFault();
    }
    return true;
}
void latchSystemFault(Cause cause) {
    confirm(Ledger<NUM_TEMPERATURE_LOOPS>::System,cause,Evidence{});
}
// Keep the original machine-wide score: every counted event increments it,
// a clean pass removes one. Remember which channels contributed since zero.
class FaultDebounce {
    uint8_t score=0, channels=0;
public:
    bool add(uint8_t channel) {
        channels |= ledger.channelBit(channel);
        return ++score > 10;
    }
    void cleanPass() {
        if (score && !--score) channels=0;
    }
    void confirmFault(TemperatureController& act, Cause cause, Evidence& evidence) {
        const uint8_t participants=channels;
        score=channels=0;
        uint8_t channel=act.pwmIndex;
        if (participants==ledger.channelBit(channel)) {
            if (cause==Cause::SensorInvalid || cause==Cause::StaleSample) act.setSensorDefect();
            else act.setSensorDecoupled();
        } else {
            // The tripping channel's readings do not describe the group.
            channel=ledger.System;
            cause=Cause::SharedFaultCount;
            evidence.uptimeMs=HAL::timeInMilliseconds();
            evidence.valid=Evidence::Uptime | (uint16_t(participants)<<12);
        }
        if (confirm(channel,cause,evidence)) Printer::stopForThermalFault();
    }
};
bool liveTemperatureValid(uint8_t channel) {
    return channel < NUM_TEMPERATURE_LOOPS && tempController[channel]->displayReadingFresh();
}
void requestLiveReport() {liveRequested=true;}
void requestDiagnosticReplay() {
    const uint32_t now=HAL::timeInMilliseconds();
    if(!replayRequestedOnce || uint32_t(now-lastReplayRequest)>=5000) {
        replayRequestedOnce=true;
        lastReplayRequest=now;
        report.requestReplay();
    }
}
static void serviceReport() {
    if(!ledger.active()&&!Printer::printJob.nonThermalEmergency())return;
    // At most one whole nonblocking span after the thermal pass. A live
    // request cannot starve the retained diagnosis: cancellation first,
    // then one report line, then a periodic/live reading when idle.
    UsbSerial sink;
    // Keep cancellation shared across transport->thermal promotion.
    if(cancellation.service(true,sink)!=ReportProgress::Idle)return;
    if(Printer::printJob.nonThermalEmergency()) {
        static uint8_t cursor=0;
        if(cursor<3) {
            ReportLine line;
            switch(cursor) {
            case 0: line.text(PSTR("fatal: "));break;
            case 1: line.text(PSTR("!! "));break;
            case 2: line.text(PSTR("Error: "));break;
            }
            line.text(Printer::printJob.diagnosticStorageEmergency() ? PSTR("DIAGNOSTIC STORAGE FAULT") :
                      Printer::printJob.transportEmergency() ? PSTR("COMMUNICATION LOST") :
                      Printer::printJob.heatWaitEmergency() ? PSTR("HEAT WAIT FAILED") : PSTR("MOTION FAULT"));
            if(line.finish()&&sink.tryWriteSpan(line.data(),line.size()))++cursor;
        }
        return;
    }
    const auto progress=report.service(ledger,sink);
    if(progress!=ReportProgress::Idle)return;
    const uint32_t now=HAL::timeInMilliseconds();
    if(!liveRequested&&uint32_t(now-lastLiveReport)<1000)return;
    // Individual channel lines keep even a 3-heater report <=63 bytes and
    // never claim an invalid measurement as 0 C. These diagnostic lines
    // are not a replacement for measured electrical current.
    ReportLine line;
    Evidence e{};
    // First a conventional Repetier temperature line for valid readings,
    // then explicit per-channel evidence (including unknown readings).
    if(liveChannel==0) {
        const uint8_t selected=Extruder::current->tempControl.pwmIndex;
        if(liveTemperatureValid(selected)) {
            e.valid=Evidence::Measured;
            line.text(PSTR("T:"));
            line.optionalDecimal(e,Evidence::Measured,tempController[selected]->currentTemperatureC);
            line.text(PSTR(" /0 @:0 "));
        }
        if(liveTemperatureValid(NUM_EXTRUDER)) {
            e.valid=Evidence::Measured;
            line.text(PSTR("B:"));
            line.optionalDecimal(e,Evidence::Measured,tempController[NUM_EXTRUDER]->currentTemperatureC);
            line.text(PSTR(" /0 B@:0"));
        }
        if(!line.size())line.text(PSTR("Thermal live: no valid T/B reading"));
    }else {
        const uint8_t channel=liveChannel-1;
        line.text(PSTR("Thermal live "));
        line.channel<NUM_TEMPERATURE_LOOPS>(channel);
        line.text(PSTR(" C: "));
        if(liveTemperatureValid(channel))e.valid=Evidence::Measured;
        line.optionalDecimal(e,Evidence::Measured,tempController[channel]->currentTemperatureC);
        line.text(PSTR(" commanded PWM:0"));
    }
    if(line.finish()&&sink.tryWriteSpan(line.data(),line.size())) {
        if(++liveChannel>NUM_TEMPERATURE_LOOPS) {
            liveChannel=0;liveRequested=false;lastLiveReport=now;
        }else liveRequested=true;
    }
}
}

bool Extruder::allHeatersCalibrated() {
    for (uint8_t h = 0; h < NUM_TEMPERATURE_LOOPS; ++h)
        if (!tempController[h]->pidCalibrationValid()) return false;
    return true;
}

// Ordinary post-tune diagnostics, only after the heaters have been revoked.
// No per-sample serial output and no safety threshold derived from this data.
static void reportRelayObservation(const ThermalRelayProfile::Summary* p, uint8_t sensor,
                                   uint8_t cap, float target, uint8_t method) {
    for(uint8_t c=0;c<NUM_TEMPERATURE_LOOPS;++c)
        if(HAL::outputDuty(tempController[c]->pwmIndex)||tempController[c]->targetTemperatureC>0)return;
    if(!p) {
        Com::printFLN(PSTR("Thermal relay observation unavailable"));
        return;
    }
    Com::printFLN(PSTR("Thermal relay observation (diagnostic only)"));
    Com::printF(PSTR("Sensor: "),int(sensor));
    Com::printF(PSTR(" PWM cap: "),int(cap));
    Com::printF(PSTR(" J: "),int(method));
    Com::printFLN(PSTR(" target C: "),target);
    // Order: first heating 1s/5s, later heating 1s/5s, cooling 1s/5s.
    Com::printF(PSTR("Observed C/s [first1,first5,later1,later5,cool1,cool5]:"));
    for(uint8_t i=0;i<6;++i) {
        Com::printF(PSTR(" "));
        if(p->mask&(1u<<i))Com::printF(PSTR(""),p->rates[i]);
        else Com::printF(PSTR("?"));
    }
    Com::println();
    Com::printFLN(PSTR("Completed off phases: "),int(p->completed));
    Com::printFLN(PSTR("Observed max off rebound C: "),p->rebound);
    Com::printFLN(PSTR("Observed max time to peak ms: "),p->peakDelayMs);
    Com::printF(PSTR("Observed off duration ms min: "),p->minOffMs);
    Com::printFLN(PSTR(" max: "),p->maxOffMs);
}

static void finishAutotune(TemperatureController& controller) {
    // Revoke the duty request and normal setpoint before reporting or storing results.
    controller.clearTargetTemperature();
    autotuneIndex = 255;
    HotendCoolers::refresh(autotuneIndex);
}

/** Makes updates to temperatures and heater state every call.
Is called every 100ms.
*/
void Extruder::manageTemperatures() {
    static ThermalEmergency::FaultDebounce faults;
    // Expiry ISR has already removed power. Defer the print/UI/serial work.
    if (HAL::heaterLeaseFault() && !Printer::isAnyTempsensorDefect()) {
        ThermalEmergency::latchSystemFault(ThermalEmergency::Cause::LeaseExpired);
        Printer::stopForThermalFault();
        autotuneAbortRequested = true;
    }

    uint8_t errorDetected = 0;

    for (uint8_t controller = 0; controller < NUM_TEMPERATURE_LOOPS; controller++) {
        TemperatureController* act = tempController[controller];
        ThermalEmergency::SensorObservation observation;

        HAL::HeaterSample sample;
        const uint8_t checkedType=act->sensorType, checkedLimit=act->pidMax;
        const bool sampleValid = act->sampleForControl(&sample, observation);
        if (!sampleValid || act->sensorType == 0) {
            const uint8_t priorDuty=HAL::outputDuty(act->pwmIndex);
            HAL::setHeaterDuty(act->pwmIndex, 0);
            if(!sampleValid) ThermalEmergency::observeInvalid(controller,*act,priorDuty,observation);
            else ThermalEmergency::invalid[controller].active=false;
            act->pidHistoryValid = false;
            act->tempIState = 0;
        }
        else {
            ThermalEmergency::invalid[controller].active=false;
            if(ThermalEmergency::checkAbsoluteCutoff(controller,*act,true,observation))continue;
        }
        if (controller == autotuneIndex) {
            // Remember even a transient invalid sample observed by the periodic service.
            if (!sampleValid || act->sensorType == 0 || act->currentTemperatureC > autotuneTemperatureLimit
                || act->sensorType != autotuneSensorType || act->pidMax != autotunePowerLimit
                || Printer::heatingInhibited()) {
                HAL::setHeaterDuty(act->pwmIndex, 0);
                autotuneAbortRequested = true;
            }
            continue; // Autotune owns this heater's duty request.
        }

        if (!act->isSensorDefect() && !sampleValid) {
            errorDetected = 1;
            if (faults.add(controller)) {
                auto evidence=ThermalEmergency::invalidEvidence(controller);
                faults.confirmFault(*act,ThermalEmergency::invalid[controller].cause,evidence);
            }
        }
        if (!sampleValid || act->sensorType == 0 || Printer::heatingInhibited())
            continue; // Never feed an invalid or disabled sensor sample into PID.

        // No raw/internal target assignment may bypass the heater-specific
        // target ceiling, even if a future caller forgets the public setter.
        if(!(act->targetTemperatureC>=0&&act->targetTemperatureC<=act->maximumTargetC())) {
            act->clearTargetTemperature();
            continue;
        }
        const bool heatingRequested = act->heatingRequested();
        if (heatingRequested && !act->pidCalibrationValid()) {
            act->invalidatePidCalibration();
            continue;
        }
        uint8_t on = heatingRequested && act->currentTemperatureC < act->targetTemperatureC ? HIGH : LOW;

        millis_t time = HAL::timeInMilliseconds(); // compare time for decouple tests
        // Run test if heater and sensor are decoupled
        // A passive setpoint cannot require a temperature rise or hold. Check
        // the policy before an old decouple phase can be evaluated.
        bool decoupleTestRequired = heatingRequested && !errorDetected && (time - act->lastDecoupleTest) > TemperatureController::decoupleTestPeriod;
        if (decoupleTestRequired) {
            using ThermalEmergency::Cause;
            Cause cause=Cause::None;
            float delta, threshold;
            if (act->isDecoupleFull()) {
                delta=act->currentTemperatureC-act->lastDecoupleTemp;
                threshold=DECOUPLING_TEST_MIN_TEMP_RISE;
                if (delta<threshold) cause=Cause::NoRise;
                else {
                    act->stopDecouple();
                    act->startFullDecoupleTest(time);
                }
            } else if (act->isDecoupleHold()) {
                delta=act->currentTemperatureC-act->targetTemperatureC;
                threshold=DECOUPLING_TEST_MAX_HOLD_VARIANCE;
                if (fabs(delta)>threshold) cause=Cause::HoldFailure;
                else act->lastDecoupleTest=time-TemperatureController::decoupleTestPeriod+1000;
            }
            if (cause!=Cause::None) {
                errorDetected=1;
                if (faults.add(controller)) {
                    auto evidence=ThermalEmergency::capture(*act,time);
                    observation.apply(evidence);
                    evidence.windowMs=time-act->lastDecoupleTest;
                    evidence.deltaC=delta;
                    evidence.threshold=threshold;
                    evidence.valid|=ThermalEmergency::Evidence::Window|ThermalEmergency::Evidence::Delta|ThermalEmergency::Evidence::Threshold;
                    faults.confirmFault(*act,cause,evidence);
                }
            }
        }
        if (Printer::heatingInhibited())
            continue;

        // Elapsed time and derivative on measurement with a 0.5 s low-pass filter.
        // Do not integrate unobserved error after a missed service or invalid sample.
        const millis_t elapsed = time - act->lastTemperatureUpdate;
        const bool validPeriod = act->pidHistoryValid && elapsed > 0 && elapsed <= 1000;
        // An unchanged reading is a fixed point only with zero filtered
        // slope. A pending derivative must still decay, even while passive.
        const bool updateSlope = validPeriod && (act->currentTemperatureC != act->previousTemperature
                                                 || act->filteredSlope != 0);
        const float dt = validPeriod && (heatingRequested || updateSlope) ? elapsed * 0.001f : 0;
        if (updateSlope) {
            const float slope = (act->currentTemperatureC - act->previousTemperature) / dt;
            act->filteredSlope += dt / (0.5f + dt) * (slope - act->filteredSlope);
        } else {
            act->filteredSlope = 0;
        }
        act->previousTemperature = act->currentTemperatureC;
        act->lastTemperatureUpdate = time;
        act->pidHistoryValid = true;

        uint8_t output = 0;
        if (!heatingRequested) {
            act->stopDecouple();
            act->tempIState = 0;
        } else {
            const float error = act->targetTemperatureC - act->currentTemperatureC;
            const float pd = act->pidPGain * error - act->pidDGain * act->filteredSlope;
            const float candidate = RMath::clamp(act->tempIState + act->pidIGain * error * dt,
                                              act->tempIStateLimitMin, act->tempIStateLimitMax);
            // Integrate only when unsaturated or when unwinding saturation.
            if ((pd + candidate <= act->pidMax || error < 0)
                && (pd + candidate >= 0 || error > 0))
                act->tempIState = candidate;
            // Clamp in float before converting to the AVR's narrow integer type.
            const float duty = RMath::clamp(pd + act->tempIState, 0.0f, float(act->pidMax));
            output = static_cast<uint8_t>(duty);
            if (!act->isDecoupleHold() && error > TemperatureController::decoupleHoldEntryC && output > 0)
                act->startFullDecoupleTest(time);
            else
                act->startHoldDecoupleTest(time);
        }
        if (act->currentTemperatureC > act->effectiveCutoffC())
            output = 0;
        if(act->sensorType!=checkedType || act->pidMax!=checkedLimit) output=0;
        HAL::setHeaterDuty(act->pwmIndex, output, &sample);

#if LED_PIN > -1
        if (act == &Extruder::current->tempControl)
            Gpio::Pin<LED_PIN>::write(on);
#endif // LED_PIN>-1
    }  // for controller
    HotendCoolers::refresh(autotuneIndex);

    if (!errorDetected) faults.cleanPass();

    if(Printer::isAnyTempsensorDefect()) {
#if defined(THERMAL_ALARM_PIN) && THERMAL_ALARM_PIN >= 0
        // Provisional slow active-HIGH alarm gate, not a qualified tone.
        // No continuous DC request, blocking delay or extra timer. Passive
        // transducers may need a different carrier; verify the fitted driver.
        Gpio::Pin<THERMAL_ALARM_PIN>::write((HAL::timeInMilliseconds()%1000)<250 ? HIGH : LOW);
#endif
        // Revoke again before the completed watchdog pass, independently
        // of any controller/auto-tune branch above.
        for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h)
            HAL::setHeaterDuty(tempController[h]->pwmIndex,0);
    }
#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && X45_IS_CASE_FAN
    CaseFan::service();
#endif
    // A momentarily zero PID duty does not mean the heating session ended.
    // Retain reset evidence across the whole target/autotune session.
    bool heatDemand=autotuneIndex!=255;
    for(uint8_t c=0;c<NUM_TEMPERATURE_LOOPS;++c)
        heatDemand=heatDemand || tempController[c]->heatingRequested();
    HAL::completeThermalWatchdogPass(heatDemand);
    ThermalEmergency::serviceReport();

} // manageTemperatures

void TemperatureController::updateTempControlVars() {
    tempIStateLimitMax = RMath::min(int(pidDriveMax), int(pidMax));
    tempIStateLimitMin = -float(RMath::min(int(pidDriveMin), int(pidMax)));
    tempIState = RMath::clamp(tempIState, tempIStateLimitMin, tempIStateLimitMax);
}

bool TemperatureController::adjustPidPowerLimit(int8_t increment) {
    // The panel edits active limits. A loaded zero stays off until an
    // explicit increase selects the first usable cap and requires a tune.
    const uint8_t next = pidMax == 0
        ? (increment > 0 ? PidPower::MinimumActive : 0)
        : RMath::clamp(int(pidMax) + increment, PidPower::MinimumActive, 255);
    if (next == pidMax) return false;
    invalidatePidCalibration();
    pidMax = next;
    updateTempControlVars();
    return true;
}

void TemperatureController::invalidatePidCalibration() {
    {
        InterruptProtectedBlock lock;
        Printer::senseOffsetControl.revokeObservationLocked();
    }
    tunedSensorType = tunedPowerLimit = 0;
    clearTargetTemperature();
}

BedTemperatureLimit TemperatureController::bedLimit_{BedTemperatureLimit::DefaultC};
bool TemperatureController::setBedEmergencyCutoff(uint8_t verifiedCutoff) {
    if(pwmIndex!=NUM_EXTRUDER) return false;
    // Revoke any current target, lease and pending autotune before publishing
    // a different cutoff or removing authorization. No stale rearming.
    if(!verifiedCutoff || !BedTemperatureLimit::validSetting(verifiedCutoff) ||
       verifiedCutoff!=bedLimit_.commissioned()) clearTargetTemperature();
    return bedLimit_.publish(verifiedCutoff);
}

// Unconditional shutdown must not enter PID admission or display callbacks.
void TemperatureController::clearTargetTemperatureState() {
    if (targetTemperatureC != 0) {
        InterruptProtectedBlock lock;
        Printer::senseOffsetControl.revokeObservationLocked();
    }
    tempIState = 0;
    pidHistoryValid = false;
    if (autotuneIndex < NUM_TEMPERATURE_LOOPS && tempController[autotuneIndex] == this)
        autotuneAbortRequested = true;
    HAL::setHeaterDuty(pwmIndex, 0);
    targetTemperatureC = 0;
    stopDecouple();
}

void TemperatureController::clearTargetTemperature() {
    clearTargetTemperatureState();
    Printer::pause.hotendTargetChanged(pwmIndex, PrintPause::HotendTargetChange::Invalidated);
}

bool TemperatureController::setTargetTemperature(float target, TargetRequest request) {
    // A completion/Stop owns its setpoints until presentation and drain
    // end. Preserve legitimate tail/pause restoration before presentation.
    bool accepted = request == TargetRequest::Ordinary || request == TargetRequest::Pause;
    // An adjusted wrapper request still applies the existing clamped target;
    // only a forced-off request (or an existing guard) replaces it with zero.
    if (request == TargetRequest::ForcedOff || !(target >= 0 && target <= maximumTargetC()) || Printer::heatingInhibited()
        || Printer::printJob.externalChangesBlocked()) {
        target = 0;
        accepted = false;
    }
    if (isHeatingTarget(target) && autotuneIndex != 255) {
        Com::printErrorFLN(PSTR("PID autotune active"));
        target = 0;
        accepted = false;
    }
    if (isHeatingTarget(target) && !pidCalibrationValid()) {
        Com::printErrorFLN(PSTR("PID tune required; use menu"));
        UI_STATUS_UPD("PID tune needed");
        target = 0;
        accepted = false;
    }
    // Every fitted heater target participates in the thermal context, even
    // when it is not the selected hotend. Equal accepted targets are inert.
    if (target != targetTemperatureC) {
        InterruptProtectedBlock lock;
        Printer::senseOffsetControl.revokeObservationLocked();
    }
    if (!isHeatingTarget(target)) {
        // A low nonzero request is passive, not PID control. Revoke duty,
        // integral state and any tune on this channel just as for zero.
        clearTargetTemperatureState();
        targetTemperatureC = target;
        if (target > 0 && pwmIndex < NUM_EXTRUDER) HotendCoolers::refresh(autotuneIndex);
    } else {
        const bool changed = target != targetTemperatureC;
        if (target < targetTemperatureC)
            HAL::setHeaterDuty(pwmIndex, 0);
        targetTemperatureC = target;
        if (pwmIndex < NUM_EXTRUDER) HotendCoolers::refresh(autotuneIndex);
        // Repeating the same active request must not restart NoRise or
        // erase Hold. Only a genuine retarget starts a new test window.
        if (changed) stopDecouple();
    }

    // One semantic notification after the existing output/target update.
    // An accepted pause-owned change is published by PrintPause itself.
    if (request != TargetRequest::Pause || !accepted)
        Printer::pause.hotendTargetChanged(pwmIndex, !accepted ? PrintPause::HotendTargetChange::Invalidated
            : heatingRequested() ? PrintPause::HotendTargetChange::AcceptedActive
                                 : PrintPause::HotendTargetChange::AcceptedPassive);
    return accepted;
} // setTargetTemperature

// A fresh conversion is necessary to complete a wait. Cancellation and
// timeout do not assert that a temperature was reached.
TemperatureController::WaitResult TemperatureController::waitForTargetTemperature(WaitMode mode) {
    const bool pauseResume = mode == WaitMode::PauseResume;
    const bool bed = pwmIndex == NUM_EXTRUDER;
    if (Printer::heatingInhibited())
        return WaitResult::Cancelled;
    if (pauseResume && (!heatingRequested() || !pidCalibrationValid()))
        return WaitResult::Unmet;
    const millis_t started = HAL::timeInMilliseconds();
    const float tolerance = TEMP_TOLERANCE + (pauseResume ? ADD_CONTINUE_AFTER_PAUSE_TEMP_TOLERANCE : 0);
    float previousTarget = targetTemperatureC;
    bool directionKnown = false;
    MachineInactivity::WaitOwner activity(Printer::inactivity);

    if (pauseResume) {
        Printer::idleStatus.cancel();
        // Keep the pause's service-first ordering so an abort can unwind
        // before any motion/idle transition is requested.
        activity.admit();
        Commands::checkForPeriodicalActions(WaitHeater);
    }
    while (true) {
        if (Printer::heatingInhibited() || Printer::printJob.commandsBlocked()
            || (pauseResume && !Printer::pause.isReheating()))
            return WaitResult::Cancelled;
        if (!sensorType || (pauseResume && (Printer::pause.hasRestoreFailure() || !pidCalibrationValid())))
            return WaitResult::Unmet;
        if (pauseResume && !heatingRequested())
            return WaitResult::Cancelled;
        const bool active = heatingRequested();
        // An operator changing the target to a passive value during a wait
        // cancels that wait; it must not become an unexpected cooling wait.
        if (!active && targetTemperatureC != previousTarget)
            return WaitResult::Cancelled;
        if (readingFresh()) {
            // Passive requests never wait for heating. Explicit G-code
            // cooling waits retain the existing room-temperature floor.
            if (active ? withinTargetTolerance(tolerance) : currentTemperatureC <= minimumHeatingTargetC)
                break;
            if (!directionKnown || targetTemperatureC != previousTarget) {
                previousTarget = targetTemperatureC;
                directionKnown = true;
                if (!active || targetTemperatureC < currentTemperatureC) {
                    UI_STATUS_UPD(UI_TEXT_COOLING_DOWN);
                } else if (pauseResume) {
                    UI_STATUS_UPD(UI_TEXT_HEATING_UP);
                } else if (bed) {
                    UI_STATUS_UPD(UI_TEXT_HEATING_BED);
                } else {
                    UI_STATUS_UPD(UI_TEXT_HEATING_EXTRUDER);
                }
            }
        }
        // Preserve the established hotend G-code timeout, including stale
        // readings and millis rollover. No new implicit bed/pause timeout.
        if (!pauseResume && !bed && HAL::timeInMilliseconds() - started > 300000UL)
            return WaitResult::Unmet;
        activity.admit();
        Commands::checkForPeriodicalActions(WaitHeater);
    }
    if (pauseResume) Printer::idleStatus.schedule(HAL::timeInMilliseconds());
    return WaitResult::Reached;
}

// Fixed duty levels for every measured cycle. The asymmetric rectangular
// relay fundamental accounts for unequal on/off times; span is peak-to-peak.
// J0/J1 hotend dynamic/robust, J2/J3 bed dynamic/robust. No legacy scaling.
// Keep the large autotune frame out of refused menu/G-code admission.
void TemperatureController::autotunePID(AutotuneStyle style) {
    const bool bed = pwmIndex == NUM_EXTRUDER;
    AutotuneProfile profile = AutotuneProfile::Invalid;
    switch (style) {
    case AutotuneStyle::Dynamic:
        profile = bed ? AutotuneProfile::BedDynamic : AutotuneProfile::HotendDynamic;
        break;
    case AutotuneStyle::Robust:
        profile = bed ? AutotuneProfile::BedRobust : AutotuneProfile::HotendRobust;
        break;
    }
    autotunePID(bed ? 60.0f : 210.0f, bed ? 16 : 10, true, profile);
}

void TemperatureController::autotunePID(float temp, int maxCycles, bool storeValues, AutotuneProfile profile) {
    const uint8_t controllerId = pwmIndex;
    if (autotuneIndex != 255) {
        Com::printErrorFLN(PSTR("PID autotune already active"));
        return;
    }
    if (controllerId >= NUM_TEMPERATURE_LOOPS || tempController[controllerId] != this) {
        clearTargetTemperature();
        Com::printErrorFLN(PSTR("PID autotune: invalid heater"));
        return;
    }
    if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration() ||
        PrintLine::hasLines() || PrintLine::directMoveActive() ||
        isAnyScanRunning()) {
        Com::printErrorFLN(PSTR("PID autotune requires idle printer"));
        return;
    }
    if (!autotuneProfileAllowed(controllerId, profile)) {
        Com::printErrorFLN(PSTR("PID autotune: invalid profile for heater"));
        return;
    }
    autotunePIDPrepared(temp, maxCycles, storeValues, profile);
}

__attribute__((noinline)) void TemperatureController::autotunePIDPrepared(float temp, int maxCycles, bool storeValues, AutotuneProfile profile) {
    const uint8_t controllerId = pwmIndex;
    clearTargetTemperature();
    const bool bed = controllerId == NUM_EXTRUDER;
    const float hysteresis = 0.375f;
    const float cutoff = RMath::min(float(effectiveCutoffC()), temp + (bed ? 15.0f : 20.0f));
    ThermalEmergency::SensorObservation initialObservation;
    const bool initialSampleValid = sampleForControl(nullptr, initialObservation);
    if(ThermalEmergency::checkAbsoluteCutoff(controllerId,*this,
        initialSampleValid,initialObservation))return;
    if (Printer::heatingInhibited() || isSensorDefect() || isSensorDecoupled()
        || sensorType == 0 || !PidPower::usable(pidMax)
        || !(temp > minimumHeatingTargetC + hysteresis && temp + hysteresis < cutoff)
        || temp > maximumTargetC()
        || !initialSampleValid
        || currentTemperatureC > cutoff) {
        Com::printErrorFLN(PSTR("PID autotune: heater, target, sensor or PWM limit invalid"));
        return;
    }
    // No other heater may perturb the experiment.
    stopAllHeaters();
    Printer::idleStatus.cancel();
    UI_STATUS_UPD(UI_TEXT_PID);
    Com::printInfoFLN(PSTR("PID autotune started"));
    const int method = static_cast<int>(profile);
    Com::printFLN(PSTR("Profile J: "), method);
    autotuneAbortRequested = false;
    autotuneTemperatureLimit = cutoff;
    autotuneSensorType = sensorType;
    autotunePowerLimit = pidMax;
    autotuneTargetC=temp;
    autotuneMethod=uint8_t(method);
    autotuneIndex = controllerId;
    HotendCoolers::refresh(autotuneIndex);
    stopDecouple();
    // Admission diagnostics can take time. Do not use the earlier sample
    // to authorize the first positive power request.
    ThermalEmergency::SensorObservation firstObservation;
    HAL::HeaterSample firstSample;
    const bool firstSampleValid = sampleForControl(&firstSample, firstObservation);
    if(ThermalEmergency::checkAbsoluteCutoff(controllerId,*this,
        firstSampleValid,firstObservation)) {
        finishAutotune(*this);
        return;
    }
    if (autotuneAbortRequested || Printer::heatingInhibited()
        || sensorType != autotuneSensorType || pidMax != autotunePowerLimit
        || isSensorDefect() || isSensorDecoupled()
        || !firstSampleValid
        || currentTemperatureC > cutoff) {
        finishAutotune(*this);
        Com::printErrorFLN(PSTR("PID autotune: initial authorization lost"));
        return;
    }
    const millis_t started = HAL::timeInMilliseconds();
    millis_t phaseStart = started, cycleStart = started, riseStart = started, lastSample = started;
    float riseTemp = currentTemperatureC, low = currentTemperatureC, high = currentTemperatureC;
    float kuSum = 0, tuSum = 0, prevKu = 0, prevTu = 0;
    millis_t onTime = 0;
    unsigned cycles = 0, stable = 0;
    const unsigned limit = RMath::clamp(maxCycles, 5, 20);
    bool heating = currentTemperatureC < temp - hysteresis;
    bool completeCycle = heating;
    HAL::setHeaterDuty(pwmIndex, heating ? autotunePowerLimit : 0, &firstSample);
    firstSample.release();
    if(heating && !HAL::outputDuty(pwmIndex)) {
        finishAutotune(*this);
        Com::printErrorFLN(PSTR("PID autotune: initial sample not authorized"));
        return;
    }
    ThermalRelayProfile::Recorder relayObservation;
    ThermalRelayProfile::PublicationTracker relayPublication(firstObservation.publishedAt);
    relayObservation.begin(started,currentTemperatureC,autotunePowerLimit,HAL::outputDuty(pwmIndex));
    if(!firstObservation.rawKnown)relayObservation.invalidate();

    for (;;) {
        Commands::checkForPeriodicalActions(WaitHeater);
        if(Printer::printJob.emergencyLocked()) {
            finishAutotune(*this);
            return;
        }
        ThermalEmergency::SensorObservation observation;
        HAL::HeaterSample sample;
        const bool sampleValid = sampleForControl(&sample, observation);
        const float measured = currentTemperatureC;
        const millis_t now = HAL::timeInMilliseconds();
        if(ThermalEmergency::checkAbsoluteCutoff(controllerId,*this,
            sampleValid,observation)) {
            finishAutotune(*this);
            return;
        }
        if (autotuneAbortRequested || Printer::heatingInhibited()
            || Printer::printJob.isBusy() || PrintLine::hasLines() || PrintLine::directMoveActive() || isAnyScanRunning()
            || sensorType != autotuneSensorType || pidMax != autotunePowerLimit
            || isSensorDefect() || isSensorDecoupled() || !sampleValid) {
            finishAutotune(*this);
            if(ThermalEmergency::faultLedger().active())return;
            Com::printErrorFLN(PSTR("PID autotune aborted: sensor, settings, fault or cancellation"));
            showError(ui_text_autodetect_pid, ui_text_temperature_wrong);
            break;
        }
        if (measured > cutoff) {
            finishAutotune(*this);
            Com::printErrorFLN(PSTR("PID autotune failed: temperature too high"));
            showError(ui_text_autodetect_pid, ui_text_temperature_wrong);
            break;
        }
        if (now - started > (bed ? 3600000UL : 1200000UL)
            || now - phaseStart > (bed ? 600000UL : 180000UL)) {
            finishAutotune(*this);
            Com::printErrorFLN(PSTR("PID autotune failed: timeout"));
            showError(ui_text_autodetect_pid, ui_text_timeout);
            break;
        }
        // An excessively late sample invalidates timing/identification, even
        // if the ADC itself is still fresh.
        if (now - lastSample > 1000) {
            finishAutotune(*this);
            Com::printErrorFLN(PSTR("PID autotune: temperature service delayed"));
            break;
        }
        if (now - lastSample < 100)
            continue;
        lastSample = now;
        if(!observation.rawKnown||!relayPublication.next(observation.publishedAt))
            relayObservation.invalidate();
        relayObservation.sample(now,measured,HAL::outputDuty(pwmIndex));
        low = RMath::min(low, measured);
        high = RMath::max(high, measured);
        if (heating && measured >= temp + hysteresis) {
            HAL::setHeaterDuty(pwmIndex, 0);
            heating = false;
            onTime = now - cycleStart;
            phaseStart = now;
        } else if (heating && now - riseStart >= (bed ? 60000UL : 20000UL)) {
            if (measured - riseTemp < DECOUPLING_TEST_MIN_TEMP_RISE) {
                auto evidence=ThermalEmergency::capture(*this,now);
                observation.apply(evidence);
                evidence.targetC=temp; // relay tune uses its own target, not normal setpoint
                evidence.deltaC=measured-riseTemp;
                evidence.windowMs=now-riseStart;
                evidence.threshold=DECOUPLING_TEST_MIN_TEMP_RISE;
                evidence.profile=uint8_t(method);
                evidence.valid|=ThermalEmergency::Evidence::Delta|ThermalEmergency::Evidence::Window
                    |ThermalEmergency::Evidence::Threshold|ThermalEmergency::Evidence::Profile;
                finishAutotune(*this);
                setSensorDecoupled();
                ThermalEmergency::confirm(controllerId,ThermalEmergency::Cause::NoRise,evidence);
                Printer::stopForThermalFault();
                break;
            }
            riseStart = now;
            riseTemp = measured;
        } else if (!heating && measured <= temp - hysteresis) {
            relayObservation.completeOff(now);
            if (completeCycle) {
                ++cycles;
                const millis_t period = now - cycleStart;
                const float fraction = float(onTime) / float(period);
                const float span = high - low;
                // Discard heat-up and the next transient cycle.
                if (cycles > 2 && period >= 1000 && span >= 0.75f
                    && fraction >= 0.05f && fraction <= 0.95f) {
                    const float ku = (4.0f * autotunePowerLimit * sinf(3.14159265f * fraction)) / (3.14159265f * span);
                    const float tu = period * 0.001f;
                    if (ku > 0 && ku <= 1000 && tu > 0) {
                        if (stable && (fabsf(ku - prevKu) > 0.15f * prevKu || fabsf(tu - prevTu) > 0.15f * prevTu)) {
                            stable = 0;
                            kuSum = tuSum = 0;
                        }
                        if (stable == 0) {
                            prevKu = ku;
                            prevTu = tu;
                        }
                        ++stable;
                        kuSum += ku;
                        tuSum += tu;
                    } else {
                        stable = 0;
                        kuSum = tuSum = 0;
                    }
                } else {
                    stable = 0;
                    kuSum = tuSum = 0;
                }
                if (stable >= 3 && cycles >= limit) {
                    const float ku = kuSum / stable, tu = tuSum / stable;
                    // Immutable tuning rules; read once after the measured cycles.
                    static const float rules[4][3] PROGMEM = {
                        {0.45f, 1.6f, 0.08f},
                        {1.0f / 2.2f, 2.2f, 1.0f / 6.3f},
                        {0.65f, 1.6f, 0.16f},
                        {0.45f, 3.0f, 0.08f}
                    };
                    // Admission above restricts method to 0..3.
                    const float p = pgm_read_float(&rules[method][0]);
                    const float ti = pgm_read_float(&rules[method][1]);
                    const float td = pgm_read_float(&rules[method][2]);
                    const float kp = p * ku, ki = kp / (ti * tu), kd = kp * td * tu;
                    finishAutotune(*this);
                    if (!validPidGains(kp, ki, kd)) {
                        Com::printErrorFLN(PSTR("PID autotune: invalid gains"));
                        break;
                    }
                    Com::printF(PSTR(" Ku: "), ku);
                    Com::printFLN(PSTR(" Tu: "), tu);
                    Com::printFLN(PSTR(" Kp: "), kp);
                    Com::printFLN(PSTR(" Ki: "), ki);
                    Com::printFLN(PSTR(" Kd: "), kd);
                    if (storeValues) {
                        pidPGain = kp;
                        pidIGain = ki;
                        pidDGain = kd;
                        pidDriveMax = pidMax;
                        pidDriveMin = RMath::min(20, int(pidMax));
                        tunedSensorType = sensorType;
                        tunedPowerLimit = pidMax;
                        tempIState = 0;
                        pidHistoryValid = false;
                        updateTempControlVars();
                        const bool saved=EEPROM::storePidCalibration(controllerId);
                        if(Printer::printJob.emergencyLocked())return;
                        if(!saved) {
                            Com::printErrorFLN(PSTR("PID determined; EEPROM save failed"));
                            // The settings owner has already published a terminal EEPROM fault.
                            if(!Printer::printJob.machineFaulted()) UI_STATUS_UPD("PID not saved");
                            return;
                        }
                    }
                    reportRelayObservation(relayObservation.completedProfile(),
                                           autotuneSensorType,autotunePowerLimit,temp,uint8_t(method));
                    if(storeValues) {
                        Com::printInfoFLN(PSTR("PID autotune finished; saved"));
                        UI_STATUS_UPD("PID saved");
                    } else {
                        Com::printInfoFLN(PSTR("PID autotune finished; values not saved"));
                        UI_STATUS_UPD(UI_TEXT_AUTODETECT_PID_DONE);
                    }
                    Printer::idleStatus.schedule(HAL::timeInMilliseconds() + 30000);
                    return;
                }
                if (cycles >= limit) {
                    finishAutotune(*this);
                    Com::printErrorFLN(PSTR("PID autotune: oscillation did not converge"));
                    break;
                }
            }
            completeCycle = true;
            heating = true;
            phaseStart = cycleStart = riseStart = now;
            riseTemp = low = high = measured;
        }
        // Renew only after the full sampled autotune decision, including
        // cutoff, cancellation, timing and rise checks. No ISR renewal.
        if (heating) {
            HAL::setHeaterDuty(pwmIndex, autotunePowerLimit, &sample);
            if(!HAL::outputDuty(pwmIndex)) {
                finishAutotune(*this);
                Com::printErrorFLN(PSTR("PID autotune: sample not authorized"));
                break;
            }
        }
        relayObservation.afterDecision(now,measured,HAL::outputDuty(pwmIndex));
        // Complete the second half of the watchdog handshake only after
        // the entire sampled relay decision and its safety checks finished.
        HAL::completeAutotuneWatchdogPass();
    }
    if(Printer::printJob.emergencyLocked())return;
    Printer::idleStatus.schedule(HAL::timeInMilliseconds());
} // autotunePID

void reportTempsensorAndHeaterErrors() {
    // Write full status list to console output
    for (uint8_t i = 0; i < NUM_TEMPERATURE_LOOPS; i++) {
        if (i == NUM_EXTRUDER)
            Com::printF(Com::tHeatedBed);
        else
            Com::printF(Com::tExtruderSpace, i);

        if (tempController[i]->isSensorDefect()) {
            Com::printF(Com::tTempSensorDefect);
        }
        if (tempController[i]->isSensorDecoupled()) {
            Com::printF(Com::tTempHeaterDefect);
        }
        if (!tempController[i]->isSensorDecoupled() && !tempController[i]->isSensorDefect()) {
            Com::printF(Com::tTempSensorWorking);
        }
        Com::println();
    }
    Com::printErrorFLN(Com::tThermalFaultUntilRestart);
} // reportTempsensorAndHeaterErrors
