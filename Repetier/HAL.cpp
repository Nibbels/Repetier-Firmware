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

#include "Repetier.h"
#include "TemperatureReading.h"
#include "TemperatureAdcDomain.h"
#include "HotendCoolers.h"
#include "ExtruderEnablePins.h"
#include "PhysicalEClock.h"
#include "StepExecutor.h"
#include "MotionNumericDomain.h"
#include "ExactEnergyRoot.h"
#include "PartFanControl.h"

// Non-release candidate. AVR CRT .init2 has initialized SP and r1.
// Capture reset cause before disabling a watchdog inherited from reset.
// The actual installed bootloader runs before this code and is unqualified.
#ifndef __AVR_ATmega2560__
#error Early watchdog reset sequence is specific to ATmega2560.
#endif
static_assert(WDRF==3 && WDCE==4 && WDE==3, "watchdog bit mapping");
extern "C" {
volatile uint8_t heaterWatchdogResetCause __attribute__((section(".noinit"), used, externally_visible));
// Best-effort retained evidence: a bootloader may erase MCUSR or use SRAM.
// A valid cookie from the recovery entry is written AFTER the bootloader.
// The live-session cookie must never be treated as the only safety barrier.
volatile uint32_t heaterResetCookie __attribute__((section(".noinit"), used, externally_visible));
constexpr uint32_t heaterLiveCookie=0xd39a6c51UL;
constexpr uint32_t heaterRecoveryCookie=0xd39a6c52UL;

// DO NOT remove or move this apparently unused function. Some Mega2560
// STK500v2 binaries (Arduino 1.0.5 through AVR core 1.8.6, blob 68d2e18b)
// set EIND=1 in CRT startup and use EICALL with Z=0 on a watchdog reset.
// The resulting WORD PC 0x10000 is FLASH BYTE ADDRESS 0x20000. Without a
// reserved entry the bootloader can execute arbitrary application code
// after disabling the watchdog. A direct JMP ignores EIND.
// The generated linker script must KEEP this section exactly at 0x20000,
// and the ELF/HEX verification must confirm every byte. No bootloader write.
// See coordination/tasks/Task0034.md A15/A16 and ArduinoCore-avr issue #183.
// This cannot rescue a bootloader stuck before entering application flash.
void heaterWatchdogRecoveryEntry() __attribute__((naked, used, externally_visible, section(".rf_watchdog_recovery")));
void heaterWatchdogRecoveryEntry() {
    asm volatile(
        "cli\n\t"
        // Mark this particular entry even if the bootloader cleared MCUSR.
        // Do not use stack, C++ objects, or initialize unknown board pins.
        "ldi r24,0x52\n\t"
        "sts heaterResetCookie,r24\n\t"
        "ldi r24,0x6c\n\t"
        "sts heaterResetCookie+1,r24\n\t"
        "ldi r24,0x9a\n\t"
        "sts heaterResetCookie+2,r24\n\t"
        "ldi r24,0xd3\n\t"
        "sts heaterResetCookie+3,r24\n\t"
        "jmp 0\n\t");
    // No RET: CRT at byte zero resets SP and EIND and initializes RAM.
}
void heaterWatchdogEarlyInit() __attribute__((naked, used, externally_visible, section(".init3")));
void heaterWatchdogEarlyInit() {
    // Basic assembly only in a naked function. ATmega2560 MCUSR I/O=0x34,
    // WDTCSR data address=0x60; r1 is zero after CRT .init2.
    asm volatile(
        "cli\n\t"
        "in r24,0x34\n\t"
        "sts heaterWatchdogResetCause,r24\n\t"
        "andi r24,0xf7\n\t"
        "out 0x34,r24\n\t"
        "wdr\n\t"
        "ldi r24,0x18\n\t"
        "sts 0x60,r24\n\t"
        "sts 0x60,r1\n\t"
        // Mandatory link guard: a naked startup symbol is always retained.
        // The special linker script defines this symbol only when the
        // recovery entry is asserted at the exact flash byte address.
        "ldi r24,lo8(__rf_watchdog_recovery_link_guard)\n\t");
    // Fall through to .init4, never RET.
}
}

