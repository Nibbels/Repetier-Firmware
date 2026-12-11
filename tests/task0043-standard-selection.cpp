// Actual controller and SenseOffset record encode/decode fragments.
// This models record access, not device persistence or full-load admission.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define NUM_EXTRUDER 2
static bool interruptsEnabled = true;
struct InterruptProtectedBlock {
    bool previous;
    InterruptProtectedBlock() : previous(interruptsEnabled) { interruptsEnabled = false; }
    ~InterruptProtectedBlock() { interruptsEnabled = previous; }
};
#include "SenseOffsetControl.h"
#include "EepromZoneLayout.h"
using EepromZones::Field;
using EepromZones::SenseOffset;
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
struct Digit {
    bool enabled = true;
    unsigned writes = 0;
    void setDigitZEnabled(bool value) { enabled = value; ++writes; }
    bool digitZEnabled() const { return enabled; }
} digitCompensation;
}
struct Record {
    uint16_t p, s;
    uint8_t reservedAuto, reservedHome, digit;
    unsigned reservedReads = 0, autoWrites = 0, homeWrites = 0;
    Record(uint16_t p_, uint16_t s_, uint8_t a_, uint8_t h_, uint8_t d_)
        : p(p_), s(s_), reservedAuto(a_), reservedHome(h_), digit(d_) {}
    uint16_t u16(Field f) const {
        assert(f == Field::F_RF_MOD_SENSEOFFSET_DIGITS || f == Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);
        return f == Field::F_RF_MOD_SENSEOFFSET_DIGITS ? p : s;
    }
    uint8_t u8(Field f) {
        if (f == Field::ReservedSenseOffsetAutoStart) { ++reservedReads; return reservedAuto; }
        if (f == Field::ReservedDigitHoming) { ++reservedReads; return reservedHome; }
        assert(f == Field::F_RF_DIGIT_CMP_STATE); return digit;
    }
    void u16(Field f, uint16_t v) {
        if (f == Field::F_RF_MOD_SENSEOFFSET_DIGITS) p = v;
        else { assert(f == Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX); s = v; }
    }
    void u8(Field f, uint8_t v) {
        if (f == Field::ReservedSenseOffsetAutoStart) { ++autoWrites; reservedAuto = v; }
        else if (f == Field::ReservedDigitHoming) { ++homeWrites; reservedHome = v; }
        else { assert(f == Field::F_RF_DIGIT_CMP_STATE); digit = v; }
    }
};
static bool decode(Record& d) {
    switch (SenseOffset) {
#include "standard-decode.inc"
    default: assert(false);
    }
    return true;
}
static void encode(Record& w) {
    switch (SenseOffset) {
#include "standard-encode.inc"
    default: assert(false);
    }
}
static void reset(bool overridden = false) {
    auto& c = Printer::senseOffsetControl;
    assert(c.publishStoredLimits(7500, 180)); c.beginSelection();
    if (overridden) assert(c.setThresholdDigits(1600));
    { InterruptProtectedBlock lock; c.discardObservationLocked(); }
    Printer::digitCompensation.enabled = true;
    Printer::digitCompensation.writes = 0;
}
int main() {
    static_assert(uint16_t(Field::ReservedSenseOffsetAutoStart) == 0x09c7, "reserved byte stays in place");
    static_assert(EepromZones::Schema == 6, "no new migration/schema");
    auto& c = Printer::senseOffsetControl;
    assert(c.limits().thresholdDigits == 7500 && c.limits().maxMicrometers == 180);
    unsigned valid = 0, invalid = 0;
    for (uint8_t a : {0, 1, 255}) for (uint8_t h : {0, 1, 255})
    for (uint16_t p : {500, 1000, 7500, 8800, 10999, 11000})
    for (uint16_t s : {1, 180, 300}) for (uint8_t digit : {1, 2})
    for (bool overridden : {false, true}) {
        reset(overridden);
        { InterruptProtectedBlock lock; assert(c.beginObservationLocked() && c.prepareObservationLocked()); }
        Record in{p, s, a, h, digit};
        assert(decode(in) && !in.reservedReads);
        assert(c.limits().thresholdDigits == (overridden ? 1600 : p));
        assert(c.limits().maxMicrometers == s);
        assert(c.storedLimits().thresholdDigits == p && c.storedLimits().maxMicrometers == s);
        assert(Printer::digitCompensation.enabled == (digit == 1) && Printer::digitCompensation.writes == 1);
        { InterruptProtectedBlock lock; assert(!c.takeObservationLocked()); }
        Record out{0, 0, 255, 255, 0}; encode(out);
        assert(out.p == p && out.s == s && out.digit == digit);
        assert(out.autoWrites == 1 && out.homeWrites == 1 && !out.reservedAuto && !out.reservedHome);
        c.beginSelection(); assert(c.limits().thresholdDigits == p && c.limits().maxMicrometers == s);
        ++valid;
    }
    for (uint16_t p : {0, 1, 499, 500, 7500, 11000, 11001, 32767, 65535})
    for (uint16_t s : {0, 1, 180, 300, 301, 65535}) {
        if (p >= 500 && p <= 11000 && s >= 1 && s <= 300) continue;
        reset(true);
        { InterruptProtectedBlock lock; assert(c.beginObservationLocked() && c.prepareObservationLocked()); }
        Record in{p, s, 255, 255, 2};
        assert(!decode(in) && !in.reservedReads && !Printer::digitCompensation.writes);
        assert(c.limits().thresholdDigits == 1600 && c.limits().maxMicrometers == 180);
        assert(c.storedLimits().thresholdDigits == 7500 && c.storedLimits().maxMicrometers == 180);
        { InterruptProtectedBlock lock; assert(c.takeObservationLocked()); }
        ++invalid;
    }
    // Retain the original numerical-window regression: nine old samples
    // must not survive any admitted P/cap/selection change.
    for (unsigned event = 0; event < 4; ++event) {
        reset(); assert(c.publishStoredLimits(1000, 180));
        for (unsigned i = 0; i < 9; ++i) assert(!c.observe(3000, 0, c.limits()).completed);
        if (event == 0) assert(c.setThresholdDigits(1500));
        if (event == 1) assert(c.publishStoredLimits(1500, 180));
        if (event == 2) assert(c.publishStoredLimits(1000, 90));
        if (event == 3) c.beginSelection();
        for (unsigned i = 0; i < 9; ++i) assert(!c.observe(3000, 0, c.limits()).completed);
        const auto decision = c.observe(3000, 0, c.limits());
        assert(decision.completed && decision.increment > 0);
    }
    reset(); assert(c.setThresholdDigits(1000));
    for (unsigned i = 0; i < 9; ++i) assert(!c.observe(3000, 0, c.limits()).completed);
    assert(!c.setThresholdDigits(499));
    const auto preserved = c.observe(3000, 0, c.limits());
    assert(preserved.completed && preserved.increment > 0);
    assert(interruptsEnabled);
    std::printf("Task0043 actual standard records: valid=%u invalid=%u; reserved bytes ignored/zeroed, live override retained, fresh window on admitted changes PASS\n", valid, invalid);
}
