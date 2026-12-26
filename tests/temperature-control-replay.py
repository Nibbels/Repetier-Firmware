#!/usr/bin/env python3
"""Task0010: actual sensor, controller, PWM and scheduler safety replays.

GAP marks unresolved sensor validity behavior, not a safety requirement.
Software duty requests and simulated pin transitions are distinct; this is
not physical sensor/relay or AVR timing certification. The controller clock
is deliberately accelerated in long PID scenarios; the modeled Timer3/5
register clocks advance separately per publication. Exact modular deadline,
wrap, expiry and reset tests remain in heater-lease-integrated.py. This replay
uses the actual ticket/grant, PWM and watchdog handshake implementations.
"""
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True  # Evidence capture requires a pristine source tree.
from fixtures.lcd_reset import reset_source
from fixtures.pid_menu_context import fixture_records, resolver_source

FW = Path(__file__).resolve().parents[1] / "Repetier"


def section(source, start, end):
    a = source.index(start)
    return source[a:source.index(end, a)]


def macro(source, name):
    return re.search(r"(?m)^\s*#define\s+" + name + r"\s+([^/\n]+)", source)[1].strip()


def m116_mutations(waits):
    """Faults must fail at participant-loss acceptance, not by timing out."""
    def once(old, new):
        assert waits.count(old) == 1, old
        return waits.replace(old, new)

    return (
        ("ignore-loss", once("const bool retained = (participants & uint8_t(~active)) == 0;",
                             "const bool retained = true;")),
        ("stop-at-first-pending", once(
            "if (!heater.readingFresh(now) || !heater.withinTargetTolerance(TEMP_TOLERANCE)) waiting = true;",
            "if (!heater.readingFresh(now) || !heater.withinTargetTolerance(TEMP_TOLERANCE)) { waiting = true; break; }")),
    )


