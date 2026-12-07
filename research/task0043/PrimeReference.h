#pragma once

// Task0043 FWS1 research candidate. Not linked into shipping firmware.
// Foreground only; producer must not publish/re-enter during a poll.
// The caller, not this collector, proves motion/temperature/context admission.
#include "StrainGauge.h"
#include "PressureMeasurement.h"

namespace SenseOffsetResearch {

class FreshCursor {
public:
    enum class Result : uint8_t { Fresh, Repeat, Gap, Unavailable };

    bool arm(const StrainGauge& gauge, uint32_t now) {
        armed_ = gauge.latest(now, last_) == StrainGauge::Availability::Ready;
        return armed_;
    }

    Result poll(const StrainGauge& gauge, uint32_t now, uint16_t maxGapMs,
                StrainGauge::Sample& next) {
        if (!armed_ || gauge.latest(now, next) != StrainGauge::Availability::Ready) {
            armed_ = false;
            return Result::Unavailable;
        }
        if (next.sequence == last_.sequence) {
            if (next.startedAtMs == last_.startedAtMs && next.readAtMs == last_.readAtMs
                && next.rawDigits == last_.rawDigits
                && now - last_.readAtMs <= maxGapMs)
                return Result::Repeat;
            armed_ = false;
            return Result::Gap;
        }
        // Modular sequence and clock differences. A following trigger may
        // start at the same tick as the preceding publication, never before it.
        const uint32_t elapsed = next.readAtMs - last_.readAtMs;
        const uint32_t sincePrevious = next.startedAtMs - last_.readAtMs;
        const uint32_t aperture = next.readAtMs - next.startedAtMs;
        const bool contiguous = uint16_t(next.sequence - last_.sequence) == 1
            && elapsed && elapsed <= maxGapMs
            && sincePrevious <= elapsed && aperture && aperture <= elapsed;
        if (!contiguous) {
            armed_ = false;
            return Result::Gap;
        }
        last_ = next;
        return Result::Fresh;
    }

private:
    StrainGauge::Sample last_{};
    bool armed_ = false;
};

class PrimeReference {
public:
    static constexpr uint8_t capacity = 6;
    enum class State : uint8_t { Idle, Between, Measuring, Ready, Rejected };
    struct Settings {
        uint16_t limitDigits;     // observational ceiling; not independent protection
        uint16_t maxGapMs;
        uint16_t settleMs;
        uint16_t plateauLimitMs;
        uint16_t sessionLimitMs;
        uint16_t toleranceDigits;
        uint16_t anchorToleranceDigits;
        uint16_t maxKnotSpacing;  // rate in um/s; bounded arithmetic
    };
    struct Knot { uint16_t rate; int16_t digits; };

    bool begin(const StrainGauge& gauge, uint32_t now, uint16_t context, Settings settings) {
        state_ = State::Rejected;
        count_ = 0;
        measurement_.reset();
        if (!settings.limitDigits || settings.limitDigits > 32767
            || !settings.maxGapMs || !settings.toleranceDigits
            || !settings.plateauLimitMs || settings.settleMs >= settings.plateauLimitMs
            || settings.plateauLimitMs > settings.sessionLimitMs
            || !settings.maxKnotSpacing || settings.maxKnotSpacing > 32767
            || !cursor_.arm(gauge, now))
            return false;
        StrainGauge::Sample sample{};
        if (gauge.latest(now, sample) != StrainGauge::Availability::Ready)
            return false;
        settings_ = settings;
        zero_ = gauge.effectiveZeroOffset();
        context_ = context;
        beganAt_ = now;
        if (!acceptable(gauge, sample))
            return false;
        state_ = State::Between;
        return true;
    }

    // Only call after the execution owner has established the new rate.
    // The full stable aperture and process settling are caller obligations.
    bool startPlateau(uint32_t now, uint16_t rate) {
        if (state_ != State::Between || !rate
            || now - beganAt_ > settings_.sessionLimitMs)
            return reject();
        const bool anchor = count_ >= 2 && rate == knots_[0].rate;
        if (!anchor && (count_ == capacity
            || (count_ && (rate <= knots_[count_ - 1].rate
            || uint16_t(rate - knots_[count_ - 1].rate) > settings_.maxKnotSpacing))))
            return reject();
        rate_ = rate;
        plateauAt_ = now;
        measurement_.begin({4, 0, settings_.toleranceDigits}, now, settings_.settleMs);
        state_ = State::Measuring;
        return true;
    }