namespace {
void beginHeaterLease();
__attribute__((noinline)) void failHeaterLease();
inline __attribute__((always_inline)) void expirePendingHeaterLease();
const uint8_t temperatureAdcChannels[TemperatureAdcCount] PROGMEM = {
    X5_ADC_CHANNEL,
#if NUM_EXTRUDER > 1
    X6_ADC_CHANNEL,
#endif
    X9_ADC_CHANNEL,
#ifdef X35_ADC_CHANNEL
    X35_ADC_CHANNEL,
#endif
};
// Only the currently selected channel accumulates; a complete batch resets both.
volatile uint8_t temperatureAdcCount = 0;
volatile uint16_t temperatureAdcSum = 0;
volatile uint8_t temperatureAdcPosition = 0;
volatile uint16_t temperatureAdcValues[TemperatureAdcCount] = { 0 };
volatile uint32_t temperatureAdcPublishedAt[TemperatureAdcCount] = { 0 };
volatile bool temperatureAdcReady[TemperatureAdcCount] = { false };
// Timer3 is independent of Arduino millis and owns TOV3 exclusively here.
enum : uint8_t {
    SampleValid=1, SampleFresh=2, SampleBusy=4, SampleReserved=8, SampleMatch=16,
    SamplePrevious=32, ReservationPrevious=64
};
bool heaterClockContinuity();
volatile uint8_t heaterSampleState[TemperatureAdcCount] = {};
volatile uint16_t heaterSampleStamp[TemperatureAdcCount] = {};
volatile uint16_t heaterBatchStart=0;
volatile bool heaterBatchValid=false;
volatile bool heaterBatchPrevious=false;
volatile bool heaterLeaseReady=false;
constexpr uint16_t heaterSampleMaxAge=6250; // experimental 100ms from batch start
// Exactly the prior per-sample wrap transition, specialized for the
// fixed ADC channel count. Select continuity once, not for each channel.
template<bool Continuous>
inline __attribute__((always_inline)) uint8_t sampleStateAfterWrap(uint8_t s) {
    if(!Continuous) return s & SampleBusy;
    if(s&SamplePrevious)
        s &= uint8_t(~(SampleValid|SampleFresh|SampleMatch|SamplePrevious));
    else if(s&SampleValid)
        s |= SamplePrevious;
    if(s&ReservationPrevious)
        s &= uint8_t(~(SampleReserved|SampleMatch|ReservationPrevious));
    else if(s&SampleReserved)
        s |= ReservationPrevious;
    return s;
}
template<bool Continuous, uint8_t Count>
struct HeaterSampleWrap {
    static inline __attribute__((always_inline)) void apply() {
        HeaterSampleWrap<Continuous,Count-1>::apply();
        heaterSampleState[Count-1]=sampleStateAfterWrap<Continuous>(heaterSampleState[Count-1]);
    }
};
template<bool Continuous>
struct HeaterSampleWrap<Continuous,0> {
    static inline __attribute__((always_inline)) void apply() {}
};
// A live active compare proves less than one wrap since its last grant,
// which followed a synchronized sample consume. Never clear an active
// compare flag at renewal. This requires a bounded consume-to-arm path.
void synchronizeHeaterSamples() {
    if (!(TIFR3 & _BV(TOV3))) return;
    const bool continuous=heaterClockContinuity();
    if(continuous) HeaterSampleWrap<true,TemperatureAdcCount>::apply();
    else HeaterSampleWrap<false,TemperatureAdcCount>::apply();
    if(!continuous || heaterBatchPrevious) heaterBatchValid=false;
    heaterBatchPrevious=heaterBatchValid;
    TIFR3=_BV(TOV3); // never clear compare expiry flags here
}
bool heaterClockSnapshot(uint16_t& now) {
    // Counter can cross BOTTOM during the register read. Retry once only.
    for(uint8_t attempt=0;attempt<2;++attempt) {
        synchronizeHeaterSamples();
        now=TCNT3;
        if(!(TIFR3&_BV(TOV3))) return true;
    }
    synchronizeHeaterSamples();
    return false;
}
bool heaterAgeLive(uint16_t now,uint16_t stamp,bool previous) {
    return (previous ? now<stamp : now>=stamp)
        && uint16_t(now-stamp)<=heaterSampleMaxAge;
}
bool heaterSampleLive(uint8_t c) {
    uint16_t now;
    if(!heaterClockSnapshot(now) || !(heaterSampleState[c]&SampleValid)) return false;
    if(!heaterAgeLive(now,heaterSampleStamp[c],heaterSampleState[c]&SamplePrevious)) {
        heaterSampleState[c] &= SampleBusy|SampleReserved|ReservationPrevious;
        return false;
    }
    return true;
}
void publishHeaterSample(uint8_t index, uint16_t raw) {
    uint16_t now;
    const bool clockValid=heaterClockSnapshot(now);
    // Preserve the exact old reservation, not its relation to the latest
    // publication. An observed ADC rail invalidates it immediately.
    heaterSampleState[index] &= SampleBusy|SampleReserved|ReservationPrevious;
    if(!TemperatureAdcDomain::isInterior(raw)) heaterSampleState[index] &= SampleBusy;
    if(clockValid && heaterLeaseReady && heaterBatchValid &&
       heaterAgeLive(now,heaterBatchStart,heaterBatchPrevious)) {
        heaterSampleStamp[index]=heaterBatchStart;
        heaterSampleState[index] |= SampleValid|SampleFresh|
            (heaterBatchPrevious?SamplePrevious:0);
    }
    // Use the coherent snapshot, before the next conversion begins.
    // Any later wrap is processed before the next use of these records.
    heaterBatchStart=now;
    heaterBatchValid=clockValid && heaterLeaseReady;
    heaterBatchPrevious=false;
}

inline __attribute__((always_inline)) void serviceTemperatureAdc() {
    // ADSC alone can also be clear when the ADC has been disabled.
    // ADIF proves a conversion completed since the last acknowledged result.
    const uint8_t control = ADCSRA;
    if ((control & (_BV(ADEN) | _BV(ADSC) | _BV(ADIF))) != (_BV(ADEN) | _BV(ADIF)))
        return;

    const uint16_t sum = temperatureAdcSum + ADCW;
    const uint8_t count = temperatureAdcCount + 1;
    if (count >= TemperatureAdcDomain::SamplesPerBatch) {
        const uint8_t index = temperatureAdcPosition;
        const uint16_t raw = TemperatureAdcDomain::scale(sum);
        publishHeaterSample(index, raw);
        // Scale 32 ten-bit samples to the sensor tables' 12-bit range.
        temperatureAdcValues[index] = raw;
        temperatureAdcPublishedAt[index] = HAL::timeInMilliseconds();
        temperatureAdcReady[index] = true;
        temperatureAdcSum = 0;
        temperatureAdcCount = 0;

        const uint8_t next = index < TemperatureAdcCount - 1 ? index + 1 : 0;
        temperatureAdcPosition = next;
        const uint8_t channel = pgm_read_byte(&temperatureAdcChannels[next]);
        if (channel & 8)
            ADCSRB |= _BV(MUX5);
        else
            ADCSRB &= ~_BV(MUX5);
        ADMUX = (ADMUX & ~(0x1F)) | (channel & 7);
    } else {
        temperatureAdcSum = sum;
        temperatureAdcCount = count;
    }
    // ADIF is write-one-to-clear; acknowledge the old result and start the next.
    ADCSRA |= _BV(ADIF) | _BV(ADSC);
}

volatile bool watchdogActive = false;

// Distinguish pre-start boot from a runtime stop. Once armed, the external
// supervisor must stay driven until a real reset, even on repeated stops.
// Likewise never restart an expired progress clock via startWatchdog().
bool watchdogStarted=false;

// Timer5 is borrowed by this experiment as an interrupt-free progress clock.
// It runs in normal mode with every OC pin disconnected (OC5A is a STEP pin
// on RF1000!). No Timer5 IRQ and no hardware waveform output are enabled.
// Compare A is a sticky expiry witness, NOT an ISR. A foreground thermal
// pass may extend a still-live permission, never clear an expired one.
// This avoids millis/coalesced-overflow ABA and allows the external reset
// supervisor to be fed only while a real thermal pass is recent.
// Timer5 event-driven heater PWM work must coordinate this allocation.
constexpr uint16_t watchdogProgressDuration=12500; // 200ms at /256, 16MHz
constexpr uint16_t watchdogProgressGuard=4;
static_assert(F_CPU==16000000UL,"watchdog progress clock assumes 16MHz");
bool watchdogProgressLive() {
    const uint16_t left=uint16_t(OCR5A-TCNT5);
    return left>watchdogProgressGuard && left<=watchdogProgressDuration
        && !(TIFR5&_BV(OCF5A));
}
void beginWatchdogProgress() {
    TIMSK5=0;
    TCCR5B=0;
    TCCR5A=0;
    TCCR5C=0;
    TCNT5=0;
    OCR5A=watchdogProgressDuration;
    // Only initial arming after boot may acknowledge this sticky flag.
    TIFR5=_BV(OCF5A);
    TCCR5B=_BV(CS52);
}
bool renewWatchdogProgress() {
    if(!watchdogProgressLive()) return false;
    const uint16_t now=TCNT5;
    // Recheck the previous deadline using the same coherent clock before
    // replacing OCR5A. Never clear a pending old compare on renewal.
    const uint16_t left=uint16_t(OCR5A-now);
    if(left<=watchdogProgressGuard || left>watchdogProgressDuration
        || (TIFR5&_BV(OCF5A))) return false;
    OCR5A=uint16_t(now+watchdogProgressDuration);
    return watchdogProgressLive();
}

// Separate bytes allow each ISR to post an event without a shared bit update.
volatile bool scanTick = false;
volatile bool compensationTick = false;
volatile bool featureTick = false;
volatile bool temperatureTick = false;

bool takeTick(volatile bool& pending) {
    if (!pending)
        return false;
    pending = false;
    return true;
}

inline void pingWatchdog() {
    // TPS3820 needs FALLING edges (nominal 200ms timeout, 112..300ms
    // in current TI timing table). Alternating 16ms pulses give a falling
    // edge every ~32ms while thermal progress is authorized. When the
    // permission expires leave WDI driven and static, never float it.
    // External reset is intended to precede the 1s nominal internal WDT;
    // actual oscillator, board routing and reset/power bias are unqualified.
    if (watchdogActive && watchdogProgressLive())
        Gpio::Pin<WATCHDOG_PIN>::write(Gpio::Pin<WATCHDOG_PIN>::read() ? 0 : 1);
}
} // namespace

bool HAL::takeScanTick() { return takeTick(scanTick); }
bool HAL::takeCompensationTick() { return takeTick(compensationTick); }
bool HAL::takeFeatureTick() { return takeTick(featureTick); }
bool HAL::takeTemperatureTick() { return takeTick(temperatureTick); }
bool HAL::temperatureTickPending() { return temperatureTick; }
bool HAL::watchdogEnabled() { return watchdogActive; }

