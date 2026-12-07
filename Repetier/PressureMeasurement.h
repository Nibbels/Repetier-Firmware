#pragma once

#include <stdint.h>
#include <float.h>

class PressureMeasurement {
public:
    enum class Result : uint8_t { Idle, Pending, Stable, Unstable, ReadError };

    // Optional scan-only analysis objects. Ordinary averaging windows do not
    // contain either history (readAveragePressure also uses a stack window).
    class Drift;
    class ProbeTrace;

    struct Window {
        uint32_t firstStartedAtMs;
        uint32_t lastReadAtMs;
        uint16_t lastSequence;
        int16_t mean;
        int16_t minimum;
        int16_t maximum;
    };

    struct Settings {
        uint8_t readings;
        uint16_t spacingMs;
        uint16_t tolerance;
    };

    void begin(Settings settings, uint32_t now, uint16_t settleMs = 0) {
        settings_ = settings;
        attempts_ = 0;
        allMinimum_ = INT16_MAX;
        allMaximum_ = INT16_MIN;
        startBatch(now, settleMs);
        result_ = settings_.readings ? Result::Pending : Result::ReadError;
    }

    bool acceptsSample(uint32_t startedAtMs) const {
        return result_ == Result::Pending && static_cast<int32_t>(startedAtMs - nextAt_) >= 0;
    }

    bool record(uint32_t startedAtMs, uint32_t readAtMs, int16_t digits, uint16_t sequence = 0) {
        if (!acceptsSample(startedAtMs))
            return false;

        if (!count_)
            firstStartedAtMs_ = startedAtMs;
        lastReadAtMs_ = readAtMs;
        lastSequence_ = sequence;
        sum_ += digits;
        if (digits < allMinimum_)
            allMinimum_ = digits;
        if (digits > allMaximum_)
            allMaximum_ = digits;
        if (digits < minimum_)
            minimum_ = digits;
        if (digits > maximum_)
            maximum_ = digits;
        if (++count_ < settings_.readings) {
            nextAt_ = startedAtMs + minimumSpacing();
            return true;
        }

        if (static_cast<int32_t>(maximum_) - minimum_ < settings_.tolerance) {
            result_ = Result::Stable;
        } else if (++attempts_ >= 5) {
            result_ = Result::Unstable;
        } else {
            startBatch(readAtMs, 100);
        }
        return true;
    }

    void readFailed() { result_ = Result::ReadError; }
    void reset() { result_ = Result::Idle; }

    Result result() const { return result_; }
    int16_t minimum() const { return minimum_; }
    int16_t maximum() const { return maximum_; }
    int16_t allMinimum() const { return allMinimum_; }
    int16_t allMaximum() const { return allMaximum_; }
    int16_t average() const { return count_ ? sum_ / count_ : 0; }
    // Copy only after Stable, before reset/begin. Extrema in this record
    // belong to the successful window; allMinimum/Maximum include retries.
    Window window() const {
        return {firstStartedAtMs_, lastReadAtMs_, lastSequence_, average(), minimum_, maximum_};
    }

private:
    uint16_t minimumSpacing() const { return settings_.spacingMs ? settings_.spacingMs : 1; }

    void startBatch(uint32_t now, uint16_t settleMs) {
        sum_ = 0;
        count_ = 0;
        minimum_ = INT16_MAX;
        maximum_ = INT16_MIN;
        // Require the start of a different conversion after settling.
        nextAt_ = now + settleMs + minimumSpacing();
    }

    Settings settings_{};
    uint32_t nextAt_ = 0;
    uint32_t firstStartedAtMs_ = 0;
    uint32_t lastReadAtMs_ = 0;
    int32_t sum_ = 0;
    int16_t minimum_ = 0;
    int16_t maximum_ = 0;
    // Extrema become meaningful at begin(); keep the idle object zero-filled.
    int16_t allMinimum_ = 0;
    int16_t allMaximum_ = 0;
    uint16_t lastSequence_ = 0;
    uint8_t count_ = 0;
    uint8_t attempts_ = 0;
    Result result_ = Result::Idle;
};

// Stationary/unloaded foreground use only. Eight one-second bins cover the
// recent trend; they are not a prediction of the eventual thermal plateau.
// Bin extrema retain oscillation that averaging alone could hide.
class PressureMeasurement::Drift {
public:
    enum class DriftState : uint8_t { Collecting, Drifting, Stable, Invalid };
    static constexpr uint8_t capacity = 8;
    static constexpr uint16_t binMs = 1000;
    static constexpr uint16_t maximumGapMs = 750;
    static constexpr uint16_t minimumSpanMs = 6500;
    static constexpr uint16_t maximumRangeDigits = 8;
    static constexpr uint16_t maximumSlopeMilliDigitsPerSecond = 500;
    static constexpr uint8_t requiredStableWindows = 3;

