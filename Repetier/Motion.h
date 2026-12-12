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

// Prepared move representation and queue interface shared by the foreground planner and timer executor.

#pragma once

#include <stdint.h>
#include <string.h>
#include "QueueTask.h"
#include "ManualMotion.h"
#include "PreparedDirectProfile.h"

/** Marks the first step of a new move */
constexpr int FLAG_WARMUP = 1;
constexpr int FLAG_NOMINAL = 2;
constexpr int FLAG_DECELERATING = 4;
constexpr int FLAG_QUEUE_TASK = 8;
constexpr int FLAG_ABORT_AT_ENDSTOPS = 16;
// Direct-slot-only stop mode. Both bits denote a distance request or a
// switch request whose condition was reached; the foreground knows which.
constexpr int FLAG_GUARDED_STOP_MASK = 96;
// Queue-only. An identical second G1 shares storage, never the first
// segment's Bresenham phase or the first segment's completion event.
constexpr int FLAG_REPEAT = 32;
constexpr int FLAG_REPEAT_DONE = 64;
constexpr int FLAG_BLOCKED = 128;
// Direct-slot-only aliases. Publish phase last; queued semantics unchanged.
constexpr int FLAG_SCAN_PATH = FLAG_QUEUE_TASK;
constexpr int FLAG_MECHANICAL_RETREAT = FLAG_BLOCKED;
constexpr int FLAG_SCAN_REFERENCE_REQUIRED = FLAG_NOMINAL;

constexpr int FLAG_JOIN_EXTRUDING = 8;           // Positive post-flow E demand before base-step rounding.
constexpr int FLAG_JOIN_RETRACTING = 16;          // Negative post-flow E demand before base-step rounding.
constexpr int FLAG_JOIN_STEP_PROFILE_READY = 1;  // The foreground has prepared the step ramp.
constexpr int FLAG_JOIN_END_FIXED = 2;            // The right speed is fixed. Don't check this block or any block to the left.
constexpr int FLAG_JOIN_START_FIXED = 4;          // The left speed is fixed. Don't check left block.
constexpr int FLAG_JOIN_HOST = 128;               // Ordinary optimized, unguarded host motion.
constexpr int FLAG_JOIN_GRID = 64;               // Exact primary energy crosses this boundary.

enum DirectMovePhase : char {
    DIRECT_IDLE,
    DIRECT_PREPARING,
    DIRECT_PREPARING_STOPPABLE,
    DIRECT_PREPARING_STOPPED,
    DIRECT_PREPARED,
    DIRECT_PREPARED_STOPPABLE,
    DIRECT_RUNNING,
    DIRECT_RUNNING_STOPPABLE,
    // Same physical owner/path, but the foreground/PWM has requested
    // a finite running tail. No 32-bit counter write by the requester.
    DIRECT_RUNNING_STOPPING,
    DIRECT_RUNNING_STOPPABLE_STOPPING,
    DIRECT_PREPARED_CANCELLED,
};

enum class GuardedStop : uint8_t { Normal = 0, Closed = 32, Open = 64, Distance = 96 };
enum class GuardedMoveOwner : uint8_t { Diagnostic, Presentation };
enum class GuardedMoveStatus : uint8_t { Denied, Cancelled, Limit, SwitchReached, PositionReached };
struct GuardedMoveResult {
    GuardedMoveStatus status;
    int32_t positionSteps;
};

enum class QueueMoveResult : uint8_t { Rejected, NoMotion, Published };

constexpr int FOR_DIRECT = 0;
constexpr int FOR_QUEUE = 1;

class MoveTarget;
class MoveQueue;
class PrintLine {
    friend class MoveQueue;
    friend class MotionPlanner;
    friend class StepExecutor;
    friend class FirstModelLayer;

private:
    uint8_t joinFlags;
    volatile uint8_t flags;