HARNESS = r'''
#include <cassert>
#include <cmath>
#include <cfloat>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include "ThermalEmergency.h"
#include "TemperatureAdcDomain.h"
#include "MachineInactivity.h"
#include "BedTemperatureLimit.h"
#include "HotendTemperatureLimit.h"
#include "PidPower.h"
#include "UiInfoPages.h"
// Test transport for actual report calls; no blocking dependency.
static bool diagnosticTxBlocked=false;
static unsigned diagnosticLines=0;
#include "UsbSerial.h"
volatile uint8_t UsbSerial::lossFlags_=0;
bool UsbSerial::blockingTxFailed_=false;
bool UsbSerial::writeStopLine(const char* b,uint8_t n){return tryWriteSpan(b,n);}
bool UsbSerial::tryWriteSpan(const char*,uint8_t count) {
    assert(count<=63);
    if(diagnosticTxBlocked)return false;
    ++diagnosticLines;return true;
}
using millis_t = uint32_t;
#define PROGMEM
#include "RMathBounds.h"
#define LOW 0
#define HIGH 1
#define LED_PIN -1
#define X4_PIN 0
#define X8_PIN 1
#define X10_PIN NUM_EXTRUDER
#define EXT0_EXTRUDER_COOLER_PIN 6
#ifndef EXT1_EXTRUDER_COOLER_PIN
#define EXT1_EXTRUDER_COOLER_PIN 7
#endif
#define EXT0_EXTRUDER_COOLER_SPEED 255
#define EXT1_EXTRUDER_COOLER_SPEED 255
#define FAN_BOARD_PIN -1
#define WATCHDOG_PIN 5
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER + 1)
#include "TemperatureReading.h"
#define PSTR(s) s
#include "pid-status.inc"
static void recordStatus(const char*);
#define UI_STATUS(x) recordStatus(x)
#define UI_STATUS_UPD(x) do { recordStatus(x); if (::delayAutotuneAdmission) { ::now += 101; ::delayAutotuneAdmission = false; } } while (0)
static bool delayAutotuneAdmission;
static uint8_t pins[8];
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { pins[Number]=value; }
    static void high() { write(true); }
    static void low() { write(false); }
    static bool read() { return pins[Number]; }
    static void setOutput() { (void)Number; }
};
}
static uint16_t PWM_OCR;
static millis_t now;
namespace LcdProgress {
    void startGauge(uint32_t);
    void serviceGauge(uint32_t);
    uint16_t sequence(uint32_t);
    void pressContinue(uint64_t);
    bool resetting();
    unsigned notifications();
    unsigned serviceDisplay(uint64_t);
}
static bool panelResetTest;
static uint64_t panelClockUs;
static void advancePanelClock(unsigned);

#define F_CPU 16000000UL
#define _BV(n) (1U << (n))
#define OCIE3A 1
#define OCIE3B 2
#define OCIE3C 3
#define OCF3A 1
#define OCF3B 2
#define OCF3C 3
#define TOV3 0
#define CS32 2
#define CS52 2
#define OCF5A 1
static uint8_t TIMSK3,TCCR3A,TCCR3B,TCCR3C;
static uint16_t TCNT3,OCR3A,OCR3B,OCR3C;
static uint8_t TIMSK5,TCCR5A,TCCR5B,TCCR5C;
static uint16_t TCNT5,OCR5A;
struct W1C {
    uint8_t bits=0;
    operator uint8_t() const {return bits;}
    void operator=(uint8_t mask){bits &= uint8_t(~mask);}
} TIFR3,TIFR5;
static uint32_t heaterResetCookie;
constexpr uint32_t heaterLiveCookie=0xd39a6c51UL;
static unsigned watchdogFeeds;
static millis_t lastWatchdogFeed;
#define wdt_reset() do { ++watchdogFeeds; lastWatchdogFeed=now; } while(0)
constexpr uint8_t TemperatureAdcCount = NUM_TEMPERATURE_LOOPS;
#include "adc-state.inc"
static int stalledChannel = -1;
static void publishAdc(bool advanceTimers=true) {
    // Abstract ADC publication events, not elapsed hardware time.
    // The logical controller clock can jump seconds in identification tests.
    if(advanceTimers) {
        if(++TCNT3==0) TIFR3.bits|=_BV(TOV3);
        ++TCNT5;
    }
    for (uint8_t i = 0; i < TemperatureAdcCount; ++i) {
        if (i != stalledChannel) {
            heaterBatchStart=TCNT3;heaterBatchValid=true;heaterBatchPrevious=false;
            publishHeaterSample(i,temperatureAdcValues[i]);
            temperatureAdcPublishedAt[i] = now;
            temperatureAdcReady[i] = true;
        }
    }
}
// A PWM interrupt can sample the published duty at a foreground lock boundary.
static bool sampleLatchedCoolers;
static void assertFaultCooling();
struct InterruptProtectedBlock {
    InterruptProtectedBlock() { if (sampleLatchedCoolers) assertFaultCooling(); }
};
#include "SenseOffsetControl.h"
#include "PressureFeatures.h"
static uint8_t pgm_read_byte(const uint8_t* p) { return *p; }
static float pgm_read_float(const float* p) { return *p; }
static int16_t pgm_read_word(const int16_t* p) { return *p; }
template<class T> static const T* pgm_read_word(const T* const* p) { return *p; }
struct HAL {
    static millis_t timeInMilliseconds() { return now; }
    static uint16_t temperatureAdcSample(uint8_t);
    static bool temperatureAdcSample(uint8_t, uint16_t&, uint32_t* publication=nullptr);
    #include "ticket-decl.inc"
    static bool heaterLeaseFault();
    static void completeThermalWatchdogPass(bool);
    static void completeAutotuneWatchdogPass();
    static uint8_t outputDuty(uint8_t);
    static bool takeScanTick();
    static bool takeCompensationTick();
    static bool takeFeatureTick();
    static bool takeTemperatureTick();
    static bool serialByteAvailable(){return false;}
    static bool temperatureTickPending();
    static bool watchdogEnabled();
};
#include "controller.inc"
// Independent historical 12 s oracle, not derived from the production constant.
constexpr millis_t expectedDecouplePeriod = 12000;
static_assert(TemperatureController::decoupleTestPeriod == expectedDecouplePeriod,
              "unchanged common heater decouple interval");
struct Extruder {
    TemperatureController tempControl;
    uint8_t id;
    static bool setTemperatureForExtruder(float, uint8_t,
        TemperatureController::TargetRequest = TemperatureController::TargetRequest::Ordinary);
    static Extruder* current;
    static bool allHeatersCalibrated();
    static void manageTemperatures();
    static void setHeatedBedTemperature(float);
};
static Extruder extruder[] = {
    {{0, 13, TEST_HOTEND0_CUTOFF, 0, 0, 0, 0, 0, 0}, 0},
#if NUM_EXTRUDER > 1
    {{1, 13, TEST_HOTEND1_CUTOFF, 0, 0, 0, 0, 0, 0}, 1},
#endif
};
Extruder* Extruder::current = &extruder[0];
static TemperatureController bed{NUM_EXTRUDER, 13, TemperatureController::BedAbsoluteCeilingC,
                                 0, 0, 0, 0, 0, 0};
static TemperatureController& heatedBedController = bed;
static TemperatureController* tempController[NUM_TEMPERATURE_LOOPS] = {
    &extruder[0].tempControl,
#if NUM_EXTRUDER > 1
    &extruder[1].tempControl,
#endif
    &bed
};
#define INLINE inline
#define EXTRUDER_TIMSK advanceTimerMask
#define EXTRUDER_OCIE 1
static uint8_t advanceTimerMask;
#include "ExtrusionOutput.h"
void ExtrusionOutput::startTimer(int16_t pending, uint8_t mask) {
    if (pending) advanceTimerMask = mask | _BV(EXTRUDER_OCIE);
}
void ExtrusionOutput::stopTimer() { advanceTimerMask = 0; }

namespace EepromZones { bool machineSettingsReady(); }
#include "StartLine.h"
// Observe the real setter's notification boundary. The independent
// PrintPause replay owns the actual ledger and tool-isolation tests.
struct PrintPause {
    #include "hotend-target-change.inc"
    bool owned = false;
    bool reheating = true;
    bool isReheating() { return reheating; }
    bool restoreFailure = false; // actual PrintPause ledger is replayed independently
    bool hasRestoreFailure() const { return restoreFailure; }
    bool blocksCalibration() const { return owned; }
    bool isPaused() const { return owned; }
    unsigned targetChanges = 0;
    uint8_t lastChannel = 255;
    HotendTargetChange lastChange = HotendTargetChange::Invalidated;
    void hotendTargetChanged(uint8_t channel, HotendTargetChange change) {
        ++targetChanges;
        lastChannel = channel;
        lastChange = change;
    }
};
namespace Printer {
    #include "printer-flags.inc"
    SenseOffsetControl senseOffsetControl{180};
    // The thermal-only EEPROM fixture supplies the successful full-load
    // selection boundary; it has no model-height or physical Z context.
    void beginSenseOffsetSelection(){senseOffsetControl.beginSelection();}
    StartLine startLine; // thermal fixture has no priming transaction
    bool panelJogActive(){return false;}
    void servicePanelJog(){assert(false);}
    void releasePanelJog(){assert(false);}
    static bool injectedFault=false;
void stopForSettingsFault(){injectedFault=true;}
    static bool uiError=false, movementLocked=false;
    static bool isUIErrorMessage(){return uiError;}
    static void setUIErrorMessage(bool value){uiError=value;}
    static void lockMovement(){movementLocked=true;}
    static bool needsCMPwait(){return false;}
    static void disableAllSteppersNow(){assert(false);}
    static void setHomed(bool,bool,bool){assert(false);}
    static uint8_t flag0;
    static ExtrusionOutput extrusionOutput;
    static bool isAnyTempsensorDefect();
    static unsigned stops;
    static unsigned heatWaitCalls, heatWaitStops;
    static float targetBeforeHeatWaitCut[NUM_TEMPERATURE_LOOPS];
    static unsigned dutyBeforeHeatWaitCut[NUM_TEMPERATURE_LOOPS];
    static bool fullBeforeHeatWaitCut[NUM_TEMPERATURE_LOOPS], holdBeforeHeatWaitCut[NUM_TEMPERATURE_LOOPS];
    static struct {
        bool busy = false;
        bool completion = false;
        bool completionActive() const { return completion && !emergencyLocked(); }
        bool isBusy() const { return busy || completion; }
        bool stopped = false;
        bool commandsBlocked() const { return stopped || emergencyLocked(); }
        bool externalChangesBlocked() const { return completion || commandsBlocked(); }
        bool isIdle() const { return !isBusy() && !commandsBlocked(); }
        bool heatWait = false;
        bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked() const { return isAnyTempsensorDefect() || heatWait; }
        bool heatWaitEmergency() const { return heatWait && !isAnyTempsensorDefect(); }
        bool transportEmergency() const { return false; } // thermal-only fixture
        bool diagnosticStorageEmergency() const { return false; }
        bool nonThermalEmergency() const { return heatWaitEmergency(); }
        bool motionEmergencyPending() const { return false; }
    } printJob;
    #include "printer-safety.inc"
    void clearHeaterTargets();
    void revokeHeaterOutputsLocked();
    void stopForHeatWaitFault();
    static void stopForTransportFault(){ assert(false); }
    static void finishMotionFault(){ assert(false); }
    static unsigned debugLevel;
    static void stopForThermalFault() {
        for (auto* t : tempController)
            assert(t->targetTemperatureC == 0 && HAL::outputDuty(t->pwmIndex) == 0);
        ++stops;
    }
    static bool debugInfo() { return false; }
    struct {
        unsigned cancellations = 0, schedules = 0;
        void cancel() { ++cancellations; }
        void schedule(millis_t) { ++schedules; }
    } idleStatus;
    MachineInactivity inactivity;
    PrintPause pause;
    struct {
        uint8_t service(millis_t now, unsigned mode) {
            assert(mode==0);
            if(panelResetTest) LcdProgress::serviceGauge(now);
            return 0;
        }
        bool fresh=false;
        bool readDigits(millis_t, int16_t& digits) const { digits=42; return fresh; }
        int16_t effectiveZeroOffset() const { return 0; }
        void settleTerminalTransfer() { fresh=false; }
    } strainGauge;
}
// No deposition or DMS publication is supplied by this thermal scheduler
// replay. Keep the actual begin/finish service contract explicitly ineligible.
SenseOffsetService beginSenseOffsetService(uint32_t){return {0,false};}
void finishSenseOffsetService(const SenseOffsetService& before,uint32_t,uint8_t events){
    assert(!before.positiveSteps&&!before.eligible&&!events);
}
namespace Calibration { struct { unsigned conversionMode(millis_t) const { return 0; } } scanPressure; }
namespace PrintLine { bool hasLines() { return false; } bool directMoveActive() { return false; } }
static bool scanActive = false;
static bool isAnyScanRunning() { return scanActive; }
static unsigned relayReports,relayUnavailable;
namespace Com {
    #include "com.inc"
    constexpr int tTargetBedColon = 0;
    static unsigned fields[FieldCount];
    static int rawValues[NUM_TEMPERATURE_LOOPS], rawChannel=-1;
    static bool capturing;
    template<class... T> void printErrorFLN(T...) {}
    template<class... T> void printInfoFLN(T...) {}
    static const char* lastInfo=nullptr;
    static const char* lastError=nullptr;
    static bool sawEepromFault=false;
    void printErrorFLN(const char* msg){lastError=msg;if(!std::strcmp(msg,"EEPROM settings fault"))sawEepromFault=true;}
    void printInfoFLN(const char* msg){lastInfo=msg;}
    template<class... T> void printF(T...) {}
    template<class... T> void printF(int token,T...) {
        if (capturing) { assert(token>=0 && token<FieldCount); ++fields[token]; }
    }
    void printF(int token,int value) {
        if (!capturing) return;
        assert(token>=0 && token<FieldCount); ++fields[token];
        if (rawChannel>=0) {
            assert(token==tColon);
            rawValues[rawChannel]=value; rawChannel=-1;
        } else if (token==tSpaceRaw) {
            assert(value>=0 && value<NUM_TEMPERATURE_LOOPS);
            rawChannel=value;
        }
    }
    template<class... T> void printFLN(T...) {}
    void printFLN(const char* msg) {
        if(!std::strcmp(msg,"Thermal relay observation (diagnostic only)")) {
            for(auto* c:tempController)assert(c->targetTemperatureC==0&&HAL::outputDuty(c->pwmIndex)==0);
            ++relayReports;
        }
        if(!std::strcmp(msg,"Thermal relay observation unavailable"))++relayUnavailable;
    }
    void println() {}
}
static unsigned stores;
static TemperatureController* tuned;
namespace RMath { using std::min; using std::max; }
static int ui_text_sensor_error, ui_text_heater_error;
static const char ui_text_autodetect_pid[]="PID", ui_text_temperature_wrong[]="Temperature", ui_text_timeout[]="Timeout";
static void showError(const char*, const char*) {
    if (tuned) assert(HAL::outputDuty(tuned->pwmIndex) == 0);
}
enum FirmwareState { NotBusy, WaitHeater };
struct Commands {
    enum class MotionWait { QueueAndZ };
    enum class PauseWait { Resume };
    static bool waitForMotion(MotionWait, PauseWait) { return true; }
    static void checkForPeriodicalActions(FirmwareState);
    static bool serviceTemperatureTick();
    static void serviceStrainGauge();
    static void printTemperatures(bool showRaw = false);
};
static void reportTempsensorAndHeaterErrors();
#include "conversion.inc"
#include "coolers.inc"
#include "hal.inc"
static void assertCoolerFrame(bool t0, bool t1) {
    HotendCoolers::beginPwmFrame();
    for (unsigned phase = 0; phase <= 255; ++phase) {
        HotendCoolers::applyOffEdges(uint8_t(phase));
        assert(bool(pins[6]) == (t0 || (EXT1_EXTRUDER_COOLER_PIN == 6 && t1)));
        assert(bool(pins[7]) == (EXT1_EXTRUDER_COOLER_PIN == 7 && t1));
    }
}
static void assertFaultCooling() { assertCoolerFrame(true, NUM_EXTRUDER > 1); }
// Explicit fixture injection of an already active lease, for fault tests
// that start with an invalid/stale sample. Never use a ticketless positive
// HAL setter to arrange the fixture; production cannot do this.
static void seedDuty(uint8_t channel,uint8_t duty) {
    assert(channel<=NUM_EXTRUDER && duty);
    writeLeaseDeadline(channel,uint16_t(TCNT3+heaterLeaseDuration));
    TIFR3=leaseMask(channel);
    requestedDuty[channel]=duty;
    TIMSK3|=leaseMask(channel);
}
#include "pid-autotune-eeprom-fixture.h"
namespace CaseFan { void service() {} }
#include "control.inc"
#include "hotend-setter.inc"
#include "bed-setter.inc"
void Printer::stopForHeatWaitFault() {
    // Model only the terminal-owner seam in this thermal fixture. The real
    // PrintJob transition and full motion cut have separate source replays;
    // the heater target/grant revoke below is the actual thermal production.
    ++heatWaitCalls;
    if (injectedFault || printJob.commandsBlocked() || heatingInhibited()) return;
    for (unsigned h=0; h<NUM_TEMPERATURE_LOOPS; ++h) {
        targetBeforeHeatWaitCut[h] = tempController[h]->targetTemperatureC;
        dutyBeforeHeatWaitCut[h] = HAL::outputDuty(tempController[h]->pwmIndex);
        fullBeforeHeatWaitCut[h] = tempController[h]->isDecoupleFull();
        holdBeforeHeatWaitCut[h] = tempController[h]->isDecoupleHold();
    }
    printJob.heatWait = true;
    {
        InterruptProtectedBlock lock;
        revokeHeaterOutputsLocked();
        injectedFault = true;
    }
    clearHeaterTargets();
    ++heatWaitStops;
}
static unsigned visits;
// Independent observer of the actual nested wait owner in the periodic pump.
static int expectedWaitOwner = -1; // -1 unrelated scenario; 0 unowned; 1 owned
static millis_t seededIdleStamp;
static void seedWaitActivity(int expectedOwner) {
    assert(!Printer::inactivity.waitActive());
    expectedWaitOwner = expectedOwner;
    assert(Printer::inactivity.setStepperTimeoutSeconds(1));
    seededIdleStamp = now - 5000U;
    Printer::inactivity.recordActivity(seededIdleStamp);
}
static void checkWaitActivity(bool refreshed) {
    assert(!Printer::inactivity.waitActive());
    const millis_t stamp = refreshed ? now : seededIdleStamp;
    assert(!Printer::inactivity.stepperTimeoutExpired(stamp + 1000U));
    assert(Printer::inactivity.stepperTimeoutExpired(stamp + 1001U));
    expectedWaitOwner = -1;
}
static unsigned diagnosticRefreshes, ordinaryServices;
static unsigned observedPeakDuty;
static millis_t stride = 10;
enum class Injection { None, Reach, LateUnsupported, LateLow, Transient, High, TransientHigh, Cutoff, Cycles, ProfileCycles, MenuCycles, Unstable, PowerChange, OtherFault, Cancel, CancelLow, Reentrant, Stale };
static Injection injection;
static bool postTemperature = true;
static unsigned resumeAdcAtVisit;
static bool inspectT1Tune;
// Test-only event hooks, run before publication and after the real thermal pass.
static void (*duringWait)() = nullptr;
static void (*afterTemperature)() = nullptr;
namespace GCodeInput {
    unsigned emergencyInputVisits = 0;
    void serviceEmergencyInput() { ++emergencyInputVisits; }
    void readFromSerial() { assert(false); }
    void serviceTransportTx() {}
    bool transportFailed() { return false; }
    void keepAlive(FirmwareState) {
        if (expectedWaitOwner >= 0)
            assert(Printer::inactivity.waitActive() == bool(expectedWaitOwner));
        ++visits;
        if (visits == resumeAdcAtVisit) stalledChannel = -1;
        if (inspectT1Tune) {
            assert(autotuneIndex == 1 && HAL::outputDuty(1));
            assertCoolerFrame(false, true);
            tuned->setTargetTemperature(0);
        }
        if (tuned) observedPeakDuty = std::max(observedPeakDuty, unsigned(HAL::outputDuty(tuned->pwmIndex)));
        assert(visits < 100000);
        now += stride;
        if (duringWait) duringWait();
        if (injection == Injection::Stale) stalledChannel = tuned->adcIndex();
        scanTick = true;
        if (postTemperature) temperatureTick = true;
        if (injection == Injection::Reach && visits == 3) {
            extruder[0].tempControl.sensorType = 60;
            temperatureAdcValues[0] = 102;
        }
        if (injection == Injection::LateUnsupported || injection == Injection::Transient)
            tuned->sensorType = 255;
        if (injection == Injection::LateLow) {
            tuned->sensorType = 14;
            temperatureAdcValues[tuned->adcIndex()] = 4092;
        }
        if (injection == Injection::High || injection == Injection::TransientHigh)
            temperatureAdcValues[tuned->adcIndex()] =
                tuned == &bed ? 476 : 820; // relative overshoot; bed fixture ~108..116 C below absolute 120 C
        if (injection == Injection::Cutoff)
            temperatureAdcValues[tuned->adcIndex()] = 1195; // valid converted range, above 280 C cutoff
        if (injection == Injection::Cancel || injection == Injection::CancelLow) {
            const float target = injection == Injection::CancelLow ? 10.0f : 0.0f;
            if (tuned == &bed)
                Extruder::setHeatedBedTemperature(target);
            else
                tuned->setTargetTemperature(target);
            assert(HAL::outputDuty(tuned->pwmIndex) == 0);
            assert(autotuneAbortRequested);
        }
        if (injection == Injection::Reentrant && visits == 1) {
            const auto oldDuty = HAL::outputDuty(tuned->pwmIndex);
            tuned->autotunePID(100, 5, false, TemperatureController::AutotuneProfile::HotendDynamic);
            assert(autotuneIndex == tuned->pwmIndex && HAL::outputDuty(tuned->pwmIndex) == oldDuty);
            tuned->setTargetTemperature(0); // terminate original tune after checking guard
        }
        if (injection == Injection::Cycles)
            temperatureAdcValues[tuned->adcIndex()] = visits % 2 ? 470 : 330;
        if (injection == Injection::MenuCycles) {
            constexpr float factor=4096.f/1000.f;
            const int center=int((210-temperatureCalibrationOffsets[temperatureCalibrationCount-1])*factor);
            temperatureAdcValues[tuned->adcIndex()]=(visits-1)%4<2?center+32:center-32;
        }
        if (injection == Injection::ProfileCycles || injection == Injection::Unstable)
            temperatureAdcValues[tuned->adcIndex()] = (visits - 1) % 4 < 2
                ? ((injection == Injection::Unstable && ((visits - 1)/4)%2) ? 465 : 445) : 390;
        if (injection == Injection::PowerChange) tuned->pidMax = 10;
        if (injection == Injection::OtherFault)
            assert(tuned != &bed); // bed already has 10 consecutive invalid samples
        publishAdc();
    }
}
static struct {
    bool needsFastKeyService(uint32_t) const { return true; }
    void refreshPage() {++diagnosticRefreshes;}
    void refreshEmergencyPage() {++diagnosticRefreshes;}
    void serviceDisplay() { if(panelResetTest) advancePanelClock(LcdProgress::serviceDisplay(panelClockUs)); }
    void slowAction() {
        ++ordinaryServices;
        if (afterTemperature) afterTemperature();
        if (injection == Injection::Transient || injection == Injection::TransientHigh) {
            assert(HAL::outputDuty(tuned->pwmIndex) == 0);
            tuned->sensorType = 60; // valid again before autotune's next read
            temperatureAdcValues[tuned->adcIndex()] = 330;
        }
    }
} uid;
static void recalculateZCompensation() {++ordinaryServices;}
static void loopFeatures() {++ordinaryServices;}
void handleScanWorkTasks(bool) {++ordinaryServices;}
namespace Lighting { void serviceAlarm(uint32_t) {} }
#include "scheduler.inc"
#include "temperature-report.inc"
struct GCode {
    int32_t S; bool withTarget; uint8_t T; bool withTool; bool withWait;
    bool hasS() const { return withTarget; }
    bool hasT() const { return withTool; }
    bool hasP() const { return withWait; }
};
#include "thermal-waits.inc"

// Nominal 16-us hardware timer ticks, independent ADC batches and 100-ms thermal
// events. Tests with large arbitrary clock jumps retain their original model.
static void advancePanelClock(unsigned us) {
    const auto previous=panelClockUs;
    panelClockUs+=us;
    for(uint64_t tick=previous/16;tick<panelClockUs/16;++tick) {
        if(!++TCNT3) TIFR3.bits|=_BV(TOV3);
        if(TCNT3==OCR3A) TIFR3.bits|=_BV(OCF3A);
        if(TCNT3==OCR3B) TIFR3.bits|=_BV(OCF3B);
        if(TCNT3==OCR3C) TIFR3.bits|=_BV(OCF3C);
        if(++TCNT5==OCR5A) TIFR5.bits|=_BV(OCF5A);
    }
    now=panelClockUs/1000;
    if(panelClockUs/25000!=previous/25000) {
        temperatureAdcValues[0]=((panelClockUs/100000)&1)?106:102;
        publishAdc(false);
    }
    if(panelClockUs/100000!=previous/100000) temperatureTick=true;
}

static void resetDisplayWithHeatAndGauge() {
    panelResetTest=true;
    LcdProgress::startGauge(now);
    temperatureTick=true;
    Commands::checkForPeriodicalActions(NotBusy);
    auto& hot=extruder[0].tempControl;
    assert(HAL::outputDuty(0)>0 && watchdogFeeds && hot.readingFresh());
    const auto pump=[] {
        advancePanelClock(1000);
        Commands::checkForPeriodicalActions(NotBusy);
        assert(!Printer::isAnyTempsensorDefect() && !HAL::heaterLeaseFault());
        assert(HAL::outputDuty(0)>0 && leaseLive(0,TCNT3));
    };
    while(now<160)pump();
    for(unsigned i=0;i<9;++i) {
        LcdProgress::pressContinue(panelClockUs);
        assert(!LcdProgress::resetting() && !LcdProgress::notifications());
        pump();
    }
    LcdProgress::pressContinue(panelClockUs);
    assert(LcdProgress::resetting() && LcdProgress::notifications()==1);
    const auto start=now;
    const auto feeds=watchdogFeeds;
    const uint16_t first=LcdProgress::sequence(now);
    const auto polls=GCodeInput::emergencyInputVisits;
    unsigned visits = 0, changes = 0, longestPumpUs = 0;
    float previousC = hot.currentTemperatureC;
    do {
        const auto before = panelClockUs;
        pump(); ++visits;
        const unsigned pumpUs = panelClockUs - before;
        if (pumpUs > longestPumpUs) longestPumpUs = pumpUs;
        assert(pumpUs <= 5000 && now - start < 600);
        if (previousC != hot.currentTemperatureC) {
            ++changes;
            previousC = hot.currentTemperatureC;
        }
    } while(LcdProgress::resetting());
    assert(now-start>=500 && watchdogFeeds-feeds>=5 && changes>=5 && hot.readingFresh());
    const uint16_t publications = LcdProgress::sequence(now) - first;
    assert(publications >= 4);
    assert(GCodeInput::emergencyInputVisits - polls == visits);
    std::printf("LCD reset %u ms, %u temperature changes, %u heater watchdog passes, "
                "%u DMS publications, %u emergency polls, longest LCD delay %u us\n",
                unsigned(now - start), changes, watchdogFeeds - feeds,
                unsigned(publications), visits, longestPumpUs - 1000);
}

static void service() {
    now += 100;
    publishAdc();
    Extruder::manageTemperatures();
}
static void allOff() {
    assert(Printer::isAnyTempsensorDefect() && Printer::stops == 1 && Printer::heatingInhibited());
    assert(Printer::debugLevel == 0 && Printer::extrusionOutput.blocked());
    assert(Printer::extrusionOutput.pendingSteps() == 0 && advanceTimerMask == 0);
    Printer::extrusionOutput.allow(ExtrusionOutput::Inhibit::PrintStop);
    Printer::extrusionOutput.allow(ExtrusionOutput::Inhibit::MotorsDisabled);
    Printer::extrusionOutput.allow(ExtrusionOutput::Inhibit::Pressure);
    assert(Printer::extrusionOutput.blocked());
    for (auto* c : tempController)
        assert(c->targetTemperatureC == 0 && HAL::outputDuty(c->pwmIndex) == 0);
}
static void assertHeatWaitAbort() {
    assert(Printer::heatWaitCalls == 1 && Printer::heatWaitStops == 1);
    assert(Printer::printJob.heatWaitEmergency() && Printer::printJob.commandsBlocked());
    assert(Printer::printJob.nonThermalEmergency() && Printer::heatingInhibited());
    assert(!Printer::isAnyTempsensorDefect() && !ThermalEmergency::faultLedger().active());
    assert(!Printer::idleStatus.schedules);
    for (auto* c : tempController)
        assert(c->targetTemperatureC == 0 && HAL::outputDuty(c->pwmIndex) == 0);
}
static uint16_t hotendLimitOracle(uint8_t tool) {
    // Independent literals for this fixture, not the production helper.
    const uint16_t cutoff = tool ? TEST_HOTEND1_CUTOFF : TEST_HOTEND0_CUTOFF;
    return cutoff - 5;
}
static void setMeasuredTemperature(uint8_t tool, float degrees) {
    // Choose a raw fixture input close to the requested observation through
    // the actual converter, including calibration below its final knot.
    // All admission/limit expectations remain independent literals.
    assert(tempController[tool]->sensorType == 60);
    float best = FLT_MAX;
    uint16_t selected = 0;
    for (uint16_t raw = 1; raw < 4095; ++raw) {
        const float error = std::fabs(calibratedSensorTemperature(raw * 1000.0f / 4096.0f) - degrees);
        if (error < best) { best = error; selected = raw; }
    }
    assert(selected && best < .25f);
    temperatureAdcValues[tool] = selected;
}
int main(int argc, char** argv) {
    assert(argc == 2);
    const char* name = argv[1];
    ThermalEmergency::SensorObservation diagnosticSample;
    beginHeaterLease();
    beginWatchdogProgress();
    watchdogActive=true;
    auto& c = extruder[0].tempControl;
    for (uint8_t channel = 0; channel < NUM_TEMPERATURE_LOOPS; ++channel) {
        assert(tempController[channel]->pwmIndex == channel);
        assert(tempController[channel]->adcIndex() == channel);
    }
    for (auto* t : tempController) {
        t->sensorType = 60;
        temperatureAdcValues[t->adcIndex()] = 102; // plausible room-temperature sample
        t->pidMax = 255;
        t->targetTemperatureC = 100;
        t->pidPGain = 20;
        t->pidIGain = 0.5;
        t->pidDGain = 3;
        t->pidDriveMax = 255;
        t->pidDriveMin = 20;
        t->tunedSensorType = t->sensorType;
        t->tunedPowerLimit = t->pidMax;
        t->updateTempControlVars();
    }
    publishAdc();
    if (!std::strcmp(name,"hotend-limit-targets")) {
        using Request = TemperatureController::TargetRequest;
        using Change = PrintPause::HotendTargetChange;
        for (auto* t : tempController) t->setTargetTemperature(0);
        for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool) {
            auto& t = extruder[tool].tempControl;
            const float maximum = hotendLimitOracle(tool);
            assert(t.maximumTargetC() == maximum);
            assert(t.heaterCutoffC == maximum + 5 && t.effectiveCutoffC() == maximum + 5);
            for (Request mode : {Request::Ordinary, Request::Pause}) {
                for (float request : {-1.0f, 0.0f, 10.0f, 32.875f, 33.0f,
                        maximum-.125f, maximum, maximum+.125f, maximum+5,
                        NAN, INFINITY}) {
                    assert(t.setTargetTemperature(100));
                    seedDuty(tool, 127);
                    const unsigned before = Printer::pause.targetChanges;
                    const bool accepted = request >= 0 && request <= maximum;
                    assert(t.setTargetTemperature(request, mode) == accepted);
                    const float expected = accepted ? request : 0;
                    assert(t.targetTemperatureC == expected);
                    if (expected < 33) assert(!HAL::outputDuty(tool));
                    const bool notified = mode != Request::Pause || !accepted;
                    assert(Printer::pause.targetChanges == before + unsigned(notified));
                    if (notified) {
                        assert(Printer::pause.lastChannel == tool);
                        assert(Printer::pause.lastChange == (!accepted ? Change::Invalidated
                            : expected >= 33 ? Change::AcceptedActive : Change::AcceptedPassive));
                    }
                    assert(t.setTargetTemperature(100));
                    seedDuty(tool, 127);
                    const unsigned wrapperBefore = Printer::pause.targetChanges;
                    const float clamped = request > maximum ? maximum : request < 0 ? 0 : request;
                    const float wrapperExpected = std::isnan(clamped) ? 0 : clamped;
                    assert(Extruder::setTemperatureForExtruder(request, tool, mode) == accepted);
                    assert(t.targetTemperatureC == wrapperExpected);
                    if (wrapperExpected < 33) assert(!HAL::outputDuty(tool));
                    assert(Printer::pause.targetChanges == wrapperBefore + unsigned(notified));
                    if (notified) assert(Printer::pause.lastChange == (!accepted ? Change::Invalidated
                        : wrapperExpected >= 33 ? Change::AcceptedActive : Change::AcceptedPassive));
                }
            }
            // A corrupt internal target cannot bypass the foreground guard.
            t.targetTemperatureC = maximum + .125f;
            seedDuty(tool, 127);
            service();
            assert(t.targetTemperatureC == 0 && !HAL::outputDuty(tool));
            assert(!Printer::heatingInhibited());
            assert(!Extruder::setTemperatureForExtruder(maximum + 10, tool, Request::ForcedOff));
            assert(t.targetTemperatureC == 0 && !HAL::outputDuty(tool));
        }
        assert(!Extruder::setTemperatureForExtruder(100, NUM_EXTRUDER));
    } else if (!std::strcmp(name,"hotend-limit-host")) {
        for (auto* t : tempController) t->setTargetTemperature(0);
        for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool) {
            auto& t = extruder[tool].tempControl;
            const int maximum = hotendLimitOracle(tool);
            for (int request : {0, 10, 32, 33, maximum-1, maximum, maximum+1, maximum+5, 500}) {
                const int expected = std::min(request, maximum);
                for (unsigned command = 0; command < 2; ++command) {
                    t.setTargetTemperature(0);
                    setMeasuredTemperature(tool, expected >= 33 ? float(expected) : 20.0f);
                    service();
                    GCode code{request, true, tool, true, false};
                    if (command) waitForHotend(&code); else setHotendTemperature(&code);
                    assert(t.targetTemperatureC == expected);
                    assert(!Printer::heatingInhibited());
                    for (uint8_t other = 0; other < NUM_EXTRUDER; ++other)
                        if (other != tool) assert(extruder[other].tempControl.targetTemperatureC == 0);
                    // M116 observes the admitted target through the real converter.
                    waitForTemperatures();
                    assert(t.targetTemperatureC == expected && !Printer::heatingInhibited());
                }
            }
            t.setTargetTemperature(0);
        }
    } else if (!std::strcmp(name,"hotend-limit-autotune")) {
        for (auto* t : tempController) t->setTargetTemperature(0);
        for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool) {
            auto& t = extruder[tool].tempControl;
            const float maximum = hotendLimitOracle(tool);
            for (float request : {maximum-.125f, maximum, maximum+.125f}) {
                tuned = &t;
                visits = observedPeakDuty = 0;
                injection = Injection::Cancel;
                setMeasuredTemperature(tool, 20);
                publishAdc();
                const float p = t.pidPGain, i = t.pidIGain, d = t.pidDGain;
                t.autotunePID(request, 5, false, TemperatureController::AutotuneProfile::HotendDynamic);
                const bool admitted = request <= maximum;
                assert(bool(visits) == admitted && bool(observedPeakDuty) == admitted);
                assert(t.targetTemperatureC == 0 && !HAL::outputDuty(tool) && autotuneIndex == 255);
                assert(t.pidPGain == p && t.pidIGain == i && t.pidDGain == d && stores == 0);
                if (admitted) assert(autotuneTemperatureLimit == t.heaterCutoffC);
                assert(!Printer::heatingInhibited());
            }
        }
    } else if (!std::strncmp(name,"hotend-limit-absolute-",22)) {
        const uint8_t tool = std::strstr(name,"-t1-") ? 1 : 0;
        assert(tool < NUM_EXTRUDER);
        const bool idle = std::strstr(name,"-idle") != nullptr;
        for (auto* t : tempController) t->setTargetTemperature(0);
        auto& t = extruder[tool].tempControl;
        assert(t.setTargetTemperature(idle ? 0 : hotendLimitOracle(tool)));
        service();
        ThermalEmergency::SensorObservation sample;
        sample.observe(true, temperatureAdcValues[tool]);
        t.currentTemperatureC = float(t.heaterCutoffC);
        assert(!ThermalEmergency::checkAbsoluteCutoff(tool,t,true,sample));
        const float target = t.targetTemperatureC;
        const unsigned duty = HAL::outputDuty(tool);
        setMeasuredTemperature(tool, float(t.heaterCutoffC) + 1);
        service();
        allOff();
        const auto& fire = ThermalEmergency::faultLedger().firstFire();
        assert(fire.cause == ThermalEmergency::Cause::OverTemperature && fire.channel == tool);
        assert(fire.evidence.threshold == float(hotendLimitOracle(tool) + 5));
        assert(fire.evidence.measuredC > t.heaterCutoffC && fire.evidence.measuredC <= 300);
        assert(fire.evidence.targetC == target && fire.evidence.admittedDuty == duty);
    } else if (!std::strncmp(name,"pid-menu-eeprom-",16)) {
        const unsigned mode=!std::strcmp(name,"pid-menu-eeprom-ok")?0:
            !std::strcmp(name,"pid-menu-eeprom-write-fault")?1:2;
        menuReplay=true;
        PidEepromReplay::seed();
        for(auto* h:tempController)h->setTargetTemperature(0);
        tuned=&c;
        c.pidPGain=77;c.pidIGain=7;c.pidDGain=111;
        c.updateTempControlVars();
        assert(EEPROM::storePidCalibration(0) && stores==1);
        stores=0;
        PidEepromReplay::arm(mode);
        constexpr float factor=4096.f/1000.f;
        const int center=int((210-temperatureCalibrationOffsets[temperatureCalibrationCount-1])*factor);
        temperatureAdcValues[c.adcIndex()]=center-64;
        publishAdc();
        injection=Injection::MenuCycles;
        stride=1000;
        pidPanel.menuLevel=2+mode;
        for(auto& page:pidPanel.menu)page=&fixtureUnrelatedMenu;
        for(auto& position:pidPanel.menuPos)position=255;
        pidPanel.menu[1]=fixturePidMenu(0);
        pidPanel.menu[pidPanel.menuLevel]=&fixturePidActionMenu;
        pidPanel.confirmation_=1;
        pidPanel.finishAction(UI_ACTION_CHOOSE_PID_ROBUST);
        assert(pidPanel.menuLevel==0 && pidPanel.menuPos[0]==3);
        assert(stores==1 && visits>0 && observedPeakDuty>0 && autotuneIndex==255);
        for(auto* h:tempController)assert(h->targetTemperatureC==0 && HAL::outputDuty(h->pwmIndex)==0);
        assert(!Printer::isAnyTempsensorDefect());
        const float newGains[]={c.pidPGain,c.pidIGain,c.pidDGain};
        assert(newGains[0]!=77 && newGains[1]!=7 && newGains[2]!=111);
        assert(PidEepromReplay::faultFired()==bool(mode));
        assert(lastSaveResult==(mode==0?Result::Ok:mode==1?Result::TransportFault:Result::NeedsRecovery));
        assert(EEPROM::settingsReady()==!mode && c.pidCalibrationValid()==!mode);
        if(mode){
            assert(Printer::injectedFault && Printer::movementLocked && Printer::heatingInhibited());
            assert(Com::sawEepromFault && Com::lastError && !std::strcmp(Com::lastError,"PID determined; EEPROM save failed"));
            assert(!std::strcmp(pidPanel.statusMsg,"EEPROM fault"));
            assert(!Com::lastInfo || std::strcmp(Com::lastInfo,"PID autotune finished; saved"));
        }else{
            assert(!Printer::injectedFault && !Com::sawEepromFault);
            assert(!std::strcmp(pidPanel.statusMsg,"PID saved"));
            assert(Com::lastInfo && !std::strcmp(Com::lastInfo,"PID autotune finished; saved"));
        }
        std::printf("%s: target=%g duty=%u RAM=%g,%g,%g calibrated=%d LCD=%s serial=%s\n",
            name,c.targetTemperatureC,unsigned(HAL::outputDuty(0)),newGains[0],newGains[1],newGains[2],
            c.pidCalibrationValid(),pidPanel.statusMsg,mode?Com::lastError:Com::lastInfo);
        // Recreate volatile startup state, retain the simulated EEPROM image.
        PidEepromReplay::reboot();
        Printer::injectedFault=false;
        loaded=outputsAdmitted=settingsFaultLatched=false;
        pending=AllAlerts;
        pidPanel.statusMsg[0]=0;
        c.pidPGain=c.pidIGain=c.pidDGain=-1;
        c.invalidatePidCalibration();
        assert(loadFull(false,true));
        float expected[3];
        if(mode)PidEepromReplay::defaultGains(expected);
        else std::copy(newGains,newGains+3,expected);
        assert(c.pidPGain==expected[0] && c.pidIGain==expected[1] && c.pidDGain==expected[2]);
        assert(c.pidCalibrationValid()==!mode);
        assert(EEPROM::settingsReady()==!mode && EEPROM::recoveryPending()==bool(mode));
        assert(pending==(mode?(blockBit(Hotend0)|blockBit(Admin)):0));
        if(mode){
            assert(Printer::heatingInhibited());
            assert(dialogTag && !std::strcmp(dialogTag,"EEPROM recovery"));
            assert(!std::strcmp(pidPanel.statusMsg,"EEPROM check/OK"));
        }
        for(auto* h:tempController)assert(h->targetTemperatureC==0 && HAL::outputDuty(h->pwmIndex)==0);
        std::printf("%s restart: PID=%g,%g,%g calibrated=%d alerts=%08lx LCD=%s\n",
            name,c.pidPGain,c.pidIGain,c.pidDGain,c.pidCalibrationValid(),(unsigned long)pending,pidPanel.statusMsg);
    } else if (!std::strcmp(name,"lcd-reset-sensors")) {
        resetDisplayWithHeatAndGauge();
    } else if (!std::strcmp(name,"temperature-report-freshness")) {
        for (unsigned i=0; i<NUM_TEMPERATURE_LOOPS; ++i)
            temperatureAdcValues[tempController[i]->adcIndex()] = 102 + 8*i;
        std::fill(Com::rawValues,Com::rawValues+NUM_TEMPERATURE_LOOPS,-1);
        now=2000;
        service();
        now+=125; // Control has expired, but host temperature fields stay continuous.
        assert(!c.readingFresh() && !bed.readingFresh());
        Com::capturing=true;
        Commands::printTemperatures(true);
        assert(Com::fields[Com::tTColon]==1 && Com::fields[Com::tSpaceBColon]==1);
        assert(Com::fields[Com::tSpaceRaw]==(NUM_EXTRUDER>1 ? NUM_EXTRUDER+1 : 1));
        assert(Com::rawChannel==-1);
        for (unsigned i=0; i<NUM_TEMPERATURE_LOOPS; ++i)
            assert(Com::rawValues[i]==(i==NUM_EXTRUDER || NUM_EXTRUDER>1 ? 3990-int(8*i) : -1));
        assert(Com::fields[Com::tF]==0);
        std::memset(Com::fields,0,sizeof(Com::fields));
        std::fill(Com::rawValues,Com::rawValues+NUM_TEMPERATURE_LOOPS,-1);
        now+=1001;
        stalledChannel=c.adcIndex();
        service();
        assert(!c.readingFresh() && bed.readingFresh());
        Printer::strainGauge.fresh=true;
        Commands::printTemperatures(true);
        assert(Com::fields[Com::tTColon]==0 && Com::fields[Com::tSpaceBColon]==1);
        assert(Com::fields[Com::tSpaceRaw]==(NUM_EXTRUDER>1 ? NUM_EXTRUDER : 1));
        assert(Com::rawChannel==-1 && Com::rawValues[0]==-1);
        for (unsigned i=1; i<NUM_TEMPERATURE_LOOPS; ++i)
            assert(Com::rawValues[i]==3990-int(8*i));
        assert(Com::fields[Com::tSpaceAtColon]==2 && Com::fields[Com::tF]==1);
    } else if (!std::strcmp(name,"reading-freshness")) {
        assert(!c.readingFresh() && !c.displayReadingFresh()); // Raw alone cannot supply °C.
        assert(c.displayReadingValidFor(now)==0);
        now=UINT32_MAX-40;
        publishAdc();
        HAL::HeaterSample ticket;
        ThermalEmergency::SensorObservation observation;
        assert(c.sampleForControl(&ticket, observation) && c.readingFresh());
        assert(c.displayReadingValidFor(now)==151);
        const auto first=now;
        now+=100;
        publishAdc(); // A newer raw batch must not refresh the converted result.
        assert(c.readingFresh() && c.displayReadingFresh());
        assert(c.displayReadingValidFor(now)==51);
        ++now;
        assert(!c.readingFresh() && c.displayReadingFresh());
        assert(c.displayReadingValidFor(now)==50);
        now=first;
        assert(!c.readingFresh()); // Observed control expiration survives millis wrap.
        assert(c.displayReadingValidFor(now)==151); // DisplayOnly retains its display budget.
        now=first+150;
        assert(c.displayReadingFresh() && !c.readingFresh());
        assert(c.displayReadingValidFor(now)==1);
        ++now;
        assert(!c.displayReadingFresh());
        assert(c.displayReadingValidFor(now)==0);
        now=first;
        assert(!c.displayReadingFresh() && !c.readingFresh()); // Both stay expired.
        assert(c.displayReadingValidFor(now)==0);
        publishAdc();
        assert(c.sampleForControl(nullptr, observation) && c.readingFresh());
        const auto originalType=c.sensorType;
        const float originalC=c.currentTemperatureC;
        // A new publication with an identical raw code needs its own timestamp.
        ++now;
        publishAdc();
        assert(c.sampleForControl(nullptr, observation) && observation.publishedAt==now);
        assert(c.currentTemperatureC==originalC && c.displayReadingValidFor(now)==151);
        c.configureSensor(53);
        assert(!c.displayReadingFresh());
        assert(c.sampleForControl(nullptr, observation) && c.currentTemperatureC!=originalC);
        c.configureSensor(originalType);
        assert(c.sampleForControl(nullptr, observation) && c.currentTemperatureC==originalC);
        c.configureSensor(13);
        assert(!c.displayReadingFresh() && !c.readingFresh());
        assert(c.displayReadingValidFor(now)==0);
        c.configureSensor(originalType);
        assert(!c.displayReadingFresh()); // Switching back cannot restore the old reading.
        assert(c.displayReadingValidFor(now)==0);
        assert(c.sampleForControl(nullptr, observation) && c.displayReadingFresh());
        assert(c.displayReadingValidFor(now)==151);
    } else if (!std::strcmp(name,"display-service-phase")) {
        ThermalEmergency::SensorObservation observation;
        c.configureSensor(13);
        temperatureAdcValues[0]=4060; // Cold, so any full-duty X44 demand is visible.
        for(auto* t : tempController) t->setTargetTemperature(0);
        // Timer0 overflow updates millis every 1024 us. COMPB runs every 256 us
        // and wins a coincident overflow. Each channel collects 32 conversions.
        auto clockMs=[](uint32_t tick) { return tick/4*1024/1000; };
        for(unsigned channels : {2,3,4}) { // RF1000, X44 and RF2000/v2 wiring.
            const unsigned rotation=32*channels;
            unsigned oldest=0;
            for(unsigned phase=0;phase<rotation;++phase) {
                const unsigned conversionTick=4096+phase;
                const unsigned batchTick=conversionTick-conversionTick%rotation;
                const auto published=clockMs(batchTick-1);
                now=clockMs(conversionTick);
                publishAdc();
                for(auto* t : tempController) {
                    temperatureAdcPublishedAt[t->adcIndex()]=published;
                    assert(t->sampleForControl(nullptr, observation));
                }
                // The next scheduled conversion is delayed by a whole 16-ms key tick.
                for(unsigned elapsed=0;elapsed<391+63;++elapsed) {
                    now=clockMs(conversionTick+elapsed);
                    const unsigned age=now-published;
                    assert(c.readingFresh()==(age<=100));
                    assert(c.displayReadingFresh());
                    if(age>oldest) oldest=age;
                }
                HotendCoolers::refresh(255); // Asynchronous target/menu refresh.
                assertCoolerFrame(false,false);
            }
            assert(oldest>116 && oldest<=150);
        }
        // A missed pass ages a previously cold X44 channel to full duty.
        now=observation.publishedAt+151;
        HotendCoolers::refresh(255);
        assertCoolerFrame(true,NUM_EXTRUDER>1);
        publishAdc();
        for(auto* t : tempController) assert(t->sampleForControl(nullptr, observation));
        HotendCoolers::refresh(255);
        assert(c.readingFresh() && c.displayReadingFresh());
        assertCoolerFrame(false,false);
    } else if (!std::strcmp(name,"cooler-invalid-cold")) {
        for(auto* t : tempController) t->setTargetTemperature(0);
        service();
        c.sensorType=13;
        temperatureAdcValues[0]=512;
        service();
        assert(c.currentTemperatureC>EXTRUDER_FAN_COOL_TEMP && c.readingFresh());
        assertCoolerFrame(true,false);
        temperatureAdcValues[0]=4092;
        service();
        assert(!c.readingFresh() && !c.displayReadingFresh() && c.currentTemperatureC==0 && !Printer::isAnyTempsensorDefect());
        assertCoolerFrame(true,false);
        temperatureAdcValues[0]=4060;
        service();
        assert(c.readingFresh() && c.currentTemperatureC<EXTRUDER_FAN_COOL_TEMP);
        assertCoolerFrame(false,false);
    } else if (!std::strcmp(name,"cooler-fault-publication")) {
        for (auto* t : tempController) t->setTargetTemperature(0);
        service();
        assertCoolerFrame(false, false);
        Printer::latchOutputInhibit(true);
        assertFaultCooling(); // Already full before the next sensor sweep.
        sampleLatchedCoolers = true;
        for (auto* t : tempController) t->setTargetTemperature(100);
        service(); // Sample at every interrupt-lock boundary, including between controllers.
        sampleLatchedCoolers = false;
        assertFaultCooling();
#if NUM_EXTRUDER > 1
    } else if (!std::strcmp(name,"cooler-t1-target-tune")) {
        for (auto* t : tempController) t->setTargetTemperature(0);
        service();
        auto& t1 = extruder[1].tempControl;
        t1.setTargetTemperature(100);
        assert(t1.targetTemperatureC == 100);
        assertCoolerFrame(false, true); // Before the periodic service.
        t1.setTargetTemperature(0);
        service();
        assertCoolerFrame(false, false);
        tuned = &t1;
        inspectT1Tune = true;
        publishAdc(); // A fresh conversion authorizes the initial heater lease.
        t1.autotunePID(100, 5, false, TemperatureController::AutotuneProfile::HotendDynamic);
        assert(visits && !TemperatureController::autotuneActive());
        assertCoolerFrame(false, false);
#endif
    } else if (!std::strcmp(name,"bed-limit")) {
        assert(bed.heaterCutoffC==150&&bed.effectiveCutoffC()==120&&bed.maximumTargetC()==110);
        bed.setTargetTemperature(110);
        assert(bed.targetTemperatureC==110);
        bed.setTargetTemperature(111);
        assert(!bed.targetTemperatureC&&!HAL::outputDuty(bed.pwmIndex));
        Extruder::setHeatedBedTemperature(180);
        assert(bed.targetTemperatureC==110);
        bed.targetTemperatureC=111;
        service();
        assert(!bed.targetTemperatureC&&!HAL::outputDuty(bed.pwmIndex));
        assert(bed.setBedEmergencyCutoff(90));
        assert(bed.effectiveCutoffC()==90 && bed.maximumTargetC()==80);
        bed.setTargetTemperature(80);
        assert(bed.targetTemperatureC==80);
        seedDuty(bed.pwmIndex, 255);
        assert(bed.setBedEmergencyCutoff(0));
        assert(!bed.targetTemperatureC && !HAL::outputDuty(bed.pwmIndex));
        assert(bed.effectiveCutoffC()==90 && bed.maximumTargetC()==0);
        Extruder::setHeatedBedTemperature(100);
        assert(!bed.targetTemperatureC);
        assert(!bed.setBedEmergencyCutoff(151));
        assert(bed.effectiveCutoffC()==90 && bed.maximumTargetC()==0);
        assert(!c.setBedEmergencyCutoff(120)); // cannot publish via hotend
        assert(bed.setBedEmergencyCutoff(150));
        assert(bed.effectiveCutoffC()==150 && bed.maximumTargetC()==140);
        assert(!bed.targetTemperatureC && !HAL::outputDuty(bed.pwmIndex));
    } else if (!std::strncmp(name,"absolute-",9)) {
        using namespace ThermalEmergency;
        const bool bedCase=std::strcmp(name,"absolute-hotend")!=0;
        auto& act=bedCase?bed:c;
        const bool escalate=!std::strcmp(name,"absolute-escalation");
        const bool idle=!std::strcmp(name,"absolute-idle");
        SensorObservation valid;valid.observe(true,1195);
        // Existing strict boundary, not a new numerical threshold.
        act.currentTemperatureC=act.effectiveCutoffC();
        assert(!checkAbsoluteCutoff(act.pwmIndex,act,true,valid));
        service();
        if(idle)for(auto* h:tempController)h->setTargetTemperature(0);
        if(escalate) {
            c.sensorType=255;
            for(unsigned i=0;i<11;++i)service();
            assert(faultLedger().first().cause==Cause::SensorInvalid);
        }
        const float oldTarget=act.targetTemperatureC;
        const uint8_t oldDuty=HAL::outputDuty(act.pwmIndex);
        temperatureAdcValues[act.adcIndex()]=1195;
        service();
        allOff();
        assert(faultLedger().level()==Severity::FireWarning);
        const auto& fire=faultLedger().firstFire();
        assert(fire.cause==Cause::OverTemperature&&fire.channel==act.pwmIndex);
        assert(fire.evidence.measuredC>act.effectiveCutoffC()&&fire.evidence.measuredC<=MAX_DEFECT_TEMPERATURE);
        assert(fire.evidence.threshold==act.effectiveCutoffC()&&fire.evidence.deltaC>0);
        assert(fire.evidence.rawAdc==1195&&(fire.evidence.valid&Evidence::Raw));
        assert(fire.evidence.targetC==oldTarget&&fire.evidence.admittedDuty==oldDuty);
        if(escalate)assert(faultLedger().first().cause==Cause::SensorInvalid);
        else assert(faultLedger().first().cause==Cause::OverTemperature);
        temperatureAdcValues[act.adcIndex()]=102;
        act.setTargetTemperature(100);
        service();
        allOff();
    } else if (!std::strcmp(name, "emergency-invalid-episode")) {
        using namespace ThermalEmergency;
        service();
        assert(HAL::outputDuty(0)==255);
        c.sensorType=14;temperatureAdcValues[0]=4092;
        service();
        assert(HAL::outputDuty(0)==0&&!faultLedger().active());
        // A recovered episode must not be reported as a later confirmed
        // fault. The second episode has distinct type/target/time/duty.
        c.sensorType=60;temperatureAdcValues[0]=102;
        service();
        assert(HAL::outputDuty(0)==255&&!faultLedger().active());
        c.setTargetTemperature(140);
        c.sensorType=14;temperatureAdcValues[0]=0;
        const auto started=now+100;
        service();
        assert(HAL::outputDuty(0)==0&&!faultLedger().active());
        c.setTargetTemperature(120);
        diagnosticTxBlocked=true;
        for(unsigned i=0;i<11&&!Printer::heatingInhibited();++i)service();
        assert(diagnosticLines==0);
        for(unsigned i=0;i<10;++i)service(); // blocked TX cannot stall thermal pass
        assert(diagnosticLines==0);
        diagnosticTxBlocked=false;
        for(unsigned i=0;i<100;++i)service();
        assert(diagnosticLines>2);
        allOff();
        const auto& first=faultLedger().first();
        assert(first.cause==Cause::SensorInvalid&&first.channel==0);
        const auto& e=first.evidence;
        assert(e.uptimeMs==started&&e.targetC==140&&e.admittedDuty==255);
        assert(e.rawAdc==0&&(e.valid&Evidence::Raw));
        assert(!(e.valid&Evidence::Measured)&&!(e.valid&Evidence::Requested));
        assert(e.sensorType==14&&e.powerLimit==255);
        // Additional sensor fault after global latch: original evidence
        // survives, affected heater mask grows, no new stop/heat.
        bed.sensorType=255;
        for(unsigned i=0;i<15;++i)service();
        assert(faultLedger().reasons(NUM_EXTRUDER)&causeBit(Cause::SensorInvalid));
        assert(faultLedger().first().evidence.uptimeMs==started);
        assert(faultLedger().first().evidence.targetC==140);
        assert(faultLedger().level()==Severity::ThermalError);
        assertFaultCooling();
        allOff();
    } else if (!std::strcmp(name, "emergency-stale-episode")) {
        using namespace ThermalEmergency;
        service();
        assert(HAL::outputDuty(0)==255);
        stalledChannel=0;
        // First stale batch is diagnosed before clearing its duty.
        now+=101;
        const auto started=now+100;
        for(unsigned i=0;i<11;++i)service();
        allOff();
        const auto& r=faultLedger().first();
        assert(r.cause==Cause::StaleSample&&r.channel==0);
        assert(r.evidence.uptimeMs==started&&r.evidence.admittedDuty==255);
        assert(!(r.evidence.valid&(Evidence::Raw|Evidence::Measured)));
    } else if (!std::strcmp(name, "emergency-scheduler")) {
        using namespace ThermalEmergency;
        latchSystemFault(Cause::WatchdogReset);
        const auto initialVisits=visits,initialOrdinary=ordinaryServices,initialRefresh=diagnosticRefreshes;
        const auto initialInput=GCodeInput::emergencyInputVisits;
        diagnosticTxBlocked=true;
        for(unsigned n=0;n<100;++n) {
            now+=100;publishAdc();
            scanTick=compensationTick=featureTick=temperatureTick=true;
            Commands::checkForPeriodicalActions(WaitHeater);
            assert(!scanTick&&!compensationTick&&!featureTick&&!temperatureTick);
            assert(visits==initialVisits&&ordinaryServices==initialOrdinary);
            assert(diagnosticRefreshes==initialRefresh+n+1);
            for(auto* h:tempController)assert(HAL::outputDuty(h->pwmIndex)==0);
            assertFaultCooling();
        }
        assert(diagnosticLines==0);
        diagnosticTxBlocked=false;
        for(unsigned n=0;n<100;++n) {
            now+=100;publishAdc();temperatureTick=true;
            Commands::checkForPeriodicalActions(NotBusy);
        }
        assert(diagnosticLines>2&&ordinaryServices==initialOrdinary);
        assert(GCodeInput::emergencyInputVisits==initialInput);
    } else if (!std::strcmp(name, "fault-mixed") || !std::strcmp(name, "fault-partial-decay") ||
               !std::strcmp(name, "fault-full-decay")) {
        using namespace ThermalEmergency;
        for(auto* h:tempController) h->setTargetTemperature(0);
        const bool full=!std::strcmp(name,"fault-full-decay");
        const uint8_t clean=full ? 10 : !std::strcmp(name,"fault-partial-decay") ? 3 : 0;
        temperatureAdcValues[c.adcIndex()]=0;
        for(uint8_t n=0;n<10;++n) {service();assert(!Printer::heatingInhibited());}
        temperatureAdcValues[c.adcIndex()]=102;
        for(uint8_t n=0;n<clean;++n) {service();assert(!Printer::heatingInhibited());}
        temperatureAdcValues[bed.adcIndex()]=4092;
        for(uint8_t n=0;n<clean;++n) {service();assert(!Printer::heatingInhibited());}
        service(); // The original global score crosses ten on this exact pass.
        allOff();
        const auto& ledger=faultLedger();
        const auto& first=ledger.first();
        if(full) {
            assert(first.channel==bed.pwmIndex && first.cause==Cause::SensorInvalid);
            assert(first.evidence.rawAdc==4092 && bed.isSensorDefect());
            assert(!ledger.reasons(0));
        } else {
            assert(first.channel==ledger.System && first.cause==Cause::SharedFaultCount);
            assert((first.evidence.valid&0x0fff)==Evidence::Uptime && first.evidence.contributors()==5);
            assert(ledger.reasons(ledger.System)==causeBit(Cause::SharedFaultCount));
            assert(ledger.sharedChannels()==5 && !ledger.reasons(0) && !ledger.reasons(bed.pwmIndex));
            assert(!c.isSensorDefect() && !bed.isSensorDefect());
            if(NUM_EXTRUDER==2) assert(ledger.reasons(1)==0);
            for(uint8_t n=0;n<11;++n) service();
            assert(bed.isSensorDefect() && ledger.first().evidence.contributors()==5);
        }
    } else if (!std::strcmp(name,"fault-hold-plus-bed")) {
        using namespace ThermalEmergency;
        for(auto* h:tempController) if(h!=&c) h->setTargetTemperature(0);
        temperatureAdcValues[c.adcIndex()]=410;
        service();
        assert(c.isDecoupleHold());
        temperatureAdcValues[c.adcIndex()]=318;
        now+=expectedDecouplePeriod;
        for(uint8_t n=0;n<10;++n) {service();assert(!Printer::heatingInhibited());}
        c.setTargetTemperature(0);
        temperatureAdcValues[bed.adcIndex()]=4092;
        service();
        allOff();
        const auto& first=faultLedger().first();
        assert(first.cause==Cause::SharedFaultCount && first.evidence.contributors()==5);
        assert(!c.isSensorDecoupled() && !bed.isSensorDefect());
    } else if (!std::strcmp(name, "emergency-recovery")) {
        using namespace ThermalEmergency;
        latchSystemFault(Cause::InterruptedHeating);
        assert(Printer::heatingInhibited()&&faultLedger().active());
        assert(faultLedger().first().cause==Cause::InterruptedHeating);
        assert(faultLedger().first().channel==NUM_TEMPERATURE_LOOPS);
        assert(faultLedger().first().evidence.valid==0);
        latchSystemFault(Cause::WatchdogReset);
        assert(faultLedger().first().cause==Cause::InterruptedHeating);
        assert(faultLedger().level()==Severity::ThermalError);
        for(auto* t:tempController)assert(t->targetTemperatureC==0&&HAL::outputDuty(t->pwmIndex)==0);
    } else if (!std::strcmp(name, "pid-derivative-history")) {
        for (auto* t : tempController) t->setTargetTemperature(0);
        temperatureAdcValues[c.adcIndex()] = 330;
        assert(c.sampleForControl(nullptr,diagnosticSample));
        const float measured = c.currentTemperatureC;
        // Compare the actual controller with the original expression,
        // including a passive but decaying history, a late pass and wrap.
        now = UINT32_MAX-150;
        for (bool active : {false, true}) {
            c.setTargetTemperature(active ? measured + 5 : 0);
            assert(c.heatingRequested()==active);
            for (unsigned age : {0u, 1u, 99u, 100u, 101u, 1000u, 1001u})
                for (bool history : {false, true})
                    for (float delta : {-1.0f, 0.0f, 1.0f})
                        for (float previous : {-2.0f, 0.0f, 2.0f}) {
                            c.lastTemperatureUpdate = now + 100 - age;
                            c.pidHistoryValid = history;
                            c.previousTemperature = measured + delta;
                            c.filteredSlope = previous;
                            float expected = 0;
                            if (history && age && age<=1000) {
                                const float dt = age * 0.001f;
                                const float rate = (measured - c.previousTemperature) / dt;
                                expected = previous + dt / (0.5f + dt) * (rate - previous);
                            }
                            service();
                            assert(c.pidHistoryValid && c.previousTemperature == measured);
                            assert(c.lastTemperatureUpdate == now);
                            assert(std::memcmp(&c.filteredSlope,&expected,sizeof(float)) == 0);
                            assert(c.heatingRequested()==active);
                            if (!active) assert(!HAL::outputDuty(c.pwmIndex) && !c.tempIState);
                        }
        }
    } else if (!std::strcmp(name, "pid-components")) {
        for (auto* t : tempController) t->setTargetTemperature(0);
        temperatureAdcValues[c.adcIndex()] = 330;
        assert(c.sampleForControl(nullptr,diagnosticSample));
        const float measured = c.currentTemperatureC;
        c.pidDriveMax = 100;
        c.pidDriveMin = 30;
        c.pidPGain = 4;
        c.pidIGain = 2;
        c.pidDGain = 3;
        c.updateTempControlVars();
        c.setTargetTemperature(measured + 5);
        c.pidHistoryValid = true;
        c.previousTemperature = measured + 3;
        c.filteredSlope = 0;
        c.lastTemperatureUpdate = now;
        c.tempIState = 0;
        service();
        assert(HAL::outputDuty(c.pwmIndex) == 36); // P=20, I=1, filtered D=15
        assert(std::fabs(c.tempIState - 1) < 0.001f);
        // 200 ms elapsed: integrate actual time, not a hard-coded 100 ms.
        now += 100;
        c.previousTemperature = measured;
        c.filteredSlope = 0;
        service();
        assert(HAL::outputDuty(c.pwmIndex) == 23);
        assert(std::fabs(c.tempIState - 3) < 0.001f);
        c.setTargetTemperature(measured + 50);
        c.pidPGain = 100;
        c.filteredSlope = 0;
        service();
        assert(HAL::outputDuty(c.pwmIndex) == c.pidMax && std::fabs(c.tempIState - 3) < 0.001f);
        c.setTargetTemperature(measured - 5);
        service();
        assert(HAL::outputDuty(c.pwmIndex) == 0);
        c.setTargetTemperature(0);
        service();
        assert(HAL::outputDuty(c.pwmIndex) == 0 && c.tempIState == 0);
    } else if (!std::strcmp(name, "edit-power-limit") || !std::strcmp(name, "bed-edit-power-limit")) {
        auto& t = name[0]=='b' ? bed : c;
        t.pidMax=t.tunedPowerLimit=40;
        t.updateTempControlVars();
        service();
        assert(t.pidCalibrationValid() && HAL::outputDuty(t.pwmIndex)==40);
        assert(!t.adjustPidPowerLimit(-1));
        assert(t.pidCalibrationValid() && t.targetTemperatureC==100 && HAL::outputDuty(t.pwmIndex)==40);
        assert(t.adjustPidPowerLimit(1) && t.pidMax==41);
        assert(!t.pidCalibrationValid() && t.targetTemperatureC==0 && HAL::outputDuty(t.pwmIndex)==0);
        service();
        assert(HAL::outputDuty(t.pwmIndex)==0);
    } else if (!std::strcmp(name, "untuned") || !std::strcmp(name, "bed-untuned")) {
        auto& t = !std::strcmp(name, "bed-untuned") ? bed : c;
        assert(Extruder::allHeatersCalibrated());
        t.invalidatePidCalibration();
        assert(!Extruder::allHeatersCalibrated());
        assert(!t.pidCalibrationValid());
        t.setTargetTemperature(100);
        service();
        assert(t.targetTemperatureC == 0 && HAL::outputDuty(t.pwmIndex) == 0);
        // A raw target write cannot bypass the regulator's authorization.
        t.targetTemperatureC = 100;
        service();
        assert(t.targetTemperatureC == 0 && HAL::outputDuty(t.pwmIndex) == 0);
    } else if (!std::strcmp(name, "invalid-gains")) {
        assert(!TemperatureController::validPidGains(NAN, 1, 1));
        assert(!TemperatureController::validPidGains(1, INFINITY, 1));
        assert(!TemperatureController::validPidGains(1, 1, -1));
        assert(!TemperatureController::validPidGains(0, 1, 0));
        assert(TemperatureController::validPidGains(1000, 1000, 100000));
        assert(TemperatureController::validPidGains(1, 1, -0.0f));
        assert(!TemperatureController::validPidGains(-0.0f, 1, 0));
        assert(!TemperatureController::validPidGains(1, -0.0f, 0));
        assert(!TemperatureController::validPidGains(std::nextafter(1000.0f, INFINITY), 1, 0));
        assert(!TemperatureController::validPidGains(1, 1, std::nextafter(100000.0f, INFINITY)));
        c.pidPGain = NAN;
        service();
        assert(!c.pidCalibrationValid() && HAL::outputDuty(c.pwmIndex) == 0);
    } else if (!std::strcmp(name, "stale") || !std::strcmp(name, "bed-stale")) {
        auto& affected = !std::strcmp(name, "bed-stale") ? bed : c;
        auto& other = &affected == &bed ? c : bed;
        service();
        assert(HAL::outputDuty(affected.pwmIndex) == 255);
        stalledChannel = affected.adcIndex();
        ++now;
        const auto oldSampleTime = affected.lastTemperatureUpdate;
        service();
        assert(HAL::outputDuty(affected.pwmIndex) == 0 && !Printer::isAnyTempsensorDefect());
        assert(HAL::outputDuty(other.pwmIndex) == 255 && affected.lastTemperatureUpdate == oldSampleTime && !affected.pidHistoryValid);
        stalledChannel = -1;
        service();
        assert(HAL::outputDuty(affected.pwmIndex) == 255 && !Printer::isAnyTempsensorDefect());
    } else if (!std::strcmp(name, "unpublished")) {
        temperatureAdcReady[c.adcIndex()] = false;
        stalledChannel = c.adcIndex();
        seedDuty(c.pwmIndex, 255);
        service();
        assert(HAL::outputDuty(c.pwmIndex) == 0 && HAL::outputDuty(bed.pwmIndex) == 255);
        assert(!Printer::isAnyTempsensorDefect() && !c.pidHistoryValid);
    } else if (!std::strcmp(name, "rail")) {
        c.sensorType = 13;
        temperatureAdcValues[0] = 4092;
        service();
        // The numeric conversion is preserved, but rail samples cannot heat.
        assert(c.currentTemperatureC == 0 && !Printer::isAnyTempsensorDefect());
        assert(HAL::outputDuty(0) == 0);
        c.setTargetTemperature(0);
        assert(HAL::outputDuty(0) == 0);
    } else if (!std::strcmp(name, "invalid-low")) {
        c.sensorType = 14;
        temperatureAdcValues[0] = 4092;
        for (int i = 0; i < 10; ++i) {
            seedDuty(0, 255);
            service();
            assert(c.currentTemperatureC < MIN_DEFECT_TEMPERATURE);
            assert(!Printer::isAnyTempsensorDefect() && HAL::outputDuty(0) == 0);
            assert(HAL::outputDuty(bed.pwmIndex) == 255);
            assert(!c.pidHistoryValid); // invalid readings never enter the PID history
        }
        service();
        assert(c.isSensorDefect());
        allOff();
    } else if (!std::strcmp(name, "recovery")) {
        service();
        assert(HAL::outputDuty(0) == 255);
        c.sensorType = 14;
        temperatureAdcValues[0] = 4092;
        service();
        assert(HAL::outputDuty(0) == 0 && !Printer::isAnyTempsensorDefect());
        c.sensorType = 60;
        temperatureAdcValues[0] = 102;
        service();
        assert(HAL::outputDuty(0) == 255 && !Printer::isAnyTempsensorDefect());
    } else if (!std::strcmp(name, "latched-fault-wait")) {
        service();
        assert(HAL::outputDuty(c.pwmIndex) == 255 && HAL::outputDuty(bed.pwmIndex) == 255);
        Printer::extrusionOutput.addSteps(20);
        assert(advanceTimerMask != 0);
        bed.sensorType = 255;
        for (int i = 0; i < 10; ++i) service();
        assert(!Printer::isAnyTempsensorDefect());
        c.waitForTargetTemperature(TemperatureController::WaitMode::PauseResume);
        assert(visits == 1 && watchdogFeeds && lastWatchdogFeed == now);
        allOff();
        for (auto mask : {0, 7, 255}) {
            Printer::debugLevel = mask;
            c.setTargetTemperature(180);
            Extruder::setHeatedBedTemperature(60);
            c.waitForTargetTemperature(TemperatureController::WaitMode::PauseResume);
            assert(visits == 1);
            service();
            assert(Printer::isAnyTempsensorDefect() && Printer::extrusionOutput.blocked());
            for (auto* t : tempController)
                assert(t->targetTemperatureC == 0 && HAL::outputDuty(t->pwmIndex) == 0);
        }
    } else if (!std::strcmp(name, "unconditional-clear")) {
        c.tempIState = 17;
        c.pidHistoryValid = true;
        c.setDecoupleFull();
        c.invalidatePidCalibration();
        c.targetTemperatureC = 180;
        seedDuty(c.pwmIndex, 180);
        autotuneIndex = c.pwmIndex;
        autotuneAbortRequested = false;
        delayAutotuneAdmission = true;
        const auto before = now;
        c.clearTargetTemperature();
        assert(c.targetTemperatureC == 0 && HAL::outputDuty(c.pwmIndex) == 0);
        assert(c.tempIState == 0 && !c.pidHistoryValid);
        assert(!c.isDecoupleFull() && !c.isDecoupleHold());
        assert(autotuneAbortRequested);
        assert(delayAutotuneAdmission && now == before);
        autotuneIndex = 255;
        delayAutotuneAdmission = false;
    } else if (!std::strcmp(name, "legacy-output-inhibit")) {
        service();
        pwmSlice();
        for (auto* t : tempController) assert(pins[t->pwmIndex] == HIGH);
        Printer::extrusionOutput.addSteps(20);
        Printer::latchOutputInhibit(false);
        for (auto* t : tempController) assert(pins[t->pwmIndex] == LOW);
        assert(!Printer::isAnyTempsensorDefect() && Printer::legacySimulationRejected());
        assert(Printer::extrusionOutput.blocked() && Printer::extrusionOutput.pendingSteps() == 0 && advanceTimerMask == 0);
        for (auto* t : tempController) {
            assert(t->targetTemperatureC == 0 && HAL::outputDuty(t->pwmIndex) == 0);
            t->setTargetTemperature(180);
        }
        Extruder::setHeatedBedTemperature(60);
        c.waitForTargetTemperature(TemperatureController::WaitMode::PauseResume);
        assert(visits == 0);
        service();
        for (auto* t : tempController)
            assert(t->targetTemperatureC == 0 && HAL::outputDuty(t->pwmIndex) == 0);
        // A real thermal fault remains independent of the legacy rejection.
        Printer::latchOutputInhibit(true);
        assert(Printer::isAnyTempsensorDefect() && Printer::legacySimulationRejected());
    } else if (!std::strcmp(name, "disabled")) {
        c.sensorType = 0;
        bed.sensorType = 0;
        seedDuty(0, 255);
        seedDuty(bed.pwmIndex, 255);
        service();
        assert(!Printer::isAnyTempsensorDefect() && HAL::outputDuty(0) == 0 && HAL::outputDuty(bed.pwmIndex) == 0);
    } else if (!std::strcmp(name, "invalid-high")) {
        c.sensorType = 60;
        temperatureAdcValues[0] = 4092;
        seedDuty(0, 255);
        service();
        assert(c.currentTemperatureC > MAX_DEFECT_TEMPERATURE);
        assert(!Printer::isAnyTempsensorDefect() && HAL::outputDuty(0) == 0 && !c.pidHistoryValid);
    } else if (!std::strcmp(name, "bed-invalid")) {
        bed.sensorType = 14;
        temperatureAdcValues[bed.adcIndex()] = 4092;
        seedDuty(bed.pwmIndex, 255);
        service();
        assert(HAL::outputDuty(bed.pwmIndex) == 0 && HAL::outputDuty(0) == 255 && !Printer::isAnyTempsensorDefect());
    } else if (!std::strcmp(name, "dual-invalid")) {
#if NUM_EXTRUDER > 1
        auto& second = extruder[1].tempControl;
        second.sensorType = 14;
        temperatureAdcValues[second.adcIndex()] = 4092;
        seedDuty(second.pwmIndex, 255);
        service();
        assert(HAL::outputDuty(second.pwmIndex) == 0 && HAL::outputDuty(0) == 255
            && HAL::outputDuty(bed.pwmIndex) == 255 && !Printer::isAnyTempsensorDefect());
#else
        assert(false);
#endif
    } else if (!std::strncmp(name, "hold-window-", 12)) {
        const unsigned channel = unsigned(name[12]-'0');
        assert(channel < NUM_TEMPERATURE_LOOPS);
        auto& heater = *tempController[channel];
        for (auto* other : tempController) if (other != &heater) other->setTargetTemperature(0);
        temperatureAdcValues[channel] = 410; // same valid hold sample as hold-drift
        if (std::strstr(name, "-wrap")) now = UINT32_MAX-5000;
        service();
        assert(heater.isDecoupleHold());
        const millis_t started = heater.lastDecoupleTest;
        now = started + expectedDecouplePeriod - 100;
        service(); // exactly 12 s: strict >, not >=
        assert(heater.isDecoupleHold() && heater.lastDecoupleTest == started);
        now -= 99;
        service(); // 12 s + 1 ms: successful hold test, next interval 1 s
        assert(heater.isDecoupleHold() && heater.lastDecoupleTest == now-expectedDecouplePeriod+1000);
        const millis_t rearmed = heater.lastDecoupleTest;
        now += 900;
        service(); // exactly 1 s
        assert(heater.lastDecoupleTest == rearmed);
        now -= 99;
        service(); // 1 s + 1 ms
        assert(heater.lastDecoupleTest == now-expectedDecouplePeriod+1000);
        assert(!Printer::heatingInhibited());
    } else if (!std::strcmp(name, "hold-drift")) {
        for (auto* other : tempController) if (other != &c) other->setTargetTemperature(0);
        temperatureAdcValues[0] = 410; // ~100 C in both calibrations
        service();
        assert(c.isDecoupleHold());
        temperatureAdcValues[0] = 318; // drift >20 C but within the +/-30 C PID band
        now += expectedDecouplePeriod;
        for (int i = 0; i < 10; ++i) {
            service();
            assert(!Printer::isAnyTempsensorDefect());
        }
        service();
        assert(c.isSensorDecoupled());
        allOff();
        {
            using namespace ThermalEmergency;
            const auto& first=faultLedger().first();
            assert(first.cause==Cause::HoldFailure&&first.channel==0);
            assert(first.evidence.targetC==100&&first.evidence.threshold==DECOUPLING_TEST_MAX_HOLD_VARIANCE);
            assert(first.evidence.deltaC<-DECOUPLING_TEST_MAX_HOLD_VARIANCE);
        }
    } else if (!std::strcmp(name, "unsupported")) {
        c.sensorType = 255;
        seedDuty(0, 255);
        for (int i = 0; i < 10; ++i) {
            service();
            assert(HAL::outputDuty(0) == 0 && !Printer::isAnyTempsensorDefect());
        }
        service();
        assert(c.isSensorDefect());
        allOff();
    } else if (!std::strcmp(name, "no-rise")) {
        for (auto* t : tempController) if (t != &c) t->setTargetTemperature(0);
        service();
        assert(c.isDecoupleFull() && HAL::outputDuty(0) == 255);
        now += expectedDecouplePeriod;
        for (int i = 0; i < 10; ++i) {
            service();
            assert(!Printer::isAnyTempsensorDefect() && HAL::outputDuty(0) == 255);
        }
        service();
        assert(c.isSensorDecoupled());
        allOff();
        {
            using namespace ThermalEmergency;
            const auto& first=faultLedger().first();
            assert(first.cause==Cause::NoRise&&first.channel==0);
            assert(first.evidence.targetC==100&&first.evidence.admittedDuty==255);
            assert(first.evidence.deltaC==0&&first.evidence.threshold==DECOUPLING_TEST_MIN_TEMP_RISE);
            assert(first.evidence.rawAdc==102&&(first.evidence.valid&Evidence::Raw));
            assert(first.evidence.windowMs>expectedDecouplePeriod);
        }
    } else if (!std::strcmp(name, "pwm")) {
        for (auto* t : tempController) seedDuty(t->pwmIndex, 255);
        pwmSlice();
        for (auto* t : tempController) {
            assert(pins[t->pwmIndex] == HIGH);
            t->setTargetTemperature(0);
            assert(HAL::outputDuty(t->pwmIndex) == 0);
        }
        // Revocation is synchronous, even with the previous full-duty frame latched.
        for (auto* t : tempController) assert(pins[t->pwmIndex] == LOW);
        for (int i = 0; i < 128; ++i) {
            pwmSlice();
            for (auto* t : tempController) assert(pins[t->pwmIndex] == LOW);
        }
    } else if (!std::strcmp(name, "watchdog")) {
        watchdogActive = true;
        now = 100;
        Commands::checkForPeriodicalActions(NotBusy);
        assert(watchdogFeeds == 0);
        scanTick = true;
        Commands::checkForPeriodicalActions(NotBusy);
        assert(watchdogFeeds == 0 && !temperatureTick);
        assert(GCodeInput::emergencyInputVisits == 2);
        HAL::completeAutotuneWatchdogPass();
        assert(watchdogFeeds == 0);
        publishAdc();
        temperatureTick=true;
        Commands::checkForPeriodicalActions(NotBusy);
        assert(watchdogFeeds == 1 && lastWatchdogFeed == now);
        pingWatchdog();
        assert(pins[WATCHDOG_PIN] == 1);
        TCNT5=OCR5A;
        TIFR5.bits|=_BV(OCF5A);
        pingWatchdog();
        assert(pins[WATCHDOG_PIN] == 1);
        HAL::completeThermalWatchdogPass(true);
        assert(watchdogFeeds == 1);
    } else if (!std::strcmp(name, "stop-target-admission")) {
        // Actual target setter and controller cleanup, with Stop phase
        // publication supplied by the independent PrintJob timing replay.
        for (auto* t : tempController) {
            for (float requested : {0.0f, 10.0f, 33.0f, 100.0f}) {
                Printer::printJob.stopped = false;
                t->setTargetTemperature(100);
                assert(t->targetTemperatureC == 100);
                seedDuty(t->pwmIndex, 180);
                const auto before = Printer::pause.targetChanges;
                Printer::printJob.stopped = true;
                assert(!t->setTargetTemperature(requested));
                assert(t->targetTemperatureC == 0 && !HAL::outputDuty(t->pwmIndex));
                assert(t->pidCalibrationValid());
                assert(Printer::pause.targetChanges == before + 1);
                assert(Printer::pause.lastChannel == t->pwmIndex);
                assert(Printer::pause.lastChange == PrintPause::HotendTargetChange::Invalidated);
            }
        }
        Printer::printJob.stopped = false;
        c.setTargetTemperature(100);
        assert(c.targetTemperatureC == 100);
    } else if (!std::strcmp(name, "passive-target-policy")) {
        // Independent, exact boundary oracle (not derived from the production constant).
        static_assert(TemperatureController::minimumHeatingTargetC == 33.0f, "33 C policy");
        assert(!TemperatureController::isHeatingTarget(32.999f));
        assert(TemperatureController::isHeatingTarget(33.0f));
        for (auto* t : tempController) {
            for (float passive : {0.0f, 10.0f, 32.875f}) {
                t->setTargetTemperature(100);
                seedDuty(t->pwmIndex, 180);
                t->tempIState = 17;
                t->pidHistoryValid = true;
                t->setDecoupleHold();
                const auto before = Printer::pause.targetChanges;
                assert(t->setTargetTemperature(passive));
                assert(t->targetTemperatureC == passive && !t->heatingRequested());
                assert(!HAL::outputDuty(t->pwmIndex) && !t->tempIState && !t->pidHistoryValid);
                assert(!t->isDecoupleHold() && !t->isDecoupleFull());
                assert(Printer::pause.targetChanges == before + 1);
                assert(Printer::pause.lastChannel == t->pwmIndex);
                assert(Printer::pause.lastChange == PrintPause::HotendTargetChange::AcceptedPassive);
                assert(t->pidCalibrationValid()); // turning off must not discard calibration
            }
            t->setTargetTemperature(10);
            temperatureAdcValues[t->adcIndex()] = 410; // ~94-100 C, below absolute limits
        }
        // Defense in depth: an old relative phase must not be evaluated
        // before passive revocation, even if an internal raw assignment left it set.
        for (unsigned i=0; i<12; ++i) {
            for (auto* t : tempController) {
                t->lastDecoupleTest = now - expectedDecouplePeriod - 1;
                t->setDecoupleHold();
            }
            service();
            assert(!Printer::heatingInhibited() && heaterResetCookie == 0);
            for (auto* t : tempController) {
                assert(t->currentTemperatureC > 33 && !HAL::outputDuty(t->pwmIndex));
                assert(!t->isDecoupleHold() && !t->isDecoupleFull());
            }
        }
        temperatureAdcValues[bed.adcIndex()] = 102;
        service();
        bed.setTargetTemperature(33);
        service();
        assert(bed.heatingRequested() && bed.currentTemperatureC < 31);
        assert(HAL::outputDuty(bed.pwmIndex) > 0 && heaterResetCookie == heaterLiveCookie);
        bed.setTargetTemperature(32);
        assert(!HAL::outputDuty(bed.pwmIndex));
        service();
        assert(heaterResetCookie == 0 && !Printer::heatingInhibited());
        bed.invalidatePidCalibration();
        bed.setTargetTemperature(10);
        assert(bed.targetTemperatureC == 10); // passive does not require a tune
        bed.setTargetTemperature(33);
        assert(bed.targetTemperatureC == 0 && !HAL::outputDuty(bed.pwmIndex));
        assert(bed.setBedEmergencyCutoff(40) && bed.maximumTargetC() == 30);
        Extruder::setHeatedBedTemperature(60);
        assert(bed.targetTemperatureC == 0); // no admissible active temperature
        Extruder::setHeatedBedTemperature(10);
        assert(bed.targetTemperatureC == 10 && !HAL::outputDuty(bed.pwmIndex));
    } else if (!std::strcmp(name, "passive-target-absolute")) {
        for (auto* t : tempController) t->setTargetTemperature(10);
        service();
        assert(!HAL::outputDuty(bed.pwmIndex) && !Printer::heatingInhibited());
        temperatureAdcValues[bed.adcIndex()] = 1195;
        service();
        allOff();
        assert(ThermalEmergency::faultLedger().firstFire().cause == ThermalEmergency::Cause::OverTemperature);
        assert(ThermalEmergency::faultLedger().firstFire().evidence.targetC == 10);
    } else if (!std::strncmp(name, "cu057-target-", sizeof("cu057-target-") - 1)) {
        // A repeated active M104 is the same heating request. It must not
        // postpone an existing no-rise/hold fault. Keep the actual setter,
        // converter, PID, confirmation ledger and output revocation in play.
        const bool hold = std::strstr(name, "hold") != nullptr;
        const bool retarget = std::strstr(name, "retarget") != nullptr;
        for (auto* t : tempController) t->setTargetTemperature(0);
        if (std::strstr(name, "wrap")) now = UINT32_MAX - 5000;
        temperatureAdcValues[c.adcIndex()] = hold ? 410 : 102;
        service();
        GCode command{100, true, 0};
        setHotendTemperature(&command);
        service();
        assert(c.readingFresh() && c.targetTemperatureC == 100);
        assert(hold ? c.isDecoupleHold() : c.isDecoupleFull());
        millis_t started = now;
        if (retarget) {
            // A genuine new target retains its existing new-window contract.
            // Never fix repeated requests by removing every phase reset.
            for (unsigned pass = 0; pass < 50; ++pass) service();
            assert(!Printer::heatingInhibited());
            command.S = 110;
            setHotendTemperature(&command);
            service();
            assert(c.targetTemperatureC == 110 && c.isDecoupleFull());
            started = now;
        }
        if (hold) temperatureAdcValues[c.adcIndex()] = 318;
        for (unsigned pass = 0; pass < 150 && !Printer::heatingInhibited(); ++pass) {
            if (pass % 10 == 0) setHotendTemperature(&command);
            service();
        }
        const auto cause = ThermalEmergency::faultLedger().first().cause;
        std::printf("CU057 repeated target: %s, %u ms, fault %u, target %.1f, duty %u\n",
                    name, unsigned(now - started), unsigned(cause),
                    double(c.targetTemperatureC), unsigned(HAL::outputDuty(c.pwmIndex)));
        std::fflush(stdout);
        assert(cause == (hold ? ThermalEmergency::Cause::HoldFailure : ThermalEmergency::Cause::NoRise));
        // One 100 ms pass starts the phase; strict >12000 ms first fails
        // at 12100, then ten more confirmations at the same service cadence.
        assert(now - started == 13100);
        allOff();
#include "cu057-heater-wait-witness.inc"
#include "cu057-convergence.inc"
    } else if (!std::strncmp(name, "wait-policy-", 12)) {
        using Mode = TemperatureController::WaitMode;
        using Result = TemperatureController::WaitResult;
        for (auto* t : tempController) t->setTargetTemperature(0);
        service();
        GCode current{};
        const bool immediatelySatisfied = !std::strcmp(name, "wait-policy-low") ||
            !std::strcmp(name, "wait-policy-tolerance") || !std::strcmp(name, "wait-policy-all-settled") ||
            !std::strcmp(name, "wait-policy-all-ready-lost") || !std::strcmp(name, "wait-policy-all-empty-new");
        seedWaitActivity(immediatelySatisfied ? 0 : 1);
        if (!std::strcmp(name, "wait-policy-low")) {
            assert(bed.readingFresh() && bed.currentTemperatureC < 32);
            GCode low{10,true,0};
            waitForBed(&low);
            assert(!visits && bed.targetTemperatureC == 10 && !HAL::outputDuty(bed.pwmIndex));
            GCode higher{32,true,0}; // measured below request, but cannot heat
            waitForBed(&higher);
            assert(!visits && bed.targetTemperatureC == 32 && !HAL::outputDuty(bed.pwmIndex));
            c.setTargetTemperature(10);
            assert(c.waitForTargetTemperature(Mode::PauseResume) == Result::Unmet);
            assert(!visits);
            waitForTemperatures();
            assert(visits == 1); // service once, no passive target participates
            checkWaitActivity(false);
        } else if (!std::strcmp(name, "wait-policy-all-settled")) {
            for (auto* t : tempController) {
                t->setTargetTemperature(80);
                t->currentTemperatureC = 80;
                assert(t->readingFresh() && t->heatingRequested());
            }
            // The one mandatory service pass must not spuriously refresh the
            // timestamp. Keep all converted temperatures in tolerance after
            // the actual control pass, not by replacing the production wait.
            afterTemperature = [] {
                assert(visits == 1);
                for (auto* t : tempController) t->currentTemperatureC = 80;
            };
            waitForTemperatures();
            assert(visits == 1);
            checkWaitActivity(false);
        } else if (!std::strcmp(name, "wait-policy-all-pending-lost") ||
                   !std::strcmp(name, "wait-policy-all-ready-lost")) {
            // Both initial participants must be retained, including the bed
            // after an earlier pending hotend and an initially ready set.
            c.setTargetTemperature(80);
            bed.setTargetTemperature(60);
            if (immediatelySatisfied) {
                c.currentTemperatureC = 80;
                bed.currentTemperatureC = 60;
            }
            afterTemperature = [] {
                assert(visits == 1);
                extruder[0].tempControl.currentTemperatureC = 80;
                bed.setTargetTemperature(0);
            };
            waitForTemperatures();
            assert(Printer::printJob.heatWaitEmergency() && "M116 participant loss must latch HeatWait");
            assert(visits == 1 && Printer::targetBeforeHeatWaitCut[0] == 80);
            assertHeatWaitAbort();
            if (immediatelySatisfied) checkWaitActivity(false);
        } else if (!std::strcmp(name, "wait-policy-all-new-lost")) {
            c.setTargetTemperature(80);
            afterTemperature = [] {
                assert(visits <= 2);
                extruder[0].tempControl.currentTemperatureC = 80;
                bed.setTargetTemperature(visits == 1 ? 60 : 0);
            };
            waitForTemperatures();
            assert(Printer::printJob.heatWaitEmergency() && "M116 newly joined participant loss must latch HeatWait");
            assert(visits == 2);
            assertHeatWaitAbort();
        } else if (!std::strcmp(name, "wait-policy-all-new-heater")) {
            c.setTargetTemperature(80);
            afterTemperature = [] {
                assert(visits <= 3);
                extruder[0].tempControl.currentTemperatureC = 80;
                if (visits == 1) bed.setTargetTemperature(60);
                bed.currentTemperatureC = visits < 3 ? 50 : 60;
            };
            waitForTemperatures();
            assert(visits == 3 && !Printer::heatWaitCalls);
            assert(c.readingFresh() && bed.readingFresh() && c.withinTargetTolerance(2) && bed.withinTargetTolerance(2));
        } else if (!std::strcmp(name, "wait-policy-all-empty-new")) {
            // An empty entry still services once; a heater activated in that
            // pass must participate before the invocation can complete.
            afterTemperature = [] {
                assert(visits <= 2);
                if (visits == 1) {
                    bed.setTargetTemperature(60);
                    expectedWaitOwner = 1;
                }
                bed.currentTemperatureC = visits == 1 ? 50 : 60;
            };
            waitForTemperatures();
            assert(visits == 2 && !Printer::heatWaitCalls && bed.readingFresh() && bed.withinTargetTolerance(2));
        } else if (!std::strcmp(name, "wait-policy-all-retarget")) {
            c.setTargetTemperature(80);
            bed.setTargetTemperature(60);
            afterTemperature = [] {
                assert(visits <= 3);
                extruder[0].tempControl.currentTemperatureC = 80;
                if (visits == 1) bed.setTargetTemperature(80);
                bed.currentTemperatureC = visits < 3 ? 60 : 80;
            };
            waitForTemperatures();
            assert(visits == 3 && !Printer::heatWaitCalls && bed.targetTemperatureC == 80);
            assert(c.readingFresh() && bed.readingFresh() && c.withinTargetTolerance(2) && bed.withinTargetTolerance(2));
        } else if (!std::strcmp(name, "wait-policy-cooling")) {
            bed.setTargetTemperature(10);
            temperatureAdcValues[bed.adcIndex()] = 410;
            service();
            assert(bed.currentTemperatureC > 33);
            duringWait = [] {
                assert(visits <= 2 && !HAL::outputDuty(bed.pwmIndex));
                if (visits == 2) temperatureAdcValues[bed.adcIndex()] = 102;
            };
            waitForBed(&current);
            assert(visits == 2 && bed.readingFresh() && bed.currentTemperatureC <= 33);
        } else if (!std::strcmp(name, "wait-policy-all-boundary")) {
            // M116 must not ignore exactly 33 C, nor accept different heaters
            // reaching the tolerance on different passes. Inject exact converted
            // values AFTER a real fresh ADC/control pass; no production ADC mock.
            bed.setTargetTemperature(33);
            c.setTargetTemperature(80);
            afterTemperature = [] {
                assert(visits <= 3);
                extruder[0].tempControl.currentTemperatureC = visits == 2 ? 70 : 80;
                bed.currentTemperatureC = visits == 1 ? 25 : 33;
            };
            waitForTemperatures();
            assert(visits == 3 && bed.readingFresh() && c.readingFresh());
        } else if (!std::strcmp(name, "wait-policy-active-floor")) {
            bed.setTargetTemperature(33);
            bed.currentTemperatureC = 36;
            afterTemperature = [] {
                assert(visits <= 2);
                bed.currentTemperatureC = visits == 1 ? 30 : 31;
            };
            waitForBed(&current);
            // 30 is below the passive cooling floor but outside active tolerance.
            assert(visits == 2 && bed.currentTemperatureC == 31);
        } else if (!std::strcmp(name, "wait-policy-tolerance")) {
            c.setTargetTemperature(100);
            c.currentTemperatureC = 98;
            assert(c.readingFresh());
            waitForHotend(&current);
            assert(!visits); // inclusive 2 C hotend boundary
            bed.setTargetTemperature(60);
            bed.currentTemperatureC = 62;
            waitForBed(&current);
            assert(!visits); // inclusive 2 C bed boundary
            checkWaitActivity(false);
            seedWaitActivity(1);
            afterTemperature = [] {
                assert(visits <= 2);
                extruder[0].tempControl.currentTemperatureC = visits == 1 ? 95.875f : 96.0f;
            };
            assert(c.waitForTargetTemperature(Mode::PauseResume) == Result::Reached);
            assert(visits == 2); // inclusive 4 C pause boundary, not 4.125 C
        } else if (!std::strcmp(name, "wait-policy-bed-clamped")) {
            // A user-facing maximum of 80 C retains the existing 90 C
            // independent cutoff. M140 and M190 admit the same target.
            assert(bed.setBedEmergencyCutoff(90) && bed.maximumTargetC()==80);
            GCode aboveLimit{200,true,0};
            setBedTemperature(&aboveLimit);
            assert(bed.targetTemperatureC==80);
            bed.setTargetTemperature(0);
            seedWaitActivity(1);
            afterTemperature = [] {
                assert(visits<=2 && bed.targetTemperatureC==80);
                // Exact converted readings after fresh ADC/service passes.
                // The original 200 C request is deliberately never reached.
                bed.currentTemperatureC=visits==1?77:78;
            };
            waitForBed(&aboveLimit);
            assert(visits==2 && bed.readingFresh() && bed.currentTemperatureC==78);
            assert(bed.targetTemperatureC==80 && bed.effectiveCutoffC()==90);
        } else if (!std::strcmp(name, "wait-policy-retarget")) {
            bed.setTargetTemperature(60);
            duringWait = [] {
                if (visits == 1) bed.setTargetTemperature(80);
            };
            afterTemperature = [] {
                assert(visits <= 3);
                bed.currentTemperatureC = visits < 3 ? 60 : 80;
            };
            waitForBed(&current);
            assert(visits == 3 && bed.targetTemperatureC == 80);
        } else if (!std::strcmp(name, "wait-policy-cancel")) {
            temperatureAdcValues[bed.adcIndex()] = 410;
            bed.setTargetTemperature(60);
            service();
            duringWait = [] { bed.setTargetTemperature(10); };
            waitForBed(&current);
            assert(visits == 1 && Printer::targetBeforeHeatWaitCut[bed.pwmIndex] == 10 && bed.currentTemperatureC > 33);
            assertHeatWaitAbort(); // cancel, not a new cooling wait or normal idle
        } else if (!std::strcmp(name, "wait-policy-stop")) {
            bed.setTargetTemperature(60);
            duringWait = [] { Printer::printJob.stopped = true; };
            waitForBed(&current);
            assert(visits == 1 && Printer::printJob.commandsBlocked());
            assert(Printer::heatWaitCalls == 1 && !Printer::heatWaitStops);
            assert(!Printer::printJob.heatWaitEmergency() && !Printer::idleStatus.schedules);
        } else if (!std::strcmp(name, "wait-policy-hotend-unmet") || !std::strcmp(name, "wait-policy-bed-unmet")) {
            auto& rejected = !std::strcmp(name, "wait-policy-bed-unmet") ? bed : c;
            rejected.tunedSensorType = 0;
            assert(!rejected.pidCalibrationValid());
            GCode heat{60,true,0};
            if (&rejected == &bed) waitForBed(&heat);
            else waitForHotend(&heat);
            assert(!visits && Printer::targetBeforeHeatWaitCut[rejected.pwmIndex] == 0);
            assertHeatWaitAbort();
            checkWaitActivity(false);
        } else if (!std::strcmp(name, "wait-policy-pause-cancel")) {
            c.setTargetTemperature(100);
            duringWait = [] { Printer::pause.reheating = false; };
            assert(c.waitForTargetTemperature(Mode::PauseResume) == Result::Cancelled);
            assert(visits == 1 && !Printer::pause.isReheating());
        } else if (!std::strcmp(name, "wait-policy-pause-target")) {
            c.setTargetTemperature(100);
            duringWait = [] { extruder[0].tempControl.setTargetTemperature(10); };
            assert(c.waitForTargetTemperature(Mode::PauseResume) == Result::Cancelled);
            assert(visits == 1 && c.targetTemperatureC == 10 && !HAL::outputDuty(0));
        } else if (!std::strcmp(name, "wait-policy-other-restore-failed")) {
            c.setTargetTemperature(100);
            duringWait = [] { Printer::pause.restoreFailure = true; };
            assert(c.waitForTargetTemperature(Mode::PauseResume) == Result::Unmet);
            assert(visits == 1 && c.targetTemperatureC == 100);
        } else if (!std::strcmp(name, "wait-policy-result-timeout")) {
            temperatureAdcValues[c.adcIndex()] = 410;
            now = UINT32_MAX - 150000;
            service();
            assert(c.currentTemperatureC > 33 && c.readingFresh());
            stride = 100000;
            const auto start = now;
            assert(c.waitForTargetTemperature(Mode::GCode) == Result::Unmet);
            assert(visits == 4 && now - start == 400000 && !HAL::outputDuty(0));
            assert(!Printer::heatWaitCalls && !Printer::idleStatus.schedules);
        } else if (!std::strcmp(name, "wait-policy-timeout")) {
            temperatureAdcValues[c.adcIndex()] = 410;
            now = UINT32_MAX - 150000;
            service();
            assert(c.currentTemperatureC > 33 && c.readingFresh());
            stride = 100000;
            const auto start = now;
            GCode off{0,true,0};
            waitForHotend(&off);
            // Strict > 300 s, including wrap; no invented bed or pause timeout.
            assert(visits == 4 && now - start == 400000 && !HAL::outputDuty(0));
            assertHeatWaitAbort();
        } else assert(false);
        if (expectedWaitOwner >= 0) checkWaitActivity(true);
    } else if (!std::strncmp(name, "wait-stale-", 11)) {
        const bool low = !std::strcmp(name, "wait-stale-low");
        const bool bedWait = low || !std::strcmp(name, "wait-stale-bed");
        const bool all = !std::strcmp(name, "wait-stale-all");
        auto& heater = bedWait ? bed : c;
        for (auto* t : tempController) t->setTargetTemperature(0);
        temperatureAdcValues[heater.adcIndex()] = low ? 102 : 410; // room or ~94-100 C
        service();
        heater.setTargetTemperature(low ? 10 : std::round(heater.currentTemperatureC));
        stalledChannel = heater.adcIndex();
        ++now;
        service(); // 101 ms since this channel's last publication
        assert(!heater.readingFresh() && !Printer::heatingInhibited());
        if (low) assert(heater.currentTemperatureC <= 33);
        else assert(std::fabs(heater.currentTemperatureC - heater.targetTemperatureC) < TEMP_TOLERANCE);
        resumeAdcAtVisit = 3;
        seedWaitActivity(1);
        if (bedWait) {
            GCode cmd{};
            waitForBed(&cmd);
        } else if (all) {
            waitForTemperatures();
        } else if (!std::strcmp(name, "wait-stale-resume")) {
            heater.waitForTargetTemperature(TemperatureController::WaitMode::PauseResume);
        } else {
            GCode cmd{};
            waitForHotend(&cmd);
        }
        assert(visits == resumeAdcAtVisit && heater.readingFresh());
        checkWaitActivity(true);
    } else if (!std::strcmp(name, "wait")) {
        // A passive request cannot complete from an invalid or stale reading.
        // Restore the valid room-temperature conversion on the third visit.
        c.sensorType = 255;
        c.currentTemperatureC = 0;
        c.setTargetTemperature(25);
        injection = Injection::Reach;
        seedWaitActivity(1);
        c.waitForTargetTemperature(TemperatureController::WaitMode::GCode);
        assert(visits == 3 && watchdogFeeds && lastWatchdogFeed == now);
        assert(c.readingFresh() && std::fabs(c.currentTemperatureC - 25) <= TEMP_TOLERANCE && HAL::outputDuty(0) == 0);
        checkWaitActivity(true);
    } else if (!std::strncmp(name, "autotune-", 9)) {
        const bool useBed = std::strstr(name, "-bed-") != nullptr;
        tuned = useBed ? &bed : &c;
        auto& t = *tuned;
        for (auto* other : tempController) other->setTargetTemperature(0);
        t.setTargetTemperature(100); // must not restart normal heating after autotune
        seedDuty(t.pwmIndex, 255);
        t.sensorType = 60;
        temperatureAdcValues[t.adcIndex()] = 330;
        float target = 100;
        if(!std::strcmp(name,"autotune-bed-high"))target=90;
        bool store = false;
        const float oldP = t.pidPGain, oldI = t.pidIGain, oldD = t.pidDGain;
        const bool entry = std::strstr(name, "entry") != nullptr;
        if (!std::strcmp(name, "autotune-entry-unsupported")) t.sensorType = 255;
        else if (!std::strcmp(name, "autotune-entry-low")) {
            t.sensorType = 14;
            temperatureAdcValues[t.adcIndex()] = 4092;
        } else if (!std::strcmp(name, "autotune-entry-stale")) now += 101;
        else if (std::strstr(name, "-entry-admission-stale")) delayAutotuneAdmission = true;
        else if (!std::strcmp(name, "autotune-entry-disabled")) t.sensorType = 0;
        else if (!std::strcmp(name, "autotune-entry-latched")) Printer::latchOutputInhibit(true);
        else if (!std::strcmp(name, "autotune-entry-decoupled")) t.setSensorDecoupled();
        else if (!std::strcmp(name, "autotune-entry-legacy-rejected")) Printer::latchOutputInhibit(false);
        else if (!std::strcmp(name, "autotune-entry-high")) temperatureAdcValues[t.adcIndex()] = 820;
        else if (!std::strcmp(name, "autotune-entry-absolute")) temperatureAdcValues[t.adcIndex()] = 1195;
        else if (!std::strcmp(name, "autotune-entry-target")) target = 500;
        else if (!std::strcmp(name, "autotune-bed-entry-target")) target = 181; // retain the historical out-of-range witness
        else if (!std::strcmp(name, "autotune-entry-controller")) {}
        else if (std::strstr(name, "-late")) {
            injection = Injection::LateUnsupported;
            postTemperature = false; // fault between periodic temperature services
        } else if (std::strstr(name, "-stale")) {
            injection = Injection::Stale;
            stride = 101;
            postTemperature = false;
        } else if (!std::strcmp(name, "autotune-low")) {
            injection = Injection::LateLow;
            postTemperature = false;
        } else if (!std::strcmp(name, "autotune-transient")) injection = Injection::Transient;
        else if (!std::strcmp(name, "autotune-transient-high")) injection = Injection::TransientHigh;
        else if (!std::strcmp(name, "autotune-cancel") || !std::strcmp(name, "autotune-bed-cancel")) injection = Injection::Cancel;
        else if (!std::strcmp(name, "autotune-cancel-low") || !std::strcmp(name, "autotune-bed-cancel-low")) injection = Injection::CancelLow;
        else if (!std::strcmp(name, "autotune-reentrant")) injection = Injection::Reentrant;
        else if (!std::strcmp(name, "autotune-high") || !std::strcmp(name, "autotune-bed-high")) {
            injection = Injection::High;
            postTemperature = false;
        } else if (!std::strcmp(name, "autotune-cutoff") || !std::strcmp(name, "autotune-cutoff-periodic")) {
            target = 270;
            injection = Injection::Cutoff;
            postTemperature = std::strcmp(name,"autotune-cutoff-periodic")==0;
        } else if (std::strstr(name, "-power-change")) injection = Injection::PowerChange;
        else if (std::strstr(name, "-timeout")) {
            temperatureAdcValues[t.adcIndex()] = 445; // cooling phase, no crossing
            stride = 1000;
        } else if (std::strstr(name, "-no-rise")) stride = 1000;
        else if (std::strstr(name, "-unstable")) { injection = Injection::Unstable; stride = 1000; store = true; }
        else if (std::strstr(name, "-entry-profile")) {}
        else if (std::strstr(name, "-entry-busy")) Printer::printJob.busy = true;
        else if (std::strstr(name, "-entry-pause")) Printer::pause.owned = true;
        else if (std::strstr(name, "-entry-scan")) scanActive = true;
        else if (std::strstr(name, "-entry-completion")) Printer::printJob.completion = true;
        else if (std::strstr(name, "-success")) {
            injection = Injection::ProfileCycles;
            stride = 1000;
            store = std::strstr(name, "-store") != nullptr;
        } else if (!std::strcmp(name, "autotune-other-fault")) {
            bed.sensorType = 255;
            for (int i = 0; i < 10; ++i) service();
            assert(!Printer::isAnyTempsensorDefect());
            // The preceding regular pass consumed the hotend ticket. A
            // newly completed ADC batch is required before autotune admission.
            publishAdc();
            injection = Injection::OtherFault;
        } else assert(false);
        const bool invalidController = !std::strcmp(name, "autotune-entry-controller");
        const char* methodSuffix = std::strstr(name, "-j");
        const int method = methodSuffix ? methodSuffix[2] - '0' : (useBed ? 3 : 1);
        const char* limitSuffix = std::strstr(name, "-limit");
        if (limitSuffix) {
            unsigned limit = 0;
            assert(std::sscanf(limitSuffix + 6, "%u", &limit) == 1 && limit <= 255);
            t.pidMax = uint8_t(limit);
        }
        const bool lowMax = t.pidMax < 40;
        // Independent expected J domain; do not use the admission predicate as its own oracle.
        const bool wrongProfile = useBed ? method != 2 && method != 3 : method != 0 && method != 1;
        const bool busy = Printer::printJob.busy || Printer::pause.owned || scanActive || Printer::printJob.completion;
        const bool expectSuccess = std::strstr(name, "-success") && !lowMax && !wrongProfile;
        float high = 0, low = 0;
        if (expectSuccess) {
            temperatureAdcValues[t.adcIndex()] = 445;
            assert(t.sampleForControl(nullptr,diagnosticSample));
            high = t.currentTemperatureC;
            temperatureAdcValues[t.adcIndex()] = 390;
            assert(t.sampleForControl(nullptr,diagnosticSample));
            low = t.currentTemperatureC;
            assert(high > target && low < target);
            t.invalidatePidCalibration();
        }
        if (wrongProfile || busy) t.setTargetTemperature(0);
        const unsigned feedsBefore=watchdogFeeds;
        // The numeric caller ID no longer exists. In the actual-source replay
        // invalidate the registry entry for the real receiver instead, retaining
        // the invalid-heater/clear-target witness. Restore it before normal service.
        if (invalidController) tempController[t.pwmIndex] = nullptr;
        t.autotunePID(target, 5, store, static_cast<TemperatureController::AutotuneProfile>(method));
        if (invalidController) {
            tempController[t.pwmIndex] = &t;
            assert(Com::lastError && !std::strcmp(Com::lastError, "PID autotune: invalid heater"));
        }
        assert(autotuneIndex == 255 && HAL::outputDuty(t.pwmIndex) == 0 && t.targetTemperatureC == 0);
        if (entry || lowMax || wrongProfile || busy) assert(visits == 0);
        else assert(visits > 0);
        if(!postTemperature) assert(watchdogFeeds==feedsBefore);
        if(expectSuccess) assert(watchdogFeeds>feedsBefore);
        assert(relayReports==unsigned(expectSuccess)&&relayUnavailable==0);
        if (expectSuccess) {
            assert(visits == 19 && !Printer::isAnyTempsensorDefect());
            assert(stores == unsigned(store));
            assert(Com::lastInfo && !std::strcmp(Com::lastInfo,store?"PID autotune finished; saved":"PID autotune finished; values not saved"));
            assert(!std::strcmp(pidPanel.statusMsg,store?"PID saved":"PID determined"));
            assert(t.pidCalibrationValid() == store);
            if (store) {
                const float p[] = {0.45f, 1.0f/2.2f, 0.65f, 0.45f};
                const float ti[] = {1.6f, 2.2f, 1.6f, 3.0f};
                const float td[] = {0.08f, 1.0f/6.3f, 0.16f, 0.08f};
                // Full PWM relay (low=0), 2 s high and 2 s low.
                const float ku = 4.0f * t.pidMax / (3.14159265f * (high - low));
                const float expectedP = p[method] * ku;
                assert(std::fabs(t.pidPGain - expectedP) < 0.001f);
                assert(std::fabs(t.pidIGain - expectedP / (4 * ti[method])) < 0.001f);
                assert(std::fabs(t.pidDGain - expectedP * 4 * td[method]) < 0.01f);
                assert(t.tempIStateLimitMax == t.pidMax && t.tempIStateLimitMin == -20);
                assert(t.tempIState == 0 && !t.pidHistoryValid);
                std::printf("rule J%d: P=%f I=%f D=%f\n", method, t.pidPGain, t.pidIGain, t.pidDGain);
            }
            assert(observedPeakDuty <= t.pidMax);
        } else assert(stores == 0);
        if (lowMax || wrongProfile) assert(observedPeakDuty == 0 && stores == 0);
        if (!expectSuccess || !store) assert(t.pidPGain == oldP && t.pidIGain == oldI && t.pidDGain == oldD);
        if (std::strstr(name, "-no-rise")) {
            assert(t.isSensorDecoupled()); allOff();
            using namespace ThermalEmergency;
            const auto& first=faultLedger().first();
            assert(first.cause==Cause::NoRise&&first.channel==t.pwmIndex);
            assert(first.evidence.targetC==target&&first.evidence.admittedDuty>0);
            assert(first.evidence.valid&Evidence::Profile);
            assert(first.evidence.windowMs>=uint32_t(t.pwmIndex==NUM_EXTRUDER?60000:20000));
        }
        if (injection == Injection::OtherFault) allOff();
        if(injection==Injection::Cutoff||!std::strcmp(name,"autotune-entry-absolute")) {
            using namespace ThermalEmergency;
            allOff();
            const auto& e=faultLedger().firstFire().evidence;
            assert(faultLedger().firstFire().cause==Cause::OverTemperature&&e.threshold==t.effectiveCutoffC());
            if(injection==Injection::Cutoff)assert(e.targetC==target&&e.profile==method&&(e.valid&Evidence::Profile)&&e.admittedDuty>0);
            else assert(e.targetC==0&&e.admittedDuty==0);
        }
        if(injection==Injection::High||injection==Injection::TransientHigh)
            assert(ThermalEmergency::faultLedger().level()!=ThermalEmergency::Severity::FireWarning);
        // One subsequent normal service must not re-enable the old target.
        service();
        assert(HAL::outputDuty(t.pwmIndex) == 0);
    } else {
        assert(false);
    }
    assert(!Printer::inactivity.waitActive());
    std::printf("%s: passed\n", name);
}
'''


