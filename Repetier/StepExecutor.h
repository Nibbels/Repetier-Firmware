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

#ifndef STEP_EXECUTOR_H
#define STEP_EXECUTOR_H

#include <stdint.h>
#include "PreparedStepCadence.h"
#include "RampArithmetic.h"
#include "PreparedQueuedProfile.h"

class PrintLine;

class StepExecutor {
public:
    static constexpr uint16_t minimumStepIntervalTicks = 512;

    static float nominalFeedrate();
    static uint8_t stepsPerInterrupt();
    static void stepSlowedZCompensation();
    static bool needCmpWait();
#ifdef __AVR__
    static uint32_t correctionDeadline();
    static void serviceCorrectionBetweenSlots();
#endif
    static long performQueueMove();
    static long performDirectMove();
    static bool queuedMotionMoving();
    static bool suspendQueuedEnergy();

private:
    struct StepClock {
        uint32_t ticks = 0;
        uint32_t steps = 0;
        uint16_t peak = 0;
        uint8_t epochs = 0; // saturated count of 32-bit time wraps, not direct energy

        void start(uint16_t speed) {
            peak = speed;
            steps = 0;
            ticks = 0;
            epochs = 0;
        }
    };
    // Each live execution path owns its Bresenham phase. Suspended queued
    // motion keeps its phase while a direct jog runs.
    struct StepErrors {
        int32_t value[4];

        void start(int32_t primarySteps) {
            value[0] = value[1] = value[2] = primarySteps >> 1;
            value[3] = 0; // E starts at the original zero phase.
        }

        bool advance(uint8_t axis, int32_t delta) {
            return (value[axis] -= delta) < 0;
        }

        // Queued slots always account the nominal phase, even when a
        // physical limit suppresses the pulse. Only Timer1 owns this phase.
        // Normalize in registers and publish once; direct cancellation
        // retains the separate advance/account transaction.
        bool advanceQueued(uint8_t axis, int32_t delta, int32_t primarySteps) {
            int32_t next = value[axis] - delta;
            const bool pulse = next < 0;
            if (pulse)
                next += primarySteps;
            value[axis] = next;
            return pulse;
        }

        void account(uint8_t axis, int32_t primarySteps) {
            value[axis] += primarySteps;
        }
    };
    enum class DirectionOwner : int8_t { None, Direct = -1, Queued = 1 };
    static StepClock stepClocks[2];
    static StepErrors stepErrors[2];
    static DirectionOwner directionOwner;
    // Timer1-owned nominal periods. Keep suspended queue state intact.
    static volatile uint32_t stepIntervalTicks;
    static uint32_t guardedIntervalTicks;
    static uint16_t queuedRate;
    // Nonzero only after reserving a published, immutable, motor-ready successor.
    static uint32_t queuedExitEnergy;
    // Cached pressure target for the sole distance-domain queue clock.
    static uint16_t queuedCadencePeriod;
    static uint16_t queuedCadenceScale;
    static volatile int32_t queuedPrimarySteps;
    static int32_t directPrimarySteps;
    static volatile float nominalFeedrate_;

    static bool ensureMotorsReady(uint8_t requested);
    static bool enableSteppers(PrintLine& move);
    static void adjustDirections(PrintLine& move);
    static void updateAdvanceSteps(const PrintLine& move, uint16_t speed);

    // Ordinary direct moves reuse StepClock::ticks as armed energy and
    // peak as its floor root; only guarded moves use the time clock.
    static uint32_t armDirectStep(PrintLine& move);
    // Stop-to-stop queue qualification: reuse the queue clock
    // (ticks=armed energy, peak=floor root, steps=braking horizon),
    // and the former scale/rate cache. No new per-slot state.
    static void initializeQueuedPath(PrintLine& move);
    static uint32_t __attribute__((noinline,noclone)) startQueuedEnergy(PrintLine& move);
    static uint32_t __attribute__((noinline,noclone)) initializeQueuedEnergy(PrintLine& move, uint16_t entry);
    static PrintLine* readyQueuedSuccessor();
    static uint32_t __attribute__((noinline,noclone)) reserveQueuedExit(PrintLine& move);
    static uint32_t __attribute__((noinline,noclone)) finishQueuedSegment(PrintLine& move, uint16_t anchor);
    static uint32_t __attribute__((noinline,noclone)) armQueuedEnergy(PrintLine& move);
    static uint32_t __attribute__((noinline,noclone)) queuedNextBoundary(
        const PrintLine& move, uint16_t targetRate);
    static uint32_t __attribute__((noinline,noclone)) queuedRestPeriod(const PrintLine& move, uint16_t scale);
    static uint16_t nextStepSpeed(PrintLine& move, StepClock& clock, uint8_t pulses, uint32_t interval);
    // Compile the two execution paths separately; avoid runtime indexing and
    // branching on the fixed motion owner in the pulse loop.
    template<uint8_t forQueue>
    static long __attribute__((noinline)) performMove(PrintLine* move);
    static void finishMove(PrintLine& move, bool queued);
};

#endif
