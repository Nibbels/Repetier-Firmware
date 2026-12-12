// Actual key/action/rendering fragments, real PrintJob and SenseOffset owner.
// Device pins, flash reads, pause state and unrelated menu/hardware actions are
// supplied. No EEPROM writer is provided: the live path must not require one.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <string>
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(text) text
#define FSTRINGPARAM(text) const char* text
#include "panel-geometry.inc"
#include "panel-ids.inc"
#include "UiInfoPages.h"
#include "DecimalDigits.h"
using millis_t = uint32_t;
static bool interruptsEnabled = true;
struct InterruptProtectedBlock {
    bool previous;
    InterruptProtectedBlock() : previous(interruptsEnabled) { interruptsEnabled = false; }
    ~InterruptProtectedBlock() { interruptsEnabled = previous; }
};
#include "SenseOffsetControl.h"
#include "PrintJob.h"
namespace HAL {
static millis_t now = 123;
millis_t timeInMilliseconds() { return now; }
uint8_t readFlashByte(const char* p) { return uint8_t(*p); }
}
uint8_t pgm_read_byte(const char* p) { return uint8_t(*p); }
enum Pins {
    ENABLE_KEY_1, ENABLE_KEY_2, ENABLE_KEY_3, ENABLE_KEY_4, ENABLE_KEY_5,
    ENABLE_KEY_E1, ENABLE_KEY_E2, ENABLE_KEY_E3, ENABLE_KEY_E4, ENABLE_KEY_E5,
    ENABLE_KEY_E6, PinCount
};
namespace Gpio {
static bool pressed[PinCount] = {};
template<int PinNumber> struct Pin { static bool read() { return !pressed[PinNumber]; } };
}
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
bool blockAll = false, errorMessage = false;
bool isUIErrorMessage() { return errorMessage; }
void setUIErrorMessage(bool value) { errorMessage = value; }
struct ZMotion { bool enabled = true; bool compensationEnabled() const { return enabled; } } zMotion;
struct ZOffset { int16_t sense = 12; int16_t senseMicrometers() const { return sense; } } zOffset;
struct Pause {
    bool advance = true;
    bool allowsQueueAdvance() const { return advance; }
    bool manualExtrusionActive() const { return false; }
} pause;
bool panelJogActive() { return false; }
void releasePanelJog() { assert(false); }
}
namespace Lighting { bool available() { return true; } }
namespace AccessoryOutputs {
enum class Output { CaseLight };
unsigned toggles = 0;
void toggle(Output) { ++toggles; }
}
namespace Com { void printFLN(const char*) { assert(false); } }
namespace Commands { void emergencyStop() { assert(false); } }
void waitWithEmergencyInput(int) { assert(false); }

struct UIDisplay {
    uint8_t menuLevel = 0, menuPos[2] = {}, confirmationRows_ = 0;
    int activeAction = 0, confirmation_ = 0, lastButtonAction = 0, pendingMaintenanceAction_ = 0;
    millis_t autoReturnTime_ = 0, lastSwitch = 0;
    static constexpr millis_t menuAutoReturnDelayMs = 30000;
    static constexpr uint8_t panelPageCount = UiInfoPage::Count;
    uint8_t col = 0;
    char printCols[UI_COLS + 1] = {};
    unsigned refreshes = 0, invalidations = 0, escapes = 0;
    struct JogKeys { void disarm(int) { assert(false); } } jogKeys_;
    bool maintenanceOpen() const { return false; }
    void leaveMaintenanceForHost() { assert(false); }
    void okAction() { assert(false); }
    void executeCommandAction(int) { assert(false); }
    void menuEsc() { ++escapes; menuLevel = 0; }
    void refreshPage() { ++refreshes; }
    void invalidatePage() { ++invalidations; }
    int16_t ui_check_keys() const;
    void executeAction(int);
    void mainSwitchCase(int);
    void rightAction();
    void backAction();
    void nextPreviousAction(int8_t);
    void senseOffsetUpAction();
    void senseOffsetDownAction();
    void addInt(int16_t, uint8_t = 0, char = ' ');
    void addLong(int32_t, char = 0, char = ' ');
    void addStringP(const char*);
    void parse(const char*, bool = true);
    void renderField(char c1, char c2, bool) {
        assert(c1 == 's' && (c2 == 'S' || c2 == 'M'));
#include "panel-fields.inc"
    }
};
#include "panel-keys.inc"
#include "panel-dispatch.inc"
#include "panel-admission.inc"
#include "panel-arrows.inc"
#include "panel-pages.inc"
#include "panel-writers.inc"
#include "panel-format.inc"
#define UI_PAGE4(name, row1, row2, row3, row4) static const char* adjustmentRow = row3;
#include "panel-row.inc"
#undef UI_PAGE4

