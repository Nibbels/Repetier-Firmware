// Host-only observation at actual acquisition, probe and HBS boundaries.
// Every field below is software-visible. Plant state is deliberately absent.
#ifndef SCAN_CONTACT_WITNESS_OBSERVER_H
#define SCAN_CONTACT_WITNESS_OBSERVER_H
#include "scan-contact-witness-rule.h"

namespace ScanWitness {

struct Input {
    uint32_t startedAtMs = 0, readAtMs = 0, acceptedAtMs = 0;
    uint16_t sequence = 0;
    int16_t rawDigits = 0, correctedDigits = 0;
    bool valid = false, shortcut = false;
};

static Input accepted, consumed;
static unsigned attempt = 0;
static bool prepared = false, measured = false, retreated = false;
static long measuredZ = 0;
static ScanWitnessRule::Evidence evidence;
static unsigned mode = 0, vetoes = 0, admitted = 0;
// Explicit harness controls are separate from the rule's input and decision.
static unsigned control = 0, forcedVetoes = 0;
static bool faultArmed = false, partialFault = false;

static Input input(const StrainGauge::Sample& sample, int16_t digits, uint32_t now, bool shortcut) {
    Input result;
    result.startedAtMs = sample.startedAtMs;
    result.readAtMs = sample.readAtMs;
    result.acceptedAtMs = now;
    result.sequence = sample.sequence;
    result.rawDigits = sample.rawDigits;
    result.correctedDigits = digits;
    result.valid = true;
    result.shortcut = shortcut;
    return result;
}

static void accept(const StrainGauge::Sample& sample, int16_t digits, uint32_t now, long z) {
    accepted = input(sample, digits, now, false);
    std::fprintf(stderr, "A,%u,%u,%u,%u,%u,%ld,%d,%d\n", attempt,
        unsigned(sample.sequence), unsigned(sample.startedAtMs), unsigned(sample.readAtMs),
        unsigned(now), z, int(sample.rawDigits), int(digits));
}

static void selectAccepted(int16_t digits) {
    // The sample accepted by PressureMeasurement, not whichever conversion
    // happens to be newest when the caller later consumes its result.
    assert(accepted.valid && accepted.correctedDigits == digits);
    consumed = accepted;
}

static void selectShortcut(const StrainGauge::Sample& sample, int16_t digits, uint32_t now) {
    consumed = input(sample, digits, now, true);
}

static void begin(int16_t baseline, uint32_t now, long z, int32_t x, int32_t y, unsigned retries) {
    ++attempt;
    prepared = true;
    measured = retreated = false;
    consumed = Input{};
    evidence.reset(now);
    std::fprintf(stderr, "B,%u,%d,%u,%ld,%ld,%ld,%u\n", attempt, int(baseline),
        unsigned(now), z, long(x), long(y), retries);
}

static void use(unsigned leg, int16_t digits, uint32_t now, long z) {
    assert(prepared && consumed.valid && consumed.correctedDigits == digits);
    assert(leg < 4);
    evidence.observe(leg, {z, consumed.rawDigits, digits, consumed.sequence,
                          consumed.startedAtMs, consumed.readAtMs}, now);
    // A sample reused at a motion-free phase transition keeps its sequence,
    // start/read time and accepted time; it is not a second conversion.
    std::fprintf(stderr, "S,%u,%u,%u,%u,%u,%u,%ld,%d,%d,%u,%u\n", attempt, leg,
        unsigned(consumed.sequence), unsigned(consumed.startedAtMs), unsigned(consumed.readAtMs),
        unsigned(now), z, int(consumed.rawDigits), int(digits),
        unsigned(consumed.acceptedAtMs), unsigned(consumed.shortcut));
}

static void completedMove(uint32_t now, long from, long to) {
    assert(from != to);
    std::fprintf(stderr, "M,%u,%u,%ld,%ld,%d\n", attempt, unsigned(now), from, to, to > from ? 1 : -1);
}

static void completedMeasurement(uint32_t now, long z) {
    assert(prepared);
    measured = true;
    measuredZ = z;
    std::fprintf(stderr, "D,%u,%u,%ld\n", attempt, unsigned(now), z);
    if (control >= 1 && control <= 5 && !faultArmed) {
        faultArmed = true;
        std::fprintf(stderr, "F,%u,%u,%u\n", attempt, unsigned(now), control);
    }
}

static void completedRetreat(uint32_t now, long z) {
    assert(prepared && measured);
    retreated = true;
    std::fprintf(stderr, "T,%u,%u,%ld\n", attempt, unsigned(now), z);
}

static void beforePublication(uint32_t now, int x, int y, long z, unsigned retries) {
    assert(prepared && measured && retreated && z == measuredZ);
    std::fprintf(stderr, "P,%u,%u,%d,%d,%ld,%u\n", attempt, unsigned(now), x, y, z, retries);
}

static bool allowPublication(uint32_t now) {
    if (!mode) return true;
    const unsigned legs = evidence.mask();
    const bool allow = evidence.valid() && ScanWitnessRule::Evidence::permits(mode, legs);
    if (allow) ++admitted; else ++vetoes;
    std::fprintf(stderr, "W,%u,%u,%u,%u,%u,%u\n", attempt, unsigned(now), mode,
        legs, unsigned(allow), unsigned(evidence.valid()));
    return allow;
}

static bool injectVeto(uint32_t now, unsigned retries) {
    if (control != 7 && (control != 6 || forcedVetoes)) return false;
    ++forcedVetoes;
    ++vetoes;
    if (mode) { assert(admitted); --admitted; }
    std::fprintf(stderr, "I,%u,%u,%u,%u\n", attempt, unsigned(now), control, retries);
    return true;
}

static void reset(uint32_t now, long z, unsigned retries) {
    std::fprintf(stderr, "R,%u,%u,%ld,%u\n", attempt, unsigned(now), z, retries);
    prepared = measured = retreated = false;
    consumed = Input{};
    evidence.reset(now);
}

static void retry(uint32_t now, long z, unsigned retries) {
    std::fprintf(stderr, "H,%u,%u,%ld,%u\n", attempt, unsigned(now), z, retries);
}

} // namespace ScanWitness
#endif