    static MoveQueue queue;
    static PrintLine direct;
    static void publishWarmup();
    inline bool isStepProfileReady() const {
        return joinFlags & FLAG_JOIN_STEP_PROFILE_READY;
    } // isStepProfileReady

    inline void invalidateStepProfile() {
        joinFlags &= ~FLAG_JOIN_STEP_PROFILE_READY;
    } // invalidateStepProfile

    inline void markStepProfileReady() {
        joinFlags |= FLAG_JOIN_STEP_PROFILE_READY;
    } // markStepProfileReady

    static bool directStopping(char phase) {
        return phase==DIRECT_RUNNING_STOPPING || phase==DIRECT_RUNNING_STOPPABLE_STOPPING;
    }
    static bool directRunningStoppable(char phase) {
        return phase==DIRECT_RUNNING_STOPPABLE || phase==DIRECT_RUNNING_STOPPABLE_STOPPING;
    }

    static bool directMovePreparing(char phase) {
        return phase >= DIRECT_PREPARING && phase <= DIRECT_PREPARING_STOPPED;
    }

    uint8_t primaryAxis;
    uint8_t dir;                 ///< Direction of movement. 1 = X+, 2 = Y+, 4= Z+, values can be combined.
    int32_t delta[4];            ///< Steps we want to move.
    float fullSpeed; ///< Segment feed in mm/s, also published to the status display.

    // Lookahead revises these values while the slot is owned by the planner.
    struct LookaheadData {
        float speedX;
        float speedY;
        float speedZ;
        float speedE;
        // Only the pair planner reads the reciprocal. After publishing
        // the successor this word can hold the suffix braking bound.
        float invFullSpeed;
        uint32_t gridExit() const {
            uint32_t energy;
            memcpy(&energy,&invFullSpeed,sizeof(energy));
            return energy;
        }
        void setGridExit(uint32_t energy) {
            memcpy(&invFullSpeed,&energy,sizeof(energy));
        }
        // The last slot needs distance for admission and repeat matching.
        // On a closed grid link retain the braking credit of its successor
        // instead. Neither the active path nor Timer1 consumes this word.
        float distance;
        uint32_t successorGain() const {
            uint32_t gain;
            memcpy(&gain,&distance,sizeof(gain));
            return gain;
        }
        void setSuccessorGain(uint32_t gain) {
            memcpy(&distance,&gain,sizeof(gain));
        }
        uint32_t accelerationPrim;
    };

    // Common prepared fields read by Timer1.
    struct StepProfile {
        speed_t vMax;
        speed_t vStart;
        speed_t vEnd;
        // Q16 gain <= 32768 for normal host moves, <= 16384 otherwise.
        uint16_t advanceL;
    };
#ifdef __AVR__
    static_assert(sizeof(StepProfile)==8, "Compact active step profile");
#endif

    // Queued moves retain lookahead. Direct moves publish distance-domain
    // limits; fixed-rate scans only publish the prepared plateau period.
    static_assert(sizeof(PreparedDirectProfile::Limits)<=sizeof(LookaheadData), "Direct profile must not enlarge queue slots");
    union {
        LookaheadData lookahead;
        PreparedDirectProfile::Limits directProfile;
    };
    StepProfile stepProfile;

    void setAxisSteps(uint8_t axis, int32_t steps);
    void setSegmentGeometry(const float axisDistanceMM[], bool conservativeUpper = false);