def main():
    # Keep factory initialization in the same canonical thermal replay gate.
    subprocess.run([sys.executable, str(FW.parent / "tests/temperature-controller-initialization.py")], check=True)
    header = (FW / "Extruder.h").read_text()
    control = (FW / "TemperatureControl.cpp").read_text()
    conversion = (FW / "TemperatureSensors.cpp").read_text()
    hal = (FW / "HAL.cpp").read_text()
    config = (FW / "Configuration.h").read_text()
    extruder = (FW / "Extruder.cpp").read_text()
    commands = (FW / "Commands.cpp").read_text()
    include = '#include "Repetier.h"'
    printer = (FW / "Printer.h").read_text()
    handlers = (FW / "GCodeThermal.cpp").read_text()
    report = section(commands, "void Commands::printTemperatures(", "void Commands::changeFeedrateMultiply(")
    hotend_setter = section(extruder, "bool Extruder::setTemperatureForExtruder(",
                            "void Extruder::setTemperatureForAllExtruders(")
    field_names = sorted(set(re.findall(r"Com::(t[A-Z]\w*)", control + report + hotend_setter)))
    ui = (FW / "Ui.cpp").read_text()
    actions = (FW / "UiActions.cpp").read_text()
    continue_action = section(actions, "    case UI_ACTION_RF_CONTINUE:", "\n    }") + "\n    }"
    continue_id = re.search(r"^constexpr int UI_ACTION_RF_CONTINUE = \d+;", (FW / "Ui.h").read_text(), re.M)[0]
    runtime = (FW / "EepromZoneRuntime.cpp").read_text()
    live = (FW / "EepromZoneLive.cpp").read_text()
    settings = (FW / "UiSettings.cpp").read_text()
    formatting = (FW / "UiFormatting.cpp").read_text()
    ui_header = (FW / "Ui.h").read_text()
    lang = (FW / "UiLang.h").read_text()
    validation = (FW / "EepromZoneValidation.h").read_text()
    session = (FW / "EepromZoneSession.h").read_text()
    apply = live[live.index("bool LiveSettings::applyBlock"):]
    fragments = {
        "pid-status.inc": "\n".join("#define " + n + " " + macro(lang,n) for n in
            ("UI_TEXT_PID","UI_TEXT_AUTODETECT_PID_DONE","UI_TEXT_HEATING_UP","UI_TEXT_COOLING_DOWN",
             "UI_TEXT_HEATING_BED","UI_TEXT_HEATING_EXTRUDER")) + "\n",
        "pid-menu-records.inc": fixture_records(FW),
        "pid-menu.inc": "\n".join(re.search(r"^constexpr int " + n + r" = \d+;", ui_header, re.M)[0] for n in
            ("UI_ACTION_CHOOSE_PID_ROBUST","UI_ACTION_CHOOSE_PID_DYNAMIC"))
            + "\n" + section(ui,"void UIDisplay::closeMaintenance()","\nvoid UIDisplay::leaveMaintenanceForHost()")
            + section(ui,"void UIDisplay::exitmenu()","} // unlock") + "}\n"
            + section(formatting,"void UIDisplay::setStatusP(","} // setStatusP") + "}\n"
            + resolver_source(FW)
            + "void UIDisplay::finishAction(int action){switch(action){\n"
            + section(settings,"    case UI_ACTION_CHOOSE_PID_ROBUST:","\n    }\n} // finishAction")
            + "\n default:assert(false);}}\n",
        "pid-eeprom-types.inc": "namespace EepromZones {\n"
            + section(session,"enum class Result :","// Provider")
            + section(validation,"inline Field shifted(","inline bool sensorSupported(") + "}\n",
        "pid-eeprom-live.inc": "namespace EepromZones {\n"
            + section(live,"namespace {","    case Preheat: {")
            + "default:return false;}\nreturn w.complete();}\n"
            + section(apply,"bool LiveSettings::applyBlock","    case Geometry:").replace("validBlock(","PidEepromReplay::valid(")
            + section(apply,"    case Hotend0: case Hotend1: {","    case Preheat:")
            + "default:break;}\nreturn true;}\nvoid LiveSettings::finishMotion(){}\n}\n",
        "pid-eeprom-runtime.inc": "namespace {\n"
            + section(runtime,"uint8_t thermalBlock(","TemperatureController& controller(")
            + section(runtime,"bool idle() {","bool persist(const Patch*").replace("uid.dismissRecoveryDialog();","pidPanel.dismissRecoveryDialog();")
            + section(runtime,"bool saveLive(","void progress()")
            + section(runtime,"void reportRecovery()","bool readBlockChecked(") + "}\n"
            + section(runtime,"bool EEPROM::settingsReady()","bool EEPROM::acknowledgeRecovery()")
            + section(runtime,"bool EEPROM::storePidCalibration(","void EEPROM::storeDriveLimit("),
        "lcd-reset.inc": reset_source(ui),
        "lcd-service.inc": section(ui, "void UIDisplay::serviceDisplay()", "} // serviceDisplay") + "}\n"
            + section(actions, "void UIDisplay::pressPlay()", "void UIDisplay::mainSwitchCase(")
            + f"\n{continue_id}\n"
            + "void UIDisplay::executeCommandAction(int action) { switch(action) {\n"
            + continue_action + "\ndefault:assert(false); } }\n",
        "strain-gauge-firmware.inc": (FW / "StrainGauge.cpp").read_text().split('#include "StrainGauge.h"', 1)[1],
        "temperature-report.inc": report,
        "thermal-waits.inc": section(handlers, "static bool hotendToolAvailable(", "void reportTemperature(")
            + section(handlers, "void waitForHotend(GCode*", "void waitForTemperatures(")
            + section(handlers, "void waitForTemperatures()", "void setBedTemperature(")
            + section(handlers, "void setBedTemperature(GCode*", "void setCaseLight("),
        "printer-flags.inc": "\n".join(re.findall(r"^    static constexpr int (?:legacySimulationRejectedMask|tempSensorDefectMask) = \d+;", printer, re.M)),
        "printer-safety.inc": section(printer, "    static void latchOutputInhibit(", "\n#if NUM_EXTRUDER > 1\n    static INLINE float getMaxExtruderOffsetMM("),
        "adc-state.inc": section(hal, "volatile uint16_t temperatureAdcValues", "inline __attribute__((always_inline)) void serviceTemperatureAdc"),
        "ticket-decl.inc": section((FW / "HAL.h").read_text(), "    class HeaterSample {", "    static bool heaterLeaseFault();"),
        "controller.inc": section(header, "constexpr int TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL", "}; // TemperatureController") + "};",
        "hotend-target-change.inc": section((FW / "PrintPause.h").read_text(),
            "    enum class HotendTargetChange", "    void hotendTargetChanged("),
        "conversion.inc": conversion.split(include, 1)[1],
        "control.inc": control.split(include, 1)[1].replace('#include "UsbSerial.h"', '').replace('#include "GCodeInput.h"', ''),
        "hotend-setter.inc": hotend_setter,
        "bed-setter.inc": section(extruder, "void Extruder::setHeatedBedTemperature(", "void Extruder::disableAllExtruders("),
        "scheduler.inc": section(commands, "static bool serviceTransportFailure()", "static void serviceThermalEmergency();")
            + section(commands, "bool Commands::serviceTemperatureTick()", "bool Commands::waitForMotion("),
        "com.inc": "\n".join(f"constexpr int {n}={i};" for i,n in enumerate(field_names + ["FieldCount"])),
        "coolers.inc": (FW / "HotendCoolers.cpp").read_text().split(include, 1)[1],
        "hal.inc": (
            "namespace {\n" + section(hal, "volatile bool watchdogActive = false;", "uint16_t HAL::integerSqrt(")
            + section(hal, "uint16_t HAL::temperatureAdcSample(", "void HAL::analogStart(")
            + section(hal, "constexpr uint8_t heaterPwmStep", "static_assert(PartFanControl::validCarrier")
            + "static volatile uint8_t requestedDuty[NUM_EXTRUDER + 3];\n"
            + section(hal, "// Non-release candidate: /256", "\n} // namespace")
            + section(hal, "bool HAL::heaterLeaseFault()", "ISR(TIMER3_COMPA_vect)")
            + section(hal, "uint8_t HAL::outputDuty(", "void HAL::setBoardFan(")
            + "void pwmSlice() {\n"
            + section(hal, "    static uint8_t pwm_count_heater", "    pwm_count_cooler += coolerPwmStep;")
            + "    pwm_count_cooler += coolerPwmStep;\n}\n"
        ),
    }
    hotend_limits = ("hotend-limit-targets", "hotend-limit-host", "hotend-limit-autotune")
    def absolute_limits(tools):
        return tuple(f"hotend-limit-absolute-t{tool}-{mode}" for tool in range(tools)
                     for mode in ("idle", "active"))
    scenarios = hotend_limits + (
        "pid-menu-eeprom-ok", "pid-menu-eeprom-write-fault", "pid-menu-eeprom-verify-fault",
        "lcd-reset-sensors", "temperature-report-freshness", "reading-freshness", "display-service-phase", "cooler-invalid-cold", "cooler-fault-publication", "unconditional-clear", "rail", "invalid-low", "invalid-high", "bed-invalid", "recovery", "disabled", "latched-fault-wait", "legacy-output-inhibit",
        "stale", "bed-stale", "unpublished", "autotune-entry-stale", "autotune-entry-admission-stale", "autotune-bed-entry-admission-stale", "autotune-stale", "autotune-bed-stale",
        "unsupported", "no-rise", "hold-drift", "pwm", "watchdog", "wait",
        "wait-stale-hotend", "wait-stale-bed", "wait-stale-all", "wait-stale-resume", "wait-stale-low",
        "stop-target-admission", "passive-target-policy", "passive-target-absolute",
        "convergence-heat-after-ready", "convergence-heat-after-wait",
        "convergence-heat-control", "convergence-heat-wait", "convergence-heat-pause",
        "convergence-heat-slow", "convergence-heat-slow-all",
        "convergence-cool-wait", "convergence-cool-pause", "convergence-cool-slow",
        "convergence-cool-slow-all", "convergence-cool-slow-hotend",
        "cu057-no-rise", "cu057-plateau-hotend", "cu057-plateau-wrap", "cu057-phase-gap",
        "cu057-plateau-bed", "cu057-plateau-pause", "cu057-plateau-all", "cu057-slow-bed",
        "cu057-cooling", "cu057-cooling-stalled",
        "cu057-target-repeat-full", "cu057-target-repeat-full-wrap",
        "cu057-target-repeat-hold", "cu057-target-repeat-hold-wrap", "cu057-target-retarget",
        "wait-policy-low", "wait-policy-all-settled", "wait-policy-cooling", "wait-policy-all-boundary", "wait-policy-active-floor",
        "wait-policy-all-pending-lost", "wait-policy-all-ready-lost", "wait-policy-all-new-lost",
        "wait-policy-all-new-heater", "wait-policy-all-empty-new", "wait-policy-all-retarget",
        "wait-policy-tolerance", "wait-policy-bed-clamped", "wait-policy-retarget", "wait-policy-cancel", "wait-policy-stop",
        "wait-policy-hotend-unmet", "wait-policy-bed-unmet",
        "wait-policy-pause-cancel", "wait-policy-pause-target", "wait-policy-other-restore-failed", "wait-policy-result-timeout", "wait-policy-timeout",
        "autotune-entry-unsupported", "autotune-entry-low", "autotune-entry-disabled",
        "autotune-entry-latched", "autotune-entry-decoupled", "autotune-entry-legacy-rejected", "autotune-entry-high",
        "autotune-entry-target", "autotune-bed-entry-target", "autotune-entry-controller", "autotune-late",
        "autotune-low", "autotune-transient", "autotune-transient-high", "autotune-high", "autotune-cutoff", "autotune-timeout",
        "autotune-cancel", "autotune-cancel-low", "autotune-bed-cancel-low", "autotune-reentrant", "autotune-other-fault", "autotune-success", "autotune-success-store",
        "autotune-bed-late", "autotune-bed-timeout", "autotune-bed-high", "autotune-bed-cancel", "autotune-bed-success-store",
        "pid-derivative-history", "pid-components", "edit-power-limit", "bed-edit-power-limit", "untuned", "bed-untuned", "invalid-gains",
        "autotune-power-change", "autotune-bed-power-change",
        "autotune-no-rise", "autotune-bed-no-rise", "autotune-unstable", "autotune-bed-unstable",
        "autotune-entry-busy", "autotune-bed-entry-busy",
        "autotune-entry-pause", "autotune-bed-entry-pause",
        "autotune-entry-scan", "autotune-bed-entry-scan",
        "autotune-entry-completion", "autotune-bed-entry-completion",
        *(f"autotune-success-store-limit{n}" for n in (0, 10, 39, 40, 41, 255)),
        *(f"autotune-bed-success-store-limit{n}" for n in (0, 10, 39, 40, 41, 255)),
        *(f"autotune-success-store-j{j}" for j in range(6)),
        *(f"autotune-bed-success-store-j{j}" for j in range(6)),
        "fault-mixed", "fault-partial-decay", "fault-full-decay", "fault-hold-plus-bed",
        "emergency-invalid-episode", "emergency-stale-episode", "emergency-recovery", "emergency-scheduler",
        "absolute-hotend", "absolute-bed", "absolute-idle", "absolute-escalation", "bed-limit",
        "autotune-entry-absolute", "autotune-cutoff-periodic",
    )
    with TemporaryDirectory(prefix="rfx-temperature-control-") as tmp:
        work = Path(tmp)
        for name, data in fragments.items():
            (work / name).write_text(data)
        (work / "replay.cpp").write_text(HARNESS)
        for board, tools in (("RF1000", 1), ("RF2000", 2), ("RF2000", 1)):
            profile = (FW / (board + ".h")).read_text()
            common = (FW / "RFx000Defaults.h").read_text()
            defines = {"SENSOR_TEMPERATURE_OFFSETS_C": macro(profile, "SENSOR_TEMPERATURE_OFFSETS_C")}
            defines.update({n: macro(common, n) for n in (
                "MIN_DEFECT_TEMPERATURE", "MAX_DEFECT_TEMPERATURE")})
            defines.update({n: macro(config, n) for n in (
                "EXTRUDER_FAN_COOL_TEMP", "DECOUPLING_TEST_MAX_HOLD_VARIANCE",
                "DECOUPLING_TEST_MIN_TEMP_RISE",
                "MAX_ROOM_TEMPERATURE",
                "EMERGENCY_PAUSE_DIGITS_MAX",
                "TEMP_TOLERANCE", "ADD_CONTINUE_AFTER_PAUSE_TEMP_TOLERANCE")})
            defines["NUM_EXTRUDER"] = str(tools)
            defines["TEST_HOTEND0_CUTOFF"] = "275"
            defines["TEST_HOTEND1_CUTOFF"] = "275"
            defines["UI_COLS"] = 16 if board=="RF1000" else 20
            device = work / "pid-eeprom-device.o"
            board_flags = ["-DMOTHERBOARD=DEVICE_TYPE_" + board, "-DNUM_EXTRUDER=" + str(tools)]
            if board=="RF2000" and tools==1:
                board_flags.append("-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN")
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            *board_flags, "-I", str(FW), "-c",
                            str(FW.parent / "tests/pid-autotune-eeprom-device.cpp"), "-o", str(device)], check=True)
            source_files = [str(work / "replay.cpp"), str(FW.parent / "tests/lcd-sensor-progress.cpp"), str(device)]
            exe = work / "replay"
            compiler = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                        *[f"-D{k}={v}" for k, v in defines.items()],
                        "-I", str(FW), "-I", str(work), "-I", str(FW.parent / "tests"), *source_files, "-o", str(exe)]
            subprocess.run(compiler, check=True)
            selected = scenarios + absolute_limits(tools) + (("dual-invalid","cooler-t1-target-tune") if tools > 1 else ()) + tuple(
                f"{case}-{channel}{suffix}" for case in ("hold-window", "cu057-entry", "cu057-rise")
                for channel in range(tools + 1) for suffix in ("", "-wrap")) + tuple(
                f"cu057-cross-{channel}-{arrival}" for channel in range(tools + 1) for arrival in (130, 131))
            for scenario in selected:
                subprocess.run([str(exe), scenario], check=True, timeout=10)
            print(f"{board} / {tools} hotend(s): {len(selected)} cases passed", flush=True)
            if board == "RF1000":
                # Each actual-source mutant reaches the same one-pass loss
                # fixture. Compiler errors, timeouts and other assertions
                # cannot be mistaken for an effective participant oracle.
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
                for label, changed in m116_mutations(fragments["thermal-waits.inc"]):
                    (work / "thermal-waits.inc").write_text(changed)
                    subprocess.run(compiler, check=True)
                    result = subprocess.run([str(exe), "wait-policy-all-pending-lost"],
                                            capture_output=True, text=True, timeout=10)
                    assert result.returncode and "M116 participant loss must latch HeatWait" in result.stderr, (label, result)
                (work / "thermal-waits.inc").write_text(fragments["thermal-waits.inc"])
                print("M116 ignored-loss and incomplete-participant-scan mutants rejected", flush=True)
            if tools == 2:
                subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                                *[f"-D{k}={v}" for k, v in defines.items()], "-DEXT1_EXTRUDER_COOLER_PIN=6",
                                "-I", str(FW), "-I", str(work), "-I", str(FW.parent / "tests"), *source_files, "-o", str(exe)], check=True)
                for case in ("cooler-t1-target-tune", "cooler-fault-publication"):
                    subprocess.run([str(exe), case], check=True, timeout=10)
                # Mixed profile seams execute the actual setter, controller,
                # host waits, autotune and absolute cutoff. Other thermal/safety
                # scenarios above remain on the supported stock 275 C profiles.
                for cutoffs in ((245, 275), (290, 275)):
                    mixed = dict(defines, TEST_HOTEND0_CUTOFF=str(cutoffs[0]),
                                 TEST_HOTEND1_CUTOFF=str(cutoffs[1]))
                    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                                    *[f"-D{k}={v}" for k, v in mixed.items()],
                                    "-I", str(FW), "-I", str(work), "-I", str(FW.parent / "tests"),
                                    *source_files, "-o", str(exe)], check=True)
                    for case in hotend_limits + absolute_limits(tools):
                        subprocess.run([str(exe), case], check=True, timeout=10)
                    print(f"CU056 mixed cutoffs {cutoffs}: actual thermal boundaries PASS", flush=True)



if __name__ == "__main__":
    main()
