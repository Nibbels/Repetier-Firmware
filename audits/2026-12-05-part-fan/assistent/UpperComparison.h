#ifndef RFX000_RESEARCH_UPPER_COMPARISON_H
#define RFX000_RESEARCH_UPPER_COMPARISON_H

#include <stdint.h>

namespace partfan {

// Human-observed upper end of a running fan's range. The caller applies level()
// as soon as a public call returns, with kick disabled and one fixed timebase.
// Dwell is supplied by the caller and must cover electrical and rotor settling.
class UpperComparison {
public:
    enum class Answer : uint8_t { Different, Same, Repeat, UseReference };
    enum class Outcome : uint8_t {
        Idle, Comparing, Plateau, ReferenceWithinResolution, ReferenceChosen, NoContrast,
        Inconsistent, Cancelled
    };

    bool begin(uint16_t minimum, uint16_t reference, uint16_t ceiling,
               uint16_t dwellMs, uint32_t nowMs, uint16_t tolerance = 1) {
        if (outcome_ == Outcome::Comparing || !minimum || minimum >= reference ||
            reference > ceiling || ceiling > 256 || !dwellMs ||
            !tolerance || tolerance > 256) return false;
        reference_ = upper_ = reference;
        lower_ = minimum;
        dwellMs_ = dwellMs;
        tolerance_ = tolerance;
        outcome_ = Outcome::Comparing;
        startPair(Probe::Minimum, minimum, false, nowMs);
        return true;
    }

    // A long gap in foreground service counts as one actual presentation.
    // Never consume an unissued second level by "catching up" a missed switch.
    void service(uint32_t nowMs) {
        if (outcome_ != Outcome::Comparing || uint32_t(nowMs - since_) < dwellMs_) return;
        if (completed_ < 2) ++completed_;
        atCandidate_ = !atCandidate_;
        since_ = nowMs;
    }

    bool canAnswer() const { return outcome_ == Outcome::Comparing && completed_ == 2; }
    Outcome outcome() const { return outcome_; }
    uint16_t level() const {
        return outcome_ == Outcome::Comparing ? (atCandidate_ ? candidate_ : reference_) : 0;
    }
    // The upper result is the confirmed side of a bracket no wider than
    // tolerance_. The reference itself is trivially equal to the reference.
    uint16_t result() const {
        switch (outcome_) {
        case Outcome::Plateau: return upper_;
        case Outcome::ReferenceWithinResolution:
        case Outcome::ReferenceChosen: return reference_;
        default: return 0;
        }
    }

    bool answer(Answer answer, uint32_t nowMs) {
        if (!canAnswer()) return false;
        if (answer == Answer::Repeat) {
            startPair(probe_, candidate_, !candidateFirst_, nowMs);
            return true;
        }
        if (answer == Answer::UseReference) {
            outcome_ = Outcome::ReferenceChosen;
            return true;
        }
        if (answer != Answer::Same && answer != Answer::Different) return false;
        const bool same = answer == Answer::Same;
        switch (probe_) {
        case Probe::Minimum:
            if (same) startPair(Probe::CheckFlat, lower_, !candidateFirst_, nowMs);
            else bisect(nowMs);
            break;
        case Probe::Middle:
            if (same) upper_ = candidate_;
            else lower_ = candidate_;
            bisect(nowMs);
            break;
        case Probe::CheckLower:
            if (same) outcome_ = Outcome::Inconsistent;
            else if (upper_ == reference_) outcome_ = Outcome::ReferenceWithinResolution;
            else startPair(Probe::CheckUpper, upper_, !upperCandidateFirst_, nowMs);
            break;
        case Probe::CheckUpper:
            outcome_ = same ? Outcome::Plateau : Outcome::Inconsistent;
            break;
        case Probe::CheckFlat:
            outcome_ = same ? Outcome::NoContrast : Outcome::Inconsistent;
            break;
        }
        return true;
    }

    void cancel() { outcome_ = Outcome::Cancelled; }

private:
    enum class Probe : uint8_t { Minimum, Middle, CheckLower, CheckUpper, CheckFlat };

    void startPair(Probe probe, uint16_t q, bool candidateFirst, uint32_t nowMs) {
        probe_ = probe;
        candidate_ = q;
        atCandidate_ = candidateFirst_ = candidateFirst;
        completed_ = 0;
        since_ = nowMs;
    }

    void bisect(uint32_t nowMs) {
        // Remember the orientation of the judgement that established each bound.
        if (candidate_ == lower_) lowerCandidateFirst_ = candidateFirst_;
        if (candidate_ == upper_) upperCandidateFirst_ = candidateFirst_;
        if (upper_ - lower_ <= tolerance_) {
            startPair(Probe::CheckLower, lower_, !lowerCandidateFirst_, nowMs);
        } else {
            startPair(Probe::Middle, lower_ + (upper_ - lower_) / 2, !candidateFirst_, nowMs);
        }
    }

    Outcome outcome_ = Outcome::Idle;
    Probe probe_ = Probe::Minimum;
    uint16_t reference_ = 0, lower_ = 0, upper_ = 0, candidate_ = 0, dwellMs_ = 0;
    uint16_t tolerance_ = 1; // Bracket width in electrical drive codes.
    uint32_t since_ = 0;
    uint8_t completed_ = 0;
    bool atCandidate_ = false, candidateFirst_ = false;
    bool lowerCandidateFirst_ = false, upperCandidateFirst_ = false;
};

} // namespace partfan
#endif