// Retain the single shared machine-code owner: the loop-bound audit checks
// this exact body and all call sites, rather than recognizing arbitrary LTO copies.
__attribute__((noinline,noclone)) uint16_t HAL::integerSqrt(int32_t a) {
    const uint32_t x=static_cast<uint32_t>(a);
    if(x>=0x01000000UL && x<0x40000000UL)
        return ExactEnergyRoot::fastEnergyRoot(x);
    // Exact restoring fallback for the remaining nonnegative signed domain.
    // http://www.mikrocontroller.net/articles/AVR_Arithmetik#32_Bit_.2F_32_Bit
    //-----------------------------------------------------------
    // Fast and short 32 bits AVR sqrt routine, avr-gcc ABI compliant
    // R25:R24 = floor(SQRT(R25:R24:R23:R22)), nonnegative int32 input.
    // Last-bit test includes residual bit 15; no nearest-root rounding.
    // Destroys R18-R19,R22-R23,R26-R27
    // Exact linked cost is checked by the Timer1 CPU audit.
    //-----------------------------------------------------------

    uint16_t b;

    __asm volatile(
        "ldi   R19, 0xc0 \n\t"
        "clr   R18 \n\t" // rotation mask in R19:R18
        "ldi   R27, 0x40 \n\t"
        "sub   R26, R26 \n\t" // developing sqrt in R27:R26, C=0
        "1:  brcs  2f \n\t"   // C --> Bit is always 1
        "cp    %C1, R26 \n\t"
        "cpc   %D1, R27 \n\t" // Does test value fit?
        "brcs  3f \n\t"       // C --> nope, bit is 0
        "2:  sub   %C1, R26 \n\t"
        "sbc   %D1, R27 \n\t" // Adjust argument for next bit
        "or    R26, R18 \n\t"
        "or    R27, R19 \n\t" // Set bit to 1
        "3:  lsr   R19 \n\t"
        "ror   R18 \n\t" // Shift right mask, C --> end loop
        "eor   R27, R19 \n\t"
        "eor   R26, R18 \n\t" // Shift right only test bit in result
        "rol   %A1 \n\t"      // Bit 0 only set if end of loop
        "rol   %B1 \n\t"
        "rol   %C1 \n\t"
        "rol   %D1 \n\t"    // Shift left remaining argument (C used at 1:)
        "sbrs  %A1, 0 \n\t" // Skip if 15 bits developed
        "rjmp  1b \n\t"     // Develop 15 bits of the sqrt
        "brcs  4f \n\t"     // High carry always admits the final bit
        "lsl   %B1 \n\t"    // Include residual bit 15 in the strict comparison
        "cpc   R26, %C1 \n\t"
        "cpc   R27, %D1 \n\t"
        "brcc  5f \n\t"
        "4:  inc   R26 \n\t" // Developing root is even, no high-byte carry
        "5:  mov   %B0, R27 \n\t" // return in R25:R24
        "mov   %A0, R26 \n\t"
        : "=r"(b), "+r"(a)
        :
        : "r18", "r19", "r27", "r26", "cc");
    return b;
} // integerSqrt

uint16_t MotionNumericDomain::floorEnergyRoot(uint32_t energy) {
    if (!energy) return 0;
    return HAL::integerSqrt(static_cast<int32_t>(energy));
}

// Fixed-rate scan preparation only. Preserve the former Task0025 table
// values exactly, without 26 KiB of lookup data or a per-pulse division.
// This runs in the foreground before publishing the scan slot.
int32_t HAL::CPUDivU2(unsigned int divisor) {
    if (divisor < 512) return F_CPU / (divisor ? divisor : 1);
    const uint32_t width = divisor < 8192 ? 32 : 4096;
    const uint32_t base = uint32_t(divisor) / width * width;
    const uint32_t a = F_CPU / base;
    const uint32_t b = F_CPU / (base + width);
    return a - (a - b) * (divisor - base) / width;
} // CPUDivU2

void HAL::setupTimer() {
    beginHeaterLease();
    EXTRUDER_TCCR = 0;                       // Normal mode on the shared timer.
    // Timer0 supplies both PWM and Advance. Establish its clock explicitly;
    // do not inherit CS02 or WGM02 from an earlier boot stage.
    TCCR0B = _BV(CS01) | _BV(CS00);          // Normal mode, clk/64.
    EXTRUDER_TIMSK &= ~_BV(EXTRUDER_OCIE);   // Arm Compare A when Advance has work.

    PWM_TCCR = 0; // Setup PWM interrupt
    {
        // Timer0 has been counting during setup. Discard the old match and
        // enable delivery together. A new match after the clear stays pending.
        InterruptProtectedBlock lock;
        TIFR0 = _BV(OCF0B);
        PWM_TIMSK |= (1 << PWM_OCIE);
    }

    TCCR1A = 0; // Stepper timer 1 interrupt to no prescale CTC mode
    TCCR1C = 0;
    TIMSK1 = 0;
    TCCR1B = (_BV(WGM12) | _BV(CS10)); // no prescaler == 0.0625 usec tick | 001 = clk/1
    OCR1A = 65500;                     // start off with a slow frequency.
    TIMSK1 |= (1 << OCIE1A);           // Enable interrupt

} // setupTimer

void HAL::showStartReason() {
    // Check startup - does nothing if bootloader sets MCUSR to 0
    uint8_t mcu = heaterWatchdogResetCause;
    if (mcu != 0)
    {
        if (mcu & 1)
            Com::printInfoFLN(Com::tPowerUp);
        if (mcu & 2)
            Com::printInfoFLN(Com::tExternalReset);
        if (mcu & 4)
            Com::printInfoFLN(Com::tBrownOut);
        if (mcu & 8)
            Com::printInfoFLN(Com::tWatchdog);
        if (mcu & 32)
            Com::printInfoFLN(Com::tSoftwareReset);
    } else {
        Com::printInfoFLN(Com::tUnknownReset);
    }
    MCUSR = 0;
} // showStartReason

void (*resetFunc)(void) = 0; // declare reset function @ address 0

namespace {
// Only the deliberate restart releases Z holding torque. Thermal, transport
// and motion faults have a separate latched stop that keeps the motors held.
__attribute__((noinline, noclone)) void cutMachineOutputsForReset() {
    TIMSK1 = 0; // coordinated/guarded XYZ movement
    TIMSK0 = 0; // Advance, software PWM and clock
    Gpio::Pin<X_STEP_PIN>::low();
    Gpio::Pin<Y_STEP_PIN>::low();
    Gpio::Pin<Z_STEP_PIN>::low();
    Gpio::Pin<EXT0_STEP_PIN>::low();
#if NUM_EXTRUDER > 1
    Gpio::Pin<EXT1_STEP_PIN>::low();
#endif
    Gpio::Pin<X_ENABLE_PIN>::write(!X_ENABLE_ON);
    Gpio::Pin<Y_ENABLE_PIN>::write(!Y_ENABLE_ON);
    Gpio::Pin<Z_ENABLE_PIN>::write(!Z_ENABLE_ON);
    ExtruderEnablePins::write(0, false);
#if NUM_EXTRUDER > 1
    ExtruderEnablePins::write(1, false);
#endif
    Gpio::Pin<X24_PIN>::low();
#if FAN_BOARD_PIN >= 0
    Gpio::Pin<FAN_BOARD_PIN>::low();
#endif
    AccessoryOutputs::cutForReset();
    // PWM service has stopped. Commit full cooling to the assigned pins now.
    HotendCoolers::holdPinsHighForReset();
}
}

void HAL::resetHardwareLocked() {
    // Commands::emergencyStop holds the terminal-admission lock through reset.
    // Terminal transition: neither this invocation nor an interrupted
    // caller may resume. Use the same fixed all-pin cut as lease expiry,
    // not the reversible per-channel cancellation/renewal checks.
    watchdogActive=false;
    failHeaterLease();
    TCCR3B = 0; // failHeaterLease already disabled all Timer3 interrupts
    cutMachineOutputsForReset();
    // Prefer an actual peripheral reset after emergency shutdown. Do not
    // jump into CRT with live timers; no WDI pulses or WDR here. External
    // supervisor should win, internal WDT is independent backup. During
    // pre-watchdog boot retain the legacy safe-output fallback.
    if(watchdogStarted) for(;;) {}
    resetFunc();
    // A restart must not return to an interrupted print.
    for (;;) {}
} // resetHardwareLocked

uint16_t HAL::temperatureAdcSample(uint8_t index) {
    // The PWM interrupt can publish between the two byte loads on AVR.
    InterruptProtectedBlock lock;
    return temperatureAdcValues[index];
}

// Caller holds the ADC publication lock. The ticket path must reserve
// this exact batch before the PWM ISR can replace it.
static bool readAdcBatchLocked(uint8_t index, uint16_t& raw, uint32_t& publishedAt) {
    raw = temperatureAdcValues[index];
    if (!temperatureAdcReady[index])
        return false;
    publishedAt = temperatureAdcPublishedAt[index];
    return true;
}

static bool checkAdcAge(uint8_t index, uint32_t publishedAt, uint32_t* publication) {
    // Read the clock after the snapshot so a just-published timestamp is not
    // in the future. Unsigned subtraction works across ordinary millis wrap.
    if (TemperatureReading::controlFresh(HAL::timeInMilliseconds(), publishedAt)) {
        if(publication)*publication=publishedAt;
        return true;
    }
    {
        // Expired data must not become valid again on a later clock wrap.
        // Do not invalidate a newer batch published since the snapshot.
        InterruptProtectedBlock lock;
        if (temperatureAdcPublishedAt[index] == publishedAt)
            temperatureAdcReady[index] = false;
    }
    return false;
}

