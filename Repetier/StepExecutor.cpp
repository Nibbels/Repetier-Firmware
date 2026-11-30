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

static_assert(X_AXIS == 0 && Y_AXIS == 1 && Z_AXIS == 2 && E_AXIS == 3,
              "StepErrors initialization requires the established axis order");
// CPUDivU2 has a finite fallback for zero, at one step/s. The complete
// Q10-scaled period fits the signed Timer1 return/storage contract.
static_assert((uint64_t(F_CPU) * DigitCompensation::maximumIntervalScale >> 10) <= INT32_MAX,
              "scaled legacy period fits timer return type");
// All nonzero pressure scales are bounded at their sole publisher.
// The unscaled period is at least minimumStepIntervalTicks. Therefore
// the packed interval is positive and the group count fits fast8_t.
constexpr uint16_t minimumScaledPeriodTicks =
    uint32_t(StepExecutor::minimumStepIntervalTicks) * DigitCompensation::minimumIntervalScale / 1024;
static_assert(minimumScaledPeriodTicks == 512, "requalify packing bound");
static_assert((StepExecutor::legacyPackingIntervalTicks + minimumScaledPeriodTicks - 1) /
                  minimumScaledPeriodTicks == 7, "fixed fallback has at most seven slots");
StepExecutor::StepClock StepExecutor::stepClocks[2];
StepExecutor::StepErrors StepExecutor::stepErrors[2];
StepExecutor::DirectionOwner StepExecutor::directionOwner = DirectionOwner::None;
volatile uint32_t StepExecutor::stepIntervalTicks = 10000;
uint32_t StepExecutor::guardedIntervalTicks = 10000;
uint16_t StepExecutor::queuedRate = 0;
uint8_t StepExecutor::stepsPerTimerCall = 1;
MotionAdmission::CadenceCursor StepExecutor::queuedCadence{};
uint16_t StepExecutor::queuedCadencePeriod = 0;
uint16_t StepExecutor::queuedCadenceScale = 0;

uint8_t StepExecutor::stepsPerInterrupt() {
    return PrintLine::directMoveActive() || directionOwner == DirectionOwner::Direct
        ? 1 : stepsPerTimerCall;
}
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
    if (Printer::blockAll)
        return false;
    if (Printer::printJob.emergencyLocked())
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
    if (move.isEMove()) {
        const uint8_t id = Extruder::current->id;
        if (id >= NUM_EXTRUDER)
            return false;
        requested |= id == 0 ? 8U : 16U;
    }
    if (!ensureMotorsReady(requested))
        return false;
    if (move.isEMove()) {
        InterruptProtectedBlock lock;
        if (Printer::blockAll)
            return false;
        if (Printer::printJob.emergencyLocked())
            return false;
        Printer::extrusionOutput.allow(ExtrusionOutput::Inhibit::MotorsDisabled);
    }
    return true;
}

inline void StepExecutor::adjustDirections(PrintLine& move) {
    if (Printer::blockAll) {
        // do not enable anything in case everything is blocked
        return;
    }

    if (move.isXMove()) {
        Printer::setXDirection(move.isXPositiveMove());
    }
    if (move.isYMove()) {
        Printer::setYDirection(move.isYPositiveMove());
    }
    if (move.isEMove()) {
        if (!Printer::extrusionOutput.advanceEnabled())
            Extruder::setDirection(move.isEPositiveMove());
    }
}

inline void StepExecutor::updateAdvanceSteps(const PrintLine& move, uint16_t speed) {
    if (!Printer::extrusionOutput.advanceEnabled() || Printer::extrusionOutput.blocked())
        return;

    // The planner publishes Q16 gain <= 16384; both operands fit uint16_t.
    // The full product fits uint32_t and the extracted lead <= 16383.
    const int16_t leadSteps = (uint32_t(speed) * uint16_t(move.stepProfile.advanceL)) >> 16;
    HAL::forbidInterrupts();
    Printer::extrusionOutput.setLeadSteps(leadSteps);
    HAL::allowInterrupts();
}

