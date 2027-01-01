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
#include "ScanProbe.h"
#include "StepExecutor.h"
#include "ExactQueuedPeriod.h"

static_assert(X_AXIS == 0 && Y_AXIS == 1 && Z_AXIS == 2 && E_AXIS == 3,
              "StepErrors initialization requires the established axis order");
// The maximum rest-to-rest wait of the distance kernel, including the
// 5% pressure factor at one requested step/s, fits the signed timer API.
static_assert(31250ULL * DigitCompensation::maximumIntervalScale <= INT32_MAX,
              "reduced rest wait fits signed timer return");
StepExecutor::StepClock StepExecutor::stepClocks[2];
StepExecutor::StepErrors StepExecutor::stepErrors[2];
StepExecutor::DirectionOwner StepExecutor::directionOwner = DirectionOwner::None;
volatile uint32_t StepExecutor::stepIntervalTicks = 10000;
uint32_t StepExecutor::guardedIntervalTicks = 10000;
#ifdef __AVR__
uint16_t StepExecutor::guardedPhaseFloor = UINT16_MAX;
#endif
uint16_t StepExecutor::queuedRate = 0;
uint32_t StepExecutor::queuedExitEnergy = 0;
uint16_t StepExecutor::queuedCadencePeriod = 0;
uint16_t StepExecutor::queuedCadenceScale = 0;

volatile int32_t StepExecutor::queuedPrimarySteps;
int32_t StepExecutor::directPrimarySteps;
volatile float StepExecutor::nominalFeedrate_ = 0;

float StepExecutor::nominalFeedrate() {
    InterruptProtectedBlock lock;
    return nominalFeedrate_;
}

static inline bool hasQueuedOvertravel() {
    return Printer::xyMotion.hasQueuedOvertravel() || Printer::zMotion.hasQueuedOvertravel();
}

MotorWake motorWake;
static_assert(MotorWake::settleTicks >= stepperEnableDelayMs + 2, "retain physical wake margin");

bool StepExecutor::ensureMotorsReady(uint8_t requested) {
    // All readiness and enable transitions use the same short IRQ
    // transaction. No delay or nested service while the lock is held.
    InterruptProtectedBlock wakeLock;
    if (Printer::printJob.machineFaulted())
        return false;
    if (motorWake.readyFor(requested))
        return true;
    const uint8_t newly = motorWake.newChannels(requested);
    if (newly) {
        Printer::unmarkAllSteppersDisabled();
        if (newly & 1) Printer::assertXStepper();
        if (newly & 2) Printer::assertYStepper();
        if (newly & 4) Printer::assertZStepper();
        if (newly & 0x18) Extruder::assertEnable();
        motorWake.afterAsserted(newly, HAL::timeInMilliseconds());
        return false;
    }
    motorWake.service(HAL::timeInMilliseconds());
    return motorWake.readyFor(requested);
}

inline bool StepExecutor::enableSteppers(PrintLine& move) {
    uint8_t requested = (move.isXMove() ? 1 : 0)
        | (move.isYMove() ? 2 : 0) | (move.isZMove() ? 4 : 0);
    // Only the two fitted extruder channels exist. Do not generate a
    // variable-count shift while entering from the closed Timer1 path.
    static_assert(NUM_EXTRUDER == 1 || NUM_EXTRUDER == 2, "fitted motor wake channels");
    // A positive host extrusion can round to zero for several segments.
    // Wake its tool before entering a chain that can use a later E step
    // as braking distance. The Bresenham mask still drives base pulses.
    const uint8_t printing=FLAG_JOIN_HOST | FLAG_JOIN_EXTRUDING;
    const bool drivesExtruder = move.isEMove() || move.stepProfile.advanceL ||
        (move.joinFlags & printing)==printing;
    if (drivesExtruder) {
        const uint8_t id = Extruder::current->id;
        if (id >= NUM_EXTRUDER)
            return false;
        requested |= id == 0 ? 8U : 16U;
    }
    if (!ensureMotorsReady(requested))
        return false;
    if (drivesExtruder) {
        InterruptProtectedBlock lock;
        if (Printer::printJob.machineFaulted())
            return false;
        Printer::extrusionOutput.allow(ExtrusionOutput::Inhibit::MotorsDisabled);
    }
    return true;
}

inline void StepExecutor::adjustDirections(PrintLine& move) {
    if (Printer::printJob.machineFaulted()) {
        // do not enable anything in case everything is blocked
        return;
    }

    if (move.isXMove()) {
        Printer::setXDirection(move.isXPositiveMove());
    }
    if (move.isYMove()) {
        Printer::setYDirection(move.isYPositiveMove());
    }
    // E direction belongs exclusively to the Timer0 ExtrusionOutput owner.
}

inline void StepExecutor::updateAdvanceSteps(const PrintLine& move, uint16_t speed) {
    if (!Printer::extrusionOutput.advanceEnabled() || Printer::extrusionOutput.blocked())
        return;

    // Host gain <= 32768 with speed <= 31250, integer/direct gain <= 16384.
    // Both products fit uint32_t and the extracted lead is at most 16383.
    const uint32_t lead = uint32_t(speed) * uint16_t(move.stepProfile.advanceL);
    HAL::forbidInterrupts();
    // A nested terminal or pressure IRQ may have inhibited E since the
    // unlocked calculation began. Never republish lead after inhibition.
    if (!Printer::extrusionOutput.blocked() && !Printer::printJob.machineFaulted() &&
        !HAL::heaterLeaseFault())
        Printer::extrusionOutput.trackLead(lead);
    HAL::allowInterrupts();
}

void StepExecutor::stepSlowedZCompensation() {
    if (Printer::printJob.machineFaulted() || Printer::zMotion.scanInProgress()) {
        return;
    }

    if (!motorWake.readyFor(4)) {
        if (!Printer::isAxisHomed(Z_AXIS) || !Printer::zMotion.correctionCanMove()
            || !ensureMotorsReady(4))
            return;
    }
    // Time and ramp eligibility now live in the sole physical Z owner.
    // No work/callback credits and no catch-up burst on a late service.
    if (Printer::zMotion.stepCorrection())
        ZMotion::finishPulse();
}

#ifdef __AVR__
// Only the existing idle and queued XY-only correction owners may get
// an earlier compare. Direct/scan and nominal Z keep their own deadlines.
static bool cmpBetweenSlotsAllowed(PrintLine* move) {
    if (Printer::printJob.machineFaulted() || Printer::zMotion.scanInProgress() || PrintLine::directMoveActive())
        return false;
    return !move || (Printer::pause.allowsQueueAdvance() && move->isXOrYMove() && !move->isZMove());
}
uint32_t __attribute__((noinline)) StepExecutor::correctionDeadline() {
    // setMotionTimer holds the IRQ lock. A settled correction cannot
    // request an earlier compare, independent of the current path.
    if (Printer::zMotion.correctionSettledLocked()) return 0;
    if (!cmpBetweenSlotsAllowed(PrintLine::queue.active()) || !motorWake.readyFor(4))
        return 0;
    return Printer::zMotion.correctionRetryAt();
}
void StepExecutor::serviceCorrectionBetweenSlots() {
    if (cmpBetweenSlotsAllowed(PrintLine::queue.active()) && motorWake.readyFor(4))
        stepSlowedZCompensation();
}
#endif