bool HAL::temperatureAdcSample(uint8_t index, uint16_t& sample, uint32_t* publication) {
    if (index >= TemperatureAdcCount) {
        sample = 0;
        return false;
    }
    uint32_t publishedAt;
    {
        InterruptProtectedBlock lock;
        if (!readAdcBatchLocked(index, sample, publishedAt))
            return false;
    }
    return checkAdcAge(index, publishedAt, publication);
}

HAL::HeaterSample::~HeaterSample() { release(); }
void HAL::HeaterSample::release() {
    InterruptProtectedBlock lock;
    if(index_!=255) {
        heaterSampleState[index_] &= SampleValid|SampleFresh|SamplePrevious;
        index_=255;
    }
}
bool HAL::HeaterSample::read(uint8_t index, uint16_t& raw, uint32_t* publication) {
    raw = 0;
    if (index_ != 255 || index >= TemperatureAdcCount)
        return false;
    uint32_t publishedAt;
    {
        InterruptProtectedBlock lock;
        if (!heaterLeaseReady || !readAdcBatchLocked(index, raw, publishedAt))
            return false;
        // A conservatively invalidated timer stamp can still yield a
        // diagnostic reading. Only an interior, live batch can be reserved.
        if (TemperatureAdcDomain::isInterior(raw) && heaterSampleLive(index) &&
            (heaterSampleState[index] & (SampleFresh | SampleBusy)) == SampleFresh) {
            heaterSampleState[index] |= SampleBusy | SampleReserved | SampleMatch;
            if (heaterSampleState[index] & SamplePrevious)
                heaterSampleState[index] |= ReservationPrevious;
            stamp_ = heaterSampleStamp[index];
            index_ = index;
        }
    }
    // A newer publication preserves this reservation or revokes it on a
    // rail. No grant is possible here. On expiry release the old ticket
    // without clearing a newer sample's freshness.
    if (checkAdcAge(index, publishedAt, publication))
        return true;
    if (index_ != 255)
        release();
    return false;
}
bool HAL::HeaterSample::consume(uint8_t channel) {
    // Caller holds the IRQ lock through grant publication.
    if(index_!=channel || index_==255) return false;
    uint16_t now;
    if(!heaterClockSnapshot(now) || !(heaterSampleState[index_]&SampleReserved)) return false;
    const bool young=heaterAgeLive(now,stamp_,heaterSampleState[index_]&ReservationPrevious);
    // Consume only the reserved batch. A newer batch retains its eligibility.
    if(heaterSampleState[index_]&SampleMatch)
        heaterSampleState[index_] &= uint8_t(~SampleFresh);
    heaterSampleState[index_] &= uint8_t(~(SampleReserved|SampleMatch|ReservationPrevious));
    return young;
}

void HAL::analogStart() {
    // Called during boot before enabling Timer0 COMPB.
    ADMUX = _BV(REFS0); // Use AVCC as the temperature ADC reference.
    temperatureAdcPosition = 0;
    temperatureAdcCount = 0;
    temperatureAdcSum = 0;
    for (uint8_t i = 0; i < TemperatureAdcCount; i++) {
        temperatureAdcValues[i] = 0;
        temperatureAdcPublishedAt[i] = 0;
        temperatureAdcReady[i] = false;
        heaterSampleState[i]=0;
    }
    heaterBatchValid=false;
    heaterBatchPrevious=false;
    ADCSRA = _BV(ADEN) | _BV(ADSC) | _BV(ADIF) | ANALOG_PRESCALER;
    while (ADCSRA & _BV(ADSC)) { } // wait for conversion
    /* ADCW must be read once, otherwise the next result is wrong. */
    uint16_t dummyADCResult;
    dummyADCResult = ADCW;
    (void)dummyADCResult;
    // The Timer0 COMPB handler services the conversion loop.
    uint8_t channel = pgm_read_byte(&temperatureAdcChannels[temperatureAdcPosition]);

    if (channel & 8) // Reading channel 0-7 or 8-15?
        ADCSRB |= _BV(MUX5);
    else
        ADCSRB &= ~_BV(MUX5);

    ADMUX = (ADMUX & ~(0x1F)) | (channel & 7);
    ADCSRA |= _BV(ADIF) | _BV(ADSC); // Discard dummy result and start the first channel.

} // analogStart

//initialize watchdog
void HAL::WDT_Init(void) {
    // avr-libc emits the timed WDTCSR unlock sequence. Reset-only, not WDIE.
    // 1s nominal independent fallback, deliberately slower than the external
    // TPS3820 path (progress permission ~200ms + supervisor ~200ms nominal).
    // This is a research setting, not a guaranteed ordering or hard bound.
    wdt_enable(WDTO_1S);
}


// Watchdog support
void HAL::startWatchdog() {
    if(watchdogStarted) return;
    Com::printFLN(Com::tStartWatchdog);
    // external watchdog
    // A known recovery entry or interrupted heating session is not normal
    // continuation. At this point board identification and safe GPIO setup
    // have completed; no command has been admitted yet. MCUSR alone is
    // insufficient: the known Arduino bootloaders erase it.
    const uint32_t cookie=heaterResetCookie;
    const bool resetDuringHeat=cookie==heaterLiveCookie
        && !(heaterWatchdogResetCause&_BV(PORF));
    if(cookie==heaterRecoveryCookie || resetDuringHeat
        || (heaterWatchdogResetCause&_BV(WDRF))) {
        // The live cookie alone cannot distinguish a watchdog from another
        // reset. Only WDRF or the known watchdog recovery entry is evidence.
        ThermalEmergency::latchSystemFault(
            cookie==heaterRecoveryCookie || (heaterWatchdogResetCause&_BV(WDRF))
            ? ThermalEmergency::Cause::WatchdogReset
            : ThermalEmergency::Cause::InterruptedHeating);
        Printer::stopForThermalFault();
    }
    // One-shot retained marker. An unrecognized power cycle may latch once
    // if SRAM survives and MCUSR is lost; the next restart can clear it.
    // No stale target or duty is restored on any boot.
    heaterResetCookie=0;
    InterruptProtectedBlock lock;
    Gpio::Pin<WATCHDOG_PIN>::low();
    Gpio::Pin<WATCHDOG_PIN>::setOutput();
    beginWatchdogProgress();
    watchdogStarted=true;
    watchdogActive=true;
    pingWatchdog();
    HAL::WDT_Init();
} // startWatchdog

void HAL::stopWatchdog() {
    // Only pre-start boot may float WDI. A runtime stop must not disable
    // the external supervisor or feed the internal one.
    if(watchdogStarted) {
        InterruptProtectedBlock lock;
        watchdogActive=false;
        revokeAllHeaters();
        return;
    }
    watchdogActive = false;
                              // external watchdog
    Gpio::Pin<WATCHDOG_PIN>::low(); // Nibbels: In case you stop the watchdog it has to be set floating. thatwhy disable internal pullup as this will make the state like OUTPUT-high. This is not really needed as this function does not do anything when starting the arduino. rightnow at start it sets a pin to input which is already input.
    Gpio::Pin<WATCHDOG_PIN>::setInput();
} // stopWatchdog

// ================== Interrupt handling ======================
/** \brief Sets the timer 1 compare value to delay ticks.
This function sets the OCR1A compare counter to get the next interrupt
at delay ticks measured from the last interrupt. delay must be << 2^24 */
static inline __attribute__((always_inline)) uint16_t setTimer(uint16_t top, uint8_t serviceTicks = 0) {
    HAL::forbidInterrupts();
    // Linked #310 compare-tail bound: 128 cycles, including RETI.
    // Recheck the bound on each recovery image after every change.
    const uint16_t earliest = TCNT1 + 128U + serviceTicks;
    if (top < earliest) top = earliest;
    OCR1A = top;
    ZMotion::observeTopWrite();
    return top;
} // setTimer

// Reuse the legacy long-delay storage; positive means the next vector
// services a subevent and the nominal event still has this many ticks left.
volatile long __attribute__((used)) stepperWait = 0;

void HAL::discardMotionWaitLocked() {
    // The retired slot cannot own a future compare. No physical edge or
    // OCR/flag write here; the next Timer1 service chooses the live owner.
    stepperWait = 0;
}
#include "CompareDeadline.h"

