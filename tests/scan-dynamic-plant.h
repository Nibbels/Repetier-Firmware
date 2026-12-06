// Research-only continuous-time plant; no production dependency.
// Positions/deformations: um. Time: ms. Force: ADC-digits equivalent, NOT N.
// The SLS is a lumped, massless, nonadhesive compliance with one memory state.
// Motor moves are instantaneous events here; the caller owns motion timing.
// Neither its parameters nor the play operator are calibrated RFx000 bounds.
#ifndef SCAN_DYNAMIC_PLANT_H
#define SCAN_DYNAMIC_PLANT_H

#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>

namespace ScanDynamic {

struct Config {
    double stiffnessDigitsPerUm = 131.072; // Total instantaneous stiffness K.
    double relaxedFraction = 1.0;         // k_inf / K; 1 selects elastic control.
    double tauMs = 100.0;                 // Fixed-strain relaxation time.
    double backlashUm = 0.0;              // Total flank-to-flank lost travel.
    double baselineDigits = 0.0;
    double driftDigitsPerSecond = 0.0;
    double waveAmplitude = 0.0;
    double wavePeriodMs = 1000.0;
    double noiseAmplitude = 0.0;
    double noiseBinMs = 25.0;
    uint32_t seed = 1;
    double pulseAmplitude = 0.0;
    double pulseStartMs = 0.0;
    double pulseDurationMs = 0.0;
    int polarity = -1;                    // Compression normally decreases digits.
    bool noContact = false;               // Electrical-disturbance control only.
};

class Plant {
public:
    Plant(Config config, double initialCommandUm, double surfaceUm)
        : config_(config), command_(initialCommandUm), actual_(initialCommandUm),
          surface_(surfaceUm) {
        assert(std::isfinite(initialCommandUm) && std::isfinite(surfaceUm));
        assert(std::isfinite(config_.stiffnessDigitsPerUm) && config_.stiffnessDigitsPerUm > 0);
        assert(std::isfinite(config_.relaxedFraction) && config_.relaxedFraction > 0 && config_.relaxedFraction <= 1);
        assert(std::isfinite(config_.tauMs) && config_.tauMs > 0);
        assert(std::isfinite(config_.backlashUm) && config_.backlashUm >= 0);
        assert(std::isfinite(config_.baselineDigits) && std::isfinite(config_.driftDigitsPerSecond));
        assert(std::isfinite(config_.waveAmplitude) && std::isfinite(config_.wavePeriodMs) && config_.wavePeriodMs > 0);
        assert(std::isfinite(config_.noiseAmplitude) && config_.noiseAmplitude >= 0);
        assert(std::isfinite(config_.noiseBinMs) && config_.noiseBinMs > 0);
        assert(std::isfinite(config_.pulseAmplitude) && std::isfinite(config_.pulseStartMs));
        assert(std::isfinite(config_.pulseDurationMs) && config_.pulseDurationMs >= 0);
        assert(config_.polarity == -1 || config_.polarity == 1);
        observeForce();
    }

    void moveTo(double commandUm) {
        assert(std::isfinite(commandUm));
        command_ = commandUm;
        const double halfPlay = config_.backlashUm * 0.5;
        // Persistent centred play. Initially actual == command (mid-play).
        // Short reversals preserve the existing flank position; a new request
        // does not independently consume another complete backlash allowance.
        actual_ = std::max(command_ - halfPlay, std::min(actual_, command_ + halfPlay));
        observeForce();
    }

    void setSurface(double surfaceUm) {
        assert(std::isfinite(surfaceUm));
        surface_ = surfaceUm;
        // q belongs to the lumped probe compliance, not separate material
        // patches. Moving XY does not erase its mechanical memory.
        observeForce();
    }

    // Exact raw-signal area for constant commanded/actual Z over this interval.
    // The ADC must receive every elapsed interval while it is active.
    double elapse(double dtMs) {
        assert(std::isfinite(dtMs) && dtMs >= 0);
        if (dtMs == 0)
            return 0;
        const double start = time_;
        const double forceArea = integrateForce(dtMs);
        const double rawArea = config_.baselineDigits * dtMs
            + config_.driftDigitsPerSecond * (start * dtMs + 0.5 * dtMs * dtMs) / 1000.0
            + waveIntegral(start, dtMs) + noiseIntegral(start, dtMs)
            + pulseIntegral(start, dtMs) + config_.polarity * forceArea;
        time_ += dtMs;
        assert(std::isfinite(rawArea) && std::isfinite(time_));
        return rawArea;
    }