bool StepExecutor::needCmpWait() {
    if (Printer::printJob.machineFaulted() || Printer::zMotion.scanInProgress()) {
        return false;
    }

    if (!motorWake.readyFor(4) && !Printer::isAxisHomed(Z_AXIS))
        return false;
    return Printer::zMotion.correctionDelaysQueue();
}

// IRQ exclusion makes the signed16 snapshot coherent. While Timer1 owns
// the transaction, Timer0 can only reduce non-Advance nominal debt.
static inline bool pendingNominalExtrusionLocked() {
    return Printer::extrusionOutput.nominalDebtLocked() && !Printer::extrusionOutput.blocked();
}
static inline bool pendingNominalExtrusion() {
    InterruptProtectedBlock lock;
    return pendingNominalExtrusionLocked();
}

/**
  Processes the moves from the queue and moves the stepper motors one step. If the last step is reached, the next movement from the queue is started.
  The function must be called from a timer loop. It returns the time for the next call. */
long StepExecutor::performQueueMove() {
    auto& queue = PrintLine::queue;
    PrintLine* move = queue.active();
    if (move == nullptr) {
        if (!queue.count()) {
            HAL::forbidInterrupts();
            return 1000;
        }

        move = queue.activateFront();

        switch (move->queueTaskId()) {
        case QueueTask::None: {
            break;
        }

        case QueueTask::Pause: {
            queue.retireFront();
            Printer::pause.request(PrintPause::Destination::InPlace);
            return 1000;
        }

        case QueueTask::PauseAndPark: {
            queue.retireFront();
            Printer::pause.request(PrintPause::Destination::Park);
            return 1000;
        }

        default: {
            // this is an unknown task - we should never end up here
            queue.retireFront();
            return 1000;
        }
        }

        // A blocked slot must never arm a step.
        if (move->isBlocked()) {
            queue.releaseFront();
            return 2000;
        }
        HAL::allowInterrupts();

        if (move->isWarmUp()) {
            // This is a warmup move to initalize the path planner correctly. Just waste
            // a bit of time to get the planning up to date.
            if (queue.count() <= move->getWaitForXLinesFilled()) {
                queue.releaseFront();
                return 2000;
            }

            queue.retireFront();
            return MoveQueue::warmupDelayTicks; // allow lookahead to fill
        }

        if (!enableSteppers(*move)) {
            HAL::forbidInterrupts();
            queue.releaseFront(); // still not executing; lookahead may replan
            return 2000;
        }
        initializeQueuedPath(*move);
        return startQueuedEnergy(*move);
    }

    // The final admitted logical slot may have published E pulses which
    // still belong to this queue entry. Do not re-arm an exhausted profile
    // after pause/direct ownership changes; finish only after physical E.
    if (move->stepsRemaining<=0 || move->isNoMove()) {
        // No pulse or queue update is open. Timer1 is self-masked with
        // a temporary TOP. Let E, PWM and RX run around the locked debt
        // snapshot and on return. A 1000-tick poll could preempt RX again
        // after PWM and overflow. Space these retries by two wire bytes
        // at 250 kbaud. The first wait after the last slot is unchanged.
        HAL::allowInterrupts();
        if (pendingNominalExtrusion()) return 1280;
        // Anchor at observed completion. Protect the shared AVR latch.
        uint16_t anchor=0;
#ifdef __AVR__
        HAL::forbidInterrupts();
        anchor=TCNT1;
#endif
        HAL::allowInterrupts();
        return finishQueuedSegment(*move,anchor);
    }
    auto& clock=stepClocks[FOR_QUEUE];
    if (clock.epochs==2 || directionOwner!=DirectionOwner::Queued) {
        directionOwner=DirectionOwner::Queued;
        nominalFeedrate_=move->fullSpeed;
        adjustDirections(*move);
        HAL::allowInterrupts();
        return startQueuedEnergy(*move);
    }

    return performMove<FOR_QUEUE>(move);
} // performQueueMove

// A pause/direct-owner admission invalidates an armed queue boundary,
// but never its already completed Bresenham/position prefix. On resume
// the candidate re-arms from rest rather than consuming the stale arm.
// Only Timer1 writes the clock. A direct-owned wait is not cancelled.
bool StepExecutor::queuedMotionMoving() {
    // Foreground and Timer1 may query this; only Timer1 publishes the
    // completed boundary. Never sample a torn 16-bit rate.
    InterruptProtectedBlock lock;
    return PrintLine::queue.active() && directionOwner==DirectionOwner::Queued && queuedRate;
}

bool StepExecutor::suspendQueuedEnergy() {
    const auto* move=PrintLine::queue.active();
    // A pending pause/direct request cannot discard a moving boundary.
    // If already stationary, discard only the next unconsumed arm.
    // This can run before OCIE1A is excluded; do not admit IRQs here.
    if (!move || directionOwner!=DirectionOwner::Queued || queuedRate) return false;
    Printer::senseOffsetControl.revokeObservationLocked();
    auto& clock=stepClocks[FOR_QUEUE];
    if (!clock.epochs) clock.epochs=2;
    return true;
}

// Called only by Timer1 with interrupts closed during a split wait.
// A cancelled, never-consumed first direct arm owns no physical step.
// Moving boundaries and the fixed-rate scan owner retain their wait.
bool StepExecutor::stoppedBeforeFirstDirectSlot() {
    const auto& direct=PrintLine::direct;
    return directionOwner==DirectionOwner::Direct &&
        PrintLine::directStopping(direct.task) &&
        !(direct.flags & FLAG_SCAN_PATH) && !stepClocks[FOR_DIRECT].steps;
}

// Every caller has a fixed XY axis and motion owner. Retain the shared
// semantics, but propagate those constants through masks and array indices
// instead of doing variable shifts and pointer multiplication per limit hit.
template <int8_t limitDirection>
static inline __attribute__((always_inline)) bool canStepAtXYLimit(uint8_t axis, PrintLine* move, uint8_t forQueue) {
    auto& xy = Printer::xyMotion;
    const bool towardLimit = limitDirection > 0 ? move->isPositiveMoveOfAxis(axis) : move->isNegativeMoveOfAxis(axis);
    if (forQueue) {
        InterruptProtectedBlock lock;
        Printer::senseOffsetControl.revokeObservationLocked();
    }
    if (!towardLimit)
        return !forQueue || !xy.repayQueuedOvertravel(axis, -limitDirection);

    if (move->isAbortAtEndstops()) {
        move->setMoveOfAxisFinished(axis);
        if (forQueue)
            xy.clearQueuedOvertravel(axis);
        else
            Printer::stopDirectAxis(axis);
    } else {
        xy.recordSkippedStep(axis, limitDirection);
    }
    return false;
}

