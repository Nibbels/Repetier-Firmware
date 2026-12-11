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

#pragma once

#include "HAL.h"
#include "ExtruderEnablePins.h"
#include "MotorWake.h"
#include "ThermalEmergency.h"

#include "BedTemperatureLimit.h"
#include "HotendTemperatureLimit.h"
#include "PidPower.h"
#include <float.h>
#include <string.h>

// Report latched sensor/heater faults; regulation is in TemperatureControl.cpp.
extern void reportTempsensorAndHeaterErrors();

constexpr int TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL = 2;  ///< Full heating enabled
constexpr int TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_HOLD = 4;  ///< Holding target temperature
constexpr int TEMPERATURE_CONTROLLER_FLAG_SENSDEFECT = 8;     ///< Indicating sensor defect
constexpr int TEMPERATURE_CONTROLLER_FLAG_SENSDECOUPLED = 16; ///< Indicating sensor decoupling
/** TemperatureController represents one heater/sensor loop.
The supported RF builds use one or two hotends plus the heated bed.

*/
class TemperatureController {
public:
    const uint8_t pwmIndex;     ///< Heater channel: hotends first, then bed.
    uint8_t sensorType;         ///< Runtime sensor changes go through configureSensor().
    // Heater ADC publications and PWM outputs use the same channel order.
    uint8_t adcIndex() const { return pwmIndex; }
    static constexpr millis_t decoupleTestPeriod = 12000; ///< Rise/initial hold test interval in ms.
    const uint16_t heaterCutoffC; ///< Immutable measured-temperature ceiling.
    enum : uint16_t { BedAbsoluteCeilingC=BedTemperatureLimit::AbsoluteC,
                      BedDefaultCutoffC=BedTemperatureLimit::DefaultC,
                      BedTargetMarginC=BedTemperatureLimit::MarginC };
    uint16_t effectiveCutoffC() const {
        return pwmIndex==NUM_EXTRUDER && heaterCutoffC>bedLimit_.monitor()
            ? uint16_t(bedLimit_.monitor()) : heaterCutoffC;
    }
    uint16_t maximumTargetC() const {
        if(pwmIndex!=NUM_EXTRUDER) return HotendTemperatureLimit::maximumTargetC(heaterCutoffC);
        if(!bedLimit_.commissioned()) return 0;
        const uint16_t ceiling=effectiveCutoffC();
        return ceiling>BedTargetMarginC ? ceiling-BedTargetMarginC : 0;
    }
    // Foreground settings owner only. Zero revokes bed permission.
    bool setBedEmergencyCutoff(uint8_t verifiedCutoff);
    static uint8_t commissionedBedCutoff() {return bedLimit_.commissioned();}
private:
    static BedTemperatureLimit bedLimit_;
public:
    int16_t currentTemperature; ///< Currenttemperature value read from sensor.
    float currentTemperatureC;  ///< Current temperature in degC.
    float targetTemperatureC;   ///< Target temperature in degC.

    uint32_t lastTemperatureUpdate; ///< Time in millis of the last temperature update.

    float tempIState;    ///< Integral contribution in PWM counts, not accumulated error.
    uint8_t pidDriveMax; ///< Used for windup in PID calculation.
    uint8_t pidDriveMin; ///< Used for windup in PID calculation.
    float pidPGain;      ///< Pgain (proportional gain) for parallel PID (PWM counts, Celsius, seconds).
    float pidIGain;      ///< Igain (integral) for parallel PID (PWM counts, Celsius, seconds).
    float pidDGain;      ///< Dgain (damping) for parallel PID (PWM counts, Celsius, seconds).
    uint8_t pidMax;      ///< Maximum PWM value, the heater should be set.
    float tempIStateLimitMax;
    float tempIStateLimitMin;
    bool pidHistoryValid;
    float previousTemperature;
    float filteredSlope;

    uint8_t flags;

    millis_t lastDecoupleTest;   ///< Last time of decoupling sensor-heater test
    float lastDecoupleTemp;      ///< Temperature on last test

    // A saved tune is tied to the actual sensor and power limit.
    uint8_t tunedSensorType;
    uint8_t tunedPowerLimit;