void StepExecutor::stepSlowedZCompensation() {
    if (Printer::blockAll || Printer::zMotion.scanInProgress()) {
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
    if (Printer::blockAll || Printer::zMotion.scanInProgress() || PrintLine::directMoveActive())
        return false;
    return !move || (Printer::pause.allowsQueueAdvance() && move->isXOrYMove() && !move->isZMove());
}
uint32_t __attribute__((noinline)) StepExecutor::correctionDeadline() {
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
    if (Printer::blockAll || Printer::zMotion.scanInProgress()) {
        return false;
    }

    if (!motorWake.readyFor(4) && !Printer::isAxisHomed(Z_AXIS))
        return false;
    return Printer::zMotion.correctionDelaysQueue(Printer::doHeatBedZCompensation);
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

        case QueueTask::EnableZCompensation: // M3001
        {
            Printer::enableCMPnow();
            queue.retireFront();
            return 1000;
        }

        case QueueTask::DisableZCompensation: // M3000
        {
            // disable the z compensation
            Printer::disableCMPnow(); // Hier nicht unbedingt warten, das soll im fluss der queue einfach abgeschaltet werden. zu große abstände regelt die needCmpWait
            queue.retireFront();
            return 1000;
        }

        case QueueTask::EnableSenseOffset: // M3909
        {
            Printer::enableSenseOffsetnow();
            queue.retireFront();
            return 1000;
        }

        default: {
            // this is an unknown task - we should never end up here
            queue.retireFront();
            return 1000;
        }
        }

        // Lookahead holds a block until it has refreshed a queued step profile.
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

            long wait = move->getWaitTicks();
            queue.retireFront();
            return (wait); // waste some time for path optimization to fill up
        }

        if (!enableSteppers(*move)) {
            HAL::forbidInterrupts();
            queue.releaseFront(); // still not executing; lookahead may replan
            return 2000;
        }
        adjustDirections(*move);
        directionOwner = DirectionOwner::Queued;
        move->fixStartAndEndSpeed();

        queuedPrimarySteps = move->delta[move->primaryAxis];
        stepErrors[FOR_QUEUE].start(queuedPrimarySteps);
        stepClocks[FOR_QUEUE].start(move->stepProfile.vStart);
        nominalFeedrate_ = move->fullSpeed;

        // A new segment owns its first period and starts with one slot.
        // Do not advance its ramp using the previous segment's speed.
        queuedCadence.reset();
        if (move->stepProfile.cadence.distanceCandidate())
            return startQueuedEnergy(*move);
        queuedRate = move->stepProfile.vStart;
        const uint32_t startPeriod = HAL::CPUDivU2(queuedRate ? queuedRate : 1);
        stepIntervalTicks = startPeriod < minimumStepIntervalTicks
            ? minimumStepIntervalTicks : startPeriod;
        stepsPerTimerCall = 1;

        HAL::forbidInterrupts();

        updateAdvanceSteps(*move, queuedRate);

        return (stepIntervalTicks >> 1); // Wait 50% to next interrupt.
    }

    if (move->stepProfile.cadence.distanceCandidate()) {
        auto& clock=stepClocks[FOR_QUEUE];
        if (clock.epochs==1) return 1000; // invalid arm: no nominal slot
        if (clock.epochs==2 || directionOwner!=DirectionOwner::Queued) {
            directionOwner=DirectionOwner::Queued;
            nominalFeedrate_=move->fullSpeed;
            adjustDirections(*move);
            HAL::allowInterrupts();
            return startQueuedEnergy(*move);
        }
    }
    if (directionOwner != DirectionOwner::Queued) {
        directionOwner = DirectionOwner::Queued;
        nominalFeedrate_ = move->fullSpeed;
        adjustDirections(*move);
        updateAdvanceSteps(*move, queuedRate);
    }

    return performMove<FOR_QUEUE>(move);
} // performQueueMove

// A pause/direct-owner admission invalidates an armed queue boundary,
// but never its already completed Bresenham/position prefix. On resume
// the candidate re-arms from rest rather than consuming the stale arm.
// Only Timer1 writes the clock. A direct-owned wait is not cancelled.
bool StepExecutor::suspendQueuedEnergy() {
    const auto* move=PrintLine::queue.active();
    if (!move || !move->stepProfile.cadence.distanceCandidate() ||
        directionOwner!=DirectionOwner::Queued) return false;
    auto& clock=stepClocks[FOR_QUEUE];
    if (!clock.epochs) clock.epochs=2;
    return true;
}

