#include <cassert>
#include <cstdio>
#include "scan-contact-witness-rule.h"
using ScanWitnessRule::Sample;
using ScanWitnessRule::Evidence;
using ScanWitnessRule::positivePair;

int main() {
    Sample low = {-10, 475, 475, 1, 0, 125};
    Sample high = {-5, 500, 500, 2, 274, 399};
    assert(positivePair(low, high) && positivePair(high, low));
    low.raw = low.digits = 476; // exactly 24 == 22 + .005 * (399+1)
    assert(!positivePair(low, high));
    low.raw = low.digits = 475;
    Sample same = high;
    same.z = low.z;
    assert(!positivePair(low, same));
    same = low;
    same.z = high.z;
    same.raw = same.digits = 500;
    assert(!positivePair(low, same)); // same conversion cannot be two observations
    same = low;
    same.raw = same.digits = 525;
    assert(!positivePair(same, high)); // tensile signal is not compression evidence
    same = high;
    same.sequence = low.sequence; // wrapped sequence alone does not mean same conversion
    assert(positivePair(low, same));

    Sample wrappedLow = low, wrappedHigh = high;
    wrappedLow.started += 0xffffff80U; wrappedLow.read += 0xffffff80U;
    wrappedHigh.started += 0xffffff80U; wrappedHigh.read += 0xffffff80U;
    assert(positivePair(wrappedLow, wrappedHigh));
    assert(positivePair(wrappedHigh, wrappedLow));
    same = high;
    same.read = same.started + 0x80000000U;
    assert(!positivePair(low, same));

    Evidence evidence;
    evidence.reset(0);
    for (unsigned leg = 0; leg < 4; ++leg) {
        Sample a = leg % 2 ? low : high, b = leg % 2 ? high : low;
        a.started = 500*leg; a.read = 500*leg+125; a.sequence = 2*leg+1;
        b.started = 500*leg+150; b.read = 500*leg+275; b.sequence = 2*leg+2;
        evidence.observe(leg, a, 500*leg+125);
        evidence.observe(leg, b, 500*leg+275);
    }
    assert(evidence.mask() == 15 && evidence.valid());
    assert(Evidence::permits(1, evidence.mask()) && Evidence::permits(2, evidence.mask()));
    assert(Evidence::permits(1, 3) && !Evidence::permits(2, 3));
    assert(Evidence::permits(1, 12) && !Evidence::permits(2, 12));
    assert(Evidence::permits(2, 13) && Evidence::permits(2, 14));
    assert(!Evidence::permits(1, 5) && !Evidence::permits(1, 10));
    evidence.reset(0);
    evidence.observe(0, high, 400);
    same = high; same.started = 450; same.read = 575; ++same.sequence;
    --same.digits; // changed correction epoch invalidates existing evidence
    evidence.observe(0, same, 575);
    assert(!evidence.valid() && evidence.mask() == 0);
    evidence.reset(0);
    assert(evidence.valid() && evidence.mask() == 0);
    evidence.observe(0, low, 100); // sample read would be in the future
    assert(!evidence.valid());
    evidence.reset(0xffffff80U);
    wrappedHigh.started = 0xffffff80U; wrappedHigh.read = 0xffffff80U+125;
    wrappedLow.started = 0xffffff80U+274; wrappedLow.read = 0xffffff80U+399;
    evidence.observe(0, wrappedHigh, uint32_t(400 + 0xffffff80U));
    evidence.observe(0, wrappedLow, uint32_t(400 + 0xffffff80U));
    assert(evidence.valid() && evidence.mask() == 1);
    evidence.reset(123); // no evidence may survive baseline/retry/frame reset
    assert(evidence.mask() == 0);
    evidence.reset(0);
    evidence.observe(0, high, 400);
    same = high; --same.z;
    evidence.observe(0, same, 400); // inconsistent position for the same conversion
    assert(!evidence.valid());
    evidence.reset(0);
    evidence.observe(0, low, 400);
    evidence.observe(0, high, 400); // increasing Z in an approach leg
    assert(!evidence.valid());
    evidence.reset(0);
    evidence.observe(1, low, 400);
    evidence.observe(0, high, 400); // returning to a completed phase without reset
    assert(!evidence.valid());
    evidence.reset(0);
    evidence.observe(0, high, 400);
    evidence.observe(0, low, 399); // observation time moves backwards
    assert(!evidence.valid());
    evidence.reset(0);
    evidence.observe(0, high, 400);
    evidence.observe(0, low, 500); // newer use must not resurrect an older conversion
    assert(!evidence.valid());

    // An arbitrary free-space offset outside the assumed difference envelope
    // can imitate one cycle, and a repeated imitation can defeat both rules.
    // These are observability controls, not additional physical assumptions.
    Evidence imitation;
    imitation.reset(0);
    for (unsigned leg = 0; leg < 4; ++leg) {
        Sample a = {leg % 2 ? -10 : -5, int16_t(leg % 2 ? 450 : 500), int16_t(leg % 2 ? 450 : 500), uint16_t(2*leg+1), 500*leg, 500*leg+125};
        Sample b = {leg % 2 ? -5 : -10, int16_t(leg % 2 ? 500 : 450), int16_t(leg % 2 ? 500 : 450), uint16_t(2*leg+2), 500*leg+150, 500*leg+275};
        if (leg >= 2) a.raw = a.digits = b.raw = b.digits = 500;
        imitation.observe(leg, a, 500*leg+125);
        imitation.observe(leg, b, 500*leg+275);
    }
    assert(imitation.valid() && imitation.mask() == 3);
    assert(Evidence::permits(1, imitation.mask()) && !Evidence::permits(2, imitation.mask()));
    imitation.reset(0);
    for (unsigned leg = 0; leg < 4; ++leg) {
        Sample a = {leg % 2 ? -10 : -5, int16_t(leg % 2 ? 450 : 500), int16_t(leg % 2 ? 450 : 500), uint16_t(2*leg+1), 500*leg, 500*leg+125};
        Sample b = {leg % 2 ? -5 : -10, int16_t(leg % 2 ? 500 : 450), int16_t(leg % 2 ? 500 : 450), uint16_t(2*leg+2), 500*leg+150, 500*leg+275};
        imitation.observe(leg, a, 500*leg+125);
        imitation.observe(leg, b, 500*leg+275);
    }
    assert(imitation.valid() && imitation.mask() == 15);
    assert(Evidence::permits(1, imitation.mask()) && Evidence::permits(2, imitation.mask()));
    std::puts("Directional contact witness: polarity, strict bound, identity, wrap and epoch checks passed");
}