template <uint8_t axis, uint8_t forQueue>
static inline __attribute__((always_inline)) bool canStepXY(PrintLine* move) {
    static_assert(axis == X_AXIS || axis == Y_AXIS, "XY limit check requires X or Y");
    if (Printer::isXYMaxEndstopHitLocked(axis)) {
        // The software maximum may disagree with the physical minimum
        // before homing. Never let it mask a contact in the travel direction.
        if (move->isNegativeMoveOfAxis(axis) && Printer::isMinEndstopHit(axis))
            return canStepAtXYLimit<-1>(axis, move, forQueue);
        return canStepAtXYLimit<1>(axis, move, forQueue);
    }
    if (Printer::isMinEndstopHit(axis))
        return canStepAtXYLimit<-1>(axis, move, forQueue);

    auto& xy = Printer::xyMotion;
    // A returning queue move still accounts for skipped steps when the switch opens.
    if (forQueue && xy.queuedOvertravel(axis)) {
        {
            InterruptProtectedBlock lock;
            Printer::senseOffsetControl.revokeObservationLocked();
        }
        if (move->isNegativeMoveOfAxis(axis))
            return !xy.repayQueuedOvertravel(axis, -1);
        if (move->isPositiveMoveOfAxis(axis))
            return !xy.repayQueuedOvertravel(axis, 1);
    }
    return true;
}

#ifdef __AVR__
// The only caller is M3028's single-axis guarded slot. No CMP or queue
// can emit a pulse during this reservation. Use the same exact edge
// gate as guarded Z, and preserve the ordinary XY directional limits.
template<uint8_t axis>
static inline uint32_t guardedXYStep(PrintLine* move,int8_t direction,uint16_t period) {
    const uint32_t earliest=ZMotion::prepareGuardedEdge(period);
    asm volatile("" : : "r"(earliest) : "memory");
    const bool allowed=canStepXY<axis,FOR_DIRECT>(move);
    HAL::forbidInterrupts();
    if (!allowed) return 0;
    if (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked() || !Printer::isAxisHomed(axis)) {
        move->setMoveOfAxisFinished(axis);
        Printer::stopDirectAxis(axis);
        return 0;
    }
    const uint32_t retry=axis==X_AXIS
        ? ZMotion::guardedRise(&Gpio::Pin<X_STEP_PIN>::outputRegister(),Gpio::Pin<X_STEP_PIN>::mask,period,earliest)
        : ZMotion::guardedRise(&Gpio::Pin<Y_STEP_PIN>::outputRegister(),Gpio::Pin<Y_STEP_PIN>::mask,period,earliest);
    if (!retry) Printer::xyMotion.recordMotorStep(axis,direction);
    return retry;
}
#endif

/**
  Processes the one-and-only direct move and moves the stepper motors one step.
  The function must be called from a timer loop. It returns the time for the next call. */
long StepExecutor::performDirectMove() {
    auto& direct = PrintLine::direct;
    if (direct.task==DIRECT_PREPARED_CANCELLED) {
        HAL::allowInterrupts();
        finishMove(direct,false);
        return 1000;
    }
    if (PrintLine::directMovePreparing(direct.task)) {
        return 2000;
    }
    if (direct.task == DIRECT_PREPARED_STOPPABLE || direct.task == DIRECT_PREPARED) {
        // Cancellation is also a startup gate. A guarded request can lose
        // its reference or command admission while waiting for motor wake.
        // Never energize a stale request just to cancel it at the next pulse.
        const bool guardedStartup = direct.flags & FLAG_GUARDED_STOP_MASK;
        const bool scanStartup = direct.flags & FLAG_SCAN_PATH;
        if (!scanStartup && !direct.directProfile.valid) {
            HAL::allowInterrupts();
            finishMove(direct,false);
            return 1000;
        }
        if (!(direct.flags & FLAG_SCAN_PATH) &&
            (Printer::printJob.machineFaulted() || (guardedStartup &&
             (Printer::printJob.commandsBlocked() || !Printer::isAxisHomed(direct.primaryAxis) ||
              Printer::zMotion.compensationEnabled() || !Printer::zMotion.correctionCleared())))) {
            finishMove(direct, false);
            return 1000;
        }
        if (direct.flags & FLAG_SCAN_PATH) {
            // Scan/retreat may never wake a motor. A pending ordinary wake
            // is not a settled driver, even though its pin is already high.
            if (!Printer::zStepperEnabled()) {
                finishMove(direct, false);
                return 1000;
            }
        } else {
            if (!enableSteppers(direct))
                return 2000;
            adjustDirections(direct);
        }
        direct.task = (direct.task == DIRECT_PREPARED_STOPPABLE ? DIRECT_RUNNING_STOPPABLE : DIRECT_RUNNING);
        Printer::senseOffsetControl.revokeObservationLocked();
        directionOwner = DirectionOwner::Direct;

        // Publish the phase and the multibyte feedrate coherently; the
        // remaining clock/error initialization is exclusively Timer1-owned.
        nominalFeedrate_ = direct.fullSpeed;
        if (!guardedStartup) HAL::allowInterrupts();
        directPrimarySteps = direct.delta[direct.primaryAxis];
        stepErrors[FOR_DIRECT].start(directPrimarySteps);
        stepClocks[FOR_DIRECT].start(direct.stepProfile.vStart);
        if (scanStartup) {
            // Fixed scan rate was prepared outside the publication mask.
            HAL::allowInterrupts();
            const uint32_t interval = direct.directProfile.plateauTicks;
            asm volatile("" : : "g"(interval) : "memory");
            HAL::forbidInterrupts();
            guardedIntervalTicks = interval < minimumStepIntervalTicks ? minimumStepIntervalTicks : interval;
            updateAdvanceSteps(direct, direct.stepProfile.vStart);
            return guardedIntervalTicks >> 1;
        }

        auto& clock=stepClocks[FOR_DIRECT];
        clock.ticks=uint32_t(clock.peak)*clock.peak;
        HAL::allowInterrupts();
        const uint32_t delay=armDirectStep(direct);
        if (!delay) {
            finishMove(direct,false);
            return 1000;
        }
        if (guardedStartup) {
            guardedIntervalTicks=delay;
#ifdef __AVR__
            guardedPhaseFloor=UINT16_MAX;
#endif
        }
        // No Advance lead before a cancellable first nominal step.
        return delay;
    }

    if (directionOwner != DirectionOwner::Direct) {
        Printer::senseOffsetControl.revokeObservationLocked();
        directionOwner = DirectionOwner::Direct;
        nominalFeedrate_ = direct.fullSpeed;
        adjustDirections(direct);
        updateAdvanceSteps(direct, stepClocks[FOR_DIRECT].peak);
    }

    return performMove<FOR_DIRECT>(&direct);
} // performDirectMove

// Called with I=1 and OCIE1A excluded. All mutable execution data is
// Timer1-owned. Only the stop-phase byte can change while calculating.

// One exact period owner for the distance-domain direct and queued ramps.
static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d);