inline __attribute__((always_inline)) void setMotionTimer(uint32_t delay, bool serviceContinuation = false) {
    // Fast ordinary intervals already offer frequent CMP opportunities.
    // Use the existing idle service cadence as the split boundary, not a
    // new motion rate/packing threshold. Idle explicitly uses this path.
    if (!serviceContinuation && delay < 3000U) {
        // A normal vector is admitted only with zero remainder. Avoid
        // redundant four-byte stores on every physical step. Retain the
        // whole delay if a sticky compare predates the new TOP.
        // Reserve two microseconds after the audited compare tail when
        // short slots saturate Timer1. Keep the requested TOP whenever
        // it already leaves that room. Slow slots and CMP continuations
        // retain their original deadline calculation.
        setTimer(uint16_t(delay), 32);
        if (TIFR1 & _BV(OCF1A))
            stepperWait = delay + 1U;
        return;
    }
    HAL::forbidInterrupts();
    const uint32_t correction = StepExecutor::correctionDeadline();
    const uint16_t first = CompareDeadline::firstTop(delay, correction);
    const uint16_t actual = setTimer(first);
    // Account the actual programmed TOP (including lateness clamp).
    // A sticky flag may refer to a preceding TOP; retain the whole wait.
    stepperWait = CompareDeadline::remaining(delay, actual, TIFR1 & _BV(OCF1A));
}

/** \brief Timer interrupt routine to drive the stepper motors.
*/
ISR(TIMER1_COMPA_vect) {
    // Higher-priority motion may be repeatedly admitted before Timer3.
    // Observe the same sticky hardware expiry before any motion work.
    expirePendingHeaterLease();
    // A terminal thermal stop is not a normal queue drain. No new STEP
    // output or queued control task, even if an old caller republishes work.
    if(Printer::printJob.emergencyLocked()) {
        cbi(TIMSK1,OCIE1A);
        return;
    }
    // Account before every possible OCR1A rewrite. The terminal thermal
    // guard above remains prior to motion accounting.
    ZMotion::accountCompare(OCR1A);
    // Mechanical block is also a motion fence. No stale queued, direct,
    // compensation or control task may run while the foreground unwinds.
    if (Printer::printJob.machineFaulted() && !(Printer::printJob.retreatActive() && PrintLine::mechanicalRetreatActive())) {
        stepperWait = 0;
        OCR1A = 3000;
        ZMotion::observeTopWrite();
        return;
    }
    uint32_t remaining = stepperWait;
    // A service-only compare may discard an unconsumed stationary
    // queue arm, or a cancelled direct arm before its first slot.
    // The existing normal dispatch retires the stopped direct request;
    // neither a moving direct boundary nor a fixed-rate scan is shortened.
    if (remaining && (Printer::printJob.stopBraking() || PrintLine::directMoveActive() || !Printer::pause.allowsQueueAdvance()) &&
        (StepExecutor::suspendQueuedEnergy() || StepExecutor::stoppedBeforeFirstDirectSlot())) {
        remaining=0;
        stepperWait=0;
    }
    cbi(TIMSK1, OCIE1A); // prevent retrigger; Timer1 owns the scheduler.
    OCR1A = 61000;
    ZMotion::observeTopWrite();

    // Timer1 is self-masked and the temporary TOP is committed.
    // Before any new motion transaction, offer one pending vector a
    // slot, even if the previous PWM and overflow services delayed RX.
    // Advance still wins priority. CLI is the first resumed instruction.
    asm volatile("sei\n\tnop\n\tcli" ::: "memory");

    // E may become pending during that one lower-priority handler.
    // Recheck the enabled compare before entering any motion work.
    // Only the still-pending E vector can win this second opening.
    asm volatile(
        "lds r0, %0\n\t"
        "sbrs r0, %1\n\t"
        "rjmp 1f\n\t"
        "sbis %2, %3\n\t"
        "rjmp 1f\n\t"
        "sei\n\t"
        "nop\n\t"
        "cli\n\t"
        "1:"
        :
        : "n" (_SFR_MEM_ADDR(EXTRUDER_TIMSK)), "I" (EXTRUDER_OCIE),
          "I" (_SFR_IO_ADDR(TIFR0)), "I" (OCF0A)
        : "r0", "memory");

    uint32_t delay = 3000U;
    if (remaining) {
        // A CMP continuation is still between motion transactions. Give
        // pending E/PWM/overflow/RX vectors bounded admission opportunities
        // before the correction, too: an earlier E-only gate can otherwise
        // leave a nearly full receive FIFO waiting through the Z transaction.
        // Timer1 is self-masked, its temporary TOP is committed, and the
        // final CLI precedes all correction work. Each RETI needs a resumed
        // instruction before another vector may be admitted.
        asm volatile("sei\n\tnop\n\tnop\n\tnop\n\tnop\n\tcli" ::: "memory");
        // A CMP subevent must never consume the nominal slot.
        StepExecutor::serviceCorrectionBetweenSlots();
        // CMP has finished its pulse and committed the position/clock.
        // Timer1 is still self-masked and the temporary TOP is live.
        // Three bounded admission points allow E, PWM and a waiting RX
        // to run in priority order. After each nested RETI a resumed NOP
        // permits another pending vector before the final CLI. Timer1
        // remains self-masked; no new motion transaction is open here.
        asm volatile("sei\n\tnop\n\tnop\n\tnop\n\tcli" ::: "memory");
        delay = remaining - 1U;
    } else {
        // The idle CMP transaction cannot publish a queue activation or
        // direct request. Decide the active motion owners before it, while
        // Timer1 is self-masked and interrupts are still closed.
        const bool directActive = PrintLine::directMoveActive();
        if (!Printer::printJob.machineFaulted() &&
            (Printer::printJob.stopBraking() || directActive || !Printer::pause.allowsQueueAdvance()) &&
            StepExecutor::queuedMotionMoving()) {
            // Pending direct/pause is not yet a physical owner: finish
            // the admitted boundary and brake the queue first.
            delay = StepExecutor::performQueueMove();
        } else if (directActive) {
            StepExecutor::suspendQueuedEnergy();
            delay = StepExecutor::performDirectMove();
        } else {
            bool cmpWait = false;
            if (!PrintLine::hasActiveQueuedMove()) {
                // The last queued segment can retire just before a pending
                // E service and a fresh Timer1 compare. PWM can then take
                // the entry opening while RX waits through the idle path.
                // With no active segment, TOP committed and Timer1 still
                // masked, allow two more selections before any Z pulse.
                // The resumed NOP covers the instruction after RETI.
                asm volatile("sei\n\tnop\n\tnop\n\tcli" ::: "memory");
                StepExecutor::stepSlowedZCompensation();
                // A byte can finish immediately after the opening above.
                // Do not join the complete Z transaction and compare tail
                // behind a simultaneous PWM match and Timer0 overflow.
                // The Z pulse is low, Timer1 is still self-masked and TOP
                // is temporary. Allow up to five selections (E, PWM, OVF
                // and two RX), then close before the next owner decision.
                asm volatile("sei\n\tnop\n\tnop\n\tnop\n\tnop\n\tnop\n\tcli" ::: "memory");
                cmpWait = StepExecutor::needCmpWait();
            }
            if (!cmpWait) {
                if (PrintLine::hasLines() && !Printer::printJob.stopBraking() && Printer::pause.allowsQueueAdvance())
                    delay = StepExecutor::performQueueMove();
                else {
                    StepExecutor::suspendQueuedEnergy();
                    Printer::extrusionOutput.onIdleTick();
                }
            }
        }
    }
    // One final compare commit for all nonterminal owners.
    setMotionTimer(delay, remaining != 0);
    sbi(TIMSK1, OCIE1A);
} // ISR(TIMER1_COMPA_vect)

// Heater and secondary fan PWM use the stock duty cycle resolution.
constexpr uint8_t heaterPwmStep = 2;
constexpr uint8_t heaterPwmMask = 0xFE;
constexpr uint8_t coolerPwmStep = 1;
constexpr uint8_t coolerPwmMask = 0xFF;
static_assert(PartFanControl::validCarrier(PART_FAN_DEFAULT_PWM_SPEED_DIVISOR), "Part fan carrier");
static_assert(PartFanControl::validRange(PART_FAN_PWM_MIN, PART_FAN_PWM_MAX), "Part fan range");

