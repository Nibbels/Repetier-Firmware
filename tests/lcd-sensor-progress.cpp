// Peripheral half of the integrated LCD-reset/thermal scheduler regression.
#include <cassert>
#include <cstdint>
#include <cstring>
#include <vector>
#include "StartLine.h"

namespace PanelGauge {
#include "strain-gauge-device.h"
static StrainGauge gauge;
}

namespace PanelBus {
#include "lcd-reset-bus.h"

static UIDisplay panel;
static unsigned notices;
static bool heatBedScanRunning() { return false; }
namespace Printer {
static constexpr bool injectedFault=false;
bool isUIErrorMessage(){return false;}
StartLine startLine; // idle Play/LCD-reset fixture
struct {
    bool isPaused() const { return false; }
    bool resume() { assert(false); return false; }
} pause;
struct { bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked() const { return false; } } printJob;
}
namespace EEPROM { bool recoveryPending(){return false;} }
namespace Com { void printFLN(const char*) {} }
static void showInformation(const char*, const char*, const char*) {
    ++notices;
    panel.refreshPage();
}
static const uint8_t LCDLineOffsets[] = {0, 0x40, UI_COLS, 0x40+UI_COLS};
#define PSTR(value) value
#define UI_ROWS 4
#define UI_TEXT_MANUAL "Manual"
#define UI_TEXT_LCD_CIRCUIT "LCD"
#define UI_TEXT_RESET "Reset"
#include "lcd-service.inc"
}

namespace LcdProgress {
void startGauge(uint32_t now) {
    PanelGauge::gauge.begin(now);
    PanelBus::panel.normalCharacters_ = true;
    PanelBus::panel.nextRow_ = PanelBus::panel.transmitColumn_ = 0;
}
void serviceGauge(uint32_t now) { PanelGauge::gauge.service(now); }
uint16_t sequence(uint32_t now) {
    PanelGauge::StrainGauge::Sample sample;
    assert(PanelGauge::gauge.latest(now, sample) == PanelGauge::StrainGauge::Availability::Ready);
    return sample.sequence;
}
void pressContinue(uint64_t us) {
    PanelBus::now = us;
    PanelBus::panel.executeCommandAction(PanelBus::UI_ACTION_RF_CONTINUE);
    assert(PanelBus::now == us);
}
bool resetting() { return PanelBus::panel.resetPhase_ != 0; }
unsigned notifications() { return PanelBus::notices; }
unsigned serviceDisplay(uint64_t us) {
    PanelBus::now = us;
    PanelBus::panel.serviceDisplay();
    return unsigned(PanelBus::now - us);
}
}
