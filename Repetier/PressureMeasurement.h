#ifndef PRESSURE_MEASUREMENT_H
#define PRESSURE_MEASUREMENT_H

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
    int16_t allMinimum_ = INT16_MAX;
    int16_t allMaximum_ = INT16_MIN;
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

    DriftState record(uint32_t startedAtMs, uint32_t readAtMs, uint16_t sequence, int16_t digits) {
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

    void evaluate() {
        if (size_ < capacity) {
            state_ = DriftState::Collecting;
            return;
        }
        const uint16_t origin = bins_[next_].time;
        const int16_t anchor = bins_[next_].mean;
        float sx = 0, sy = 0;
        int16_t lo = INT16_MAX, hi = INT16_MIN;
        for (uint8_t i = 0; i < capacity; ++i) {
            sx += uint16_t(bins_[i].time - origin);
            sy += int32_t(bins_[i].mean) - anchor;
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
        const float xm = sx / capacity, ym = sy / capacity;
        float xx = 0, xy = 0;
        for (uint8_t i = 0; i < capacity; ++i) {
            const float dx = uint16_t(bins_[i].time - origin) - xm;
            const float dy = (int32_t(bins_[i].mean) - anchor) - ym;
            xx += dx * dx;
            xy += dx * dy;
        }
        if (!(xx > 0)) {
            invalidate();
            return;
        }
        const float milliSlope = xy * 1000000.0f / xx;
        slope_ = milliSlope > 32767 ? 32767 : milliSlope < -32768 ? -32768 : int16_t(milliSlope);
        mean_ = int16_t(anchor + ym);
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
    enum class FitStatus : uint8_t { Ready, Incomplete, Invalid, Overflow, NoKink, Unsupported, Unstable, OutOfRange };
    struct Fit {
        int32_t zSteps;
        float zUnroundedSteps, slopeDigitsPerStep, baselineDigits, residualSse;
        uint8_t loadedCount, freeCount;
    };
    static constexpr uint8_t capacity = 24;
    static constexpr uint16_t maximumDurationMs = 60000;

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

    bool append(uint16_t epoch, int32_t z, const Window& window) {
        if (!active_ || epoch != epoch_ || status_ == FitStatus::Invalid ||
            status_ == FitStatus::Overflow || status_ == FitStatus::OutOfRange)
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

    FitStatus fit(uint16_t epoch, Fit& output) const {
        if (!active_ || epoch != epoch_)
            return FitStatus::Invalid;
        if (status_ != FitStatus::Incomplete)
            return status_;
        if (count_ < 5)
            return FitStatus::Incomplete;

        // x grows into compression; y is signed idle-minus-digits. Use a
        // free-end origin to avoid large coordinate/baseline cancellation.
        float scale = 1;
        for (uint8_t i = 0; i < count_; ++i) {
            const float value = rawY(i);
            if (absf(value) > scale) scale = absf(value);
        }
        // scale is in [1, 65535], so this reciprocal is positive and finite.
        // Reuse it instead of repeating software division in each candidate.
        const float inverseScale = 1.0f / scale;
        const float span = x(count_ - 1);
        float xm = 0, ym = 0;
        for (uint8_t i = 0; i < count_; ++i) { xm += x(i); ym += rawY(i) * inverseScale; }
        xm /= count_; ym /= count_;
        float xx = 0, xy = 0, nullLoss = 0;
        for (uint8_t i = 0; i < count_; ++i) {
            const float dx = x(i) - xm, dy = rawY(i) * inverseScale - ym;
            xx += dx * dx; xy += dx * dy; nullLoss += dy * dy;
        }
        if (!(xx > 0)) return FitStatus::Unsupported;
        const float affineSlope = xy / xx;
        float affineLoss = 0;
        for (uint8_t i = 0; i < count_; ++i) {
            const float r = rawY(i) * inverseScale - ym - affineSlope * (x(i) - xm);
            affineLoss += r * r;
        }
        Candidate best = {0, 0, 0, FLT_MAX};
        bool ambiguous = false;
        const float coordinateTolerance = 16 * FLT_EPSILON * (span > 1 ? span : 1);

        // Independent plateau/line intersections are interior minima.
        // Refitted boundary models complete the constrained continuous-knot
        // search; clamping an independent intersection would be incorrect.
        for (uint8_t split = 2; split <= count_ - 3; ++split) {
            float b = 0, rx = 0, ry = 0;
            for (uint8_t i = 0; i < split; ++i) b += rawY(i) * inverseScale;
            b /= split;
            const uint8_t loaded = count_ - split;
            for (uint8_t i = split; i < count_; ++i) { rx += x(i); ry += rawY(i) * inverseScale; }
            rx /= loaded; ry /= loaded;
            float rxx = 0, rxy = 0;
            for (uint8_t i = split; i < count_; ++i) {
                const float dx = x(i) - rx;
                rxx += dx * dx;
                rxy += dx * (rawY(i) * inverseScale - ry);
            }
            if (rxx > 0 && rxy > 0) {
                const float slope = rxy / rxx;
                const float c = rx + (b - ry) / slope;
                if (c >= x(split - 1) && c <= x(split))
                    consider({c, b, slope, loss(c, b, slope, inverseScale)}, best, ambiguous, coordinateTolerance);
            }
        }
        for (uint8_t boundary = 1; boundary <= count_ - 3; ++boundary) {
            const float c = x(boundary);
            float hm = 0;
            for (uint8_t i = 0; i < count_; ++i) hm += hinge(x(i) - c);
            hm /= count_;
            float hh = 0, hy = 0;
            for (uint8_t i = 0; i < count_; ++i) {
                const float h = hinge(x(i) - c) - hm;
                hh += h * h; hy += h * (rawY(i) * inverseScale - ym);
            }
            if (hh > 0 && hy > 0) {
                const float slope = hy / hh, b = ym - slope * hm;
                consider({c, b, slope, loss(c, b, slope, inverseScale)}, best, ambiguous, coordinateTolerance);
            }
        }
        if (!(best.slope > 0) || best.sse >= nullLoss - lossTolerance(nullLoss, best.sse) ||
            best.sse >= affineLoss - lossTolerance(affineLoss, best.sse))
            return FitStatus::NoKink;
        if (ambiguous) return FitStatus::Unstable;
        uint8_t free = 0, loaded = 0;
        for (uint8_t i = 0; i < count_; ++i) {
            if (x(i) < best.c - coordinateTolerance) ++free;
            if (x(i) > best.c + coordinateTolerance) ++loaded;
        }
        if (free < 2 || loaded < 3) return FitStatus::Unsupported;
        const float z = points_[count_ - 1].z - best.c;
        if (!(z >= INT16_MIN && z <= INT16_MAX)) return FitStatus::OutOfRange;
        output = {int32_t(z >= 0 ? z + 0.5f : z - 0.5f), z,
                  best.slope * scale, points_[count_ - 1].digits - best.b * scale,
                  best.sse * scale * scale, loaded, free};
        return FitStatus::Ready;
    }

private:
    struct Point { int16_t z, digits; };
    struct Candidate { float c, b, slope, sse; };
    bool fail(FitStatus status) { status_ = status; return false; }
    static float absf(float value) { return value < 0 ? -value : value; }
    static float hinge(float value) { return value > 0 ? value : 0; }
    float x(uint8_t i) const { return int32_t(points_[count_ - 1].z) - points_[count_ - 1 - i].z; }
    float rawY(uint8_t i) const { return int32_t(points_[count_ - 1].digits) - points_[count_ - 1 - i].digits; }
    float loss(float c, float b, float slope, float inverseScale) const {
        float result = 0;
        for (uint8_t i = 0; i < count_; ++i) {
            const float residual = rawY(i) * inverseScale - b - slope * hinge(x(i) - c);
            result += residual * residual;
        }
        return result;
    }
    float lossTolerance(float a, float b) const {
        const float magnitude = a > b ? a : b;
        return 64 * FLT_EPSILON * FLT_EPSILON * count_ + 16 * FLT_EPSILON * magnitude;
    }
    void consider(Candidate candidate, Candidate& best, bool& ambiguous, float coordinateTolerance) const {
        if (best.sse == FLT_MAX || candidate.sse < best.sse - lossTolerance(candidate.sse, best.sse)) {
            best = candidate;
            ambiguous = false;
        } else if (absf(candidate.sse - best.sse) <= lossTolerance(candidate.sse, best.sse) &&
                   absf(candidate.c - best.c) > coordinateTolerance) {
            ambiguous = true;
        }
    }

    Point points_[capacity]{};
    uint32_t beganAt_ = 0, lastReadAt_ = 0;
    uint16_t epoch_ = 0, lastSequence_ = 0;
    uint8_t count_ = 0;
    FitStatus status_ = FitStatus::Incomplete;
    bool active_ = false;
};

#endif