// Every caller has a fixed XY axis and motion owner. Retain the shared
// semantics, but propagate those constants through masks and array indices
// instead of doing variable shifts and pointer multiplication per limit hit.
template <int8_t limitDirection>
static inline __attribute__((always_inline)) bool canStepAtXYLimit(uint8_t axis, PrintLine* move, uint8_t forQueue) {
    auto& xy = Printer::xyMotion;
    const bool towardLimit = limitDirection > 0 ? move->isPositiveMoveOfAxis(axis) : move->isNegativeMoveOfAxis(axis);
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
    if (Printer::isMaxEndstopHit(axis)) {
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
        if (move->isNegativeMoveOfAxis(axis))
            return !xy.repayQueuedOvertravel(axis, -1);
        if (move->isPositiveMoveOfAxis(axis))
            return !xy.repayQueuedOvertravel(axis, 1);
    }
    return true;
}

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
        if (!guardedStartup && !direct.directProfile.valid) {
            HAL::allowInterrupts();
            finishMove(direct,false);
            return 1000;
        }
        if (!(direct.flags & FLAG_SCAN_PATH) &&
            (Printer::blockAll || (guardedStartup &&
             (Printer::printJob.commandsBlocked() || !Printer::isAxisHomed(direct.primaryAxis))))) {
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
        directionOwner = DirectionOwner::Direct;

        // Publish the phase and the multibyte feedrate coherently; the
        // remaining clock/error initialization is exclusively Timer1-owned.
        nominalFeedrate_ = direct.fullSpeed;
        if (!guardedStartup) HAL::allowInterrupts();
        directPrimarySteps = direct.delta[direct.primaryAxis];
        stepErrors[FOR_DIRECT].start(directPrimarySteps);
        stepClocks[FOR_DIRECT].start(direct.stepProfile.vStart);
        if (direct.flags & FLAG_GUARDED_STOP_MASK) {
            // Guarded direct moves have their own time clock; never
            // overwrite the suspended queued period or selected group.
            const speed_t start = direct.stepProfile.vStart ? direct.stepProfile.vStart : 1;
            // The interval lookup reads immutable Flash only. Timer1's own
            // vector is already excluded; neither Advance nor thermal/UART
            // IRQs read or write this interval. Let them run during lookup.
            HAL::allowInterrupts();
            const uint32_t interval = HAL::CPUDivU2(start);
            asm volatile("" : : "g"(interval) : "memory");
            HAL::forbidInterrupts();
            guardedIntervalTicks = interval < minimumStepIntervalTicks ? minimumStepIntervalTicks : interval;
        }

        if (!guardedStartup) {
            auto& clock=stepClocks[FOR_DIRECT];
            clock.ticks=uint32_t(clock.peak)*clock.peak;
            HAL::allowInterrupts();
            const uint32_t delay=armDirectStep(direct);
            if (!delay) {
                finishMove(direct,false);
                return 1000;
            }
            // No Advance lead before a cancellable first nominal step.
            // The first completed boundary publishes its actual rate.
            return delay;
        }
        updateAdvanceSteps(direct, direct.stepProfile.vStart);

        return (guardedIntervalTicks >> 1); // Wait 50% to next interrupt.
    }

    if (directionOwner != DirectionOwner::Direct) {
        directionOwner = DirectionOwner::Direct;
        nominalFeedrate_ = direct.fullSpeed;
        adjustDirections(direct);
        updateAdvanceSteps(direct, stepClocks[FOR_DIRECT].peak);
    }

    return performMove<FOR_DIRECT>(&direct);
} // performDirectMove

// Called with I=1 and OCIE1A excluded. All mutable execution data is
// Timer1-owned. Only the stop-phase byte can change while calculating.