    double signal() const {
        return config_.baselineDigits + config_.driftDigitsPerSecond * time_ / 1000.0
            + config_.waveAmplitude * std::sin(twoPi() * time_ / config_.wavePeriodMs)
            + noiseValue(noiseIndex(time_)) + pulseAt(time_) + config_.polarity * force();
    }

    double force() const {
        if (config_.noContact)
            return 0;
        return config_.stiffnessDigitsPerUm * std::max(0.0, overlap() - alpha() * q_);
    }

    // Zero-external-force contact coordinate, including temporary free recovery.
    // Increasing Z increases clearance. This can differ from relaxed surface().
    double freeSurface() const { return surface_ - alpha() * q_; }
    double actualZ() const { return actual_; }
    double commandZ() const { return command_; }
    double surface() const { return surface_; }
    double timeMs() const { return time_; }
    double peakForce() const { return peakForce_; }

private:
    static double twoPi() { return 6.283185307179586476925286766559; }
    double alpha() const { return 1.0 - config_.relaxedFraction; }
    double overlap() const { return surface_ - actual_; }

    void observeForce() { peakForce_ = std::max(peakForce_, force()); }

    double integrateContact(double dtMs, double d) {
        const double oneMinusDecay = -std::expm1(-dtMs / config_.tauMs);
        const double q0 = q_;
        const double kInf = config_.stiffnessDigitsPerUm * config_.relaxedFraction;
        const double kRelax = config_.stiffnessDigitsPerUm * alpha();
        const double area = kInf * d * dtMs
            + kRelax * (d - q0) * config_.tauMs * oneMinusDecay;
        q_ += (d - q_) * oneMinusDecay;
        // At fixed d force is monotone, so both segment endpoints suffice.
        observeForce();
        // Only a roundoff-sized negative area is possible at recontact.
        assert(area >= -1e-9 * (1.0 + config_.stiffnessDigitsPerUm * std::abs(d) * dtMs));
        return std::max(0.0, area);
    }

    double integrateForce(double dtMs) {
        observeForce();
        const double d = overlap();
        const double a = alpha();
        const double freeRate = config_.relaxedFraction / config_.tauMs;
        if (config_.noContact || d <= 0) {
            q_ *= std::exp(-freeRate * dtMs);
            observeForce();
            return 0;
        }
        const double freeDeformation = a * q_;
        if (d >= freeDeformation)
            return integrateContact(dtMs, d);

        // Initially detached, but recovery may restore contact at unchanged Z.
        // Free recovery has tau_free = tau / relaxedFraction, not tau.
        const double recontactAt = std::log(freeDeformation / d) / freeRate;
        if (recontactAt >= dtMs) {
            q_ *= std::exp(-freeRate * dtMs);
            observeForce();
            return 0;
        }
        q_ = d / a; // Exact zero-force boundary; a > 0 on this branch.
        return integrateContact(dtMs - recontactAt, d);
    }

    double waveIntegral(double start, double dtMs) const {
        if (config_.waveAmplitude == 0)
            return 0;
        const double omega = twoPi() / config_.wavePeriodMs;
        // cos(a)-cos(b), written to avoid cancellation for short intervals.
        return config_.waveAmplitude * 2.0
            * std::sin(omega * (start + 0.5 * dtMs)) * std::sin(omega * 0.5 * dtMs) / omega;
    }

    uint64_t noiseIndex(double at) const {
        assert(at >= 0 && at / config_.noiseBinMs < double(std::numeric_limits<uint64_t>::max()));
        return static_cast<uint64_t>(std::floor(at / config_.noiseBinMs));
    }

    double noiseValue(uint64_t bin) const {
        if (config_.noiseAmplitude == 0)
            return 0;
        // Integer hash of physical time bin and seed, never conversion count.
        uint32_t x = static_cast<uint32_t>(bin)
            ^ (static_cast<uint32_t>(bin >> 32) * uint32_t(0x9e3779b9u)) ^ config_.seed;
        x ^= x >> 16;
        x *= uint32_t(0x7feb352du);
        x ^= x >> 15;
        x *= uint32_t(0x846ca68bu);
        x ^= x >> 16;
        return config_.noiseAmplitude * (2.0 * double(x) / 4294967295.0 - 1.0);
    }

