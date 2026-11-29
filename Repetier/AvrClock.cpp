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
volatile uint8_t remainder;
}

ISR(TIMER0_OVF_vect) {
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
    uint32_t ms;
    uint8_t fraction, ticks;
    bool pending;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        ms = elapsedMs;
        fraction = remainder;
        ticks = TCNT0;
        pending = TIFR0 & _BV(TOV0);
        if (pending) {
            // Resample after seeing the pending flag. This covers a wrap
            // between the first counter read and flag read, including 255.
            // More than one unserviced overflow cannot be reconstructed.
            ticks = TCNT0;
        }
    }
    // Move work from the always-active overflow ISR to this rare foreground
    // query. Each serviced overflow preserves ms*1000 + fraction*8 modulo
    // 2^32, including millis rollover. Add hardware ticks and at most one
    // pending overflow. No separate overflow count is needed.
    const uint16_t extra = uint16_t(fraction) * 8u + uint16_t(ticks) * 4u
                         + (pending ? 1024u : 0u);
    return uint32_t(ms * uint32_t(1000) + extra);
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