uint32_t StepExecutor::armDirectStep(PrintLine& move) {
    auto& clock=stepClocks[FOR_DIRECT];
    const auto& limits=move.directProfile;
    if (!limits.valid || move.stepsRemaining<=0) return 0;
    const auto root=[](uint32_t energy) -> uint16_t {
        if (!energy) return 0;
        const uint16_t r=HAL::integerSqrt(static_cast<int32_t>(energy));
        return uint32_t(r)*r>energy ? uint16_t(r-1) : r;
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
                end=diff<=limits.drop?cap:before+limits.drop;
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
                const uint32_t halfDrop=limits.drop/2;
                denom=root(limits.ceiling<halfDrop?limits.ceiling:halfDrop);
            }
            if (denom)
                ticks=before==limits.ceiling && end==before
                    ? limits.plateauTicks : PreparedDirectProfile::ceilEnergyPeriod(denom);
        }
        // Even a rejected normal plan must observe a concurrent stop
        // before returning, exactly as with the previous aggregate plan.
        if (!stopping && PrintLine::directStopping(move.task)) {
            stopping=true;
            continue;
        }
        if (!ticks || ticks>0xffffffUL) return 0;
        clock.ticks=end;
        clock.peak=nextRoot;
        return ticks<minimumStepIntervalTicks ? minimumStepIntervalTicks : ticks;
    }
    return 0; // the second iteration is always stopping
}

// Diagnostic first integration uses rest-to-rest segments, not the
// unqualified mechanical join policy. Selection remains disabled in
// MotionPlanner. All arithmetic and real STEP emission use the same
// executor/guard/Advance owners as the legacy path.
uint32_t StepExecutor::startQueuedEnergy(PrintLine& move) {
    auto& clock=stepClocks[FOR_QUEUE];
    clock.start(0);
    queuedRate=0;
    // Both first activation and re-arm own a stationary entry. Release
    // any previous lead before waiting for the first physical slot.
    updateAdvanceSteps(move,0);
    stepsPerTimerCall=1;
    queuedCadenceScale=UINT16_MAX;
    const uint16_t maximum=move.stepProfile.vMax;
    const uint32_t acceleration=move.lookahead.accelerationPrim;
    // Freeze the admitted scalar domain at activation. The marker is
    // diagnostic only; the future planner must supply this rate cap.
    if (maximum && maximum<=31250 && acceleration &&
        acceleration<1024000000UL) {
        const uint32_t ceiling=uint32_t(maximum)*maximum;
        clock.steps=(ceiling-1)/(acceleration<<1)+1;
        const uint32_t delay=armQueuedEnergy(move);
        if (delay) return delay;
    }
    // Never retire an unexecuted path on a failed arm. This diagnostic
    // fence is not a production terminal-fault handling claim.
    clock.epochs=1;
    return 1000;
}

uint32_t StepExecutor::armQueuedEnergy(PrintLine& move) {
    auto& clock=stepClocks[FOR_QUEUE];
    // Activation admitted these immutable bounds; each successful
    // arm keeps energy <= ceiling and publishes its exact floor root.
    if (move.stepsRemaining<=0) return 0;
    const uint16_t maximum=move.stepProfile.vMax;
    const uint16_t scale=move.primaryAxis<=Y_AXIS ? Printer::digitCompensation.intervalScale():0;
    if (queuedCadenceScale!=scale) {
        queuedCadenceScale=scale;
        queuedCadencePeriod=scale ? uint16_t(uint32_t(maximum)*1024UL/scale):maximum;
    }
    const uint32_t ceiling=uint32_t(maximum)*maximum;
    const uint32_t drop=move.lookahead.accelerationPrim<<1;
    const uint32_t left=uint32_t(move.stepsRemaining-1);
    const uint32_t cap=left>=clock.steps?ceiling:drop*left;
    const uint32_t target=uint32_t(queuedCadencePeriod)*queuedCadencePeriod;
    const uint32_t end=PreparedQueuedProfile::boundedReducedEnergy(clock.ticks,drop,cap,target);
    if (end==PreparedQueuedProfile::invalidEnergy) return 0;
    const auto root=[](uint32_t energy) -> uint16_t {
        if (!energy) return 0;
        const uint16_t r=HAL::integerSqrt(static_cast<int32_t>(energy));
        return uint32_t(r)*r>energy ? uint16_t(r-1):r;
    };
    const uint16_t nextRoot=end==clock.ticks?clock.peak:
        end==target?queuedCadencePeriod:root(end);
    uint16_t denom=uint16_t(clock.peak+nextRoot);
    uint32_t restFloor=0;
    if (!denom) {
        const uint32_t half=drop/2;
        denom=root(half<ceiling?half:ceiling);
        if (!denom) return 0;
        restFloor=PreparedQueuedProfile::reductionRestFloor(maximum,scale);
    }
    uint32_t delay=PreparedDirectProfile::ceilEnergyPeriod(denom);
    if (delay<restFloor) delay=restFloor;
    clock.ticks=end;
    clock.peak=nextRoot;
    stepIntervalTicks=delay;
    return delay;
}