    // Constant-initialized factory defaults: no startup work, no additional
    // stored configuration. Runtime readings, targets, PID history and tune
    // authorization all start cleared, independently of the factory gains.
    constexpr TemperatureController(uint8_t channel, uint8_t sensor, uint16_t cutoffC,
                                    uint8_t driveMax, uint8_t driveMin,
                                    float pGain, float iGain, float dGain, uint8_t powerLimit)
        : pwmIndex(channel), sensorType(sensor), heaterCutoffC(cutoffC),
          currentTemperature(0), currentTemperatureC(0), targetTemperatureC(0),
          lastTemperatureUpdate(0), tempIState(0),
          pidDriveMax(driveMax), pidDriveMin(driveMin),
          pidPGain(pGain), pidIGain(iGain), pidDGain(dGain), pidMax(powerLimit),
          tempIStateLimitMax(0), tempIStateLimitMin(0), pidHistoryValid(false),
          previousTemperature(0), filteredSlope(0), flags(0),
          lastDecoupleTest(0), lastDecoupleTemp(0),
          tunedSensorType(0), tunedPowerLimit(0) {}

    static bool validPidGains(float p, float i, float d) {
        // Nonnegative IEEE binary32 values are ordered by their unsigned bit pattern.
        // P and I require positive gains. D also accepts either encoding of zero.
        static_assert(sizeof(float) == sizeof(uint32_t) && FLT_RADIX == 2 &&
                      FLT_MANT_DIG == 24 && FLT_MAX_EXP == 128, "binary32 PID gains required");
        auto bits = [](float gain) {
            uint32_t raw;
            memcpy(&raw, &gain, sizeof(raw));
            return raw;
        };
        const uint32_t pBits = bits(p), iBits = bits(i), dBits = bits(d);
        return pBits - 1U < bits(1000.0f) && iBits - 1U < bits(1000.0f) &&
               (dBits <= bits(100000.0f) || dBits == 0x80000000UL);
    }
    bool pidCalibrationValid() const {
        return sensorType != 0 && tunedSensorType == sensorType && tunedPowerLimit == pidMax
            && PidPower::usable(pidMax) && validPidGains(pidPGain, pidIGain, pidDGain);
    }
    bool adjustPidPowerLimit(int8_t increment);
    void invalidatePidCalibration();
    enum class AutotuneStyle : uint8_t { Dynamic, Robust };
    enum class AutotuneProfile : int {
        Invalid = -1, HotendDynamic = 0, HotendRobust = 1,
        BedDynamic = 2, BedRobust = 3
    };
    static bool autotuneProfileAllowed(uint8_t controller, AutotuneProfile profile) {
        return controller <= NUM_EXTRUDER
            && (controller == NUM_EXTRUDER
                ? profile == AutotuneProfile::BedDynamic || profile == AutotuneProfile::BedRobust
                : profile == AutotuneProfile::HotendDynamic || profile == AutotuneProfile::HotendRobust);
    }

    void clearTargetTemperature();
    // Exact setpoint acceptance, not heater permission or measured readiness.
    // Pause marks the pause owner's own change. Adjusted preserves the
    // clamped target without exact acceptance; ForcedOff preserves rejection
    // by the existing hotend wrapper, even for an originally requested zero.
    enum class TargetRequest : uint8_t { Ordinary, Pause, Adjusted, ForcedOff };
    bool setTargetTemperature(float target, TargetRequest request = TargetRequest::Ordinary);
    void configureSensor(uint8_t type);
    bool readingFresh(uint32_t now = HAL::timeInMilliseconds()) const {
        return cachedReadingFresh(now, false);
    }
    bool displayReadingFresh(uint32_t now = HAL::timeInMilliseconds()) const {
        return cachedReadingFresh(now, true);
    }
    // Remaining display-age ticks including now; zero means invalid.
    uint16_t displayReadingValidFor(uint32_t now) const;
    bool sampleForControl(HAL::HeaterSample* sample, ThermalEmergency::SensorObservation& observation);
    void updateTempControlVars();
    // Shared admission, regulation and wait policy. The configuration value
    // also defines the minimum selectable bed/preheat target.
    static constexpr float minimumHeatingTargetC = MAX_ROOM_TEMPERATURE;
    static constexpr bool isHeatingTarget(float target) { return target >= minimumHeatingTargetC; }
    bool heatingRequested() const { return isHeatingTarget(targetTemperatureC); }
    bool withinTargetTolerance(float tolerance) const {
        return fabs(targetTemperatureC - currentTemperatureC) <= tolerance;
    }
    enum class WaitMode : uint8_t { GCode, PauseResume };
    // Reached requires a valid fresh reading in the existing wait band.
    // Unmet is not a new thermal fault or host-stop policy.
    enum class WaitResult : uint8_t { Reached, Cancelled, Unmet };
    WaitResult waitForTargetTemperature(WaitMode mode);
    void autotunePID(AutotuneStyle style);
    void autotunePID(float temp, int maxCycles, bool storeResult, AutotuneProfile profile);
private:
    void clearTargetTemperatureState();
    bool cachedReadingFresh(uint32_t now, bool forDisplay) const;
    bool updateCurrentTemperature(HAL::HeaterSample* sample, ThermalEmergency::SensorObservation* observation);
    void autotunePIDPrepared(float temp, int maxCycles, bool storeResult, AutotuneProfile profile);
public:
    static bool autotuneActive();