uint32_t StepExecutor::armDirectStep(PrintLine& move) {
    auto& clock=stepClocks[FOR_DIRECT];
    const auto& limits=move.directProfile;
    if (!limits.valid || move.stepsRemaining<=0) return 0;
    const auto root=[](uint32_t energy) -> uint16_t {
        if (!energy) return 0;
        return HAL::integerSqrt(static_cast<int32_t>(energy));
    };
    // Scalar candidate, not an address-taken lambda and eleven-byte
    // aggregate result. The stopped-state recheck can cause at most one
    // recalculation; no clock publication before the final admission.
    const uint32_t before=clock.ticks;
    bool stopping=PrintLine::directStopping(move.task);
    for (uint8_t attempt=0;attempt<2;++attempt) {
        uint32_t end=before;
        bool valid=true;
        if (stopping) {
            if (!clock.steps || before<=limits.exitEnergy)
                valid=false;
            else {
                const uint32_t diff=before-limits.exitEnergy;
                end=diff<=limits.drop?limits.exitEnergy:before-limits.drop;
            }
        } else {
            const uint32_t cap=PreparedDirectProfile::cap(limits,uint32_t(move.stepsRemaining-1));
            if (before>limits.ceiling || (before>cap && before-cap>limits.drop))
                valid=false;
            else if (before>cap) end=cap;
            else {
                const uint32_t diff=cap-before;
                end=diff<=limits.rise?cap:before+limits.rise;
            }
        }
        uint16_t nextRoot=clock.peak;
        uint32_t ticks=0;
        if (valid) {
            nextRoot=end==before?clock.peak:
                end==limits.ceiling?move.stepProfile.vMax:
                end==limits.exitEnergy?move.stepProfile.vEnd:root(end);
            uint16_t denom=uint16_t(clock.peak+nextRoot);
            if (!denom) {
                const uint32_t halfRise=limits.rise/2;
                denom=root(limits.ceiling<halfRise?limits.ceiling:halfRise);
            }
            if (denom)
                ticks=before==limits.ceiling && end==before
                    ? limits.plateauTicks : queuedEnergyPeriod(denom);
        }
        // Even a rejected normal plan must observe a concurrent stop
        // before returning, exactly as with the previous aggregate plan.
        if (!stopping && PrintLine::directStopping(move.task)) {
            stopping=true;
            continue;
        }
        // The slowest rest-to-rest slot has denominator one and takes
        // 32M clocks. The split compare scheduler has a signed 32-bit
        // delay (plus at most one 16-bit phase anchor), not a 24-bit one.
        if (!ticks || ticks>32000000UL) return 0;
        clock.ticks=end;
        clock.peak=nextRoot;
        return ticks<minimumStepIntervalTicks ? minimumStepIntervalTicks : ticks;
    }
    return 0; // the second iteration is always stopping
}

// A queued energy profile must brake if its job, direct owner or pause
// state no longer permits queue advancement.
static bool queuedBrakeRequested() {
    return Printer::printJob.stopBraking() || PrintLine::directMoveActive() || !Printer::pause.allowsQueueAdvance();
}

PrintLine* StepExecutor::readyQueuedSuccessor() {
    auto* next=PrintLine::queue.following();
    if (!next || next->queueTaskId()!=QueueTask::None || next->isWarmUp()
        || next->isBlocked() || !next->isStepProfileReady()
        || next->isAbortAtEndstops() || next->isNoMove()
        || next->stepsRemaining<=0 || !next->stepProfile.vStart
        || next->stepProfile.vStart>next->stepProfile.vMax) return nullptr;
    return next;
}

uint32_t StepExecutor::reserveQueuedExit(PrintLine& move) {
    const bool repeat=(move.flags & (FLAG_REPEAT|FLAG_REPEAT_DONE))==FLAG_REPEAT;
    const uint16_t exit=move.stepProfile.vEnd;
    if ((!repeat && !exit) || exit>move.stepProfile.vMax || move.isAbortAtEndstops()) return 0;
    const bool grid=move.joinFlags & FLAG_JOIN_GRID;
    const bool brake=queuedBrakeRequested() || hasQueuedOvertravel();
    if (!repeat) {
        if (!grid && brake) return 0;
        auto* next=readyQueuedSuccessor();
        if (!next || !enableSteppers(*next)) return 0;
        if (!grid) return uint32_t(exit)*exit;
    }
    auto& clock=stepClocks[FOR_QUEUE];
    uint32_t bound=grid ? move.lookahead.gridExit() : 0;
    // At or beyond the prepared horizon a full stop fits. Otherwise
    // drop*n is strictly below vMax^2 and the product cannot wrap.
    if (repeat && !brake) {
        // The entire second segment is immutable, including on resume
        // from part-way through the first. Its exit is either certified
        // by the grid or conservatively taken as zero.
        const uint32_t total=move.delta[move.primaryAxis];
        const uint32_t ceiling=uint32_t(move.stepProfile.vMax)*move.stepProfile.vMax;
        if (total>=clock.steps) bound=ceiling;
        else {
            bound+=(move.lookahead.accelerationPrim<<1)*total;
            if (bound>ceiling) bound=ceiling;
        }
    }
    // Load the remaining length only after the repeat calculation. Keeping
    // both live forces AVR GCC 7 to spill six bytes and write SP in Timer1.
    const uint32_t n=uint32_t(move.stepsRemaining);
    if (n>=clock.steps) return brake ? 0 : bound;
    const uint32_t gain=(move.lookahead.accelerationPrim<<1)*n;
    if (brake) return clock.ticks>gain ? clock.ticks-gain : 0;
    // A reachable join needs |entry^2-exit^2| of the available gain.
    // Half the remainder bounds any hump above the higher endpoint.
    // Flatten only small humps, keeping the original braking corridor.
    if (clock.ticks && n>=2) {
        const bool falling=clock.ticks>bound;
        const uint32_t high=falling ? clock.ticks : bound;
        const uint32_t change=high-(falling ? bound : clock.ticks);
        if (gain>=change && (gain-change)/2 <= (high>>5))
            clock.steps=falling ? UINT32_MAX : 0;
    }
    return bound;
}

uint32_t StepExecutor::startQueuedEnergy(PrintLine& move) {
    stepClocks[FOR_QUEUE].ticks=0;
    return initializeQueuedEnergy(move,0);
}

// Timer1 alone owns this latch. Clear it also at every repeat and resume.
static bool queuedOnRamp;
uint32_t StepExecutor::initializeQueuedEnergy(PrintLine& move, uint16_t entry) {
    queuedOnRamp=false;
    auto& clock=stepClocks[FOR_QUEUE];
    // ticks already holds the attained energy, including the fraction
    // lost if the previous floor root were squared again.
    clock.peak=entry;
    clock.epochs=0;
    queuedRate=entry;
    queuedExitEnergy=0;
    // A continuous join transfers the attained rate, not the nominal
    // planner endpoint. Re-arm after suspension is genuinely stationary.
    updateAdvanceSteps(move,entry);
    queuedCadenceScale=UINT16_MAX;
    const uint16_t maximum=move.stepProfile.vMax;
    const uint32_t acceleration=move.lookahead.accelerationPrim;
    // The planner admits the representational rate cap before publishing.
    // Retain a fail-closed fence until the final ingress proof is complete.
    if (maximum && maximum<=31250 && entry<=maximum && acceleration &&
        acceleration<1024000000UL) {
        const uint32_t ceiling=uint32_t(maximum)*maximum;
        clock.steps=(ceiling-1)/(acceleration<<1)+1;
        queuedExitEnergy=reserveQueuedExit(move);
        const uint32_t delay=armQueuedEnergy(move);
        if (delay) return delay;
    }
    // No new path or pulse is legal after an invalid armed boundary.
    Printer::latchMotionFault();
    return 1000;
}