// Share the actual elapsed-time and gain publication between ramp phases.
// Cruise and the first deceleration publication need no multiplication.
__attribute__((noinline)) speed_t StepExecutor::nextStepSpeed(PrintLine& move, StepClock& clock, uint8_t pulses, uint32_t interval) {
    const auto& stepProfile = move.stepProfile;
    clock.steps += pulses;
    const bool accelerating = clock.steps <= stepProfile.accelSteps;
    if (!accelerating) {
        if (move.stepsRemaining > static_cast<int32_t>(stepProfile.decelSteps))
            return stepProfile.accelSteps ? clock.peak : stepProfile.vMax;

        if (!(move.flags & FLAG_DECELERATING)) {
            clock.ticks = 0;
            clock.epochs = 0;
            move.flags |= FLAG_DECELERATING;
            // gain(0, acceleration, 0) is identically zero.
            return RampArithmetic::decelerate(clock.peak, stepProfile.vEnd, 0);
        }
    }

    // Nominal period <=16000000 ticks and <=20 completed slots:
    // this product fits uint32_t before the single epoch update.
    RampArithmetic::advance(clock.ticks, clock.epochs,
        RampArithmetic::periodProduct(interval, pulses));
    const auto increment = RampArithmetic::gain(clock.ticks, stepProfile.fAcceleration, clock.epochs);
    if (!accelerating)
        return RampArithmetic::decelerate(clock.peak, stepProfile.vEnd, increment);
    clock.peak = RampArithmetic::accelerate(stepProfile.vStart, stepProfile.vMax, increment);
    return clock.peak;
}

