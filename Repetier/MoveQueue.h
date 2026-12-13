#pragma once

#include "Printer.h"

#include "Motion.h"

// The foreground fills and publishes slots. The step timer activates and retires them.
class MoveQueue {
public:
    static constexpr uint8_t capacity = 40;
    static constexpr uint8_t warmupLines = 4;
    static_assert(warmupLines < capacity, "reserve a slot for the first move");
    static constexpr long warmupDelayTicks = 100000L; // historical planner refill delay
    struct RemainingMotion {
        float xyzMm;
        float filamentMm;
        float seconds;
    };

    // Foreground only. The result includes the unfinished part of the front move.
    RemainingMotion remainingMotion() const;

    uint8_t count() const { return count_; }
    uint8_t readIndex() const { return readIndex_; }
    uint8_t writeIndex() const { return writeIndex_; }
    PrintLine* active() { return active_; }
    // Timer1 only. The planner excludes the active and immediately following
    // published slots from rewrites; foreground cannot retire them.
    PrintLine* following() {
        if (!active_ || count_ < 2) return nullptr;
        uint8_t index=readIndex_;
        nextIndex(index);
        return &slot(index);
    }
    PrintLine& slot(uint8_t index) { return slots_[index]; }
    PrintLine& writeSlot() { return slot(writeIndex_); }

    void __attribute__((noinline)) extendLookahead();
    bool storeRepeat();

    bool publish(bool startsMotion) {
        // Timer1 can interrupt a prepared slot. Only the foreground may
        // discard it, but a pending fault already forbids publishing it.
        InterruptProtectedBlock lock;
        if (Printer::printJob.machineFaulted()) return false;
        nextIndex(writeIndex_);
        ++count_;
        if (startsMotion)
            Printer::idleStatus.cancel();
        return true;
    }

    void publishTask(QueueTask task) {
        PrintLine& move = writeSlot();
        move.flags |= FLAG_QUEUE_TASK;
        move.setQueueTaskId(task);
        publish(false);
    }

    PrintLine* activateFront() {
        active_ = &slot(readIndex_);
        return active_;
    }

    void releaseFront() { active_ = nullptr; }

    void retireFront() {
        HAL::forbidInterrupts();
        nextIndex(readIndex_);
        active_->setQueueTaskId(QueueTask::None);
        active_ = nullptr;
        --count_;
    }

    void clear() {
        InterruptProtectedBlock lock;
        count_ = 0;
        readIndex_ = writeIndex_;
        active_ = nullptr;
    }

    static void nextIndex(uint8_t& index) {
        index = index >= capacity - 1 ? 0 : index + 1;
    }

    static void previousIndex(uint8_t& index) {
        index = index ? index - 1 : capacity - 1;
    }

private:
    static bool sameGrid(const PrintLine& a, const PrintLine& b);
    static uint32_t gridGain(const PrintLine& move);
    static float estimateSeconds(const PrintLine& move, uint32_t totalSteps, uint32_t remainingSteps);

    PrintLine slots_[capacity];
    PrintLine* active_ = nullptr;
    uint8_t readIndex_ = 0;
    uint8_t writeIndex_ = 0;
    volatile uint8_t count_ = 0;
};

inline const MoveQueue& PrintLine::queuedMoves() { return queue; }
inline uint8_t PrintLine::queuedMoveCount() { return queue.count(); }
inline bool PrintLine::hasActiveQueuedMove() { return queue.active() != nullptr; }
inline void PrintLine::discardQueuedMoves() {
    // All callers have retired/aborted the direct owner as well. A
    // stationary queue may still own a many-second unconsumed arm.
    // Retire the slots and their timer remainder as one transaction.
    InterruptProtectedBlock lock;
    queue.clear();
    HAL::discardMotionWaitLocked();
}

inline void PrintLine::queueTask(QueueTask task) { queue.publishTask(task); }