    // Must run throughout collection, including between rate plateaus. The
    // continuousAdmission argument is not an instantaneous velocity test:
    // it witnesses uninterrupted eligible motion since startPlateau.
    // A changed context also rejects a sealed reference. It is not a
    // replacement for the existing force-protection service.
    State poll(const StrainGauge& gauge, uint32_t now, uint16_t context,
               bool continuousAdmission, bool apertureAdmitted) {
        if (state_ == State::Idle || state_ == State::Rejected)
            return state_;
        if (context != context_ || gauge.effectiveZeroOffset() != zero_
            || (state_ != State::Ready && now - beganAt_ > settings_.sessionLimitMs)
            || (state_ == State::Measuring && (!continuousAdmission
                || now - plateauAt_ > settings_.plateauLimitMs))) {
            reject();
            return state_;
        }
        StrainGauge::Sample sample{};
        const auto result = cursor_.poll(gauge, now, settings_.maxGapMs, sample);
        if (result == FreshCursor::Result::Gap || result == FreshCursor::Result::Unavailable) {
            reject();
            return state_;
        }
        if (state_ == State::Ready || result == FreshCursor::Result::Repeat)
            return state_;
        if (!acceptable(gauge, sample)) {
            reject();
            return state_;
        }
        if (state_ != State::Measuring)
            return state_;
        // Reject unqualified conversions only when the averaging window would
        // actually admit them. Before settling, still check raw force/faults.
        if (measurement_.acceptsSample(sample.startedAtMs) && !apertureAdmitted) {
            reject();
            return state_;
        }
        measurement_.record(sample.startedAtMs, sample.readAtMs,
                            gauge.correctedDigits(sample), sample.sequence);
        switch (measurement_.result()) {
        case PressureMeasurement::Result::Stable:
            finishKnot(measurement_.average());
            break;
        case PressureMeasurement::Result::Unstable:
        case PressureMeasurement::Result::ReadError:
            reject();
            break;
        default:
            break;
        }
        return state_;
    }

    void invalidate() {
        if (state_ != State::Idle) reject();
    }

    void reset() {
        measurement_.reset();
        count_ = 0;
        state_ = State::Idle;
    }

    State state() const { return state_; }
    uint8_t knotCount() const { return count_; }
    bool knot(uint8_t index, Knot& value) const {
        if (state_ != State::Ready || index >= count_)
            return false;
        value = knots_[index];
        return true;
    }

    // No extrapolation, no estimate from an incomplete/failed session.
    bool estimate(uint16_t rate, int16_t& digits) const {
        if (state_ != State::Ready || rate < knots_[0].rate
            || rate > knots_[count_ - 1].rate)
            return false;
        for (uint8_t i = 1; i < count_; ++i) {
            const Knot& hi = knots_[i];
            if (rate > hi.rate)
                continue;
            const Knot& lo = knots_[i - 1];
            // maxKnotSpacing <= 32767; |digit difference| <= 65534.
            // Signed int32 product is representable even on a 16-bit AVR.
            const int32_t delta = int32_t(hi.digits) - lo.digits;
            digits = int16_t(int32_t(lo.digits) + delta * int32_t(rate - lo.rate)
                / int32_t(hi.rate - lo.rate));
            return true;
        }
        return false;
    }

private:
    static uint16_t magnitude(int16_t digits) {
        return uint16_t(digits < 0 ? -int32_t(digits) : int32_t(digits));
    }

    bool acceptable(const StrainGauge& gauge, const StrainGauge::Sample& sample) const {
        // Keep saturated/near-rail observations out of the reference; this
        // matches the driver's raw-only domain without changing protection.
        return sample.rawDigits > -27768 && sample.rawDigits < 27767
            && magnitude(gauge.correctedDigits(sample)) < settings_.limitDigits;
    }

    bool reject() {
        state_ = State::Rejected;
        count_ = 0;
        measurement_.reset();
        return false;
    }

    void finishKnot(int16_t mean) {
        if (count_ >= 2 && rate_ == knots_[0].rate) {
            const int32_t delta = int32_t(mean) - knots_[0].digits;
            if (delta > settings_.anchorToleranceDigits
                || delta < -int32_t(settings_.anchorToleranceDigits))
                reject();
            else
                state_ = State::Ready;
            return;
        }
        if (count_) {
            const int16_t prior = knots_[count_ - 1].digits;
            // Deliberately strict conditioned V-F model. Do not repair a
            // decreasing magnitude or a sign reversal by smoothing it away.
            if (magnitude(mean) < magnitude(prior)
                || (prior < 0 && mean > 0) || (prior > 0 && mean < 0)) {
                reject();
                return;
            }
        }
        knots_[count_++] = {rate_, mean};
        state_ = State::Between;
    }

    Settings settings_{};
    FreshCursor cursor_;
    PressureMeasurement measurement_;
    Knot knots_[capacity]{};
    uint32_t beganAt_ = 0;
    uint32_t plateauAt_ = 0;
    uint16_t context_ = 0;
    uint16_t rate_ = 0;
    int16_t zero_ = 0;
    uint8_t count_ = 0;
    State state_ = State::Idle;
};

} // namespace SenseOffsetResearch
