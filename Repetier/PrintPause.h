#pragma once

#include <stdint.h>

class PrintPause {
public:
    enum class Destination : uint8_t { InPlace, Park };

    // The step timer reads one byte to decide whether the print queue may run.
    bool allowsQueueAdvance() const { return phase_ == Phase::Running; }
    bool isPaused() const { return !allowsQueueAdvance(); }
    // A queued pause request already stops queue advance, but the menu
    // becomes paused only when the foreground begins the retract.
    bool menuPauseActive() const { return phase_ >= Phase::SettlingExtrusion; }
    // Foreground only: cancel can clear the phase before the owner unwinds.
    bool blocksCalibration() const { return isPaused() || servicingMotion_; }
    bool isSettled() const {
        const Phase phase = phase_;
        return phase == Phase::Paused || phase == Phase::Standby;
    }
    bool isWarmPause() const { return phase_ == Phase::Paused; }
    bool isReheating() const { return phase_ == Phase::Reheating; }

    void request(Destination destination);
    void queueRequest(Destination destination);
    void pressPause();
    bool resume();
    void cancel();
    void cancelLocked(); // Terminal cleanup only. Preserves the programmed holding current.
    void serviceMotion();
    void serviceStandby(uint32_t now);

    bool manualExtrusionActive() const { return phase_ >= Phase::ManualExtrusion; }
    int32_t limitZJog(int32_t steps) const;
    void extrudeManually(int32_t steps);
    // Display-only signed travel of panel E, including its emitted in-flight
    // prefix. The caller excludes interrupts for the return-ledger/debt pair.
    int32_t manualTravelStepsLocked() const;

    // Track accepted direct E steps, then remove any canceled before output.
    void recordDirectExtrusion(int8_t direction) {
        if (tracksDirectExtrusion())
            extruderReturnSteps_ -= direction;
    }

    void discardPendingExtrusion(int16_t steps) {
        if (steps && tracksDirectExtrusion())
            extruderReturnSteps_ += steps;
    }

    // Foreground only. Validate all supplied values before publishing any.
    // On success the staged array contains the accepted physical offsets.
    bool configureParking(float (&mm)[4], uint8_t mask);
    void restoreDefaultParking();

    struct SenseOffsetSample {
        bool wasPaused;
        bool resetWindow;
    };
    SenseOffsetSample beginSenseOffsetSample();
    bool allowsSenseOffsetLearning() const {
        return allowsQueueAdvance() && !pauseSinceSenseSample_;
    }

private:
    enum class Phase : uint8_t {
        Running,
        RetractRequested,
        RetractAndParkRequested,
        // All phases from here through FinishingManualExtrusion belong
        // to an entered pause, until cancelLocked publishes Running.
        SettlingExtrusion,
        ParkRequested,
        Parking,
        Paused,
        Standby,
        Reheating,
        ReturnRequested,
        Retracting,
        Returning,
        ManualExtrusion, StandbyManualExtrusion, FinishingManualExtrusion
    };

    bool tracksDirectExtrusion() const {
        const Phase phase = phase_;
        return phase == Phase::Retracting || phase == Phase::Returning ||
               phase >= Phase::ManualExtrusion || manualTravelActive_;
    }

    void dispatchPendingMotion();
    void waitUntilSettled();
    bool acceptsPauseRequest() const;
    void retract(Destination destination);
    void park();
    void returnToPrint();
    bool moveBackToPrintPosition();
    // Intent is admission only; it is not evidence that a target was reached.
    enum class RestoreIntent : uint8_t { NotRequired, NewTargets, VerifyTargets, Cancelled, Failed };
    enum class RestoreResult : uint8_t { NotRequired, Satisfied, Cancelled, Failed };
    RestoreIntent prepareTemperatureRestore();
    RestoreResult restoreExtruderTemperatures(RestoreIntent intent);
    bool restoreCheckRequired(uint8_t tool) const { return temperatureRestore_[tool] == verifyTarget; }
    bool hasRestoreFailure() const;
    friend class TemperatureController;
    enum class HotendTargetChange : uint8_t { AcceptedPassive, AcceptedActive, Invalidated };
    void hotendTargetChanged(uint8_t channel, HotendTargetChange change);
    static constexpr uint8_t maxStandbyDropC = 100;
    static constexpr uint8_t verifyTarget = maxStandbyDropC + 1;
    static constexpr uint8_t restoreFailed = maxStandbyDropC + 2;
    void settle(uint32_t now, uint32_t extraWarmTime = 0);
    bool finishExtrusion(Phase phase);
    void finishManualExtrusion();
    bool moveWhile(Phase phase, int32_t x, int32_t y, int32_t z, int32_t e);
    int32_t stepsToReturn(uint8_t axis) const;
    static bool deriveParkingSteps(uint8_t axis, float mm, int32_t& steps);

    volatile Phase phase_ = Phase::Running;
    volatile bool pauseSinceSenseSample_ = false;
    bool parked_ = false;
    bool servicingMotion_ = false; // foreground owner; cancel does not release
    uint32_t standbyAt_ = 0;
    float parkMm_[4] = {}; // desired relative distances, not executed positions
    int32_t returnPosition_[3] = {};
    volatile int32_t extruderReturnSteps_ = 0;
    int32_t returnBeforeJog_ = 0;
    // Observe idle manual E through the same accepted/canceled ledger used
    // in pause. Only settled foreground completion accumulates this counter;
    // the physical E ISR and its pulse writer do not gain another counter.
    uint32_t manualTravelSteps_ = 0;
    int16_t manualPendingBefore_ = 0;
    volatile bool manualTravelActive_ = false;
    // 0: no restore; 1..100: admitted reduction; the two named values
    // preserve a required current target or an unresolved failed restore.
    static_assert(NUM_EXTRUDER == 1 || NUM_EXTRUDER == 2, "fitted hotend restore channels");
    uint8_t temperatureRestore_[NUM_EXTRUDER] = {};
};

