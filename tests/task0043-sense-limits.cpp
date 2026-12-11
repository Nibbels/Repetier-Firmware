#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>

#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"
#include "UiSettingIncrement.h"

struct GCode {
    int32_t P, S;
    bool explicitP, explicitS;
    bool hasP() const { return explicitP; }
    bool hasS() const { return explicitS; }
};
struct Com {
    static constexpr const char* tSenseOffsetDisabled = "disabled";
    template<class... T> static void printFLN(T...) {}
    template<class... T> static void printF(T...) {}
};
struct Printer {
    static SenseOffsetControl senseOffsetControl;
    struct Job { bool emergencyLocked() const { return false; } };
    static Job printJob;
};
SenseOffsetControl Printer::senseOffsetControl{180};
Printer::Job Printer::printJob;
enum class QueueTask { EnableSenseOffset };
static unsigned queued = 0, stores = 0;
void queueTask(QueueTask task) { assert(task == QueueTask::EnableSenseOffset); ++queued; }

enum Zone { SenseOffset };
enum class Field { F_RF_MOD_SENSEOFFSET_OFFSET_MAX, F_RF_MOD_SENSEOFFSET_DIGITS,
                   F_RF_MOD_SENSEOFFSET_AUTOSTART, F_RF_ZERO_DIGIT_STATE, F_RF_DIGIT_CMP_STATE };
struct Decoder {
    uint16_t p, s;
    uint16_t u16(Field f) const { return f == Field::F_RF_MOD_SENSEOFFSET_DIGITS ? p : s; }
    uint8_t u8(Field f) const { return f == Field::F_RF_MOD_SENSEOFFSET_AUTOSTART ? 0 : 1; }
};
inline bool rangeU16(uint16_t v, uint16_t lo, uint16_t hi) { return v >= lo && v <= hi; }
inline bool rangeU8(uint8_t v, uint8_t lo, uint8_t hi) { return v >= lo && v <= hi; }
bool validStored(uint16_t p, uint16_t s) {
    Decoder d{p, s}; bool ok = false;
    switch (SenseOffset) {
#include "validation.inc"
    }
    return ok;
}
namespace EEPROM {
void storeSenseOffsetSettings(int16_t p, int16_t s, bool saveP, bool saveS) {
    const auto old = Printer::senseOffsetControl.storedLimits();
    const int16_t np = saveP ? p : old.thresholdDigits;
    const int16_t ns = saveS ? s : old.maxMicrometers;
    assert(validStored(uint16_t(np),uint16_t(ns)));
    Printer::senseOffsetControl.publishStoredLimits(np,ns); ++stores;
}
}
#include "command.inc"
enum Action { UI_ACTION_SENSEOFFSET_DIGITS, UI_ACTION_SENSEOFFSET_MAX };
void menu(Action a, int8_t increment) { switch(a) {
#include "menu.inc"
} }

void reset() {
    auto& c=Printer::senseOffsetControl;
    c.setThresholdDigits(3200); c.setMaxMicrometers(55);
    c.publishStoredLimits(3200,55); queued=stores=0;
}

int main() {
    auto& c=Printer::senseOffsetControl;
#ifdef LIMIT_CANDIDATE
    constexpr int16_t activeMaxP=11000, activeMaxS=300;
#else
    constexpr int16_t activeMaxP=10999, activeMaxS=299;
#endif
    unsigned activation=0, commandCases=0, eeprom=0;
    for (int32_t p : {INT16_MIN,-1,0,1,499,500,10999,11000,11001,INT16_MAX})
        for (int32_t s : {INT16_MIN,-1,0,1,9,10,299,300,301,INT16_MAX}) {
            reset(); c.publishStoredLimits(int16_t(p),int16_t(s)); c.activateStoredLimits();
            assert(c.limits().thresholdDigits==(p>0 && p<=activeMaxP?p:3200));
            assert(c.limits().maxMicrometers==(s>0 && s<=activeMaxS?s:55)); ++activation;
        }
    for (uint16_t p : {uint16_t(0),uint16_t(1),uint16_t(10999),uint16_t(11000),uint16_t(11001),uint16_t(65535)})
        for (uint16_t s : {uint16_t(0),uint16_t(1),uint16_t(299),uint16_t(300),uint16_t(301),uint16_t(65535)}) {
            assert(validStored(p,s)==(p<=11000 && s>=1 && s<=300)); ++eeprom;
        }
    for (int32_t p : {INT32_MIN,-1,0,1,499,500,10999,11000,11001,32767,32768,INT32_MAX})
        for (int32_t s : {INT32_MIN,-1,0,1,9,10,299,300,301,32768,INT32_MAX})
            for (bool hasP : {false,true}) for (bool hasS : {false,true}) {
                reset(); GCode command{p,s,hasP,hasS}; setSenseOffsetParameters(&command);
                const bool saveP=hasP && p>0 && p<=activeMaxP;
                const bool saveS=hasS && s>0 && s<=300;
                const bool enable=(!hasP || saveP) && (!hasS || saveS);
                assert(stores==unsigned(saveP || saveS) && queued==unsigned(enable));
                assert(c.storedLimits().thresholdDigits==(saveP?p:3200));
                assert(c.storedLimits().maxMicrometers==(saveS?s:55));
                assert(c.limits().thresholdDigits==(hasP && p==0?0:3200));
                assert(c.limits().maxMicrometers==(saveS?s:55));
                if (enable) { c.activateStoredLimits();
                    assert(c.limits().thresholdDigits==(saveP?p:3200));
                    assert(c.limits().maxMicrometers==(saveS?s:55)); }
                ++commandCases;
            }
    reset(); c.publishStoredLimits(10900,290);
    menu(UI_ACTION_SENSEOFFSET_DIGITS,1); menu(UI_ACTION_SENSEOFFSET_MAX,1);
    assert(c.storedLimits().thresholdDigits==11000 && c.storedLimits().maxMicrometers==300);
    c.activateStoredLimits();
#ifdef LIMIT_CANDIDATE
    assert(c.limits().thresholdDigits==11000 && c.limits().maxMicrometers==300);
#else
    assert(c.limits().thresholdDigits==3200 && c.limits().maxMicrometers==55);
#endif
    GCode off{0,0,true,false}; const auto before=stores; setSenseOffsetParameters(&off);
    assert(c.limits().thresholdDigits==0 && stores==before && queued==0);
    assert(c.storedLimits().thresholdDigits==11000);
    std::printf("SenseOffset limits %s: %u activation, %u EEPROM domain, %u command cases; menu endpoints and P0 PASS\n",
#ifdef LIMIT_CANDIDATE
                "candidate",
#else
                "historical",
#endif
                activation,eeprom,commandCases);
}