// Keep the arithmetic phases separate on the 8-bit target: retaining
// the ceiling, cap, target, both roots and the cold rest-floor division
// simultaneously caused GCC7 to spill a 24-byte Timer1 stack frame.
uint32_t StepExecutor::queuedNextBoundary(const PrintLine& move, uint32_t targetEnergy) {
    const uint32_t left=uint32_t(move.stepsRemaining-1);
    const uint32_t drop=move.lookahead.accelerationPrim<<1;
    const auto& clock=stepClocks[FOR_QUEUE];
    // Both before and target are already <= the immutable ceiling.
    // boundedReducedEnergy never exceeds max(before,target), so a
    // separate ceiling multiply and clamp cannot change its result.
    // Above horizon the stop cap is nonbinding. Below horizon the
    // product is < ceiling, and the sum < 2*31250^2 (no overflow).
    uint32_t cap=!clock.steps ? queuedExitEnergy :
        left>=clock.steps ? UINT32_MAX : queuedExitEnergy+drop*left;
    // A normal horizon is at most ceil(31250^2/2). UINT32_MAX marks
    // a short falling profile inside that horizon, so the product fits.
    // Hold until the braking ramp wins.
    // A temporarily reduced rate may recover only up to the exit.
    if (clock.steps==UINT32_MAX && cap>clock.ticks)
        cap=clock.ticks>queuedExitEnergy ? clock.ticks : queuedExitEnergy;
    const uint32_t end=PreparedQueuedProfile::boundedReducedEnergy(clock.ticks,drop,cap,
        targetEnergy);
    // On the ordinary braking envelope the next cap is end - drop.
    // No target can legally request more braking, or exceed the cap.
    // Exclude the two flattened profiles and the unbounded ceiling.
    // An unbounded cap cannot equal a legal end (at most 31250²).
    if (end==cap && clock.steps && clock.steps!=UINT32_MAX && cap!=UINT32_MAX)
        queuedOnRamp=true;
    return end;
}

static uint16_t queuedFloorRoot(uint32_t energy) {
    if (!energy) return 0;
    return HAL::integerSqrt(static_cast<int32_t>(energy));
}

uint32_t StepExecutor::queuedRestPeriod(
    const PrintLine& move, uint16_t scale) {
    const uint16_t maximum=move.stepProfile.vMax;
    const uint32_t ceiling=uint32_t(maximum)*maximum;
    const uint32_t half=move.lookahead.accelerationPrim;
    const uint16_t denom=queuedFloorRoot(half<ceiling?half:ceiling);
    if (!denom) return 0;
    const uint32_t delay=queuedEnergyPeriod(denom);
    const uint32_t floor=PreparedQueuedProfile::reductionRestFloor(maximum,scale);
    return delay<floor?floor:delay;
}

// The reciprocal knots give the exact corrected quotient down to 512.
// Smaller denominators retain exact division (including long waits).
static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d) {
    if(d>=8192) return ExactQueuedPeriod::period(d);
    if(d>=512) return ExactQueuedPeriod::lowPeriod(d);
    return PreparedDirectProfile::ceilEnergyPeriod(d);
}

uint32_t StepExecutor::armQueuedEnergy(PrintLine& move) {
    auto& clock=stepClocks[FOR_QUEUE];
    // Activation admitted these immutable bounds; each successful
    // arm keeps energy <= ceiling and publishes its exact floor root.
    if (move.stepsRemaining<=0) return 0;
    const uint16_t scale=move.primaryAxis<=Y_AXIS ? Printer::digitCompensation.intervalScale():0;
    if (queuedCadenceScale!=scale) {
        queuedCadenceScale=scale;
        const uint16_t maximum=move.stepProfile.vMax;
        queuedCadencePeriod=scale ? uint16_t(uint32_t(maximum)*1024UL/scale):maximum;
    }
    // Consume an already armed slot before applying a new brake request.
    // Thereafter target zero without changing the existing stop envelope.
    const uint16_t targetRate=queuedBrakeRequested()?0:queuedCadencePeriod;
    const uint32_t targetEnergy=uint32_t(targetRate)*targetRate;
    uint32_t end;
    if (queuedOnRamp) {
        end=clock.ticks-(move.lookahead.accelerationPrim<<1);
    } else if (clock.ticks<=targetEnergy &&
               (targetEnergy<=queuedExitEnergy ||
                (clock.steps && uint32_t(move.stepsRemaining)>clock.steps))) {
        // With a positive horizon, remaining > horizon means the next
        // boundary is still uncapped. Zero and UINT32_MAX are the two
        // flattened profiles. Neither can enter by this distance check.
        const uint32_t next=clock.ticks+(move.lookahead.accelerationPrim<<1);
        end=next<targetEnergy ? next : targetEnergy;
    } else {
        end=queuedNextBoundary(move,targetEnergy);
    }
    if (end==PreparedQueuedProfile::invalidEnergy) return 0;
    // The target-rate equality avoids a square root on steady cruise.
    const uint16_t nextRoot=end==clock.ticks?clock.peak:
        end==targetEnergy?targetRate:
        queuedFloorRoot(end);
    const uint16_t denom=uint16_t(clock.peak+nextRoot);
    const uint32_t delay=denom?queuedEnergyPeriod(denom):
        queuedRestPeriod(move,scale);
    if (!delay) return 0;
    clock.ticks=end;
    clock.peak=nextRoot;
    stepIntervalTicks=delay;
    return delay;
}

// Isolate completion from step scheduling.
inline void StepExecutor::finishMove(PrintLine& move, bool queued) {
    move.dir &= ~240;
    if (!queued && pendingNominalExtrusion()) {
        // Keep DIRECT_* active while the last accepted physical E pulses
        // settle. Subsequent visits cannot consume another logical slot.
        move.stepsRemaining=0;
        return;
    }

    auto& queue = PrintLine::queue;
    if (queued) {
        queue.retireFront();
    } else {
        Printer::stopDirectAxis(X_AXIS);
        Printer::stopDirectAxis(Y_AXIS);
        Printer::stopDirectAxis(Z_AXIS);
        Printer::stopDirectAxis(E_AXIS);
        move.stepsRemaining = 0;
        move.task = DIRECT_IDLE;
    }

    if (queue.count() == 0 && !isAnyScanRunning()) {
        Printer::idleStatus.schedule(HAL::timeInMilliseconds());
        nominalFeedrate_ = 0;
    }
}