    double noiseIntegral(double start, double dtMs) const {
        if (config_.noiseAmplitude == 0)
            return 0;
        const double end = start + dtMs;
        double at = start;
        double area = 0;
        while (at < end) {
            uint64_t bin = noiseIndex(at);
            double boundary = double(bin + 1) * config_.noiseBinMs;
            // A rounded boundary can fall on the preceding interval's index.
            if (boundary <= at) {
                ++bin;
                boundary = double(bin + 1) * config_.noiseBinMs;
            }
            const double next = std::min(end, boundary);
            assert(next > at);
            area += noiseValue(bin) * (next - at);
            at = next;
        }
        return area;
    }

    double pulseAt(double at) const {
        return at >= config_.pulseStartMs && at < config_.pulseStartMs + config_.pulseDurationMs
            ? config_.pulseAmplitude : 0;
    }

    double pulseIntegral(double start, double dtMs) const {
        const double begin = std::max(start, config_.pulseStartMs);
        const double end = std::min(start + dtMs, config_.pulseStartMs + config_.pulseDurationMs);
        return config_.pulseAmplitude * std::max(0.0, end - begin);
    }

    Config config_;
    double command_;
    double actual_;
    double surface_;
    double q_ = 0; // Dashpot deformation; persists through free recovery.
    double time_ = 0;
    double peakForce_ = 0;
};

class Aperture {
public:
    void start(Plant& plant, double durationMs, bool snapshot = false) {
        assert(!active_ && std::isfinite(durationMs) && durationMs > 0);
        owner_ = &plant;
        duration_ = durationMs;
        elapsed_ = 0;
        area_ = 0;
        startedAt_ = plant.timeMs();
        snapshot_ = snapshot;
        snapshotValue_ = plant.signal();
        ready_ = false;
        active_ = true;
    }

    // Every elapsed interval advances the plant, including ADC-off time.
    // A long call is split at conversion completion so a delayed read cannot
    // enlarge the aperture. Snapshot is an isolated old-fixture comparator.
    void advance(Plant& plant, double dtMs) {
        assert(std::isfinite(dtMs) && dtMs >= 0);
        if (!active_) {
            plant.elapse(dtMs);
            return;
        }
        assert(owner_ == &plant);
        assert(std::abs(plant.timeMs() - (startedAt_ + elapsed_))
            <= 1e-9 * (1.0 + plant.timeMs()));
        const double remaining = duration_ - elapsed_;
        const double converting = std::min(dtMs, remaining);
        area_ += plant.elapse(converting);
        elapsed_ += converting;
        if (converting >= remaining) {
            unquantized_ = snapshot_ ? snapshotValue_ : area_ / duration_;
            assert(std::isfinite(unquantized_));
            // Clamp before integer conversion: no overflow or wrap for rails.
            // 'saturated' means the rounded code needed clipping. This does
            // not claim to model analog-overload or modulator recovery.
            const double rounded = std::round(unquantized_);
            saturated_ = rounded < -32768.0 || rounded > 32767.0;
            result_ = rounded < -32768.0 ? int16_t(-32768)
                : rounded > 32767.0 ? int16_t(32767)
                : static_cast<int16_t>(std::lround(unquantized_));
            active_ = false;
            ready_ = true;
        }
        if (dtMs > converting)
            plant.elapse(dtMs - converting);
    }

    bool ready() const { return ready_; }
    bool active() const { return active_; }
    int16_t result() const { return result_; }
    double unquantized() const { return unquantized_; }
    bool saturated() const { return saturated_; }

private:
    Plant* owner_ = nullptr;
    double duration_ = 0;
    double elapsed_ = 0;
    double area_ = 0;
    double startedAt_ = 0;
    double snapshotValue_ = 0;
    double unquantized_ = 0;
    int16_t result_ = 0;
    bool snapshot_ = false;
    bool active_ = false;
    bool ready_ = false;
    bool saturated_ = false;
};

} // namespace ScanDynamic

#endif
