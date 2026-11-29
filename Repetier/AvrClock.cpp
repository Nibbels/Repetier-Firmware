#include "AvrClock.h"
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include <util/delay_basic.h>
#include <stdint.h>

static_assert(F_CPU == 16000000UL, "RF clock assumes 16 MHz");

namespace {
// Timer0 /64: 4 us per count, 1024 us per overflow.
// Store the sub-millisecond remainder in units of 8 us (0..124).
volatile uint32_t elapsedMs;
volatile uint32_t overflows;
uint8_t remainder;
}

ISR(TIMER0_OVF_vect) {
    ++overflows;
    uint32_t ms = elapsedMs + 1;
    uint8_t f = remainder + 3;
    if (f >= 125) {
        f -= 125;
        ++ms;
    }
    remainder = f;
    elapsedMs = ms;
}

unsigned long millis() {
    uint32_t result;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        result = elapsedMs;
    }
    return result;
}

unsigned long micros() {
    uint32_t count;
    uint8_t ticks;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        count = overflows;
        ticks = TCNT0;
        if (TIFR0 & _BV(TOV0)) {
            // Resample after seeing the pending flag. This covers a wrap
            // between the first counter read and flag read, including 255.
            // More than one unserviced overflow cannot be reconstructed.
            ++count;
            ticks = TCNT0;
        }
    }
    // Assemble the tick counter first. AVR GCC7 can implement the byte
    // shift with register moves, instead of a ten-iteration 32-bit shift.
    return uint32_t(((count << 8) | ticks) << 2);
}

void delay(unsigned long milliseconds) {
    uint32_t start = micros();
    while (milliseconds) {
        if (uint32_t(micros() - start) >= 1000) {
            start += 1000;
            --milliseconds;
        }
    }
}

void delayMicroseconds(unsigned int microseconds) {
    // AVR-libc's 16-bit delay loop consumes four cycles per iteration
    // except the final branch. At 16 MHz four iterations are one us.
    // Split large requests instead of overflowing the loop count.
    // Setup/call overhead covers the final one-cycle-short branch.
    while (microseconds > 16383) {
        _delay_loop_2(65532);
        microseconds -= 16383;
    }
    if (microseconds)
        _delay_loop_2(uint16_t(microseconds << 2));
}