void StepExecutor::initializeQueuedPath(PrintLine& move) {
    {
        // Initial and seamless activation both run with interrupts enabled.
        // Record even one-step minima before any path pulse; no float or ADC.
        InterruptProtectedBlock lock;
        if (Printer::senseOffsetMinimum.activate(move, Printer::zMotion.nominalStepsLocked())
                == FirstModelLayer::Change::Lower)
            Printer::senseOffsetControl.revokeObservationLocked();
        if (!Printer::senseOffsetMinimum.continuesAtMinimum(&move, Printer::zMotion.nominalStepsLocked()))
            Printer::senseOffsetControl.revokeObservationLocked();
    }
    adjustDirections(move);
    directionOwner=DirectionOwner::Queued;
    move.fixStartAndEndSpeed();
    queuedPrimarySteps=move.delta[move.primaryAxis];
    stepErrors[FOR_QUEUE].start(queuedPrimarySteps);
    nominalFeedrate_=move.fullSpeed;
}

uint32_t StepExecutor::finishQueuedSegment(PrintLine& move, uint16_t anchor) {
    // Keep the address and the completed energy while starting a fresh
    // line. Do not fetch a later command or reuse a Bresenham remainder.
    if ((move.flags & (FLAG_REPEAT|FLAG_REPEAT_DONE))==FLAG_REPEAT &&
        !move.stepsRemaining && !move.isNoMove() &&
        !Printer::printJob.machineFaulted()) {
        if (!queuedRate) {
            InterruptProtectedBlock lock;
            Printer::senseOffsetControl.revokeObservationLocked();
        }
        move.flags |= FLAG_REPEAT_DONE;
        move.stepsRemaining=move.delta[move.primaryAxis];
        initializeQueuedPath(move);
        if (!queuedRate && queuedBrakeRequested()) {
            queuedExitEnergy=0;
            stepClocks[FOR_QUEUE].epochs=2;
            updateAdvanceSteps(move,0);
            return 1000;
        }
        return initializeQueuedEnergy(move,queuedRate)+anchor;
    }
    // All physical outputs of the old slot are already low. The next
    // slot was protected by the pair planner for the entire reservation.
    // Abort/endstop paths remain stationary barriers.
    if (queuedExitEnergy && queuedRate && move.stepsRemaining==0) {
        auto* next=readyQueuedSuccessor();
        if (next && !Printer::printJob.machineFaulted()
            && enableSteppers(*next)) {
            uint16_t entry=queuedRate;
            if (!(move.joinFlags & FLAG_JOIN_GRID)) {
                entry=PreparedQueuedProfile::continuationRate(
                    next->stepProfile.vStart,move.stepProfile.vEnd,queuedRate);
                stepClocks[FOR_QUEUE].ticks=uint32_t(entry)*entry;
            }
            if (!entry) {
                InterruptProtectedBlock lock;
                Printer::senseOffsetControl.revokeObservationLocked();
            }
            finishMove(move,true);
            PrintLine::queue.activateFront();
            HAL::allowInterrupts();
            initializeQueuedPath(*next);
            // If quantization loses the last fraction of a step/s during
            // braking, suspend at that genuine stationary boundary.
            if (!entry && queuedBrakeRequested()) {
                queuedRate=0;
                queuedExitEnergy=0;
                stepClocks[FOR_QUEUE].epochs=2;
                updateAdvanceSteps(*next,0);
                return 1000;
            }
            return initializeQueuedEnergy(*next,entry)+anchor;
        }
        // Reservation loss is not a legal ordinary transition. Do not
        // fabricate another path, wake-and-wait, or emit another pulse.
        Printer::latchMotionFault();
        return 1000;
    }
    {
        InterruptProtectedBlock lock;
        Printer::senseOffsetControl.revokeObservationLocked();
    }
    queuedRate=0;
    queuedExitEnergy=0;
    updateAdvanceSteps(move,0);
    finishMove(move,true);
    return 1000;
}

