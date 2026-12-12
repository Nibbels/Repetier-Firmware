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
#include "UiSettingIncrement.h"
#include "EepromZoneLayout.h"
using EepromZones::Field;
using EepromZones::SenseOffset;

namespace Printer {
SenseOffsetControl senseOffsetControl{180};
}
struct Decoder {
    uint16_t p, s;
    uint8_t retiredDigitCmp;
    uint16_t u16(Field f) const {
        assert(f == Field::F_RF_MOD_SENSEOFFSET_DIGITS || f == Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX);
        return f == Field::F_RF_MOD_SENSEOFFSET_DIGITS ? p : s;
    }
    uint8_t u8(Field f) const { assert(f == Field::ReservedDigitCmp); return retiredDigitCmp; }
};
inline bool rangeU8(uint8_t v, uint8_t lo, uint8_t hi) { return v >= lo && v <= hi; }
bool validStored(uint16_t p, uint16_t s, uint8_t retiredDigitCmp = 1) {
    Decoder d{p, s, retiredDigitCmp};
    bool ok = false;
    switch (SenseOffset) {
#include "validation.inc"
    default: assert(false);
    }
    return ok;
}

// Persistence is supplied. Inspect exact field/value requests and ensure
// a failed transaction cannot publish a different live pair or fence.
namespace EEPROM {
struct Patch {
    Field field;
    uint16_t value;
    static Patch word(Field field, uint16_t value) { return {field, value}; }
};
static unsigned calls = 0;
static bool succeeds = true;
static int16_t durableP = 7500, durableS = 180;
bool persist(const Patch* patches, uint8_t count) {
    assert(count >= 1 && count <= 2);
    ++calls;
    int16_t nextP = durableP, nextS = durableS;
    bool seenP = false, seenS = false;
    for (uint8_t i = 0; i < count; ++i) {
        if (patches[i].field == Field::F_RF_MOD_SENSEOFFSET_DIGITS) {
            assert(!seenP && !seenS); seenP = true; nextP = int16_t(patches[i].value);
        } else {
            assert(patches[i].field == Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX && !seenS);
            seenS = true; nextS = int16_t(patches[i].value);
        }
    }
    assert(validStored(uint16_t(nextP), uint16_t(nextS)));
    if (succeeds) { durableP = nextP; durableS = nextS; }
    return succeeds;
}
void storeSenseOffsetSettings(int16_t digits, int16_t micrometers, bool saveDigits, bool saveMaximum);
}
#include "store.inc"

enum Action { UI_ACTION_SENSEOFFSET_DIGITS, UI_ACTION_SENSEOFFSET_MAX };
void menu(Action action, int8_t increment) {
    switch (action) {
#include "menu.inc"
    }
}
struct UIDisplay {
    static void senseOffsetUpAction();
    static void senseOffsetDownAction();
};
#include "actions.inc"

void reset() {
    auto& c = Printer::senseOffsetControl;
    assert(c.publishStoredLimits(7500, 180));
    c.beginSelection();
    assert(c.setThresholdDigits(1600));
    { InterruptProtectedBlock lock; c.discardObservationLocked(); }
    EEPROM::calls = 0; EEPROM::succeeds = true;
    EEPROM::durableP = 7500; EEPROM::durableS = 180;
}

int main() {
    auto& c = Printer::senseOffsetControl;
    unsigned validationCases = 0, stores = 0, live = 0, edits = 0;
    for (uint32_t p = 0; p <= UINT16_MAX; ++p) {
        assert(validStored(uint16_t(p), 180) == (p >= 500 && p <= 11000));
        ++validationCases;
    }
    for (uint32_t s = 0; s <= UINT16_MAX; ++s) {
        assert(validStored(7500, uint16_t(s)) == (s >= 1 && s <= 300));
        ++validationCases;
    }
    for (uint16_t digit = 0; digit <= UINT8_MAX; ++digit) {
        assert(validStored(7500, 180, uint8_t(digit))); // Retired byte never invalidates P/cap.
        ++validationCases;
    }
    for (int16_t p : {INT16_MIN, -1, 0, 1, 499, 500, 7500, 10999, 11000, 11001, INT16_MAX})
    for (int16_t s : {INT16_MIN, -1, 0, 1, 9, 10, 180, 299, 300, 301, INT16_MAX})
    for (bool saveP : {false, true}) for (bool saveS : {false, true})
    for (bool success : {false, true}) {
        reset(); EEPROM::succeeds = success;
        { InterruptProtectedBlock lock; assert(c.beginObservationLocked() && c.prepareObservationLocked()); }
        const bool called = (saveP || saveS) && (!saveP || (p >= 500 && p <= 11000))
            && (!saveS || (s >= 1 && s <= 300));
        EEPROM::storeSenseOffsetSettings(p, s, saveP, saveS);
        const bool published = called && success;
        const int16_t expectedP = published && saveP ? p : 7500;
        const int16_t expectedS = published && saveS ? s : 180;
        assert(EEPROM::calls == unsigned(called));
        assert(EEPROM::durableP == expectedP && EEPROM::durableS == expectedS);
        const auto saved = c.storedLimits(), selected = c.limits();
        assert(saved.thresholdDigits == expectedP && saved.maxMicrometers == expectedS);
        assert(selected.thresholdDigits == 1600 && selected.maxMicrometers == expectedS);
        { InterruptProtectedBlock lock; assert(c.takeObservationLocked() == !published); }
        ++stores;
    }
    reset();
    for (int32_t p = 500; p <= 11000; ++p) for (bool up : {false, true}) {
        assert(c.setThresholdDigits(p));
        if (up) UIDisplay::senseOffsetUpAction(); else UIDisplay::senseOffsetDownAction();
        const int32_t step = p >= 2000 ? 250 : 100;
        int32_t expected = p + (up ? step : -step);
        if (expected < 500) expected = 500;
        if (expected > 11000) expected = 11000;
        assert(c.limits().thresholdDigits == expected);
        assert(c.storedLimits().thresholdDigits == 7500 && EEPROM::calls == 0);
        ++live;
    }
    for (int16_t p : {500, 600, 7500, 10900, 11000})
    for (int16_t s : {1, 10, 180, 290, 300})
    for (int8_t delta : {-128, -1, 0, 1, 127})
    for (Action action : {UI_ACTION_SENSEOFFSET_DIGITS, UI_ACTION_SENSEOFFSET_MAX}) {
        reset(); assert(c.publishStoredLimits(p, s));
        EEPROM::durableP = p; EEPROM::durableS = s;
        menu(action, delta);
        int32_t expectedP = p, expectedS = s;
        if (action == UI_ACTION_SENSEOFFSET_DIGITS) {
            expectedP += int32_t(delta) * 100;
            if (expectedP < 500) expectedP = 500;
            if (expectedP > 11000) expectedP = 11000;
        } else {
            expectedS += int32_t(delta) * 10;
            if (expectedS < 10) expectedS = 10;
            if (expectedS > 300) expectedS = 300;
        }
        assert(EEPROM::calls == 1 && EEPROM::durableP == expectedP && EEPROM::durableS == expectedS);
        assert(c.storedLimits().thresholdDigits == expectedP && c.storedLimits().maxMicrometers == expectedS);
        assert(c.limits().thresholdDigits == 1600 && c.limits().maxMicrometers == expectedS);
        ++edits;
    }
    assert(interruptsEnabled);
    std::printf("Task0043 actual limits: validation=%u saved-pair/outcome=%u live-panel=%u persistent-menu=%u; no public off, no panel persistence, failed store preserves live/fence PASS\n",
                validationCases, stores, live, edits);
}