/**
* PART FAN CONFIGURATION
*/
namespace {
// Hotends, bed, board fan and part fan, in the existing PWM channel order.
volatile uint8_t requestedDuty[NUM_EXTRUDER + 3];
constexpr uint8_t boardFanChannel = NUM_EXTRUDER + 1;
constexpr uint8_t partFanChannel = NUM_EXTRUDER + 2;
uint8_t requestedFanSpeed = 0;
volatile uint16_t fanKickstart = 0;
volatile uint8_t fanDivisor = PART_FAN_DEFAULT_PWM_SPEED_DIVISOR; // 0 = PDM
volatile uint8_t fanPhase = 0, fanDividerTicks = 0;
uint8_t fanMaxDuty = PART_FAN_PWM_MAX;
uint8_t fanMinDuty = PART_FAN_PWM_MIN;
// Non-release candidate: /256, 16us/tick, nominal 200ms lease.
// Deadline and guard require full-system timing qualification.
constexpr uint16_t heaterLeaseDuration = 12500;
constexpr uint16_t heaterLeaseGuard = 4;
volatile bool heaterLeaseFailed = false;
volatile uint8_t heaterGrantProgress = 0;
static_assert(F_CPU == 16000000UL && NUM_EXTRUDER <= 2, "lease clock assumptions");
static_assert(OCIE3A == OCF3A && OCIE3B == OCF3B && OCIE3C == OCF3C
              && OCIE3B == OCIE3A+1 && OCIE3C == OCIE3A+2, "compare bit mapping");
// Callers validate the channel. Keep the compare-bit selection acyclic on AVR.
inline uint8_t leaseMask(uint8_t channel) {
    if(channel==0) return _BV(OCIE3A);
    if(channel==1) return _BV(OCIE3B);
#if NUM_EXTRUDER > 1
    if(channel==2) return _BV(OCIE3C);
#endif
    return 0;
}
inline uint16_t leaseDeadline(uint8_t channel) {
    switch (channel) { case 0: return OCR3A; case 1: return OCR3B; default: return OCR3C; }
}
inline void writeLeaseDeadline(uint8_t channel, uint16_t deadline) {
    switch (channel) { case 0: OCR3A=deadline; break; case 1: OCR3B=deadline; break; default: OCR3C=deadline; break; }
}
void beginHeaterLease() {
    InterruptProtectedBlock lock;
    TIMSK3=0;
    TCCR3B=0;
    TCCR3A=0;
    TCCR3C=0;
    TCNT3=0;
    OCR3A=OCR3B=OCR3C=0;
    TIFR3=_BV(OCF3A)|_BV(OCF3B)|_BV(OCF3C)|_BV(TOV3);
    TCCR3B=_BV(CS32);
    heaterLeaseReady=true;
}
// IRQs masked by caller. No serial, no float, no motion calls.
inline __attribute__((always_inline)) void cutExpiredHeaterLease() {
    heaterLeaseFailed=true;
    heaterGrantProgress=0;
#if X4_PIN > -1
    Gpio::Pin<X4_PIN>::low();
#endif
#if defined(X8_PIN) && X8_PIN > -1 && NUM_EXTRUDER > 1
    Gpio::Pin<X8_PIN>::low();
#endif
    Gpio::Pin<X10_PIN>::low();
    requestedDuty[0]=0;
    requestedDuty[1]=0;
#if NUM_EXTRUDER > 1
    requestedDuty[2]=0;
#endif
    TIMSK3=0;
}

// Share the identical failure body. Timer3 and larger handlers keep the
// out-of-line leaf; the small Advance ISR can inline the cold branch
// without saving every call-clobbered register on its normal path.
__attribute__((noinline)) void failHeaterLease() { cutExpiredHeaterLease(); }

// IRQs masked. An inactive channel can have a stale compare flag, so
// intersect the hardware flag with the *enabled* lease vector bits.
// Never acknowledge a pending flag or touch a deadline here; the same
// terminal all-off leaf handles both this path and the Timer3 vectors.
inline __attribute__((always_inline)) bool pendingHeaterExpiry() {
    constexpr uint8_t compareMask = _BV(OCIE3A) | _BV(OCIE3B)
#if NUM_EXTRUDER > 1
        | _BV(OCIE3C)
#endif
        ;
    return (TIFR3 & TIMSK3 & compareMask) != 0;
}
inline __attribute__((always_inline)) void expirePendingHeaterLease() {
    if (pendingHeaterExpiry()) failHeaterLease();
}

inline __attribute__((always_inline)) bool leaseWindowLive(uint16_t deadline,uint8_t mask,uint16_t now) {
    const uint16_t left=uint16_t(deadline-now);
    return left>heaterLeaseGuard && left<=heaterLeaseDuration && !(TIFR3 & mask);
}
bool leaseLive(uint8_t c,uint16_t now) {
    return leaseWindowLive(leaseDeadline(c),leaseMask(c),now);
}
// Fixed channels in the frame and clock-continuity checks avoid the variable
// register selection and bit shifts in the generic grant/renewal path.
template<uint8_t c>
inline __attribute__((always_inline)) bool fixedLeaseLive(uint16_t now) {
    static_assert(c<=NUM_EXTRUDER,"heater channel");
    return leaseWindowLive(leaseDeadline(c),leaseMask(c),now);
}
template<uint8_t c>
inline __attribute__((always_inline)) bool continuityChannel(uint16_t now) {
    return requestedDuty[c] && (TIMSK3&leaseMask(c)) && fixedLeaseLive<c>(now);
}
template<uint8_t c>
inline __attribute__((always_inline)) bool validActiveChannel(uint16_t now) {
    return !requestedDuty[c] || fixedLeaseLive<c>(now);
}
bool heaterClockContinuity() {
    if(!heaterLeaseReady || heaterLeaseFailed) return false;
    const uint16_t now=TCNT3;
    return continuityChannel<0>(now) || continuityChannel<1>(now)
#if NUM_EXTRUDER > 1
        || continuityChannel<2>(now)
#endif
        ;
}
bool checkHeaterLeases() {
    if (!heaterLeaseReady || heaterLeaseFailed) return false;
    const uint16_t now=TCNT3;
    if(validActiveChannel<0>(now) && validActiveChannel<1>(now)
#if NUM_EXTRUDER > 1
        && validActiveChannel<2>(now)
#endif
        ) return true;
    failHeaterLease();
    return false;
}
} // namespace

bool HAL::heaterLeaseFault() { return heaterLeaseFailed; }
// The regular thermal pass and autotune may complete in either order.
// Bit 7 is consumed once with the per-channel grant bits. Autotune cannot
// keep the watchdog alive on its own if the regular service is stalled.
constexpr uint8_t thermalPassComplete=0x80;
static void tryThermalWatchdogFeed(bool heatDemand,bool regularPass) {
    InterruptProtectedBlock lock;
    if(!watchdogActive || !heaterLeaseReady) return;
    checkHeaterLeases(); // expired demands are removed before considering feed
    if(regularPass) heaterGrantProgress |= thermalPassComplete;
    if(!(heaterGrantProgress&thermalPassComplete)) return;
    const uint8_t powered=(requestedDuty[0] ? _BV(0) : 0)
                         | (requestedDuty[1] ? _BV(1) : 0)
#if NUM_EXTRUDER > 1
                         | (requestedDuty[2] ? _BV(2) : 0)
#endif
                         ;
    if((heaterGrantProgress & powered)!=powered) return;
    const bool anyPower=powered!=0;
    if(Printer::isAnyTempsensorDefect()) {
        // Retain diagnostics only while the real completed thermal pass
        // demonstrates all software heater outputs off. Read GPIO, not
        // current: a failed-closed MOSFET/triac is outside this proof.
        if(!regularPass || anyPower || TIMSK3 || Gpio::Pin<X4_PIN>::read()
#if NUM_EXTRUDER > 1
            || Gpio::Pin<X8_PIN>::read()
#endif
            || Gpio::Pin<X10_PIN>::read())return;
    }
    // Do not resurrect a missed hardware progress deadline, even if a
    // delayed foreground pass now looks healthy. Both watchdogs must expire.
    if(!renewWatchdogProgress()) return;
    // Feed only after a complete foreground thermal pass and fresh grants
    // for all currently powered channels since the previous feed.
    // A latched all-off fault may retain diagnostics if progress is timely.
    heaterGrantProgress=0;
    if(heatDemand || anyPower) heaterResetCookie=heaterLiveCookie;
    else if(!heaterLeaseFailed && !Printer::heatingInhibited()) heaterResetCookie=0;
    wdt_reset();
}
void HAL::completeThermalWatchdogPass(bool heatDemand) {
    tryThermalWatchdogFeed(heatDemand,true);
}
void HAL::completeAutotuneWatchdogPass() {
    tryThermalWatchdogFeed(true,false);
}
ISR(TIMER3_COMPA_vect) { failHeaterLease(); }
ISR(TIMER3_COMPB_vect, ISR_ALIASOF(TIMER3_COMPA_vect));
#if NUM_EXTRUDER > 1
ISR(TIMER3_COMPC_vect, ISR_ALIASOF(TIMER3_COMPA_vect));
#endif