template<uint8_t forQueue>
long StepExecutor::performMove(PrintLine* move) {
    static_assert(forQueue == FOR_QUEUE || forQueue == FOR_DIRECT, "Invalid execution owner");
    auto& errors = stepErrors[forQueue];
    const auto guard = forQueue ? GuardedStop::Normal :
        static_cast<GuardedStop>(move->flags & FLAG_GUARDED_STOP_MASK);
    const bool guarded = guard != GuardedStop::Normal;
    const bool scan = !forQueue && (move->flags & FLAG_SCAN_PATH);
    const bool energyDirect = !forQueue && !scan;
    constexpr bool energyQueued = forQueue == FOR_QUEUE;
#ifdef __AVR__
    // M3028 reserves a single axis, never a mixed XYZ/E slot.
    // Its exact physical gate is shared across the three axes.
    const bool guardedAxis = energyDirect && guarded;
#endif
    const bool retreat = scan && (move->flags & FLAG_MECHANICAL_RETREAT);
    if (guarded) {
        // Timer1 is the only pulse owner. Check the requested home switch
        // before each pulse, also on the tick following the final pulse.
        // Never bypass the ordinary directional hardware/software limits.
        const bool cancelled = scan
            ? (!Printer::zStepperEnabled() ||
               ((move->flags & FLAG_SCAN_REFERENCE_REQUIRED) && !Printer::zMotion.isHomed()) ||
               (retreat ? (!Printer::printJob.retreatActive() || !PrintLine::mechanicalRetreatActive())
                        : (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked() ||
                           Calibration::scanSession.aborting())))
            : (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked() ||
               !Printer::isAxisHomed(move->primaryAxis));
        if (cancelled || PrintLine::directStopping(move->task)) {
            finishMove(*move, false);
            return 1000;
        }
        if (guard != GuardedStop::Distance) {
            // Exactly three volatile switch reads, in their original order.
            // Avoid a masked counter loop in the guarded step path.
            const bool first = Printer::isMinEndstopHit(move->primaryAxis);
            const bool second = Printer::isMinEndstopHit(move->primaryAxis);
            const bool third = Printer::isMinEndstopHit(move->primaryAxis);
            const uint8_t closed = uint8_t(first) + uint8_t(second) + uint8_t(third);
            if ((closed >= 2) == (guard == GuardedStop::Closed)) {
                move->flags |= FLAG_GUARDED_STOP_MASK;
                finishMove(*move, false);
                return 1000;
            }
        }
        if (move->stepsRemaining <= 0 || move->isNoMove()) {
            finishMove(*move, false);
            return 1000;
        }
    }
    // Retain a real nested IRQ admission window, but observe the
    // counter only at the subsequent closed transaction boundary.
    HAL::allowInterrupts();
    asm volatile("nop" ::: "memory");
    HAL::forbidInterrupts();
    if (energyDirect && !stepClocks[FOR_DIRECT].steps && PrintLine::directStopping(move->task)) {
        HAL::allowInterrupts();
        finishMove(*move,false);
        return 1000;
    }
    // Exactly one physical slot per invocation, or no slot on rejection.
    if (move->stepsRemaining <= 0 || move->isNoMove()) {
        HAL::allowInterrupts();
        finishMove(*move,forQueue);
        return 1000;
    }
    // A direct owner must not overtake an old queued E suffix. Within
    // the same queue segment, only slots which will actually publish E
    // need the two-pulse reservation below. XYZ-only Bresenham slots may
    // progress while the previous physical E pulses are delivered.
    // Segment completion still waits for the nominal E suffix.
    if (!forQueue && pendingNominalExtrusionLocked()) return 1000;
    const fast8_t max_loops = 1;

    fast8_t completed = 0;
#ifdef __AVR__
    uint16_t primaryAnchor=0;
#endif
    for (; completed < max_loops;) {
        HAL::forbidInterrupts();
#ifdef __AVR__
        // Admission before any E/XYZ Bresenham, Advance or ledger change.
        // A later opposite-correction cancellation is deliberately not
        // predicted in this first timing-floor experiment.
        if (move->isZMove() && errors.value[Z_AXIS] < move->delta[Z_AXIS]) {
            const uint32_t retry = ZMotion::physicalRetryAt(minimumStepIntervalTicks);
            if (retry) {
                return retry; // preserve the armed profile and all slot state
            }
        }
#endif


        // Do not partially execute an overflowing E/XYZ transaction.
        // A nested Advance service can only move debt toward zero;
        // it cannot consume the reserved two-step capacity.
        if (move->isEMove() &&
            !Printer::extrusionOutput.blocked() &&
            !Printer::extrusionOutput.canAcceptBaseSteps(move->isEPositiveMove()) &&
            errors.value[E_AXIS] < move->delta[E_AXIS]) {
            return minimumStepIntervalTicks;
        }

        if (move->isEMove()) {
            HAL::allowInterrupts();
            bool doESteps = forQueue
                ? errors.advanceQueued(E_AXIS, move->delta[E_AXIS], queuedPrimarySteps)
                : errors.advance(E_AXIS, move->delta[E_AXIS]);
            if (doESteps && !forQueue)
                errors.account(E_AXIS, directPrimarySteps);

            // Close admission before checking the guards: a nested IRQ
            // may have inhibited or cleared E during Bresenham arithmetic.
            HAL::forbidInterrupts();
            // Queue overtravel belongs to the frozen print path. The pressure guard applies to both paths.
            if (Printer::extrusionOutput.blocked() || Printer::printJob.machineFaulted() ||
                HAL::heaterLeaseFault() ||
                (forQueue && hasQueuedOvertravel())) {
                Printer::senseOffsetControl.revokeObservationLocked();
                doESteps = false;
            }

            if (doESteps) {
                const bool forward = move->isEPositiveMove();
                const int8_t dir = forward ? 1 : -1;
                Printer::extrusionOutput.addSteps(dir);
                if (forQueue && forward) {
                    Printer::senseOffsetControl.positiveBaseStepLocked();
                    // Only material laid along an XY path spans a layer.
                    // A retract or stationary prime must leave the carry intact.
                    if (move->isXOrYMove() && Printer::extrusionCompensation.addDepositionStep())
                        Printer::extrusionOutput.addSteps(dir);
                }
                if (!forQueue)
                    Printer::pause.recordDirectExtrusion(dir);
            }
        }

        if (move->isXMove()) {
            if (forQueue ? errors.advanceQueued(X_AXIS, move->delta[X_AXIS], queuedPrimarySteps)
                         : errors.advance(X_AXIS, move->delta[X_AXIS])) {
                HAL::allowInterrupts();
                int8_t dir = (Printer::getXDirectionIsPos() ? 1 : -1);
#ifdef __AVR__
                if (guardedAxis) {
                    const uint16_t period=guardedIntervalTicks<=65535UL
                        ? uint16_t(guardedIntervalTicks) : minimumStepIntervalTicks;
                    const uint32_t retry=guardedXYStep<X_AXIS>(move,dir,period);
                    if (retry) {
                        errors.value[X_AXIS] += move->delta[X_AXIS];
                        return retry;
                    }
                } else
#endif
                if (canStepXY<X_AXIS, forQueue>(move)) {
                    Printer::startXStep(dir);
                }
                HAL::forbidInterrupts();
#ifdef __AVR__
                // Sample after the physical edge and its motor ledger.
                // A nested IRQ before this sample can only delay the next edge.
                if ((energyDirect || energyQueued) && move->primaryAxis==X_AXIS) primaryAnchor=TCNT1;
#endif

                if (forQueue) {
                    Printer::xyMotion.advanceNominal(X_AXIS, dir);
                } else if (move->isXMove()) {
                    // Endstop handling clears the axis flag when it rejects a direct step and stops the axis.
                    errors.account(X_AXIS, directPrimarySteps);
                    Printer::xyMotion.advanceDirect(X_AXIS, dir);
                }
            }
        }

        if (move->isYMove()) {
            if (forQueue ? errors.advanceQueued(Y_AXIS, move->delta[Y_AXIS], queuedPrimarySteps)
                         : errors.advance(Y_AXIS, move->delta[Y_AXIS])) {
                HAL::allowInterrupts();
                int8_t dir = (Printer::getYDirectionIsPos() ? 1 : -1);
#ifdef __AVR__
                if (guardedAxis) {
                    const uint16_t period=guardedIntervalTicks<=65535UL
                        ? uint16_t(guardedIntervalTicks) : minimumStepIntervalTicks;
                    const uint32_t retry=guardedXYStep<Y_AXIS>(move,dir,period);
                    if (retry) {
                        errors.value[Y_AXIS] += move->delta[Y_AXIS];
                        return retry;
                    }
                } else
#endif
                if (canStepXY<Y_AXIS, forQueue>(move)) {
                    Printer::startYStep(dir);
                }
                HAL::forbidInterrupts();
#ifdef __AVR__
                // Sample after the physical edge and its motor ledger.
                // A nested IRQ before this sample can only delay the next edge.
                if ((energyDirect || energyQueued) && move->primaryAxis==Y_AXIS) primaryAnchor=TCNT1;
#endif

                if (forQueue) {
                    Printer::xyMotion.advanceNominal(Y_AXIS, dir);
                } else if (move->isYMove()) {
                    errors.account(Y_AXIS, directPrimarySteps);
                    Printer::xyMotion.advanceDirect(Y_AXIS, dir);
                }
            }
        }

        if (move->isZMove()) {
            if (forQueue ? errors.advanceQueued(Z_AXIS, move->delta[Z_AXIS], queuedPrimarySteps)
                         : errors.advance(Z_AXIS, move->delta[Z_AXIS])) {
                const auto path = forQueue
                    ? (move->isAbortAtEndstops() ? ZMotion::Path::QueuedUntilEndstop : ZMotion::Path::Queued)
                    : (scan ? ZMotion::Path::Scan :
                       (guarded || PrintLine::directRunningStoppable(move->task) ? ZMotion::Path::StoppableDirect : ZMotion::Path::Direct));
#ifdef __AVR__
                uint32_t retry=0;
                const uint16_t period=guardedAxis && guardedIntervalTicks<=65535UL
                    ? uint16_t(guardedIntervalTicks) : 0;
                const bool continuing = Printer::zMotion.stepPath(path, move->isZPositiveMove() ? 1 : -1,period,&retry);
                if (retry) {
                    // Pure Z guard: no X/Y/E mutation, and the pulse owner
                    // has not advanced either motor or direct position.
                    errors.value[Z_AXIS] += move->delta[Z_AXIS];
                    return retry;
                }
                if ((energyDirect || energyQueued) && move->primaryAxis==Z_AXIS) primaryAnchor=TCNT1;
#else
                const bool continuing = Printer::zMotion.stepPath(path, move->isZPositiveMove() ? 1 : -1);
#endif
                if (!continuing)
                    move->setMoveOfAxisFinished(Z_AXIS);

                if (!forQueue && continuing)
                    errors.account(Z_AXIS, directPrimarySteps);
            }
        }
        else if (!guarded && move->isXOrYMove()) {
            // M3028 explicitly reserves a correction-free single axis.
            // Other XY owners retain their existing CMP service.
            StepExecutor::stepSlowedZCompensation();
        }

        move->stepsRemaining--;


        Printer::endXYZSteps();
        ++completed;

        // All base STEP outputs and their position accounting are settled.
        // Timer1's own compare stays masked, but other pending IRQs must
        // get a service opportunity after the physical pulse. AVR executes
        // one instruction after SEI before admitting a pending interrupt;
        // the explicit NOP makes that opportunity independent of LTO.
        HAL::allowInterrupts();
        asm volatile("nop" ::: "memory");
    }

    // TCNT1 uses AVR's shared temporary high-byte latch. Read it while
    // the pulse transaction is still closed, then do all ramp math open.
    // Requires the existing Timer1 service to finish before its temporary
    // 61000-tick compare wraps; global admission remains a separate gate.
    uint16_t directAnchor=0;
#ifdef __AVR__
    if (energyDirect || energyQueued) {
        HAL::forbidInterrupts();
        directAnchor=primaryAnchor?primaryAnchor:TCNT1;
    }
#endif
    HAL::allowInterrupts(); // Allow interrupts for other types, timer1 is still disabled

    if (energyDirect) {
        auto& clock=stepClocks[FOR_DIRECT];
        clock.steps+=completed;
        // This is the completed armed boundary, not the next planned one.
        updateAdvanceSteps(*move,clock.peak);
        // The requested switch may have changed on the last allowed
        // physical pulse. Observe it on a separate tick without arming
        // another pulse, just as on the previous guarded path.
        if (guarded && guard != GuardedStop::Distance &&
            move->stepsRemaining<=0 && !move->isNoMove())
            return guardedIntervalTicks;
        uint32_t delay=0;
        if (!move->isNoMove() && move->stepsRemaining>0) {
            const auto& limits=move->directProfile;
            // Both the current and next distance-domain boundary are
            // exactly at the prepared ceiling. No root, divide, horizon
            // multiplication or generic planner call on this path.
            if (limits.valid && clock.ticks==limits.ceiling &&
                uint32_t(move->stepsRemaining)>limits.horizon &&
                limits.plateauTicks &&
                !PrintLine::directStopping(move->task)) {
                delay=limits.plateauTicks<minimumStepIntervalTicks
                    ? minimumStepIntervalTicks : limits.plateauTicks;
            } else {
                delay=armDirectStep(*move);
            }
        }
        if (!delay) {
            finishMove(*move,false);
            return 1000;
        }
#ifdef __AVR__
        // Learn the shortest observed post-edge phase within the same
        // single-axis guard. The first pulse uses a different entry
        // path, so it is not a representative steady phase. Prediction
        // cannot authorize a pulse: Z's physical deadline still gates
        // it, including any earlier-than-predicted entry or sticky match.
        if (guardedAxis && delay<=65535UL) {
            if (guardedIntervalTicks<=65535UL && clock.steps>1 && primaryAnchor) {
                if (primaryAnchor<guardedPhaseFloor) guardedPhaseFloor=primaryAnchor;
                guardedIntervalTicks=delay;
                return delay+uint16_t(primaryAnchor-guardedPhaseFloor);
            }
            guardedPhaseFloor=UINT16_MAX;
            guardedIntervalTicks=delay;
            return delay;
        }
        if (guardedAxis) guardedPhaseFloor=UINT16_MAX;
#endif
        if (guarded) guardedIntervalTicks=delay;
        // The next Timer1 rising edge cannot precede the unconditional
        // interrupt prologue. A linked check on all four final images must
        // establish at least this many cycles before any branch or GPIO.
        // Never repay lateness beyond that proven minimum. The existing
        // compare clamp adds time if ramp calculation has overrun.
        // E/Advance has a different physical owner, retain its old anchor.
#ifdef __AVR__
        constexpr uint16_t primaryEntryPrefix = 51;
        static_assert(minimumStepIntervalTicks > primaryEntryPrefix, "positive delay");
        if (move->primaryAxis<=Z_AXIS) return delay+directAnchor-primaryEntryPrefix;
#endif
        return delay+directAnchor;
    }
    if (energyQueued) {
        auto& clock=stepClocks[FOR_QUEUE];
        // Early admission retries return before this publication. No
        // future arm is exposed as completed Advance speed.
        const bool finished=move->isNoMove() || move->stepsRemaining<=0;
        const uint16_t completedRate=clock.peak;
        if (finished) {
            queuedRate=completedRate;
            // Keep the exhausted queue entry/exit reservation alive until
            // the physical E suffix settles. The next visit uses a fresh
            // anchor, never repays the intervening wait.
            if (pendingNominalExtrusion()) return 1000;
            return finishQueuedSegment(*move,directAnchor);
        }
        updateAdvanceSteps(*move,completedRate);
        if (!completedRate && queuedBrakeRequested()) {
            {
                InterruptProtectedBlock lock;
                Printer::senseOffsetControl.revokeObservationLocked();
            }
            queuedRate=0;
            // The completed boundary is genuinely stationary. No new
            // rest-triangle slot may be armed before direct/pause owns it.
            clock.epochs=2;
            return 1000;
        }
        // Only a completed interior slot can reuse its period. Activation
        // and resume always enter armQueuedEnergy with an invalidated scale.
        // Match both roots and the exact energy. The stopping cap cannot bind
        // outside its horizon or at/below the reserved exit. Check the
        // foreground-owned scale again on the slow path if needed.
        const bool reuse=completedRate && queuedRate==completedRate
            && completedRate==queuedCadencePeriod
            && (uint32_t(move->stepsRemaining)>clock.steps || clock.ticks<=queuedExitEnergy)
            && queuedCadenceScale==(move->primaryAxis<=Y_AXIS ? Printer::digitCompensation.intervalScale():0)
            && !queuedBrakeRequested()
            && clock.ticks==uint32_t(completedRate)*completedRate;
        const uint32_t delay=reuse ? stepIntervalTicks : armQueuedEnergy(*move);
        queuedRate=completedRate;
        if (!delay) {
            Printer::latchMotionFault();
            return 1000;
        }
        // Initial candidate deliberately does not repay the next entry
        // prefix. Compare-tail clamping/nested service remain separate
        // linked deadline gates, not permission to increase speed.
        return delay+directAnchor;
    }
    // The remaining path is a fixed-rate scan, not a ramp integrator.
    // Preserve its nominal period, guard checks and final settled tick.
    stepClocks[FOR_DIRECT].steps+=completed;
    updateAdvanceSteps(*move,move->stepProfile.vMax);
    uint32_t interval = guardedIntervalTicks;
    if (move->isNoMove()) {
        finishMove(*move, false);
        interval >>= 1;
    }
    return interval;
} // performMove
