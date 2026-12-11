#pragma once

#include <stdint.h>
#include "TwiTransfer.h"

class StrainGauge {
public:
    struct Sample {
        uint32_t startedAtMs;
        uint32_t readAtMs;
        uint16_t sequence;
        int16_t rawDigits;
    };

    enum class Availability : uint8_t { Waiting, Ready, Fault };
    static constexpr uint8_t historyCapacity = 8;

    // Foreground only. The requested rate sets an upper limit on new starts.
    void begin(uint32_t now);
    // A scan may briefly defer a new conversion, never an in-flight bus
    // transaction or timeout. Other callers retain continuous acquisition.
    enum class TriggerMode : uint8_t { Free, Ready, Hold };
    // Started denotes submission. Confirmed follows successful trigger-write
    // completion; a consumer may count only after its clean service return.
    enum ServiceEvent : uint8_t { None = 0, Started = 1, Published = 2, Failed = 4, Confirmed = 8 };
    uint8_t service(uint32_t now, TriggerMode trigger = TriggerMode::Free);
    // Foreground terminal service only; release our own bus lease without publishing.
    void settleTerminalTransfer();
    void setSampleRateHz(uint8_t hz);

    // Copy a published snapshot. Age zero selects the newest sample.
    bool history(uint8_t age, Sample& sample) const;
    Availability latest(uint32_t now, Sample& sample) const;
    // Remaining valid clock ticks for this current cached sample, including
    // now; zero means invalid. No payload copy, conversion or bus service.
    uint16_t currentFreshFor(uint32_t now, const Sample& sample) const;
    // Foreground scan only: wait without accepting stale data while a
    // confirmed conversion is still within its existing timeout.
    Availability latestForScan(uint32_t now, Sample& sample) const;
    int16_t correctedDigits(const Sample& sample) const;
    bool readDigits(uint32_t now, int16_t& digits) const;

    // A successful complete homing establishes the reference. Until then,
    // the zero-initialized offset leaves raw digits unchanged.
    int16_t effectiveZeroOffset() const { return zeroOffset_; }

    void clearZeroOffset();
    bool setZeroFromAverage(int16_t digits);

private:
    enum class Phase : uint8_t { Off, Configure, WaitForIdle, Trigger, CheckConversion, ReadResult };

    void startTransfer(uint32_t now);
    void completeTransfer(uint32_t now);
    void checkStatus(uint32_t now, Phase next);
    void retry(uint32_t now);
    void publish(uint32_t now);
    uint16_t sampleFreshFor(uint32_t now, const Sample& sample) const;

    TwiTransfer transfer_;
    // The foreground writes into a spare slot. Publication changes only the
    // read indices and availability under interrupt protection.
    static constexpr uint8_t historySlots = historyCapacity + 1;
    Sample history_[historySlots]{};
    uint32_t nextAt_ = 0;
    uint32_t startedAt_ = 0;
    uint32_t busyUntil_ = 0;
    uint16_t sequence_ = 0;
    volatile uint16_t sampleIntervalMs_ = 125;
    volatile int16_t zeroOffset_ = 0;
    volatile uint8_t historyNext_ = 0;
    volatile uint8_t historySize_ = 0;
    volatile Availability availability_ = Availability::Fault;
    Phase phase_ = Phase::Off;
    bool awaitingTransfer_ = false;
    bool triggered_ = false;
};