// Isolate completion from step scheduling.
inline void StepExecutor::finishMove(PrintLine& move, bool queued) {
    move.dir &= ~240;
    Extruder::current->stepperDirection = 0;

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

// The interval scale has a sole foreground publisher. No nested IRQ
// changes it while Timer1 is executing. A resumed queued group completes
// under its armed period, then closes the actual prefix if the live scale
// has changed. Direct and CMP-only paths do not consume the cursor.
uint8_t StepExecutor::consumeQueuedCadence(const PrintLine& move, uint8_t actual, bool finished) {
    const uint16_t scale = move.primaryAxis <= Y_AXIS ? Printer::digitCompensation.intervalScale() : 0;
    return queuedCadence.consume(actual, finished || scale != queuedCadenceScale);
}

// Cold horizon preparation only: keep its wide arithmetic out of the pulse loop.
long StepExecutor::armQueuedCadence(PrintLine* move, uint32_t interval) {
    stepsPerTimerCall = 1;
    if (move->isNoMove() || move->stepsRemaining <= 0) {
        finishMove(*move, true);
        return interval >> 1;
    }
    // Never narrow a slow period. At slow rates use one physical
    // slot/publication; the next logical boundary may arm a horizon.
    if (interval > UINT16_MAX)
        return interval;
    uint32_t phaseRemaining = uint32_t(move->stepsRemaining);
    const auto& clock = stepClocks[FOR_QUEUE];
    const auto& profile = move->stepProfile;
    if (clock.steps < profile.accelSteps) {
        const uint32_t left = profile.accelSteps-clock.steps;
        if (left < phaseRemaining) phaseRemaining = left;
    } else if (phaseRemaining > profile.decelSteps) {
        phaseRemaining -= profile.decelSteps;
    }
    queuedCadence.start(profile.cadence, phaseRemaining);
    queuedCadencePeriod = uint16_t(interval);
    queuedCadenceScale = move->primaryAxis <= Y_AXIS ? Printer::digitCompensation.intervalScale() : 0;
    stepsPerTimerCall = queuedCadence.armed();
    return uint32_t(queuedCadencePeriod) * stepsPerTimerCall;
}

template<uint8_t forQueue>
long StepExecutor::performMove(PrintLine* move) {
    static_assert(forQueue == FOR_QUEUE || forQueue == FOR_DIRECT, "Invalid execution owner");
    auto& errors = stepErrors[forQueue];
    const auto guard = forQueue ? GuardedStop::Normal :
        static_cast<GuardedStop>(move->flags & FLAG_GUARDED_STOP_MASK);
    const bool guarded = guard != GuardedStop::Normal;
    const bool energyDirect = !forQueue && !guarded;
    const bool energyQueued = forQueue && move->stepProfile.cadence.distanceCandidate();
    const bool scan = !forQueue && (move->flags & FLAG_SCAN_PATH);
    const bool retreat = scan && (move->flags & FLAG_MECHANICAL_RETREAT);
    if (guarded) {
        // Timer1 is the only pulse owner. Check the requested home switch
        // before each pulse, also on the tick following the final pulse.
        // Never bypass the ordinary directional hardware/software limits.
        const bool cancelled = scan
            ? (!Printer::zStepperEnabled() ||
               ((move->flags & FLAG_SCAN_REFERENCE_REQUIRED) && !Printer::zMotion.isHomed()) ||
               (retreat ? (!Printer::blockAll || !PrintLine::mechanicalRetreatActive())
                        : (Printer::blockAll || Printer::printJob.commandsBlocked() ||
                           Calibration::scanSession.aborting())))
            : (Printer::blockAll || Printer::printJob.commandsBlocked() ||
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
    const bool zPrimary = forQueue && move->primaryAxis == Z_AXIS;
    fast8_t max_loops = (guarded || energyDirect || energyQueued || zPrimary) ? 1 : stepsPerTimerCall;
    if (move->stepsRemaining < max_loops)
        max_loops = move->stepsRemaining;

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
                if (!completed)
                    return retry; // preserve the armed profile and all slot state
                break; // account only the completed prefix, never the rejected slot
            }
        }
#endif


        // Do not partially execute an overflowing E/XYZ transaction.
        // A nested Advance service can only move debt toward zero;
        // it cannot consume the reserved two-step capacity.
        if (move->isEMove() && Printer::extrusionOutput.advanceEnabled() &&
            !Printer::extrusionOutput.blocked() &&
            !Printer::extrusionOutput.canAcceptBaseSteps(move->isEPositiveMove()) &&
            errors.value[E_AXIS] < move->delta[E_AXIS]) {
            if (!completed)
                return minimumStepIntervalTicks;
            break;
        }

        if (move->isEMove()) {
            HAL::allowInterrupts();
            bool doESteps = forQueue
                ? errors.advanceQueued(E_AXIS, move->delta[E_AXIS], queuedPrimarySteps)
                : errors.advance(E_AXIS, move->delta[E_AXIS]);
            if (doESteps && !forQueue)
                errors.account(E_AXIS, directPrimarySteps);

            // Queue overtravel belongs to the frozen print path. The pressure guard applies to both paths.
            if (Printer::extrusionOutput.blocked() || (forQueue && hasQueuedOvertravel())) {
                doESteps = false;
            }
            HAL::forbidInterrupts();

            if (doESteps) {
                const bool forward = move->isEPositiveMove();
                const int8_t dir = forward ? 1 : -1;
                if (Printer::extrusionOutput.advanceEnabled())
                    Printer::extrusionOutput.addSteps(dir);
                else
                {
                    Extruder::step();
                }
                if (!forQueue)
                    Printer::pause.recordDirectExtrusion(dir);

                if (forQueue && Printer::extrusionCompensation.addBaseStep(forward)) {
                    if (Printer::extrusionOutput.advanceEnabled()) {
                        Printer::extrusionOutput.addSteps(dir);
                        Printer::extrusionCompensation.consumeExtraStep(forward);
                    } else {
                        // The fixed-point normalization is not a timing guarantee.
                        Extruder::unstep();
#ifdef __AVR__
                        static_assert(F_CPU == 16000000UL, "requalify ECMP pulse timing for another clock");
                        // Minimum 31 CPU cycles (1.9375 us), independent of optimizer.
                        // GCC knows the instruction size of its fixed-cycle delay.
                        // A hidden .rept expansion can defeat AVR short-branch sizing.
                        asm volatile("" ::: "memory");
                        __builtin_avr_delay_cycles(31);
                        asm volatile("" ::: "memory");
#endif
                        Printer::extrusionCompensation.consumeExtraStep(forward);
                        Extruder::step();
                    }
                }
            }
        }

        if (move->isXMove()) {
            if (forQueue ? errors.advanceQueued(X_AXIS, move->delta[X_AXIS], queuedPrimarySteps)
                         : errors.advance(X_AXIS, move->delta[X_AXIS])) {
                HAL::allowInterrupts();
                int8_t dir = (Printer::getXDirectionIsPos() ? 1 : -1);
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
                const bool continuing = Printer::zMotion.stepPath(path, move->isZPositiveMove() ? 1 : -1);
#ifdef __AVR__
                if ((energyDirect || energyQueued) && move->primaryAxis==Z_AXIS) primaryAnchor=TCNT1;
#endif
                if (!continuing)
                    move->setMoveOfAxisFinished(Z_AXIS);

                if (!forQueue && continuing)
                    errors.account(Z_AXIS, directPrimarySteps);
            }
        }
        else if (move->isXOrYMove()) {
            StepExecutor::stepSlowedZCompensation(); // Z is free here. This is no Z-Move
        }

        move->stepsRemaining--;


        if (!Printer::extrusionOutput.advanceEnabled())
            Extruder::unstep();

        Printer::endXYZSteps();
        ++completed;

        // All base STEP outputs and their position accounting are settled.
        // Timer1's own compare stays masked, but other pending IRQs must
        // get a service opportunity between packed pulses. AVR executes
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
        uint32_t delay=0;
        if (!move->isNoMove() && move->stepsRemaining>0) {
            const auto& limits=move->directProfile;
            // Both the current and next distance-domain boundary are
            // exactly at the prepared ceiling. No root, divide, horizon
            // multiplication or generic planner call on this path.
            if (limits.valid && clock.ticks==limits.ceiling &&
                uint32_t(move->stepsRemaining)>limits.horizon &&
                limits.plateauTicks && limits.plateauTicks<=0xffffffUL &&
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
        queuedRate=finished ? 0 : clock.peak;
        updateAdvanceSteps(*move,queuedRate);
        if (finished) {
            finishMove(*move,true);
            return 1000;
        }
        const uint32_t delay=armQueuedEnergy(*move);
        if (!delay) {
            clock.epochs=1;
            return 1000;
        }
        // Initial candidate deliberately does not repay the next entry
        // prefix. Compare-tail clamping/nested service remain separate
        // linked deadline gates, not permission to increase speed.
        return delay+directAnchor;
    }
    // Only an actual completed physical prefix may advance a logical
    // horizon. A zero-progress admission retry returned above without
    // changing the cursor. Suspension keeps the old rate and cursor.
    if (forQueue && queuedCadence.active()) {
        const bool finished = move->isNoMove() || move->stepsRemaining <= 0;
        const uint8_t publication = consumeQueuedCadence(*move, completed, finished);
        if (!publication && !finished) {
            stepsPerTimerCall = queuedCadence.armed();
            return uint32_t(queuedCadencePeriod) * stepsPerTimerCall;
        }
        completed = publication;
    }
    const uint32_t previousPeriod = forQueue ? stepIntervalTicks : guardedIntervalTicks;
    const speed_t v = nextStepSpeed(*move, stepClocks[forQueue], completed, previousPeriod);
    // The queued rate and *unscaled* nominal period have the same sole
    // Timer1 owner, including across guarded/direct suspension. Activation
    // initializes both; neither DigitFlow nor CMP writes the cached period.
    // Retain every Advance publication and every ramp update. Only the
    // immutable reciprocal lookup and redundant period store are skipped.
    updateAdvanceSteps(*move, v);
    uint32_t period = previousPeriod;
    if (!forQueue || v != queuedRate || !v) {
        const uint32_t rawPeriod = HAL::CPUDivU2(v);
        period = rawPeriod < minimumStepIntervalTicks
            ? minimumStepIntervalTicks : rawPeriod;
        if (forQueue) {
            queuedRate = v;
            stepIntervalTicks = period;
        } else {
            guardedIntervalTicks = period;
        }
    }

    unsigned long interval = period;

    const uint16_t digitFlowScale = Printer::digitCompensation.intervalScale();
    if (digitFlowScale && forQueue && move->primaryAxis <= Y_AXIS) {
        // Split the nominal period at bit 16. The low product fits
        // uint32_t even for a full uint16_t scale; the upper product
        // contributes exactly at bit 6 after Q10 scaling. This avoids
        // wraparound at slow feedrates without a hot-path 64-bit multiply.
        const uint16_t upperPeriod = uint16_t(period >> 16);
        interval = uint32_t(uint16_t(period)) * digitFlowScale;
#if defined(__AVR__)
        // AVR-GCC -Os emits ten iterations of a 32-bit shift.
        // Discard the low byte, then shift the remaining 24 bits twice.
        // Exactly the low unsigned 32-bit product >> 10.
        static_assert(sizeof(interval) == 4, "AVR interval width");
        __asm__ volatile(
            "mov %A[value],%B[value] \n\t"
            "mov %B[value],%C[value] \n\t"
            "mov %C[value],%D[value] \n\t"
            "clr %D[value] \n\t"
            "lsr %C[value] \n\t"
            "ror %B[value] \n\t"
            "ror %A[value] \n\t"
            "lsr %C[value] \n\t"
            "ror %B[value] \n\t"
            "ror %A[value]"
            : [value] "+r"(interval)
            :
            : "cc");
#else
        interval >>= 10;
#endif
        if (upperPeriod) {
            uint32_t upperProduct = uint32_t(upperPeriod) * digitFlowScale;
#if defined(__AVR__)
            // The product is at most (16000000 >> 16) * 65535,
            // so shifting left by a byte cannot discard any live bit.
            // Byte shift then two right shifts: 12 straight instructions
            // instead of the compiler's six 32-bit shift iterations.
            static_assert((uint64_t(F_CPU) >> 16) * UINT16_MAX <= 0xffffff,
                          "upper Q10 product fits three bytes");
            __asm__ volatile(
                "mov %D[value],%C[value] \n\t"
                "mov %C[value],%B[value] \n\t"
                "mov %B[value],%A[value] \n\t"
                "clr %A[value] \n\t"
                "lsr %D[value] \n\t"
                "ror %C[value] \n\t"
                "ror %B[value] \n\t"
                "ror %A[value] \n\t"
                "lsr %D[value] \n\t"
                "ror %C[value] \n\t"
                "ror %B[value] \n\t"
                "ror %A[value]"
                : [value] "+r"(upperProduct)
                :
                : "cc");
#else
            upperProduct <<= 6;
#endif
            interval += upperProduct;
        }
    }

    // Prepared cadence scheduling begins here. The old path stays the
    // default until the workload-specific admission table is qualified.
    // Nominal Z and guarded/direct motion keep the existing policy.
    if (forQueue && move->stepProfile.cadence.enabled() && !move->isZMove())
        return armQueuedCadence(move, interval);

    // Packing keeps the legacy threshold and pulse count at the former
    // factory default. The last addition cannot reach twice the threshold.
    static_assert(legacyPackingIntervalTicks <= UINT16_MAX / 2,
                  "Packed interval must fit in uint16_t");
    if (forQueue) stepsPerTimerCall = 1;
    // A group cannot be considered delivered merely because its
        // intended duration was scheduled. Z-primary paths are deliberately
        // single-slot here; mixed-axis selection remains under investigation.
    if (forQueue && !guarded && !zPrimary && interval < legacyPackingIntervalTicks) {
        const uint16_t oneInterval = static_cast<uint16_t>(interval);
        uint16_t packedInterval = oneInterval;
        uint8_t pulses = 1;
        do {
            packedInterval += oneInterval;
            ++pulses;
        } while (packedInterval < legacyPackingIntervalTicks);
        interval = packedInterval;
        stepsPerTimerCall = pulses;
    }

    // A guarded switch or scan move gets one final settled validation at
    // the next timer tick, even if its last allowed pulse used up the
    // distance. Scan completion must still observe cancellation, driver
    // disable and reference loss before publishing the idle slot.
    if (move->isNoMove() || (move->stepsRemaining <= 0 &&
        (!guarded || (!scan && guard == GuardedStop::Distance)))) {
        finishMove(*move, forQueue);
        interval >>= 1; // The two half-intervals allow time to set up the next move.
    }

    return interval;
} // performMove
