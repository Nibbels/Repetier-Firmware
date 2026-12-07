#!/usr/bin/env python3
"""Exercise actual AVR clock arithmetic and GPIO logic with host MMIO stubs."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
IO = r"""
#pragma once
#include <stdint.h>
#define _BV(bit) (1 << (bit))
#define TOV0 0
#define PINA2 2
#define PINC7 7
extern uint8_t SREG;
void gpioWrite(uint8_t id, unsigned bits, bool set);
struct GpioRegister {
    uint8_t value, id;
    operator uint8_t() const { return value; }
    void operator=(unsigned bits) { value = bits; }
    void operator|=(unsigned bits) { gpioWrite(id, bits, true); value |= bits; }
    void operator&=(unsigned bits) { gpioWrite(id, bits, false); value &= bits; }
};
extern GpioRegister DDRA, DDRC, PORTA, PORTC;
GpioRegister& gpioRegister(uint16_t address);
#define _SFR_MEM8(address) gpioRegister(address)
extern uint8_t TIFR0;
struct Counter {
    uint8_t ticks = 0;
    bool wrapAfterRead = false;
    operator uint8_t() {
        const auto old = ticks;
        if (wrapAfterRead) {
            ticks = 0;
            TIFR0 |= _BV(TOV0);
            wrapAfterRead = false;
        }
        return old;
    }
};
extern Counter TCNT0;
"""
INTERRUPT = r"""
#pragma once
#include <avr/io.h>
#define ISR(vector) void vector()
#define TIMER0_OVF_vect clockOverflow
inline void cli() { SREG &= 0x7f; }
"""
ATOMIC = r"""
#pragma once
#include <avr/interrupt.h>
struct AtomicGuard {
    uint8_t saved = SREG;
    bool active = true;
    AtomicGuard() { cli(); }
    ~AtomicGuard() { SREG = saved; }
};
#define ATOMIC_RESTORESTATE ignored
#define ATOMIC_BLOCK(mode) for (AtomicGuard guard; guard.active; guard.active = false)
"""
DELAY = r"""
#pragma once
#include <stdint.h>
extern uint32_t loopIterations;
inline void _delay_loop_2(uint16_t count) {
    loopIterations += count ? uint32_t(count) : 65536UL;
}
"""
CLOCK = r"""
#include <cassert>
#include "AvrClock.cpp"
uint8_t SREG = 0x80, TIFR0 = 0;
Counter TCNT0;
uint32_t loopIterations = 0;