    // Code für den Decouple-Test der Heizkreisläufe:
    inline bool isDecoupleFull() {
        return flags & TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL;
    }
    inline void setDecoupleFull() {
        flags &= ~(TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_HOLD); // Hold aus
        flags |= TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL;    // Full an
    }
    inline bool isDecoupleHold() {
        return flags & TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_HOLD;
    }
    inline void setDecoupleHold() {
        flags &= ~(TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL); // Full aus
        flags |= TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_HOLD;    // Hold an
    }
    inline void stopDecouple() {
        flags &= ~(TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL | TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_HOLD);
    }

    // Phase 1: wir stehen auf einer Stufe und merken uns die Zeit und die Temperatur. Das wird später mit der neuen Temperatur verglichen und dann muss die Temperatur gestiegen sein.
    inline void startFullDecoupleTest(millis_t& t) {
        if (isDecoupleFull())
            return;
        lastDecoupleTest = t;
        lastDecoupleTemp = currentTemperatureC;
        // Switch active test method to "temperature has to rise":
        setDecoupleFull();
    }

    // Phase 2: Wir sind voll aufgeheizt und prüfen ob die Temperatur ohne Änderung der Zieltemperatur abdriftet.
    //         Schlägt an, wenn die Heizkartusche kaputt geht oder rausrutscht. Oder auch wenn der Sensorwert willkürlich wandert.
    //         Ist der Sensor ausserhalb der bekannten MIN-MAX Limits wird das auch erkannt.
    //
    //         ???:
    //         Der Regler steuert, wenn der Fehler anfängt, soweit es geht noch nach. Driftet der Sensorwert wegen schleichendem Sensordefekt !langsam! nach unten, heizt der PID-Regler um so mehr.
    //         Solange der PID-Regler den Drift kompensieren kann und das System glaubt, die Temperaturen sind im Rahmen von MIN-MAX könnte der Heizblock heißer sein als gewollt!
    //         Allerdings sollte der Thermistor > 300°C schnell das Zeitliche segnen völligen Mist anzeigen und dann greifen die Checks wieder.
    inline void startHoldDecoupleTest(millis_t& t) {
        // Nur starten, wenn es nicht schon läuft.
        if (isDecoupleHold())
            return;
        // Nicht starten, wenn die temperatur "noch" ausserhalb der decoupling varianz liegt. kann z.b. sein, dass die pid-control-range 30 grad ist und das hier 20.
        if (fabs(currentTemperatureC - targetTemperatureC) + 1 > DECOUPLING_TEST_MAX_HOLD_VARIANCE)
            return;
        // Beim ersten start setzt man den timer auf "jetzt". Es dauert also bis zum ersten check nicht 1 sekunde sondern so wie die config eingestellt ist.
        // Erst danach macht der code jede sekunde den "Wackelcheck".
        lastDecoupleTest = t;
        lastDecoupleTemp = targetTemperatureC;
        // Switch active test method to "temperature has to stay where it was":
        setDecoupleHold();
    }

    //4 Funktionen um die Sensorstatus Flags in den einzelnen TemperatureController zu schreiben.
    inline void setSensorDefect(bool on) {
        if (on)
            flags |= TEMPERATURE_CONTROLLER_FLAG_SENSDEFECT;
        else
            flags &= ~TEMPERATURE_CONTROLLER_FLAG_SENSDEFECT;
    }
    inline bool isSensorDefect() {
        return flags & TEMPERATURE_CONTROLLER_FLAG_SENSDEFECT;
    }
    inline void setSensorDecoupled(bool on) {
        if (on)
            flags |= TEMPERATURE_CONTROLLER_FLAG_SENSDECOUPLED;
        else
            flags &= ~TEMPERATURE_CONTROLLER_FLAG_SENSDECOUPLED;
    }
    inline bool isSensorDecoupled() {
        return flags & TEMPERATURE_CONTROLLER_FLAG_SENSDECOUPLED;
    }
}; // TemperatureController