    void begin(uint32_t now) {
        beganAt_ = now;
        next_ = size_ = stableWindows_ = binCount_ = 0;
        seen_ = false;
        state_ = DriftState::Collecting;
        slope_ = 0;
        mean_ = 0;
    }

    __attribute__((noinline)) DriftState record(uint32_t startedAtMs, uint32_t readAtMs, uint16_t sequence, int16_t digits) {
        if (state_ == DriftState::Invalid)
            return state_;
        // An in-flight conversion from before begin is simply not eligible.
        if (static_cast<int32_t>(startedAtMs - beganAt_) < 0)
            return state_;
        if (readAtMs - startedAtMs >= 0x80000000UL)
            return invalidate();
        if (seen_) {
            if (sequence == lastSequence_) {
                if (startedAtMs != lastStartedAt_ || readAtMs != lastReadAt_ || digits != lastDigits_)
                    return invalidate();
                return state(readAtMs);
            }
            const uint16_t advance = uint16_t(sequence - lastSequence_);
            if (advance >= 0x8000U || static_cast<int32_t>(startedAtMs - lastReadAt_) < 0 ||
                static_cast<int32_t>(readAtMs - lastReadAt_) <= 0)
                return invalidate();
            if (advance != 1 || readAtMs - lastReadAt_ > maximumGapMs)
                begin(startedAtMs); // New evidence span after a missed interval.
        }
        seen_ = true;
        lastSequence_ = sequence;
        lastStartedAt_ = startedAtMs;
        lastReadAt_ = readAtMs;
        lastDigits_ = digits;
        if (!binCount_) {
            binStartedAt_ = startedAtMs;
            binSum_ = 0;
            binMinimum_ = INT16_MAX;
            binMaximum_ = INT16_MIN;
        }
        if (binCount_ == UINT8_MAX)
            return invalidate();
        ++binCount_;
        binSum_ += digits;
        if (digits < binMinimum_)
            binMinimum_ = digits;
        if (digits > binMaximum_)
            binMaximum_ = digits;
        if (size_ == capacity) {
            int16_t lo = binMinimum_, hi = binMaximum_;
            for (uint8_t i = 0; i < capacity; ++i) {
                if (bins_[i].minimum < lo) lo = bins_[i].minimum;
                if (bins_[i].maximum > hi) hi = bins_[i].maximum;
            }
            if (int32_t(hi) - lo > maximumRangeDigits) {
                stableWindows_ = 0;
                state_ = DriftState::Drifting;
            }
        }
        if (readAtMs - binStartedAt_ >= binMs) {
            Bin& bin = bins_[next_];
            bin.time = uint16_t(binStartedAt_ + (readAtMs - binStartedAt_) / 2);
            bin.mean = binSum_ / binCount_;
            bin.minimum = binMinimum_;
            bin.maximum = binMaximum_;
            if (++next_ == capacity)
                next_ = 0;
            if (size_ < capacity)
                ++size_;
            binCount_ = 0;
            evaluate();
        }
        return state_;
    }

    DriftState state(uint32_t now) const {
        if (state_ == DriftState::Invalid)
            return state_;
        return !seen_ || now - lastReadAt_ > maximumGapMs ? DriftState::Collecting : state_;
    }
    int16_t mean() const { return mean_; }
    int16_t slopeMilliDigitsPerSecond() const { return slope_; }

private:
    struct Bin { uint16_t time; int16_t mean, minimum, maximum; };
    DriftState invalidate() { return state_ = DriftState::Invalid; }