void HAL::resetPwmOutputs() {
    for (auto& duty : requestedDuty)
        duty = 0;
}

uint8_t HAL::outputDuty(uint8_t channel) { return requestedDuty[channel]; }
// Valid heater channel, IRQs masked by caller. Preserve the lease check
// even on zero duty: an expired peer must still latch the global fault.
static void revokeHeaterLocked(uint8_t channel) {
    const uint8_t compareBit=leaseMask(channel);
    const uint8_t grantBit=compareBit >> OCIE3A;
    checkHeaterLeases();
    // A pending decision made before this revoke cannot rearm the heater.
    if(heaterSampleState[channel]&SampleMatch)
        heaterSampleState[channel] &= uint8_t(~SampleFresh);
    heaterSampleState[channel] &= uint8_t(~(SampleReserved|SampleMatch|ReservationPrevious));
    TIMSK3 &= uint8_t(~compareBit);
    heaterGrantProgress &= uint8_t(~grantBit);

    // Revoke the requested duty and the active output together. The PWM
    // handler can only raise a heater at frame start, from requestedDuty.
    requestedDuty[channel] = 0;
    switch (channel) {
#if X4_PIN > -1
        case 0: Gpio::Pin<X4_PIN>::low(); break;
#endif
#if defined(X8_PIN) && X8_PIN > -1 && NUM_EXTRUDER > 1
        case 1: Gpio::Pin<X8_PIN>::low(); break;
#endif
        case NUM_EXTRUDER: Gpio::Pin<X10_PIN>::low(); break;
    }
}

void HAL::revokeAllHeaters() {
    InterruptProtectedBlock lock;
    // The fitted physical outputs are fixed, independent of controller
    // pointers. Retain the expiry check before each channel cancellation.
    revokeHeaterLocked(0);
    revokeHeaterLocked(1);
#if NUM_EXTRUDER > 1
    revokeHeaterLocked(2);
#endif
}

void HAL::setHeaterDuty(uint8_t channel, uint8_t duty
    , HeaterSample* sample
) {
    if (channel > NUM_EXTRUDER)
        return;
    if (!duty) {
        InterruptProtectedBlock lock;
        revokeHeaterLocked(channel);
        return;
    }
    const uint8_t compareBit=leaseMask(channel);
    const uint8_t grantBit=compareBit >> OCIE3A;
    InterruptProtectedBlock lock;
    const bool allowed=checkHeaterLeases();
    // No positive grant after the progress clock has expired, even if
    // an old heater deadline still happens to be live.
    if(!watchdogActive || !watchdogProgressLive()) { failHeaterLease(); return; }
    if (!allowed || Printer::heatingInhibited()) return;
    // No new grant from a diagnostic read, expired or consumed reservation.
    // Existing power can only survive until its previous deadline.
    if(!sample || !sample->consume(channel)) return;
    const bool active=requestedDuty[channel]!=0;
    const uint16_t now=TCNT3;
    if(active && !leaseLive(channel,now)) { failHeaterLease(); return; }
    writeLeaseDeadline(channel,uint16_t(now+heaterLeaseDuration));
    // W1C only while previously inactive.
    if(!active) TIFR3=compareBit;
    if(!leaseLive(channel,TCNT3)) { failHeaterLease(); return; }
    // Retain interruption evidence before publishing any positive duty.
    // This is diagnostic redundancy, not the sole reset protection.
    heaterResetCookie=heaterLiveCookie;
    heaterGrantProgress |= grantBit;
    requestedDuty[channel]=duty;
    TIMSK3 |= compareBit;
}
void HAL::setBoardFan(bool enabled) { requestedDuty[boardFanChannel] = enabled ? 255 : 0; }
uint8_t HAL::partFanSpeed() { return requestedFanSpeed; }
uint8_t HAL::partFanDivisor() { return fanDivisor; }
uint8_t HAL::partFanMinDuty() { return fanMinDuty; }
uint8_t HAL::partFanMaxDuty() { return fanMaxDuty; }

static uint8_t scaledPartFanDuty(uint8_t speed) {
    return PartFanControl::scale(speed, fanMinDuty, fanMaxDuty);
}

void HAL::setPartFanDutyRange(uint8_t minimum, uint8_t maximum) {
    // The settings owner validates both endpoints before publication.
    fanMinDuty = minimum;
    fanMaxDuty = maximum;
    requestedDuty[partFanChannel] = scaledPartFanDuty(requestedFanSpeed);
}

void HAL::setPartFanDivisor(uint8_t divisor) {
    if (fanDivisor == divisor) return;
    // The ISR interprets the phase byte differently in PWM and PDM.
    InterruptProtectedBlock lock;
    fanPhase = fanDividerTicks = 0;
    fanDivisor = divisor;
}

void HAL::setPartFanSpeed(uint8_t speed) {
    const bool starting = !requestedFanSpeed && speed;
    requestedFanSpeed = speed;
    const uint8_t duty = scaledPartFanDuty(speed);
    // Coherent publication of the demand, 16-bit start countdown and phase.
    InterruptProtectedBlock lock;
    if (starting || !speed) {
        fanPhase = fanDividerTicks = 0;
        fanKickstart = starting ? PartFanControl::KickTicks : 0;
    }
    requestedDuty[partFanChannel] = duty;
}

