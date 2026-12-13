#pragma once

// Task0043 host-only physical E owner fixture. Caller defines the lock stub.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>

#include "../research/task0043/PulseObservation.h"

#define INLINE inline
#define _BV(bit) (1U << (bit))
constexpr uint8_t EXTRUDER_OCIE = 1, OCF0A = 1, otherTimer0Interrupts = 0x05;
#define EXT0_STEP_PIN 0
#define EXT1_STEP_PIN 1
uint8_t EXTRUDER_TIMSK = otherTimer0Interrupts, EXTRUDER_OCR = 0, TCNT0 = 0;
struct Timer0Flags {
    uint8_t pending = 0;
    void operator=(uint8_t clear) { pending &= ~clear; }
} TIFR0;
#include "ExtrusionOutput.h"
#include "PhysicalEClock.h"

struct Printer { static bool injectedFault; struct Job {bool machineFaulted()const{return injectedFault;}};static Job printJob; };
bool Printer::injectedFault = false;
Printer::Job Printer::printJob;
static bool heaterLeaseFailed = false;
static uint32_t edges = 0, reverseEdges = 0, pinEdges[2]{};
static bool forward = true;
static uint64_t trace = UINT64_C(14695981039346656037);

void mix(uint32_t x) {
    // Byte-wise trace digest, in addition to the direct oracle assertions.
    for (unsigned i = 0; i < 4; ++i) {
        trace = (trace ^ uint8_t(x)) * UINT64_C(1099511628211);
        x >>= 8;
    }
}

void physicalPulse(uint8_t pin, volatile int16_t& pending, int16_t remaining) {
    assert(pin < 2);
    assert(pending - remaining == (forward ? 1 : -1));
    ++edges;
    ++pinEdges[pin];
    if (!forward) ++reverseEdges;
    mix(pin);
    mix(forward);
    pending = remaining;
}
// Model the GPIO template at the physical pin-write boundary, not the AVR
// instruction sequence or pulse width.
struct HAL {
    template<int PinNumber>
    static void stepWithCount(volatile int16_t& pending, int16_t remaining) {
        physicalPulse(PinNumber, pending, remaining);
    }
};

struct Extruder {
    static Extruder* current;
    uint8_t id = 0;
    static void setDirection(uint8_t dir) {
        // The real dual-tool direction writer has no pin write for an invalid
        // tool ID. Its pulse writer below is extracted, not reimplemented.
        if (NUM_EXTRUDER == 1 || current->id < NUM_EXTRUDER)
            forward = dir != 0;
    }
#include "timed-step.inc"
};
Extruder tool;
Extruder* Extruder::current = &tool;

// Actual clock/owner functions, without the vector wrapper and thermal lease
// preamble. The fixture injects the already-latched lease state.
#include "physical-e-owner.inc"

using SenseOffsetResearch::PulseSnapshot;
using SenseOffsetResearch::TimedPulseSnapshot;
using SenseOffsetResearch::PulseInterval;
using SenseOffsetResearch::forwardPulseInterval;

static unsigned visits = 0;
static ExtrusionOutput output;

bool armed() {
    assert((EXTRUDER_TIMSK & ~_BV(EXTRUDER_OCIE)) == otherTimer0Interrupts);
    return (EXTRUDER_TIMSK & _BV(EXTRUDER_OCIE)) != 0;
}

void fire() {
    assert(armed());
    TCNT0 = EXTRUDER_OCR;
    TIFR0.pending &= ~_BV(OCF0A);
    output.serviceTimerCompare();
    ++visits;
    mix(edges);
    mix(reverseEdges);
    mix(uint16_t(output.pendingSteps()));
    mix(TCNT0);
    mix(EXTRUDER_OCR);
    mix(EXTRUDER_TIMSK);
    mix(TIFR0.pending);
}

void settle() {
    unsigned n = 0;
    while (armed()) {
        assert(++n < 500);
        fire();
    }
}

void two(int8_t direction) {
    // Two admitted steps, not an assertion about the real planner's rate.
    assert(output.canAcceptBaseSteps(direction > 0));
    output.addSteps(2 * direction);
    settle();
    assert(output.pendingSteps() == 0);
}

#ifdef E_OBSERVATION_CANDIDATE
PulseSnapshot snap() {
    InterruptProtectedBlock lock;
    const auto s = output.takePulseSnapshotLocked();
    assert(s.count == uint16_t(edges)); // independent pin-write oracle
    return s;
}
#endif