class ToolOffsets {
    float mm_[2];
public:
    constexpr ToolOffsets(float x, float y) : mm_{x, y} {}
    float operator[](uint8_t axis) const { return mm_[axis]; }
    void restoreAxis(uint8_t axis, float value) { mm_[axis] = value; }
#if NUM_EXTRUDER > 1
    // Quantize each stored tool origin toward zero once; differences between
    // these integer origins telescope across home, tool changes and live edits.
    static int32_t toSteps(float mm, float stepsPerMM) {
        return static_cast<int32_t>(mm * stepsPerMM);
    }
    int32_t steps(uint8_t axis) const;
    static void adjustSecondary(bool yAxis, int8_t increment);
#endif
};

class Extruder;
extern Extruder extruder[];

/** \brief Data to drive one extruder.

This structure contains all definitions for an extruder and all
current state variables, like current temperature, feeder position etc.
*/
class Extruder
{
    // Foreground planner cache for the selected tool; zero is unadmitted.
    // Configured maxEJerk remains independent of this derived minimum.
    static float motionJerk_;
public:
    static Extruder* current;
    static inline float motionJerk() { return motionJerk_; }

    uint8_t id;
    ToolOffsets offsetMM; ///< X/Y tool offsets in mm.
    float stepsPerMM; ///< Steps per mm.
    float maxFeedrate;              ///< Maximum feedrate in mm/s.
    float maxAcceleration;          ///< Maximum acceleration in mm/s^2.
    float maxEJerk;                 ///< Configured maximum start feedrate in mm/s.

    float advanceL;

    TemperatureController tempControl;


    // Select the tool before either edge of the sole timed physical E pulse.
    static INLINE void timedStep(volatile int16_t& pending, int16_t remaining) {
#if NUM_EXTRUDER == 1
        HAL::stepWithCount<EXT0_STEP_PIN>(pending, remaining);
#else
        switch (Extruder::current->id) {
        case 0:
            HAL::stepWithCount<EXT0_STEP_PIN>(pending, remaining);
            break;
#ifdef EXT1_STEP_PIN
        case 1:
            HAL::stepWithCount<EXT1_STEP_PIN>(pending, remaining);
            break;
#endif
        default:
            pending = remaining;
            break;
        }
#endif
    }

    /** \brief Activates the extruder stepper and sets the direction. */
    static inline void setDirection(uint8_t dir) {
#if NUM_EXTRUDER == 1
        // ExtrusionOutput::direction_ is the sole direction cache.
        // On owner reset/alignment always publish the actual pin level.
        Gpio::Pin<EXT0_DIR_PIN>::write(dir ? !EXT0_INVERSE : EXT0_INVERSE);
#else
        switch (Extruder::current->id) {
        case 0: {
            if (dir)
                Gpio::Pin<EXT0_DIR_PIN>::write(!EXT0_INVERSE);
            else
                Gpio::Pin<EXT0_DIR_PIN>::write(EXT0_INVERSE);

            break;
        }

#if defined(EXT1_DIR_PIN) && NUM_EXTRUDER > 1
        case 1: {
            if (dir)
                Gpio::Pin<EXT1_DIR_PIN>::write(!EXT1_INVERSE);
            else
                Gpio::Pin<EXT1_DIR_PIN>::write(EXT1_INVERSE);
            break;
        }
#endif // defined(EXT1_DIR_PIN) && NUM_EXTRUDER>1
        }
#endif // NUM_EXTRUDER>0

    } // setDirection

    static inline void assertEnable() {
#if NUM_EXTRUDER == 1
        ExtruderEnablePins::write(0, true);
#else
        ExtruderEnablePins::write(Extruder::current->id, true);
#endif

    } // assertEnable
    static bool allHeatersCalibrated();
    static void manageTemperatures();
    static void disableAllExtruders();
    static bool selectExtruderById(uint8_t extruderId, bool waitThroughPause = false);
    static void applyCurrentSettings();
    static void initExtruder();
    static void initHeatedBed();
    static void setHeatedBedTemperature(float temperatureInCelsius);
    static bool setTemperatureForExtruder(float temperatureInCelsius, uint8_t extr,
        TemperatureController::TargetRequest request = TemperatureController::TargetRequest::Ordinary);
    static void setTemperatureForAllExtruders(float temperatureInCelsius);
}; // Extruder

#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER + 1)
extern TemperatureController heatedBedController;

#ifdef X35_ADC_CHANNEL
// Read-only X35 diagnostic; never grants heater authorization.
bool readOptionalSensorTemperature(float& celsius);
#endif // X35_ADC_CHANNEL

extern TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
namespace ThermalEmergency {
    const Ledger<NUM_TEMPERATURE_LOOPS>& faultLedger();
    // Foreground only, after safe GPIO initialization.
    void latchSystemFault(Cause cause);
    bool liveTemperatureValid(uint8_t channel);
    void requestLiveReport();
    void requestDiagnosticReplay();
}