    __attribute__((noinline)) void evaluate() {
        if (size_ < capacity) {
            state_ = DriftState::Collecting;
            return;
        }
        const uint16_t origin = bins_[next_].time;
        // Eight uint16 times and int16 means fit exactly in these sums.
        // Convert once per sum; the centered float values stay unchanged.
        uint32_t sx = 0;
        int32_t sy = 0;
        int16_t lo = INT16_MAX, hi = INT16_MIN;
        for (uint8_t i = 0; i < capacity; ++i) {
            sx += uint16_t(bins_[i].time - origin);
            sy += bins_[i].mean;
            if (bins_[i].minimum < lo) lo = bins_[i].minimum;
            if (bins_[i].maximum > hi) hi = bins_[i].maximum;
        }
        const uint8_t newest = next_ ? next_ - 1 : capacity - 1;
        const uint16_t span = uint16_t(bins_[newest].time - origin);
        if (span < minimumSpanMs || span >= 32768U) {
            stableWindows_ = 0;
            state_ = DriftState::Collecting;
            return;
        }
        const float xm = float(sx) / capacity, ym = float(sy) / capacity;
        float xx = 0, xy = 0;
        for (uint8_t i = 0; i < capacity; ++i) {
            const float dx = uint16_t(bins_[i].time - origin) - xm;
            const float dy = float(bins_[i].mean) - ym;
            xx += dx * dx;
            xy += dx * dy;
        }
        if (!(xx > 0)) {
            invalidate();
            return;
        }
        const float milliSlope = xy * 1000000.0f / xx;
        slope_ = milliSlope > 32767 ? 32767 : milliSlope < -32768 ? -32768 : int16_t(milliSlope);
        mean_ = int16_t(ym);
        const float magnitude = milliSlope < 0 ? -milliSlope : milliSlope;
        if (magnitude <= maximumSlopeMilliDigitsPerSecond && int32_t(hi) - lo <= maximumRangeDigits) {
            if (stableWindows_ < requiredStableWindows)
                ++stableWindows_;
            state_ = stableWindows_ == requiredStableWindows ? DriftState::Stable : DriftState::Collecting;
        } else {
            stableWindows_ = 0;
            state_ = DriftState::Drifting;
        }
    }

    Bin bins_[capacity]{};
    uint32_t beganAt_ = 0, lastStartedAt_ = 0, lastReadAt_ = 0, binStartedAt_ = 0;
    int32_t binSum_ = 0;
    int16_t binMinimum_ = 0, binMaximum_ = 0, mean_ = 0, slope_ = 0, lastDigits_ = 0;
    uint16_t lastSequence_ = 0;
    uint8_t next_ = 0, size_ = 0, stableWindows_ = 0, binCount_ = 0;
    DriftState state_ = DriftState::Collecting;
    bool seen_ = false;
};

// One monotone withdrawal, owned by the scan's pressure service. The short
// hardware ring remains unchanged. This compact record keeps distinct Z/mean
// pairs; acquisition order is checked before accepting each pair. A new epoch
// invalidates every earlier point. Full capacity rejects, never wraps.
class PressureMeasurement::ProbeTrace {
public:
    // Internal diagnostics only. A never-started capture has an all-zero state.
    enum class FitStatus : uint8_t {
        Incomplete = 0, Ready = 1, Invalid = 2, Overflow = 3,
        NoKink = 4, Unsupported = 5, Unstable = 6, OutOfRange = 7, Pending = 8
    };
    struct Fit {
        int32_t zSteps;
        float zUnroundedSteps, slopeDigitsPerStep, baselineDigits, residualSse;
        uint8_t loadedCount, freeCount;
    };
    static constexpr uint8_t capacity = 24;
    static constexpr uint16_t maximumDurationMs = 60000;

    // The scan owner can reconstruct this workspace after unloaded drift.
    // Preserve its generation across that lifetime change.
    explicit constexpr ProbeTrace(uint16_t initialEpoch = 0) noexcept : epoch_(initialEpoch) {}
    uint16_t epoch() const { return epoch_; }

    uint16_t begin(uint32_t now) {
        reset();
        beganAt_ = now;
        active_ = true;
        return epoch_;
    }
    void reset() {
        if (++epoch_ == 0) ++epoch_;
        count_ = 0;
        active_ = false;
        status_ = FitStatus::Incomplete;
    }
    uint8_t count() const { return count_; }
    FitStatus status() const { return status_; }

    __attribute__((noinline)) bool append(uint16_t epoch, int32_t z, const Window& window) {
        if (!active_ || epoch != epoch_ || status_ != FitStatus::Incomplete)
            return fail(FitStatus::Invalid);
        if (z < INT16_MIN || z > INT16_MAX)
            return fail(FitStatus::OutOfRange);
        if (static_cast<int32_t>(window.firstStartedAtMs - beganAt_) < 0 ||
            window.lastReadAtMs - window.firstStartedAtMs >= 0x80000000UL ||
            window.lastReadAtMs - beganAt_ > maximumDurationMs ||
            window.minimum > window.mean || window.maximum < window.mean)
            return fail(FitStatus::Invalid);
        if (count_ && (z <= points_[count_ - 1].z ||
            static_cast<int32_t>(window.firstStartedAtMs - lastReadAt_) < 0 ||
            static_cast<int32_t>(window.lastReadAtMs - lastReadAt_) <= 0 ||
            uint16_t(window.lastSequence - lastSequence_) == 0 ||
            uint16_t(window.lastSequence - lastSequence_) >= 0x8000U))
            return fail(FitStatus::Invalid);
        if (count_ == capacity)
            return fail(FitStatus::Overflow);
        points_[count_++] = {int16_t(z), window.mean};
        lastReadAt_ = window.lastReadAtMs;
        lastSequence_ = window.lastSequence;
        return true;
    }