    int32_t stepsRemaining; ///< Remaining steps, until move is finished
    // Queue commands and the dedicated direct slot share the original one-byte storage.
    volatile char task;
    QueueTask queueTaskId() const { return static_cast<QueueTask>(static_cast<uint8_t>(task)); }
    void setQueueTaskId(QueueTask value) { task = static_cast<char>(value); }

public:
    static bool directMoveActive() { return direct.task != DIRECT_IDLE; }
    static bool mechanicalRetreatActive() {
        const char phase = direct.task;
        return (phase == DIRECT_PREPARED || phase == DIRECT_RUNNING || phase == DIRECT_RUNNING_STOPPING || phase == DIRECT_PREPARED_CANCELLED) &&
               (direct.flags & (FLAG_SCAN_PATH | FLAG_MECHANICAL_RETREAT)) ==
                   (FLAG_SCAN_PATH | FLAG_MECHANICAL_RETREAT) &&
               direct.isZPositiveMove() && !direct.isXOrYMove() && !direct.isEMove();
    }
    static bool hasStoppableDirectMove() {
        const char task = direct.task;
        return task == DIRECT_PREPARING_STOPPABLE || task == DIRECT_PREPARED_STOPPABLE || directRunningStoppable(task);
    }

    inline void setStartSpeedFixed(bool newState) {
        joinFlags = (newState ? joinFlags | FLAG_JOIN_START_FIXED : joinFlags & ~FLAG_JOIN_START_FIXED);
    } // setStartSpeedFixed

    inline void fixStartAndEndSpeed() {
        joinFlags |= FLAG_JOIN_END_FIXED | FLAG_JOIN_START_FIXED;
    } // fixStartAndEndSpeed

    inline bool isEndSpeedFixed() {
        return joinFlags & FLAG_JOIN_END_FIXED;
    } // isEndSpeedFixed

    inline void setEndSpeedFixed(bool newState) {
        joinFlags = (newState ? joinFlags | FLAG_JOIN_END_FIXED : joinFlags & ~FLAG_JOIN_END_FIXED);
    } // setEndSpeedFixed

    inline bool isWarmUp() const {
        return flags & FLAG_WARMUP;
    } // isWarmUp

    inline uint8_t getWaitForXLinesFilled() {
        // This function seems to produce a pausing if X_AXIS is the primary axis
        // or if y is the primary axis and only one line in queue
        // or if z axis is the primary and only two lines in queue
        // or if e axis is the primary and only three lines in queue
        //
        // ?????? :D But still original Repetier
        return primaryAxis;
    } // getWaitForXLinesFilled

    inline void setWaitForXLinesFilled(uint8_t b) {
        primaryAxis = b;
    } // setWaitForXLinesFilled

    inline void block() {
        flags |= FLAG_BLOCKED;
    } // block

    inline void unblock() {
        flags &= ~FLAG_BLOCKED;
    } // unblock

    inline bool isBlocked() {
        return flags & FLAG_BLOCKED;
    } // isBlocked

    // If we reach endstops or softendstops we have two options:
    // 1) abort the move and place coordinate to "is"
    // 2) stop the physical move but let "the virtual" coordinates flow. Hereby we can revert the coordinates by moving the other way.
    inline bool isAbortAtEndstops() {
        return flags & FLAG_ABORT_AT_ENDSTOPS;
    } // isAbortAtEndstops

    inline bool isNominalMove() {
        return flags & FLAG_NOMINAL;
    } // isNominalMove

    inline void setNominalMove() {
        flags |= FLAG_NOMINAL;
    } // setNominalMove

    inline bool isXPositiveMove() {
        return (dir & 17) == 17;
    } // isXPositiveMove

    inline bool isXNegativeMove() {
        return (dir & 17) == 16;
    } // isXNegativeMove

    inline bool isYPositiveMove() {
        return (dir & 34) == 34;
    } // isYPositiveMove

    inline bool isYNegativeMove() {
        return (dir & 34) == 32;
    } // isYNegativeMove

    inline bool isZPositiveMove() {
        return (dir & 68) == 68;
    } // isZPositiveMove

    inline bool isZNegativeMove() {
        return (dir & 68) == 64;
    } // isZNegativeMove

    inline bool isEPositiveMove() {
        return (dir & 136) == 136;
    } // isEPositiveMove

    inline bool isENegativeMove() {
        return (dir & 136) == 128;
    } // isENegativeMove

    inline bool isXMove() {
        return (dir & 16);
    } // isXMove