int main() {
    // All fractional phases and repeated carry, including millis rollover.
    for (uint32_t i = 1; i <= 125000; ++i) {
        clockOverflow();
        assert(millis() == i * 128 / 125);
        assert(micros() == i * 1024);
    }
    elapsedMs = UINT32_MAX;
    remainder = 124;
    const uint32_t before = uint32_t(uint64_t(UINT32_MAX)*1000 + 124*8);
    clockOverflow();
    assert(millis() == 1 && remainder == 2);
    assert(micros() == uint32_t(before+1024));
    // Seed valid clock phases directly from an independent 64-bit time
    // reference, including both 32-bit wraps and arbitrary high words.
    for (uint8_t state : {uint8_t(0), uint8_t(0x80)}) {
        SREG = state;
        for (uint64_t base : {uint64_t(0), uint64_t(1)<<22, uint64_t(4194304000ULL), uint64_t(1)<<32, uint64_t(9876543210ULL)}) {
            for (uint64_t i=base > 128 ? base-128 : 0; i<=base+128; ++i) {
                const uint64_t us=i*1024;
                elapsedMs=uint32_t(us/1000);
                remainder=uint8_t((us%1000)/8);
                TIFR0=0;
                for (unsigned tick=0;tick<256;++tick) {
                    TCNT0.ticks=uint8_t(tick);
                    assert(micros()==uint32_t(us+tick*4) && SREG==state);
                }
                TCNT0.wrapAfterRead=true;
                assert(micros()==uint32_t(us+1024) && SREG==state);
                TCNT0.ticks=255;
                assert(micros()==uint32_t(us+2044));
                assert(millis()==uint32_t(us/1000) && SREG==state);
                TIFR0=0;
                TCNT0.ticks=0;
                clockOverflow();
                assert(micros()==uint32_t(us+1024));
                assert(millis()==uint32_t((us+1024)/1000));
            }
        }
    }
    for (unsigned us : {0u, 1u, 10u, 150u, 320u, 5000u, 16383u, 16384u, 65535u}) {
        loopIterations = 0;
        delayMicroseconds(us);
        assert(loopIterations == 4UL * us);
    }
}
"""
GPIO = r"""
#include <cassert>
#include "ExtruderEnablePins.h"
GpioRegister DDRA{0,0}, DDRC{0,1}, PORTA{0,2}, PORTC{0,3};
GpioRegister& gpioRegister(uint16_t address) {
    switch(address) {
    case 0x21: return DDRA;
    case 0x22: return PORTA;
    case 0x27: return DDRC;
    case 0x28: return PORTC;
    default: assert(false); return DDRA;
    }
}
void gpioWrite(uint8_t id, unsigned bits, bool set) {
    // At the instant DDR is made output, its latch must already be inactive.
    if (id == 0) {
        assert(set && bits == 4 && bool(PORTA.value & 4) == !EXT0_ENABLE_ON);
    } else if (id == 1) {
        assert(set && bits == 128 && bool(PORTC.value & 128) == !EXT1_ENABLE_ON);
    }
}
int main() {
    for (unsigned d = 0; d < 256; ++d) {
        for (unsigned p = 0; p < 256; ++p) {
            DDRA = d; DDRC = d;
            PORTA = p; PORTC = p;
            ExtruderEnablePins::configure(0);
            ExtruderEnablePins::configure(1);
            ExtruderEnablePins::configure(2);
            const uint8_t ma = EXT0_ENABLE_PIN >= 0 ? 4 : 0;
            const uint8_t mc = NUM_EXTRUDER > 1 && EXT1_ENABLE_PIN >= 0 ? 128 : 0;
            assert(DDRA == (d | ma) && DDRC == (d | mc));
            assert(PORTA == ((p & ~ma) | (!EXT0_ENABLE_ON ? ma : 0)));
            assert(PORTC == ((p & ~mc) | (!EXT1_ENABLE_ON ? mc : 0)));
            for (bool enabled : {false, true}) {
                ExtruderEnablePins::write(0, enabled);
                ExtruderEnablePins::write(1, enabled);
                ExtruderEnablePins::write(2, enabled);
                assert(PORTA == ((p & ~ma) | (enabled == bool(EXT0_ENABLE_ON) ? ma : 0)));
                assert(PORTC == ((p & ~mc) | (enabled == bool(EXT1_ENABLE_ON) ? mc : 0)));
                assert(DDRA == (d | ma) && DDRC == (d | mc));
            }
        }
    }
}
"""

with TemporaryDirectory(prefix="rfx-native-primitives-") as directory:
    build = Path(directory)
    for name, contents in {"avr/io.h": IO, "avr/interrupt.h": INTERRUPT,
                           "util/atomic.h": ATOMIC, "util/delay_basic.h": DELAY}.items():
        target = build / name
        target.parent.mkdir(exist_ok=True)
        target.write_text(contents)
    def run(program, definitions):
        source = build / "test.cpp"
        executable = build / "test"
        source.write_text("#include <initializer_list>\n" + program)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=gnu++11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-I", str(build),
                        "-I", str(ROOT / "Repetier"), *definitions,
                        str(source), "-o", str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
    run(CLOCK, ["-DF_CPU=16000000UL"])
    for count in (1, 2):
        for on0 in (0, 1):
            for on1 in (0, 1):
                for pin0 in (-1, 24):
                    for pin1 in (-1, 30):
                        run(GPIO, ["-D__AVR_ATmega2560__", f"-DNUM_EXTRUDER={count}",
                                   f"-DEXT0_ENABLE_PIN={pin0}", f"-DEXT1_ENABLE_PIN={pin1}",
                                   f"-DEXT0_ENABLE_ON={on0}", f"-DEXT1_ENABLE_ON={on1}"])