    // Seal the completed physical trace. The normal foreground dispatcher
    // must run between advanceFit calls; no callback/reentrant pump lives here.
    __attribute__((noinline)) FitStatus beginFit(uint16_t epoch) {
        if (!active_ || epoch != epoch_)
            return FitStatus::Invalid;
        if (status_ != FitStatus::Incomplete || count_ < 5)
            return status_;
        work_.phase = FitPhase::Setup;
        status_ = FitStatus::Pending;
        return status_;
    }

    // One bounded setup, candidate or publication per call. Preserve the full
    // interior-then-boundary candidate order: tied-minimum comparison depends
    // on that order. Pending/failure never writes the caller's result.
    __attribute__((noinline)) FitStatus advanceFit(uint16_t epoch, Fit& output) {
        if (!active_ || epoch != epoch_)
            return FitStatus::Invalid;
        if (status_ != FitStatus::Pending && status_ != FitStatus::Ready)
            return status_;
        Line line;
        if (work_.phase == FitPhase::Setup) {
            // x grows into compression; y is signed idle-minus-digits. Use a
            // free-end origin to avoid large coordinate/baseline cancellation.
            uint16_t scale = 1;
            for (uint8_t i = 0; i < count_; ++i) {
                const int32_t value = rawY(i);
                const uint16_t magnitude = uint16_t(value < 0 ? -value : value);
                if (magnitude > scale) scale = magnitude;
            }
            work_.scale = scale;
            // scale is in [1, 65535], so its reciprocal is positive and finite.
            work_.inverseScale = 1.0f / work_.scale;
            const float span = x(count_ - 1);
            if (!regression(0, 0, work_.inverseScale, line, &work_.nullLoss))
                return status_ = FitStatus::Unsupported;
            work_.affineLoss = loss(0, line, work_.inverseScale);
            work_.best = {0, 0, 0, FLT_MAX};
            work_.ambiguous = false;
            work_.coordinateTolerance = 16 * FLT_EPSILON * (span > 1 ? span : 1);
            work_.freeSum = 0;
            work_.index = 2;
            work_.phase = FitPhase::Interior;
            return status_;
        }
        if (work_.phase == FitPhase::Interior) {
            // Independent plateau/line intersections are interior minima.
            // Raw differences and their full sum (24 * 65535) are exact in
            // float. Normalize the prefix only after summing, once per split.
            const uint8_t split = work_.index;
            work_.freeSum += rawY(split - 1);
            const float b = (work_.freeSum / split) * work_.inverseScale;
            if (regression(split, 0, work_.inverseScale, line) && line.slope > 0) {
                const float c = line.meanX + (b - line.meanY) / line.slope;
                if (c >= x(split - 1) && c <= x(split))
                    consider({c, b, line.slope, loss(c, {0, b, line.slope}, work_.inverseScale)},
                             work_.best, work_.ambiguous, work_.coordinateTolerance);
            }
            if (++work_.index > count_ - 3) {
                work_.index = 1;
                work_.phase = FitPhase::Boundary;
            }
            return status_;
        }
        if (work_.phase == FitPhase::Boundary) {
            // Refitted boundary models complete the constrained continuous-
            // knot search; clamping an independent intersection is incorrect.
            const uint16_t knot = x(work_.index);
            const float c = knot;
            if (regression(0, knot, work_.inverseScale, line) && line.slope > 0)
                consider({c, line.meanY - line.slope * line.meanX, line.slope,
                          loss(c, line, work_.inverseScale)}, work_.best,
                          work_.ambiguous, work_.coordinateTolerance);
            if (++work_.index > count_ - 3)
                work_.phase = FitPhase::Publish;
            return status_;
        }
        const Candidate& best = work_.best;
        if (!(best.slope > 0) || best.sse >= work_.nullLoss - lossTolerance(work_.nullLoss, best.sse) ||
            best.sse >= work_.affineLoss - lossTolerance(work_.affineLoss, best.sse))
            return status_ = FitStatus::NoKink;
        if (work_.ambiguous) return status_ = FitStatus::Unstable;
        uint8_t free = 0, loaded = 0;
        for (uint8_t i = 0; i < count_; ++i) {
            if (x(i) < best.c - work_.coordinateTolerance) ++free;
            if (x(i) > best.c + work_.coordinateTolerance) ++loaded;
        }
        if (free < 2 || loaded < 3) return status_ = FitStatus::Unsupported;
        const float z = points_[count_ - 1].z - best.c;
        if (!(z >= INT16_MIN && z <= INT16_MAX)) return status_ = FitStatus::OutOfRange;
        output = {int32_t(z >= 0 ? z + 0.5f : z - 0.5f), z,
                  best.slope * work_.scale, points_[count_ - 1].digits - best.b * work_.scale,
                  best.sse * work_.scale * work_.scale, loaded, free};
        return status_ = FitStatus::Ready;
    }

private:
    struct Point { int16_t z, digits; };
    struct Line { float meanX, meanY, slope; };
    struct Candidate { float c, b, slope, sse; };
    enum class FitPhase : uint8_t { Setup, Interior, Boundary, Publish };
    struct FitWork {
        Candidate best;
        float scale, inverseScale, affineLoss, nullLoss, coordinateTolerance, freeSum;
        uint8_t index;
        FitPhase phase;
        bool ambiguous;
    };
    bool fail(FitStatus status) { status_ = status; return false; }
    static float absf(float value) { return value < 0 ? -value : value; }
    static float hinge(float value) { return value > 0 ? value : 0; }
    __attribute__((noinline)) uint16_t x(uint8_t i) const {
        const Point* end = points_ + (count_ - 1);
        return uint16_t(int32_t(end->z) - (end - i)->z);
    }
    __attribute__((noinline)) int32_t rawY(uint8_t i) const {
        const Point* end = points_ + (count_ - 1);
        return int32_t(end->digits) - (end - i)->digits;
    }
    // One centered two-pass regression serves the affine competitor, loaded
    // suffix and fixed-knot hinge. Never subtract large raw second moments.
    // The affine fit can reuse its centered y values for the constant
    // competitor while accumulating squared residuals in sample order.
    __attribute__((noinline)) bool regression(uint8_t first, uint16_t knot, float inverseScale, Line& line,
                                              float* constantLoss = nullptr) const {
        line = {0, 0, 0};
        const uint8_t count = count_ - first;
        // Knots and raw differences are integers. Their sums are bounded by
        // 24 * 65535 < 2^21, so converting after summing preserves every bit.
        uint32_t sumX = 0;
        int32_t sumY = 0;
        for (uint8_t i = first; i < count_; ++i) {
            const uint16_t depth = x(i);
            sumX += depth > knot ? depth - knot : 0;
            sumY += rawY(i);
        }
        line.meanX = float(sumX) / count;
        line.meanY = (float(sumY) / count) * inverseScale;
        float xx = 0, xy = 0, yy = 0;
        for (uint8_t i = first; i < count_; ++i) {
            const uint16_t depth = x(i);
            const float dx = float(depth > knot ? depth - knot : 0) - line.meanX;
            const float dy = rawY(i) * inverseScale - line.meanY;
            xx += dx * dx;
            xy += dx * dy;
            if (constantLoss)
                yy += dy * dy;
        }
        if (!(xx > 0)) return false;
        if (constantLoss)
            *constantLoss = yy;
        line.slope = xy / xx;
        return true;
    }
    __attribute__((noinline)) float loss(float c, const Line& line, float inverseScale) const {
        float result = 0;
        for (uint8_t i = 0; i < count_; ++i) {
            const float residual = rawY(i) * inverseScale - line.meanY
                                 - line.slope * (hinge(x(i) - c) - line.meanX);
            result += residual * residual;
        }
        return result;
    }
    __attribute__((noinline)) float lossTolerance(float a, float b) const {
        const float magnitude = a > b ? a : b;
        return 64 * FLT_EPSILON * FLT_EPSILON * count_ + 16 * FLT_EPSILON * magnitude;
    }
    __attribute__((noinline)) void consider(const Candidate& candidate, Candidate& best, bool& ambiguous, float coordinateTolerance) const {
        if (best.sse == FLT_MAX || candidate.sse < best.sse - lossTolerance(candidate.sse, best.sse)) {
            best = candidate;
            ambiguous = false;
        } else if (absf(candidate.sse - best.sse) <= lossTolerance(candidate.sse, best.sse) &&
                   absf(candidate.c - best.c) > coordinateTolerance) {
            ambiguous = true;
        }
    }

    Point points_[capacity]{};
    FitWork work_{};
    uint32_t beganAt_ = 0, lastReadAt_ = 0;
    uint16_t epoch_ = 0, lastSequence_ = 0;
    uint8_t count_ = 0;
    FitStatus status_ = FitStatus::Incomplete;
    bool active_ = false;
};