static int16_t selectedP() { return Printer::senseOffsetControl.limits().thresholdDigits; }
static void reset() {
    Printer::printJob = PrintJob{};
    Printer::blockAll = Printer::errorMessage = false;
    Printer::pause.advance = Printer::zMotion.enabled = true;
    Printer::zOffset.sense = 12;
    auto& c = Printer::senseOffsetControl;
    assert(c.publishStoredLimits(7500, 180)); c.beginSelection();
    { InterruptProtectedBlock lock; c.discardObservationLocked(); c.takeNumericResetLocked(); }
    std::memset(Gpio::pressed, 0, sizeof(Gpio::pressed));
    AccessoryOutputs::toggles = 0;
}
static void press(UIDisplay& panel, Pins key, int expectedAction) {
    assert(!Gpio::pressed[key]);
    Gpio::pressed[key] = true;
    const int action = panel.ui_check_keys();
    assert(action == expectedAction);
    panel.executeAction(action);
    Gpio::pressed[key] = false;
    assert(panel.ui_check_keys() == 0);
}
static void printingPath() {
    reset(); UIDisplay panel;
    static_assert(UiInfoPage::Adjustment == 1, "live adjustment is the second status page");
    Printer::printJob.admitPrintMotion();
    press(panel, ENABLE_KEY_2, UI_ACTION_NEXT);
    assert(panel.menuLevel == 0 && panel.menuPos[0] == UiInfoPage::Adjustment);
    press(panel, ENABLE_KEY_3, UI_ACTION_RIGHT);
    assert(selectedP() == 7750 && "right must increase live P");
    press(panel, ENABLE_KEY_4, UI_ACTION_BACK);
    assert(selectedP() == 7500 && "left must decrease live P");
    assert(panel.menuLevel == 0 && panel.escapes == 0 && AccessoryOutputs::toggles == 0);
    assert(panel.refreshes == 3 && panel.invalidations == 1);
    assert(panel.autoReturnTime_ == HAL::now + UIDisplay::menuAutoReturnDelayMs);
    assert(Printer::senseOffsetControl.storedLimits().thresholdDigits == 7500);
    assert(Printer::senseOffsetControl.storedLimits().maxMicrometers == 180);
}
static void endpointsAndFence() {
    struct Example { int16_t p, afterRight, afterLeft; };
    const Example cases[] = {{500,600,500}, {600,700,500}, {1900,2000,1800},
                             {2000,2250,1750}, {7500,7750,7250}, {10800,11000,10550}, {11000,11000,10750}};
    for (const auto& test : cases) for (bool right : {false,true}) {
        reset(); UIDisplay panel; panel.menuPos[0] = UiInfoPage::Adjustment;
        Printer::printJob.admitPrintMotion();
        auto& c = Printer::senseOffsetControl;
        assert(c.setThresholdDigits(test.p));
        { InterruptProtectedBlock lock; c.takeNumericResetLocked(); }
        assert(!c.observe(8000,12,c.limits()).completed && c.hasNumericHistory());
        { InterruptProtectedBlock lock; assert(c.beginObservationLocked() && c.prepareObservationLocked()); }
        press(panel,right ? ENABLE_KEY_3 : ENABLE_KEY_4,right ? UI_ACTION_RIGHT : UI_ACTION_BACK);
        assert(selectedP() == (right ? test.afterRight : test.afterLeft));
        assert(!c.hasNumericHistory() && !c.inLearningRange());
        { InterruptProtectedBlock lock; assert(!c.takeObservationLocked() && "live edit must retire old authority"); }
        assert(c.storedLimits().thresholdDigits == 7500 && c.storedLimits().maxMicrometers == 180);
        assert(Printer::zOffset.sense == 12 && "P edit must not withdraw applied S");
    }
}
static void admissionAndPageIsolation() {
    for (unsigned phase = 0; phase < 9; ++phase) for (bool right : {false,true}) {
        reset(); UIDisplay panel; panel.menuPos[0] = UiInfoPage::Adjustment;
        if (phase != 0 && phase != 3) Printer::printJob.admitPrintMotion();
        if (phase == 2 || phase == 3 || phase == 4) assert(Printer::printJob.beginCompletion());
        if (phase == 4) assert(Printer::printJob.beginPresentation());
        if (phase == 5 || phase == 6) assert(Printer::printJob.beginStop());
        if (phase == 6) assert(Printer::printJob.finishStop(0));
        if (phase == 7) assert(Printer::printJob.beginThermalEmergency());
        if (phase == 8) Printer::blockAll = true;
        press(panel,right ? ENABLE_KEY_3 : ENABLE_KEY_4,right ? UI_ACTION_RIGHT : UI_ACTION_BACK);
        const bool allowed = phase < 3;
        if (allowed) assert(selectedP() == (right ? 7750 : 7250));
        else assert(selectedP() == 7500 && "terminal or presentation must not edit P");
        assert(panel.refreshes == unsigned(allowed));
    }
    for (uint8_t page = 0; page < UiInfoPage::Count; ++page) {
        if (page == UiInfoPage::Adjustment) continue;
        reset(); UIDisplay panel; panel.menuPos[0] = page;
        Printer::printJob.admitPrintMotion();
        press(panel,ENABLE_KEY_3,UI_ACTION_RIGHT); assert(selectedP() == 7500);
        press(panel,ENABLE_KEY_4,UI_ACTION_BACK); assert(selectedP() == 7500);
        assert(AccessoryOutputs::toggles == 1 && panel.escapes == 1);
    }
    reset(); UIDisplay panel; panel.menuPos[0] = UiInfoPage::Adjustment; panel.menuLevel = 1;
    press(panel,ENABLE_KEY_3,UI_ACTION_RIGHT); assert(selectedP() == 7500);
    press(panel,ENABLE_KEY_4,UI_ACTION_BACK); assert(selectedP() == 7500 && panel.escapes == 1);
}
static void renderedLiveValue() {
    for (bool enabled : {false,true}) for (bool advance : {false,true}) for (bool learning : {false,true}) {
        reset(); UIDisplay panel; panel.menuPos[0] = UiInfoPage::Adjustment;
        Printer::printJob.admitPrintMotion();
        press(panel,ENABLE_KEY_3,UI_ACTION_RIGHT);
        auto& c = Printer::senseOffsetControl;
        { InterruptProtectedBlock lock; c.takeNumericResetLocked(); }
        if (learning) assert(!c.observe(0,12,c.limits()).completed);
        Printer::zMotion.enabled = enabled; Printer::pause.advance = advance;
        panel.parse(adjustmentRow);
        const std::string expected = UI_COLS == 16
            ? std::string(enabled ? "sO:  12um" : "sO:   0um")
            : std::string(enabled ? "sO:  12 um " : "sO:   0 um ");
        assert(std::string(panel.printCols) == expected + (enabled && advance && learning ? "^" : "@") + " 7750"
               && "LCD must show live P");
        assert(std::strlen(panel.printCols) < UI_COLS);
    }
}
int main() {
    printingPath(); endpointsAndFence(); admissionAndPageIsolation(); renderedLiveValue();
    assert(interruptsEnabled);
    std::printf("Task0043 live panel %dx%d: physical-key mapping, real dispatch, printed live P, endpoints, observation fence, no persistence, phase/page isolation PASS\n",UI_COLS,UI_ROWS);
}