    inline bool isYMove() {
        return (dir & 32);
    } // isYMove

    inline bool isXOrYMove() {
        return dir & 48;
    } // isXOrYMove

    inline bool isZMove() {
        return (dir & 64);
    } // isZMove

    inline bool isEMove() {
        return (dir & 128);
    } // isEMove

    inline bool isEOnlyMove() {
        return (dir & 240) == 128;
    } // isEOnlyMove

    inline bool isNoMove() {
        return (dir & 240) == 0;
    } // isNoMove

    inline bool isXYZMove() {
        return dir & 112;
    } // isXYZMove

    inline bool isMoveOfAxis(uint8_t axis) {
        return (dir & (16 << axis));
    } // isMoveOfAxis

    inline void setMoveOfAxisFinished(uint8_t axis) {
        dir &= ~(16 << axis);
    } // setMoveOfAxisFinished

    inline bool isPositiveMoveOfAxis(uint8_t axis) {
        uint8_t mask = (17 << axis);

        return (dir & mask) == mask;
    } // isPositiveMoveOfAxis

    inline bool isNegativeMoveOfAxis(uint8_t axis) {
        return (dir & (17 << axis)) == (16 << axis);
    } // isPositiveMoveOfAxis

    inline void setMoveOfAxis(uint8_t axis) {
        dir |= 16 << axis;
    } // setMoveOfAxis

    inline void setPositiveDirectionForAxis(uint8_t axis) {
        dir |= 1 << axis;
    } // setPositiveDirectionForAxis




    static const MoveQueue& queuedMoves();
    static uint8_t queuedMoveCount();
    static INLINE bool hasLines() { return queuedMoveCount() != 0; }
    static bool hasActiveQueuedMove();

    struct ActiveMove {
        enum class Source : uint8_t { None, Direct, Queued };
        Source source;
        uint8_t axes;

        bool usesAxis(uint8_t axis) const { return axes & (1 << axis); }
    };
    static ActiveMove activeMove();

    static void discardQueuedMoves();


    static bool waitForFreeLine();
    // Caller waits before staging modal state; no foreground callbacks
    // until the prepared transaction has either committed or rejected.
    static QueueMoveResult prepareQueueMove(MoveTarget& draft, QueueMoveMode mode,
                                            uint8_t pathOptimize, float feedrate,
                                            bool updateWobble = false, uint8_t clearWobbleAxes = 0, bool ordinaryHost = false,
                                            uint16_t xyAccelerationLimit = 0);
    // Reserve the slot while the caller publishes the offset targets under its timer lock.
    static void reserveDirectMove(bool stoppable) {
        Printer::senseOffsetControl.revokeObservationLocked();
        direct.task = stoppable ? DIRECT_PREPARING_STOPPABLE : DIRECT_PREPARING;
    }
    static void prepareDirectMove(const int32_t steps[4], bool stoppable, float explicitFeedrate = 0,
                                  GuardedStop guard = GuardedStop::Normal,
                                  bool panelJog = false);
    // Exclusive idle calibration request: absolute motor position, not
    // G-code coordinates. Executor owns every emitted pulse and its ledger.
    static int32_t guardedAxisPosition(uint8_t axis);
    static GuardedMoveResult runGuardedMoveTo(uint8_t axis, int32_t targetSteps,
                                              uint16_t stepsPerSecond, GuardedStop stop,
                                              GuardedMoveOwner owner = GuardedMoveOwner::Diagnostic);
    // Bounded scan increment, using the common direct slot and timer.
    static GuardedMoveResult runScanMove(int32_t steps, bool emergencyRetreat = false);
    static void stopDirectMove();
    // Caller holds IRQ lock and has blocked normal motion admission.
    // No deceleration tail or target restoration after a terminal fault.
    static void abortDirectMoveForEmergency() {
        direct.stepsRemaining=0;
        direct.task=DIRECT_IDLE;
    }

    static void queueTask(QueueTask task);


};