/**
This timer is called 3906 times per second. It is used to update pwm values for heater and some other frequent jobs.
*/
ISR(PWM_TIMER_VECTOR) {
    // Even if PWM wins priority over Timer3, never wait for the next
    // frame boundary to act on an already-expired armed lease.
    expirePendingHeaterLease();
    static uint8_t pwm_count_heater = 0;
    static uint8_t pwm_count_cooler = 0;
    static uint8_t pwm_pos_set[NUM_EXTRUDER + 2];
    PWM_OCR += 64;

    // Move the legacy nominal 16ms compensation/WDI event away from WDT.
    // Alternate 62/63 serviced compares: 125 * 256us = 32ms.
    // Coalescence/overload can delay this event; WDT reset is independent.
    static uint8_t compensationCountdown=62;
    static bool longCompensationPeriod=false;
    if(--compensationCountdown==0) {
        longCompensationPeriod=!longCompensationPeriod;
        compensationCountdown=longCompensationPeriod?63:62;
        compensationTick=true;
        pingWatchdog();
    }

    if (pwm_count_heater == 0) {
        // PWM timer starts before startWatchdog() during setup. There is
        // no heater demand then; do not latch a boot-time false fault.
        if(watchdogActive && !watchdogProgressLive()) failHeaterLease();
        // A failed/unavailable lease check cannot enter the rising-edge
        // block, even if a stale duty byte is unexpectedly nonzero.
        if (checkHeaterLeases()) {
#if X4_PIN > -1
        if ((pwm_pos_set[0] = (requestedDuty[0] & heaterPwmMask)) > 0)
            Gpio::Pin<X4_PIN>::high();
#endif // EXT0_HEATER_PIN>-1

#if defined(X8_PIN) && X8_PIN > -1 && NUM_EXTRUDER > 1
        if ((pwm_pos_set[1] = (requestedDuty[1] & heaterPwmMask)) > 0)
            Gpio::Pin<X8_PIN>::high();
#endif // defined(EXT1_HEATER_PIN) && EXT1_HEATER_PIN>-1 && NUM_EXTRUDER>1

        if ((pwm_pos_set[NUM_EXTRUDER] = (requestedDuty[NUM_EXTRUDER] & heaterPwmMask)) > 0)
            Gpio::Pin<X10_PIN>::high();
        } else {
            // The ordinary count-zero falling-edge tests below drive all
            // heaters LOW. Do not copy stale positive duty into this frame.
            pwm_pos_set[0] = 0;
#if NUM_EXTRUDER > 1
            pwm_pos_set[1] = 0;
#endif
            pwm_pos_set[NUM_EXTRUDER] = 0;
        }
    }

    if (pwm_count_cooler == 0) {
        HotendCoolers::beginPwmFrame();
#if FAN_BOARD_PIN > -1
        if ((pwm_pos_set[NUM_EXTRUDER + 1] = (requestedDuty[NUM_EXTRUDER + 1] & coolerPwmMask)) > 0)
            Gpio::Pin<FAN_BOARD_PIN>::high();
#endif // FAN_BOARD_PIN>-1
    }

#if X4_PIN > -1
    if (pwm_pos_set[0] == pwm_count_heater && pwm_pos_set[0] != heaterPwmMask)
        Gpio::Pin<X4_PIN>::low();
#endif // #if X4_PIN>-1

#if defined(X8_PIN) && X8_PIN > -1 && NUM_EXTRUDER > 1
    if (pwm_pos_set[1] == pwm_count_heater && pwm_pos_set[1] != heaterPwmMask)
        Gpio::Pin<X8_PIN>::low();
#endif // defined(EXT1_HEATER_PIN) && EXT1_HEATER_PIN>-1 && NUM_EXTRUDER>1

    HotendCoolers::applyOffEdges(pwm_count_cooler);

    if (pwm_pos_set[NUM_EXTRUDER] == pwm_count_heater && pwm_pos_set[NUM_EXTRUDER] != heaterPwmMask)
        Gpio::Pin<X10_PIN>::low();

#if FAN_BOARD_PIN > -1
    if (pwm_pos_set[NUM_EXTRUDER + 1] == pwm_count_cooler && pwm_pos_set[NUM_EXTRUDER + 1] != coolerPwmMask)
        Gpio::Pin<FAN_BOARD_PIN>::low();
#endif // #if FAN_BOARD_PIN>-1

    // run the heater PWM speed like we were used to:
    pwm_count_heater += heaterPwmStep;
    // run alle the secondary cooler PWM speed like we were used to:
    pwm_count_cooler += coolerPwmStep;

    /**
    PART FAN SPEED CONTROL
    */
    const uint8_t fanDuty = requestedDuty[partFanChannel];
    if (!fanDuty) {
        Gpio::Pin<X24_PIN>::low(); // stop wins even during a start pulse
    } else if (fanKickstart) {
        // At the last start tick, prepare the OFF portion of the first
        // ordinary PWM period (PDM starts with an empty accumulator).
        if (--fanKickstart == 0) fanPhase = fanDivisor ? fanDuty : 0;
        Gpio::Pin<X24_PIN>::high();
    } else if (fanDuty == 255) {
        Gpio::Pin<X24_PIN>::high();
    } else if (!fanDivisor) {
        const uint8_t previous = fanPhase;
        fanPhase = uint8_t(previous + fanDuty);
        Gpio::Pin<X24_PIN>::write(fanPhase < previous);
    } else if (!fanDividerTicks) {
        fanDividerTicks = fanDivisor - 1;
        Gpio::Pin<X24_PIN>::write(fanPhase++ < fanDuty);
    } else {
        --fanDividerTicks;
    }
    /**
    END PART FAN SPEED CONTROL
    */

    static int counter100Periodical = 0; // Approximate a 100ms timer :: blocks pingwatchdog s commandloop if not working
    counter100Periodical++;
    if (counter100Periodical == 196) // Halbe 100ms Zeit -> Ping 50ms
    {
        featureTick = true;
    } else if (counter100Periodical >= 391) //(int)(F_CPU/40960))
    {
        counter100Periodical = 0;
        temperatureTick = true;
        featureTick = true; // Volle 100ms Zeit -> Ping 50ms
    }


    static char counter10Periodical = 0; // Approximate a 10ms timer :: blocks pingwatchdog s commandloop if not working
    if (++counter10Periodical >= 39) {
        counter10Periodical = 0;
        scanTick = true;

    }

    serviceTemperatureAdc();

    if (pwm_count_heater & 4)
        uid.fastAction();

} // ISR(PWM_TIMER_VECTOR)

namespace {
constexpr uint8_t advanceCompareGuard = 2;

// Compute the full-width bookkeeping before sampling the 8-bit hardware
// counter. The shortest offset is two ticks; the linked sample/write/clear
// path still needs its own <64 CPU-cycle qualification.
inline uint8_t nextPhysicalEOffset(uint32_t& remaining) {
    return remaining ? PhysicalEClock::takeOffset(remaining) : advanceCompareGuard;
}

inline void schedulePhysicalECompare(uint32_t& remaining) {
    const uint8_t offset = nextPhysicalEOffset(remaining);
    EXTRUDER_OCR = TCNT0 + offset;
    TIFR0 = _BV(OCF0A);
}
} // namespace

void ExtrusionOutput::setStepInterval(uint32_t ticks) {
    InterruptProtectedBlock lock;
    if (stepInterval_ == ticks)
        return;
    stepInterval_ = ticks;
    // A changed calibration cannot inherit a shorter remaining wait.
    // Preparation was foreground-only; publish the integer atomically.
    resetClock();
    armTimer(pendingSteps_);
}

void ExtrusionOutput::startTimer(int16_t pending, uint8_t mask) {
    if (!pending || blocked() || !stepInterval_ ||
        heaterLeaseFailed || Printer::printJob.machineFaulted())
        return;

    const int8_t direction = pending > 0 ? 1 : -1;
    if (direction_ != direction && !canChangeDirection(pending))
        return;

    // OCIE0A is masked. Clear stale flags before testing whether the old
    // target is already equal or will be reached on the next timer tick.
    // In either case its natural match wakes the owner and the full
    // remaining cooldown is still due. Replacing that target could let
    // its delayed flag service a cooldown we had just subtracted.
    TIFR0 = _BV(OCF0A);
    const uint8_t counter = TCNT0;
    if (uint8_t(EXTRUDER_OCR - counter) > 1) {
        // The linked path must finish before the earliest possible old
        // or new equality (65 CPU cycles from this one counter sample).
        EXTRUDER_OCR = counter + nextPhysicalEOffset(cooldownRemaining_);
        TIFR0 = _BV(OCF0A);
    }
    EXTRUDER_TIMSK = mask | _BV(EXTRUDER_OCIE);
}

void ExtrusionOutput::stopTimer() {
    EXTRUDER_TIMSK &= ~_BV(EXTRUDER_OCIE);
}

void ExtrusionOutput::serviceTimerCompare() {
    // Lease expiry is latched before entering this method. Do not emit
    // another pulse while the foreground terminal transaction catches up.
    if (blocked() || heaterLeaseFailed || Printer::printJob.machineFaulted() || !stepInterval_) {
        resetClock();
        return;
    }
    if (cooldownRemaining_) {
        schedulePhysicalECompare(cooldownRemaining_);
        return;
    }

    const int16_t pending = pendingSteps();
    if (pending) {
        const int8_t direction = pending > 0 ? 1 : -1;
        if (direction_ == direction) {
            const int16_t remaining = pending - direction;
            Extruder::timedStep(pendingSteps_, remaining);
            // Even the last pulse owns its complete physical cooldown.
            // New debt during this wait must not pull the deadline forward.
            cooldownRemaining_ = stepInterval_;
            schedulePhysicalECompare(cooldownRemaining_);
            return;
        } else if (canChangeDirection(pending)) {
            Extruder::setDirection(direction > 0);
            direction_ = direction;
            cooldownRemaining_ = advanceDirectionDelay;
            schedulePhysicalECompare(cooldownRemaining_);
            return;
        }
    }
    // Only a completed cooldown may leave the compare masked and ready.
    stopTimer();
}

// Inline the direction path so the interrupt only saves the registers it uses.
ISR(EXTRUDER_TIMER_VECTOR, __attribute__((flatten))) {
    // Advance outranks PWM and Timer3. Do not rely on either gaining
    // admission during a stream of advance compares and resumed masks.
    if (pendingHeaterExpiry()) cutExpiredHeaterLease();
    Printer::extrusionOutput.serviceTimerCompare();
}

#if !defined X19_PIN || X19_PIN < 0
#error The case light pin must be defined in case the case light feature shall be used.
#endif //!defined CASE_LIGHT_PIN || CASE_LIGHT_PIN < 0
