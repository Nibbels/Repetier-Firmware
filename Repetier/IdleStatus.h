#pragma once

#include <stdint.h>

// Owns the delayed transition from a motion, heat or service message to Ready.
class IdleStatus {
public:
    enum class Transition : uint8_t { Waiting, Deferred, Ready };

    void cancel() { pending_ = false; }
    void schedule(uint32_t startAt);
    Transition poll(uint32_t now);

private:
    static constexpr uint32_t readyDelayMs = 500;
    volatile uint32_t startAt_ = 0;
    volatile bool pending_ = false;
};

