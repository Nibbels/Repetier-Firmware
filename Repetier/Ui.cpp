/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

// LCD transport, startup screen, key sampling and menu navigation; see UiFormatting, UiSettings and UiActions.

#include "Repetier.h"
#include "GCodeInput.h"
#include "UiMenu.h"
#include "ThermalEmergencyPanel.h"

// Panel input and status-page timing.
namespace {
constexpr uint32_t statusPageRedrawMs = 4000;
constexpr uint8_t keyDebounceMs = 10;
constexpr int keyFirstRepeatMs = 500;
constexpr int keyRepeatReductionMs = 50;
constexpr int keyMinRepeatMs = 50;
}

bool UIMenuEntry::showEntry() const {
    bool ret = true;
    uint8_t f, f2;

    uint8_t menuMode = Printer::activeMenuModes();
    if (uid.menuHomingActive())
        menuMode |= MENU_MODE_HOMING;
    if ((menuMode & MENU_MODE_HOMING) ||
        ((menuMode & MENU_MODE_PRINTING) && !(menuMode & MENU_MODE_PAUSED)))
        menuMode |= MENU_MODE_RUNNING;
    if ((menuMode & MENU_MODE_PAUSED) && !Printer::pause.isSettled())
        menuMode |= MENU_MODE_PAUSE_TRANSITION;
    f = HAL::readFlashByte((const char*)&filter);
    if (f != 0)
        ret = (f & menuMode) != 0;
    f2 = HAL::readFlashByte((const char*)&nofilter);
    if (ret && f2 != 0) {
        ret = (f2 & menuMode) == 0;
    }
    return ret;
} // showEntry

UIDisplay uid;

// Menu up sign - code 1
// ..*.. 4
// .***. 14
// *.*.* 21
// ..*.. 4
// ***.. 28
// ..... 0
// ..... 0
// ..... 0
const uint8_t character_back[8] PROGMEM = { 4, 14, 21, 4, 28, 0, 0, 0 };

// Normal selection marker: leave the fifth pixel column empty as approved.
// Text uses the non-NUL alias 0x08; only DDRAM writes translate it to slot 0.
const uint8_t character_selector[8] PROGMEM = { 16, 24, 28, 30, 28, 24, 16, 0 };

// Degrees sign - code 2
// ..*.. 4
// .*.*. 10
// ..*.. 4
// ..... 0
// ..... 0
// ..... 0
// ..... 0
// ..... 0
const uint8_t character_degree[8] PROGMEM = { 4, 10, 4, 0, 0, 0, 0, 0 };

// selected - code 3
// ..... 0
// ***** 31
// ***** 31
// ***** 31
// ***** 31
// ***** 31
// ***** 31
// ..... 0
// ..... 0
const uint8_t character_selected[8] PROGMEM = { 0, 31, 31, 31, 31, 31, 0, 0 };

// unselected - code 4
// ..... 0
// ***** 31
// *...* 17
// *...* 17
// *...* 17
// *...* 17
// ***** 31
// ..... 0
// ..... 0
const uint8_t character_unselected[8] PROGMEM = { 0, 31, 17, 17, 17, 31, 0, 0 };

// unselected - code 5
// ..*.. 4
// .*.*. 10
// .*.*. 10
// .*.*. 10
// .*.*. 10
// .***. 14
// ***** 31
// ***** 31
// .***. 14
const uint8_t character_temperature[8] PROGMEM = { 4, 10, 10, 10, 14, 31, 31, 14 };

// unselected - code 6
// ..... 0
// ***.. 28
// ***** 31
// *...* 17
// *...* 17
// ***** 31
// ..... 0
// ..... 0

// printer ready - code 7
// *...* 17
// .*.*. 10
// ..*.. 4
// *...* 17
// ..*.. 4
// .*.*. 10
// *...* 17
// *...* 17
const uint8_t character_ready[8] PROGMEM = { 17, 10, 4, 17, 4, 10, 17, 17 };

// Move is a four-row canvas without status text. Its arrow bank temporarily
// uses slots 1/3/4/6; all normal M117 meanings are restored before other pages.
const uint8_t character_move_up[8] PROGMEM = { 4, 14, 31, 4, 4, 4, 4, 0 };
const uint8_t character_move_down[8] PROGMEM = { 4, 4, 4, 4, 31, 14, 4, 0 };
const uint8_t character_move_left[8] PROGMEM = { 4, 8, 16, 31, 16, 8, 4, 0 };
const uint8_t character_move_right[8] PROGMEM = { 4, 2, 1, 31, 1, 2, 4, 0 };

const uint8_t c8[8] PROGMEM = {
    0b00000,
    0b11000,
    0b11000,
    0b11100,
    0b11110,
    0b11111,
    0b11111,
    0b00111
};


// LCD command bytes for the supported HD44780 interface.
namespace {
constexpr uint8_t LCD_CLEAR = 0x01;
constexpr uint8_t LCD_ENTRYMODE = 0x04;
constexpr uint8_t LCD_INCREASE = LCD_ENTRYMODE | 0x02;
constexpr uint8_t LCD_DISPLAYSHIFTOFF = LCD_ENTRYMODE | 0x00;
constexpr uint8_t LCD_DISPLAYMODE = 0x08;
constexpr uint8_t LCD_DISPLAYON = LCD_DISPLAYMODE | 0x04;
constexpr uint8_t LCD_CURSOROFF = LCD_DISPLAYMODE | 0x00;
constexpr uint8_t LCD_BLINKINGOFF = LCD_DISPLAYMODE | 0x00;
constexpr uint8_t LCD_CONFIGURATION = 0x20;
constexpr uint8_t LCD_4BIT = LCD_CONFIGURATION | 0x00;
constexpr uint8_t LCD_2LINE = LCD_CONFIGURATION | 0x08;
constexpr uint8_t LCD_5X7 = LCD_CONFIGURATION | 0x00;
constexpr uint8_t LCD_SETCGRAMADDR = 0x40;
}

#define lcdPutChar(value) lcdWriteBlocking(value, 1)
#define lcdCommand(value) lcdWriteBlocking(value, 0)

static const uint8_t LCDLineOffsets[] PROGMEM = UI_LINE_OFFSETS;
static const char versionString[] PROGMEM = UI_VERSION_STRING;


UIDisplay::UIDisplay() = default;

// LCD GPIO shares PORTK with Z-enable and, on RF1000, PORTL with
// Z-direction/step. Each extended-port RMW needs exclusion from Timer1.
// Keep the 320 us delay, strobe pulse and all other writes outside the lock.
// Pin arguments are compile-time constants: unshared paths remain direct.
template<int PinNumber>
static inline __attribute__((always_inline)) void lcdWrite(bool value) {
    if (PinNumber == UI_DISPLAY_RS_PIN || PinNumber == UI_DISPLAY_D5_PIN ||
        PinNumber == UI_DISPLAY_ENABLE_PIN || (MOTHERBOARD == DEVICE_TYPE_RF1000 &&
        (PinNumber == UI_DISPLAY_D6_PIN || PinNumber == UI_DISPLAY_D7_PIN))) {
        InterruptProtectedBlock lock;
        Gpio::Pin<PinNumber>::write(value);
    } else {
        Gpio::Pin<PinNumber>::write(value);
    }
}

void lcdWriteNibble(uint8_t value) {
    lcdWrite<UI_DISPLAY_D4_PIN>(value & 1);
    lcdWrite<UI_DISPLAY_D5_PIN>(value & 2);
    lcdWrite<UI_DISPLAY_D6_PIN>(value & 4);
    lcdWrite<UI_DISPLAY_D7_PIN>(value & 8);
    lcdWrite<UI_DISPLAY_ENABLE_PIN>(HIGH); // enable pulse must be >450ns
    __asm__("nop\n\t"
            "nop\n\t"
            "nop\n\t"
            "nop\n\t"
            "nop\n\t"
            "nop\n\t");
    lcdWrite<UI_DISPLAY_ENABLE_PIN>(LOW);
    __asm__("nop\n\t"
            "nop\n\t"
            "nop\n\t"
            "nop\n\t"
            "nop\n\t"
            "nop\n\t");

} // lcdWriteNibble

// R/W is tied low. Measure from after the second falling edge, including
// the last byte of a synchronous reset, glyph upload or startup screen.
static uint32_t lcdLastWrite;

void lcdWriteByte(uint8_t c, uint8_t rs) {
    lcdWrite<UI_DISPLAY_RS_PIN>(rs);
    lcdWriteNibble(c >> 4);
    lcdWriteNibble(c & 0x0f);
    lcdLastWrite = micros();
} // lcdWriteByte

static void lcdWriteBlocking(uint8_t c, uint8_t rs) {
    HAL::delayMicroseconds(320);
    lcdWriteByte(c, rs);
}

// M117 is literal panel text: bytes 1..7 keep their established normal bitmaps.
// Slot 0 is the selection triangle; 0x08 can traverse the text buffers safely.
static const uint8_t* const normalGlyphs[] PROGMEM = {
    character_selector, character_back, character_degree, character_selected, character_unselected,
    character_temperature, c8, character_ready
};
static const uint8_t* const moveGlyphs[] PROGMEM = {
    character_selector, character_move_up, character_degree, character_move_down,
    character_move_left, character_temperature, character_move_right, character_ready
};

void UIDisplay::loadNormalCharacter(uint8_t slot) {
    const uint8_t* const* bank = moveCharacters_ ? moveGlyphs : normalGlyphs;
    createChar(slot, (const uint8_t*)pgm_read_word(&bank[slot]));
}

void UIDisplay::loadNormalCharacters() {
    moveCharacters_ = false;
    for (uint8_t slot = 0; slot <= 7; ++slot)
        loadNormalCharacter(slot);
    normalCharacters_ = true;
}

// The same setup sequence serves power-up and runtime recovery. At runtime
// the two long waits return to the foreground pump with the display suspended.
static __attribute__((noinline)) void lcdStartController() {
    Gpio::Pin<UI_DISPLAY_D4_PIN>::setOutput();
    Gpio::Pin<UI_DISPLAY_D5_PIN>::setOutput();
    Gpio::Pin<UI_DISPLAY_D6_PIN>::setOutput();
    Gpio::Pin<UI_DISPLAY_D7_PIN>::setOutput();
    Gpio::Pin<UI_DISPLAY_RS_PIN>::setOutput();
    Gpio::Pin<UI_DISPLAY_ENABLE_PIN>::setOutput();
    lcdWrite<UI_DISPLAY_RS_PIN>(LOW);
    lcdWrite<UI_DISPLAY_ENABLE_PIN>(LOW);
    lcdWrite<UI_DISPLAY_RS_PIN>(LOW);
    HAL::delayMicroseconds(10);
    lcdWriteNibble(0x03);
}

static void lcdFinishController() {
    lcdWriteNibble(0x03);
    HAL::delayMicroseconds(150);
    lcdWriteNibble(0x03);
    HAL::delayMicroseconds(150);
    lcdWriteNibble(0x02);
    HAL::delayMicroseconds(150);
    lcdCommand(LCD_4BIT | LCD_2LINE | LCD_5X7);
    lcdCommand(LCD_CLEAR);
    HAL::delayMilliseconds(2);
    lcdCommand(LCD_INCREASE | LCD_DISPLAYSHIFTOFF);
    lcdCommand(LCD_DISPLAYON | LCD_CURSOROFF | LCD_BLINKINGOFF);
}

void UIDisplay::initializeLCD(bool normal) {
    if (resetPhase_ != 0)
        return;
    Gpio::Pin<UI_DISPLAY_D4_PIN>::setInput();
    Gpio::Pin<UI_DISPLAY_D5_PIN>::setInput();
    Gpio::Pin<UI_DISPLAY_D6_PIN>::setInput();
    Gpio::Pin<UI_DISPLAY_D7_PIN>::setInput();
    Gpio::Pin<UI_DISPLAY_RS_PIN>::setInput();
    Gpio::Pin<UI_DISPLAY_ENABLE_PIN>::setInput();
    if (normal) {
        bootEyeActive_ = false;
        resetPhase_ = 1;
        resetStartedAt_ = HAL::timeInMilliseconds();
        return;
    }
    HAL::delayMilliseconds(500);
    lcdStartController();
    HAL::delayMicroseconds(5000);
    lcdFinishController();
    lastSwitch = lastRefresh = HAL::timeInMilliseconds();
} // initializeLCD

void UIDisplay::serviceLcdReset() {
    // Millisecond clocks truncate; wait one additional tick before releasing
    // either phase. The elapsed subtraction also works across clock rollover.
    if (resetPhase_ <= 2) {
        const millis_t waitMs = resetPhase_ == 1 ? 500 : 5;
        if (HAL::timeInMilliseconds() - resetStartedAt_ <= waitMs)
            return;
        if (resetPhase_ == 1) {
            lcdStartController();
            resetStartedAt_ = HAL::timeInMilliseconds();
        } else {
            lcdFinishController();
        }
    } else {
        const uint8_t slot = resetPhase_ - 3;
        loadNormalCharacter(slot);
        if (slot == 7) {
            normalCharacters_ = true;
            resetPhase_ = 0;
            nextRow_ = transmitColumn_ = 0;
            refreshPage();
            return;
        }
    }
    ++resetPhase_;
} // serviceLcdReset

// ----------- end direct LCD driver

// Deliberate printer reset notices still poll emergency input while waiting.
void UIDisplay::waitWithEmergencyInput(uint8_t tenMsIntervals) {
    while (tenMsIntervals--) {
        HAL::delayMilliseconds(10);
        GCodeInput::serviceEmergencyInput();
    }
}

void UIDisplay::printRow(uint8_t r, const char* txt) {
    if (r >= UI_ROWS)
        return;

    lcdCommand(128 + HAL::readFlashByte((const char*)&LCDLineOffsets[r]));
    uint8_t col = 0;
    while (*txt && col < UI_COLS) {
        const uint8_t value = *txt++;
        lcdPutChar(value == 8 ? 0 : value);
        ++col;
    }
    while (col < UI_COLS) {
        lcdPutChar(' ');
        ++col;
    }
} // printRow

template<int PinNumber>
static inline __attribute__((always_inline)) void initButtonLow() {
    Gpio::Pin<PinNumber>::setInput();
    Gpio::Pin<PinNumber>::high();
}

void UIDisplay::ui_init_keys() {
    initButtonLow<ENABLE_KEY_1>(); // push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_2>(); // push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_3>(); // push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_4>(); // push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_5>(); // push button, connects gnd to pin

    initButtonLow<ENABLE_KEY_E1>(); // PINJ.2, 80, X12.1 - push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_E2>(); // PINJ.4, 81, X12.2 - push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_E3>(); // PINJ.5, 82, X12.3 - push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_E4>(); // PINJ.6, 83, X12.4 - push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_E5>(); // PINH.7, 85, X12.6 - push button, connects gnd to pin
    initButtonLow<ENABLE_KEY_E6>(); // PINH.2, 86, X12.7 - push button, connects gnd to pin
} // ui_init_keys

int16_t UIDisplay::ui_check_keys() const {
    int16_t action = 0;
    // Keep the normal menu priority. In maintenance two directional contacts
    // are neutral until released; Play, Pause and the E keys keep priority.
    uint8_t pressed = 0;
    if (!Gpio::Pin<ENABLE_KEY_1>::read()) { ++pressed; action = UI_ACTION_OK; }       // push button, connects gnd to pin
    if (!Gpio::Pin<ENABLE_KEY_2>::read()) { ++pressed; action = UI_ACTION_NEXT; }     // push button, connects gnd to pin
    if (!Gpio::Pin<ENABLE_KEY_5>::read()) { ++pressed; action = UI_ACTION_PREVIOUS; } // push button, connects gnd to pin
    if (!Gpio::Pin<ENABLE_KEY_4>::read()) { ++pressed; action = UI_ACTION_BACK; }     // push button, connects gnd to pin
    if (!Gpio::Pin<ENABLE_KEY_3>::read()) { ++pressed; action = UI_ACTION_RIGHT; }    // push button, connects gnd to pin

    if (!Gpio::Pin<ENABLE_KEY_E1>::read()) { ++pressed; action = UI_ACTION_RF_HEAT_BED_UP; }      // PINJ.2, 80, X12.1 - push button, connects gnd to pin
    if (!Gpio::Pin<ENABLE_KEY_E2>::read()) { ++pressed; action = UI_ACTION_RF_HEAT_BED_DOWN; }    // PINJ.4, 81, X12.2 - push button, connects gnd to pin
    if (pressed > 1 && maintenanceOpen()) action = UI_ACTION_DUMMY;
    if (!Gpio::Pin<ENABLE_KEY_E3>::read()) action = UI_ACTION_RF_EXTRUDER_RETRACT; // PINJ.5, 82, X12.3 - push button, connects gnd to pin
    if (!Gpio::Pin<ENABLE_KEY_E4>::read()) action = UI_ACTION_RF_EXTRUDER_OUTPUT;  // PINJ.6, 83, X12.4 - push button, connects gnd to pin
    if (!Gpio::Pin<ENABLE_KEY_E5>::read()) action = UI_ACTION_RF_CONTINUE;         // PINH.7, 85, X12.6 - push button, connects gnd to pin
    if (!Gpio::Pin<ENABLE_KEY_E6>::read()) action = UI_ACTION_RF_PAUSE;            // PINH.2, 86, X12.7 - push button, connects gnd to pin
    return action;
} // ui_check_keys

void UIDisplay::initialize() {
    flags = 0;
    exitmenu();
    lastAction = 0;
    lastButtonAction = 0;
    activeAction = 0;
    statusMsg[0] = 0;

    messageLine1 = NULL;
    messageLine2 = NULL;
    messageLine3 = NULL;
    messageLine4 = NULL;

    ui_init_keys();


    initializeLCD(false);
    beginBootEye();
} // initialize

// Boot-only frame and compact pupil occupy the upper three rows. The last
// row belongs to the central firmware version throughout the animation.
static const uint8_t bootEyeGlyphs[6][8] PROGMEM = {
    { 0, 0, 0, 7, 4, 4, 4, 4 },
    { 0, 0, 0, 28, 4, 4, 4, 4 },
    { 4, 4, 4, 7, 0, 0, 0, 0 },
    { 4, 4, 4, 28, 0, 0, 0, 0 },
    { 0, 3, 12, 27, 27, 12, 3, 0 },
    { 0, 24, 6, 27, 27, 6, 24, 0 }
};
static const int8_t bootEyePositions[] PROGMEM = { 0, 1, 2, 2, 1, 0, -1, -2, -2, -1 };

// The animation is a deterministic function of its phase. Reconstruct the
// previously displayed cell from the last successful foreground refresh;
// no shadow image is needed. The first draw follows LCD_CLEAR.
static char bootEyeCell(uint8_t row, uint8_t x, uint8_t pupil, bool blink) {
    constexpr uint8_t left = UI_COLS / 2 - 5;
    constexpr uint8_t right = left + 9;
    if (row == 0 || row == 2) {
        if (x == left) return row == 0 ? 1 : 3;
        if (x == right) return row == 0 ? 2 : 4;
        if (x > left && x < right) return '-';
    } else if (x == left || x == right) {
        return '|';
    } else if (x == pupil || x == pupil + 1) {
        if (blink) return '-';
        return 5 + (x - pupil);
    }
    return ' ';
}

void UIDisplay::drawBootEye(uint16_t elapsed, uint16_t previous, bool first) {
    const uint8_t pupil = UI_COLS / 2 - 1
        + static_cast<int8_t>(pgm_read_byte(&bootEyePositions[(elapsed / 50) % 10]));
    const uint8_t oldPupil = UI_COLS / 2 - 1
        + static_cast<int8_t>(pgm_read_byte(&bootEyePositions[(previous / 50) % 10]));
    const bool blink = elapsed >= 2800 && elapsed < 3000;
    const bool oldBlink = previous >= 2800 && previous < 3000;
    for (uint8_t row = 0; row < UI_ROWS - 1; ++row) {
        bool cursorSet = false;
        for (uint8_t x = 0; x < UI_COLS; ++x) {
            const char desired = bootEyeCell(row, x, pupil, blink);
            const char old = first ? ' ' : bootEyeCell(row, x, oldPupil, oldBlink);
            if (old == desired) {
                cursorSet = false;
                continue;
            }
            if (!cursorSet) {
                lcdCommand(128 + pgm_read_byte(&LCDLineOffsets[row]) + x);
                cursorSet = true;
            }
            lcdPutChar(desired);
        }
    }
}

void UIDisplay::beginBootEye() {
    // Called after the initial LCD_CLEAR, with Timer0 already running. A
    // repeated call must not restart the eye or cover an existing fault/menu.
    if (bootEyeActive_ || normalCharacters_ || Printer::isUIErrorMessage() || menuLevel != 0
        || Printer::printJob.machineFaulted() || EEPROM::recoveryPending())
        return;
    bootEyeActive_ = true;
    for (uint8_t i = 0; i < 6; ++i)
        createChar(i + 1, bootEyeGlyphs[i]);
    // These clocks are owned by the boot screen until normal rendering resumes.
    lastSwitch = lastRefresh = HAL::timeInMilliseconds();
    drawBootEye(0, 0, true);
    printRowP(UI_ROWS - 1, versionString);
}

void UIDisplay::serviceBootEye() {
    if (!bootEyeActive_)
        return;
    if (Printer::isUIErrorMessage() || menuLevel != 0 || Printer::printJob.machineFaulted()
        || Printer::printJob.emergencyLocked() || EEPROM::recoveryPending()) {
        finishBootEye();
        return;
    }
    const millis_t now = HAL::timeInMilliseconds();
    const millis_t elapsed = now - lastSwitch;
    if (elapsed / 50 == (lastRefresh - lastSwitch) / 50)
        return;
    // Slow restores repeat the animation; only completed startup may open
    // the menu. Bound the phase before narrowing, including clock rollover.
    drawBootEye(elapsed % 4000, (lastRefresh - lastSwitch) % 4000, false);
    lastRefresh = now;
}

void UIDisplay::finishBootEye() {
    if (!bootEyeActive_)
        return;
    bootEyeActive_ = false;
    // Clear the boot tiles before changing their meanings.
    lcdCommand(LCD_CLEAR);
    HAL::delayMilliseconds(2);
    loadNormalCharacters();
    if (Printer::isUIErrorMessage() || menuLevel != 0 || Printer::printJob.machineFaulted()
        || Printer::printJob.emergencyLocked() || EEPROM::recoveryPending()
        || !TemperatureController::commissionedBedCutoff()) {
        // BedSafety is intentionally outside the ordinary recovery dialog.
        // Its existing "Bed cutoff unset" status must also remain visible.
        refreshPage();
    } else {
        // Enter the ordinary menu without synthesizing a key event (which
        // could also unlock movement). Back and timeout keep their owners.
        pushMenu((void*)&ui_menu_main);
        autoReturnTime_ = HAL::timeInMilliseconds() + menuAutoReturnDelayMs;
    }
    lastSwitch = lastRefresh = HAL::timeInMilliseconds();
}

void UIDisplay::createChar(uint8_t location, const uint8_t charmap[]) {
    location &= 0x7; // we only have 8 locations 0-7
    lcdCommand(LCD_SETCGRAMADDR | (location << 3));
    for (int i = 0; i < 8; i++) {
        lcdPutChar(pgm_read_byte(&(charmap[i])));
    }

} // createChar

void UIDisplay::printRowP(uint8_t r, PGM_P txt) {
    if (r >= UI_ROWS)
        return;
    col = 0;
    addStringP(txt);
    printCols[col] = 0;
    printRow(r, printCols);

} // printRowP

#define UI_INFO_PAGE_POINTER(name, record) &record,
const UIMenu* const ui_pages[] PROGMEM = { UI_INFO_PAGES(UI_INFO_PAGE_POINTER) };
#undef UI_INFO_PAGE_POINTER
constexpr uint8_t panelPageCount = uiMenuEntryCount(ui_pages);
static_assert(panelPageCount == UiInfoPage::Count, "Status-page binding must match index domain");


// A request invalidates all rows. Keep the cycling cursor so repeated
// status changes cannot starve the bottom of the display.
void UIDisplay::refreshPage() {
    rowsRemaining_ = UI_ROWS;
} // refreshPage

void UIDisplay::invalidatePage() {
    rowNeedsFormatting_ = true;
    refreshPage();
}

// A newly presented confirmation must be visible before the physical OK
// may accept it. Ordinary navigation and periodic telemetry remain independent.
void UIDisplay::showConfirmation() {
    nextRow_ = transmitColumn_ = 0;
    confirmationRows_ = UI_ROWS;
    refreshPage();
}

void UIDisplay::refreshEmergencyPage() {
    leaveMaintenanceForHost();
    refreshPage();
}

void UIDisplay::serviceDisplay() {
    if (!emergencyPage_ && Printer::printJob.emergencyLocked()) {
        emergencyPage_ = true;
        nextRow_ = transmitColumn_ = 0; // discard an unfinished normal row
        refreshPage();
    }
    const bool movePage = !emergencyPage_ && menuLevel && menu[menuLevel] == &ui_menu_maintenance;
    if (resetPhase_) {
        if (moveCharacters_ != movePage) {
            moveCharacters_ = movePage;
            // A navigation/fault during a bank upload restarts the bounded
            // glyph phase, never the controller's timed reset phases.
            if (resetPhase_ >= 3) resetPhase_ = 3;
        }
        serviceLcdReset();
        return;
    }
    // Ordinary redraw requests cannot release the startup screen. Faults
    // retain the existing bounded, one-glyph-per-visit restoration below.
    if (bootEyeActive_ && !emergencyPage_ && !Printer::isUIErrorMessage()
        && menuLevel == 0 && !Printer::printJob.machineFaulted() && !EEPROM::recoveryPending()) {
        serviceBootEye();
        return;
    }
    if (!transmitColumn_ && !rowsRemaining_)
        return;
    if (!normalCharacters_ || moveCharacters_ != movePage) {
        // A terminal startup can bypass finishBootEye(). Page changes also
        // restore their complete glyph bank before any new DDRAM text.
        // One glyph per visit preserves the existing cooperative service.
        moveCharacters_ = movePage;
        bootEyeActive_ = false;
        lcdCommand(LCD_CLEAR);
        HAL::delayMilliseconds(2);
        nextRow_ = transmitColumn_ = 0;
        rowNeedsFormatting_ = true;
        resetPhase_ = 3;
        return;
    }
    // micros() resolves 4 us. One extra tick covers the sampling phase.
    // Yield to the main loop, including RX, while the LCD is still busy.
    const uint32_t elapsed = micros() - lcdLastWrite;
    // If more than one overflow was pending, the 8-bit Timer0 sample
    // can step backwards by up to 255 ticks. Defer those samples too.
    if (elapsed < 324 || elapsed > uint32_t(-1024))
        return;
    if (!transmitColumn_ || rowNeedsFormatting_) {
        if (emergencyPage_)
            renderEmergencyRow(nextRow_);
        else
            renderNormalRow(nextRow_);
        uint8_t end = strlen(printCols);
        while (end < UI_COLS)
            printCols[end++] = ' ';
        printCols[UI_COLS] = 0;
        rowNeedsFormatting_ = false;
        if (!transmitColumn_) {
            --rowsRemaining_;
            lcdWriteByte(128 + pgm_read_byte(&LCDLineOffsets[nextRow_]), 0);
            transmitColumn_ = 1;
            return;
        }
    }
    // Zero selects the row address. Values 1..UI_COLS select the next
    // character, so navigation can even replace the first pending byte.
    const uint8_t value = printCols[transmitColumn_ - 1];
    lcdWriteByte(value == 8 ? 0 : value, 1);
    if (transmitColumn_++ == UI_COLS) {
        transmitColumn_ = 0;
        if (confirmationRows_) --confirmationRows_;
        nextRow_ = (nextRow_ + 1) % UI_ROWS;
    }
} // serviceDisplay

__attribute__((noinline)) void UIDisplay::renderEmergencyRow(uint8_t row) {
    if (Printer::printJob.nonThermalEmergency()) {
        ThermalEmergency::PanelLine<UI_COLS> out(printCols);
        switch (row) {
        case 0: out.text(Printer::printJob.diagnosticStorageEmergency() ? PSTR("STORAGE FAULT") :
                         Printer::printJob.transportEmergency() ? PSTR("COMMUNICATION") :
                         Printer::printJob.heatWaitEmergency() ? PSTR("HEAT WAIT FAILED") : PSTR("MOTION FAULT")); break;
        case 1: out.text(PSTR("PRINT STOPPED")); break;
        case 2: out.text(Printer::printJob.diagnosticStorageEmergency() ? PSTR("CHECK STORAGE") :
                         Printer::printJob.transportEmergency() ? PSTR("CHECK SERIAL") :
                         Printer::printJob.heatWaitEmergency() ? PSTR("CHECK HEATING") : PSTR("CHECK MOTION")); break;
        case 3: out.text(PSTR("RESTART PRINTER")); break;
        }
    } else {
        const auto& ledger = ThermalEmergency::faultLedger();
        const auto& fault = ThermalEmergency::primaryFault(ledger);
        const bool valid = ledger.active() && ThermalEmergency::liveTemperatureValid(fault.channel);
        const float live = valid ? tempController[fault.channel]->currentTemperatureC : 0;
        ThermalEmergency::panelRow<UI_COLS,UI_ROWS>(printCols, row, ledger, valid, live);
    }
} // renderEmergencyRow

__attribute__((noinline)) void UIDisplay::renderNormalRow(uint8_t row) {
    adjustMenuPos();
    UIMenu* men = menuLevel == 0
        ? (UIMenu*)pgm_read_word(&(ui_pages[menuPos[0]]))
        : (UIMenu*)menu[menuLevel];
    const uint8_t count = pgm_read_byte(&men->numEntries);
    const uint8_t first = menuLevel == 0 ? 0 : menuTop[menuLevel];
    col = 0;
    printCols[0] = 0;
    if (static_cast<MenuPageKind>(pgm_read_byte(&men->pageKind)) != MenuPageKind::Submenu) {
        const char* const* rows = (const char* const*)pgm_read_word(&men->entries);
        if (first + row < count)
            parse((const char*)pgm_read_word(&rows[first + row]));
    } else {
        UIMenuEntry** entries = (UIMenuEntry**)pgm_read_word(&men->entries);
        uint8_t skip = row;
        for (uint8_t pos = first; pos < count; ++pos) {
            UIMenuEntry* ent = (UIMenuEntry*)pgm_read_word(&entries[pos]);
            if (!ent->showEntry())
                continue;
            if (skip) {
                --skip;
                continue;
            }
            const MenuEntryKind type = static_cast<MenuEntryKind>(pgm_read_byte(&ent->entryKind));
            const int action = (int)pgm_read_word(&ent->action);
            printCols[col++] = ' ';
            parse((const char*)pgm_read_word(&ent->text));
            if (type >= MenuEntryKind::Link && type <= MenuEntryKind::EditAction) {
                if (activeAction == action)
                    printCols[0] = CHAR_SELECTED;
                else if (pos == menuPos[menuLevel])
                    printCols[0] = CHAR_SELECTOR;
                if (type == MenuEntryKind::Link) {
                    while (col < UI_COLS - 1)
                        printCols[col++] = ' ';
                    printCols[UI_COLS - 1] = CHAR_RIGHT;
                    printCols[UI_COLS] = 0;
                }
            }
            break;
        }
    }
} // renderNormalRow

void UIDisplay::showMessage(const char* line1, const char* line2, const char* line3, const char* line4) {
    messageLine1 = line1;
    messageLine2 = line2;
    messageLine3 = line3;
    messageLine4 = line4;
    pushMenu((void*)&ui_menu_message);
    if (menu[menuLevel] == &ui_menu_message) {
        if (line2 == EEPROM::recoveryDialogTag())
            showConfirmation();
        else
            confirmationRows_ = 0;
    }
    // Only the owner of the new message may request an automatic return.
    autoReturnMessage_ = false;
    autoReturnTime_ = 0;
}

void UIDisplay::scheduleMessageReturn(millis_t deadline) {
    autoReturnMessage_ = true;
    autoReturnTime_ = deadline;
}

// These are executed motor coordinates, including direct displacement. Capture all
// four before dispatching the first jog and render only the current physical row.
void UIDisplay::captureJogOrigin() {
    InterruptProtectedBlock lock;
    jogOrigin_[X_AXIS] = Printer::xyMotion.motorStepsLocked(X_AXIS);
    jogOrigin_[Y_AXIS] = Printer::xyMotion.motorStepsLocked(Y_AXIS);
    jogOrigin_[Z_AXIS] = Printer::zMotion.motorSteps();
    jogOrigin_[E_AXIS] = Printer::pause.manualTravelStepsLocked();
}

float UIDisplay::maintenanceMM(uint8_t axis) const {
    int32_t now;
    if (axis == E_AXIS) {
        InterruptProtectedBlock lock;
        now = Printer::pause.manualTravelStepsLocked();
    } else {
        now = axis == Z_AXIS ? Printer::zMotion.motorSteps() : Printer::xyMotion.motorSteps(axis);
    }
    const int32_t steps = int32_t(uint32_t(now) - uint32_t(jogOrigin_[axis]));
    return steps * Printer::mmPerStep(axis);
}

void UIDisplay::closeMaintenance() {
    if (!maintenanceOpen()) return;
    {
        InterruptProtectedBlock lock;
        jogKeys_.leave(lastButtonAction);
    }
    pendingMaintenanceAction_ = 0;
    Printer::releasePanelJog();
}

void UIDisplay::leaveMaintenanceForHost() {
    if (!maintenanceOpen()) return;
    menuPos[0] = UiInfoPage::Main;
    exitmenu();
}

uint8_t UIDisplay::pidMenuHeater() const {
    // Resolve only the live path: popped pages retain stale stack entries.
    // Action pages have action IDs, not heater IDs.
    for (uint8_t level = menuLevel; level > 0; --level) {
        UIMenu* current = static_cast<UIMenu*>(menu[level]);
        if (!current)
            break;
        if (static_cast<MenuPageKind>(pgm_read_byte(&current->pageKind)) != MenuPageKind::Submenu)
            continue;
        const uint16_t id = pgm_read_word(&current->id);
        if (id)
            return id <= NUM_TEMPERATURE_LOOPS ? uint8_t(id - 1) : NUM_TEMPERATURE_LOOPS;
    }
    return NUM_TEMPERATURE_LOOPS;
}

void UIDisplay::pushMenu(void* men) {
    if (men == menu[menuLevel]) {
        invalidatePage(); // the active message can receive new text
        return;
    }
    if (menuLevel == (MAX_MENU_LEVELS - 1)) {
        return;
    }
    if (men == &ui_menu_maintenance) {
        const bool paused = Printer::pause.isSettled();
        if (!Printer::canStartPanelJog()) return;
        captureJogOrigin();
        maintenanceFromPause_ = paused;
        {
            InterruptProtectedBlock lock;
            jogKeys_.enter(lastButtonAction);
        }
    } else if (maintenanceOpen()) {
        // A message replacing the page must never return into an old jog session.
        leaveMaintenanceForHost();
    }
    menuLevel++;
    confirmationRows_ = 0;
    if(men==&ui_menu_bed_cutoff_edit) {
        bedCutoffCandidate_=TemperatureController::commissionedBedCutoff();
        if(!bedCutoffCandidate_)bedCutoffCandidate_=BedTemperatureLimit::DefaultC;
        showConfirmation();
    }
    menu[menuLevel] = men;
    menuTop[menuLevel] = menuPos[menuLevel] = 0;

    invalidatePage();
} // pushMenu

void UIDisplay::menuEsc() {
    closeMaintenance();
    confirmationRows_ = 0;
    if (menuLevel == 1 && menuPos[0] == UiInfoPage::Adjustment) {
        // Do not return into the special key mapping and accidentally edit the force limit.
        menuPos[0] = UiInfoPage::Main;
    }
    if (menuLevel > 0) {
        menuLevel--;
        invalidatePage();
    }
}

// The durable acknowledgment can service periodic work and owns a storage
// transaction frame. Keep that lifetime off ordinary key dispatch.
__attribute__((noinline)) void UIDisplay::acknowledgeRecoveryDialog() {
    if(EEPROM::acknowledgeRecovery())menuEsc();
}

void UIDisplay::okAction() {
    if(menuLevel && menu[menuLevel]==&ui_menu_message &&
       messageLine2==EEPROM::recoveryDialogTag() && EEPROM::recoveryPending()) {
        if (!Printer::printJob.externalChangesBlocked())
            acknowledgeRecoveryDialog();
        return;
    }
    if (Printer::isUIErrorMessage()) {
        Printer::setUIErrorMessage(false);
        return;
    }

    if (menuLevel == 0) // Enter menu
    {
        pushMenu((void*)&ui_menu_main);
        return;
    }

    // Consume the key if a mode change invalidated the displayed selection.
    // Never execute or edit a replacement entry with the same keypress.
    const uint8_t previousLevel = menuLevel;
    const uint8_t previousPosition = menuPos[menuLevel];
    adjustMenuPos();
    if (menuLevel != previousLevel || menuPos[menuLevel] != previousPosition)
        return;

    UIMenu* men = (UIMenu*)menu[menuLevel];
    const MenuPageKind mtype = static_cast<MenuPageKind>(pgm_read_byte(&men->pageKind));
    if (mtype == MenuPageKind::Modification) {
        const int action = pgm_read_word(&(men->id));
        finishAction(action);
        // Reset may have opened a new recovery dialog. Do not pop it
        // as if it were the old confirmation menu.
        if(action==UI_ACTION_RESTORE_DEFAULTS && EEPROM::recoveryPending())return;
        menuEsc();
        return;
    }

    UIMenuEntry** entries = (UIMenuEntry**)pgm_read_word(&(men->entries));
    UIMenuEntry* ent = (UIMenuEntry*)pgm_read_word(&(entries[menuPos[menuLevel]]));
    if (mtype == MenuPageKind::Submenu && !ent->showEntry()) {
        adjustMenuPos();
        return;
    }
    const MenuEntryKind entType = static_cast<MenuEntryKind>(pgm_read_byte(&ent->entryKind));
    const auto payload = pgm_read_word(&ent->action);
    const int action = static_cast<int>(payload);

    if (mtype == MenuPageKind::Submenu && entType == MenuEntryKind::EditAction) // Modify action
    {
        if (Printer::printJob.externalChangesBlocked()) return;
        // Inline edits apply immediately. Only modification pages need finishAction.
        activeAction = activeAction ? 0 : action;
        return;
    }


    if (entType == MenuEntryKind::Link) { // Enter linked page
        // The payload is a near-Flash pointer, not a numeric action.
        pushMenu(const_cast<UIMenuData*>(reinterpret_cast<UIMenu*>(payload)));
        return;
    }
    if (entType == MenuEntryKind::DirectAction) {
        executeMenuCommand(action);
        return;
    }
    menuEsc();
} // okAction

void UIDisplay::rightAction() {
    if (menuLevel == 0 && menuPos[0] == UiInfoPage::Adjustment) senseOffsetUpAction();
}

void UIDisplay::backAction() {
    if (menuLevel == 0 && menuPos[0] == UiInfoPage::Adjustment) {
        // Wenn im Mod-Menü für Z-Offset/Mesh Sense-Offset/Limiter, dann anders!
        // We are in the Mod menu
        // Verkleinern des Digit-Limits
        senseOffsetDownAction();
    } else
    {
        if(menuLevel==0 && Lighting::available())
            AccessoryOutputs::toggle(AccessoryOutputs::Output::CaseLight);
        menuEsc();
        activeAction = 0;
        confirmation_ = 0;
    }
} // backAction

void UIDisplay::adjustMenuPos() {
    while (menuLevel > 0) {
        // A linked ancestor can disappear while a child editor is open. Validate
        // the live path before handling either submenu or modification pages.
        // An unmatched edge belongs to an explicitly pushed page (e.g. a fault
        // or recovery message); keep that modal page until its own owner exits.
        bool unwound = false;
        for (uint8_t child = menuLevel; child > 1; --child) {
            UIMenu* parent = static_cast<UIMenu*>(menu[child - 1]);
            if (static_cast<MenuPageKind>(pgm_read_byte(&parent->pageKind)) != MenuPageKind::Submenu)
                break;
            const uint8_t position = menuPos[child - 1];
            if (position >= pgm_read_byte(&parent->numEntries))
                break;
            UIMenuEntry** entries = (UIMenuEntry**)pgm_read_word(&parent->entries);
            UIMenuEntry* entry = (UIMenuEntry*)pgm_read_word(&entries[position]);
            if (static_cast<MenuEntryKind>(pgm_read_byte(&entry->entryKind)) != MenuEntryKind::Link ||
                reinterpret_cast<void*>(pgm_read_word(&entry->action)) != menu[child])
                break;
            if (!entry->showEntry()) {
                do { menuEsc(); } while (menuLevel >= child);
                activeAction = 0;
                confirmation_ = 0;
                unwound = true;
                break;
            }
        }
        if (unwound)
            continue;
        UIMenu* men = (UIMenu*)menu[menuLevel];
        if (static_cast<MenuPageKind>(HAL::readFlashByte((const char*)&men->pageKind)) != MenuPageKind::Submenu)
            return;

        UIMenuEntry** entries = (UIMenuEntry**)pgm_read_word(&(men->entries));
        const uint8_t count = pgm_read_byte(&(men->numEntries));
        uint8_t& position = menuPos[menuLevel];
        const uint8_t previous = position;
        if (count && position >= count)
            position = count - 1;

        // Prefer the preceding visible entry; otherwise search forward.
        while (position > 0 && position < count &&
               !((UIMenuEntry*)pgm_read_word(&(entries[position])))->showEntry())
            --position;
        while (position < count &&
               !((UIMenuEntry*)pgm_read_word(&(entries[position])))->showEntry())
            ++position;

        if (position != previous || position >= count) {
            activeAction = 0;
            confirmation_ = 0;
        }
        if (position >= count) {
            // Load/unload menus can become entirely hidden when printing starts.
            // Return to the parent and validate its selection before rendering.
            position = menuTop[menuLevel] = 0;
            menuEsc();
            continue;
        }

        uint8_t& top = menuTop[menuLevel];
        const uint8_t oldTop = top;
        if (top > position)
            top = position;
        uint8_t skipped = 0;
        for (uint8_t r = top; r < position; ++r) {
            UIMenuEntry* ent = (UIMenuEntry*)pgm_read_word(&(entries[r]));
            if (!ent->showEntry())
                ++skipped;
        }
        if (top + skipped + UI_ROWS - 1 < position)
            top = position + 1 - UI_ROWS;
        if (top != oldTop)
            invalidatePage();
        return;
    }
} // adjustMenuPos

// Browse visible menu entries in either direction, retaining the original selection
// if a full pass finds no visible alternative.
void UIDisplay::navigateMenuItems(UIMenuEntry** entries, uint8_t count, int8_t next) {
    if (!count)
        return;
    uint8_t& position = menuPos[menuLevel];
    const uint8_t previous = position;
    do {
        if (next > 0)
            position = position < count - 1 ? position + 1 : 0;
        else
            position = position > 0 ? position - 1 : count - 1;
        if (position == previous)
            break;
        if (((UIMenuEntry*)pgm_read_word(&(entries[position])))->showEntry())
            break;
    } while (true);

    if (!((UIMenuEntry*)pgm_read_word(&(entries[position])))->showEntry())
        position = previous;
}

void UIDisplay::nextPreviousAction(int8_t next) {
    if (Printer::isUIErrorMessage()) {
        Printer::setUIErrorMessage(false);
        return;
    }
    if (menuLevel == 0) {
        lastSwitch = HAL::timeInMilliseconds();
        if (next > 0) {
            menuPos[0]++;
            if (menuPos[0] >= panelPageCount)
                menuPos[0] = 0;
        } else {
            menuPos[0] = (menuPos[0] == 0 ? panelPageCount - 1 : menuPos[0] - 1);
        }
        invalidatePage();
        return;
    }

    // Consume the key if a mode change invalidated the displayed selection.
    // Never execute or edit a replacement entry with the same keypress.
    const uint8_t previousLevel = menuLevel;
    const uint8_t previousPosition = menuPos[menuLevel];
    adjustMenuPos();
    if (menuLevel != previousLevel || menuPos[menuLevel] != previousPosition)
        return;

    UIMenu* men = (UIMenu*)menu[menuLevel];
    uint8_t nr = pgm_read_byte(&(men->numEntries));
    const MenuPageKind mtype = static_cast<MenuPageKind>(HAL::readFlashByte((const char*)&men->pageKind));
    UIMenuEntry** entries = (UIMenuEntry**)pgm_read_word(&(men->entries));
    if (mtype == MenuPageKind::Submenu && activeAction == 0) {
        navigateMenuItems(entries, nr, next);
        adjustMenuPos();
        return;
    }

    if (mtype == MenuPageKind::Submenu &&
        !((UIMenuEntry*)pgm_read_word(&(entries[menuPos[menuLevel]])))->showEntry()) {
        adjustMenuPos();
        return;
    }
    const int action = mtype == MenuPageKind::Modification ? pgm_read_word(&(men->id)) : activeAction;
    changeSwitchCase(action, -next);

    autoReturnTime_ = HAL::timeInMilliseconds() + menuAutoReturnDelayMs;
} // nextPreviousAction

static bool isPanelExtrusionKey(int action) {
    return action == UI_ACTION_RF_EXTRUDER_OUTPUT || action == UI_ACTION_RF_EXTRUDER_RETRACT;
}

// Actions are events from user input. Depending on the current state, each
// action can behave differently. Other actions do always the same like home, disable extruder etc.
void UIDisplay::executeAction(int action) {
    if (action == UI_ACTION_DUMMY || Printer::printJob.emergencyLocked()) return;
    if (Printer::printJob.machineFaulted()) {
        if (action == UI_ACTION_OK || action == UI_ACTION_RF_CONTINUE) {
            Com::printFLN(PSTR("Restart after Emergency-Stop"));
            waitWithEmergencyInput(10);
            Commands::emergencyStop();
        }
        // do not allow any user inputs when we have been blocked
        return;
    }

    if (Printer::printJob.externalChangesBlocked()) {
        // During presentation/Stop navigation is read-only except the
        // existing Stop/Reset confirmations. Back on the status page
        // changes SenseOffset or lighting; it is not navigation there.
        activeAction = 0;
        if (action != UI_ACTION_OK && action != UI_ACTION_NEXT && action != UI_ACTION_PREVIOUS &&
            !(action == UI_ACTION_BACK && menuLevel))
            return;
    }
    if (maintenanceOpen()) {
        // Navigation, E and Pause/Play supersede buffered XYZ gestures.
        {
            InterruptProtectedBlock lock;
            jogKeys_.disarm(lastButtonAction);
        }
        if (Printer::panelJogActive()) {
            Printer::releasePanelJog();
            pendingMaintenanceAction_ = action;
            return;
        }
        if (isPanelExtrusionKey(action) && Printer::pause.manualExtrusionActive()) {
            if (!pendingMaintenanceAction_) pendingMaintenanceAction_ = action;
            return;
        }
        if (action == UI_ACTION_OK) {
            menuEsc();
            return;
        }
        if (action == UI_ACTION_RF_PAUSE || action == UI_ACTION_RF_CONTINUE)
            leaveMaintenanceForHost();
    }
    mainSwitchCase(action);

    refreshPage();

    autoReturnTime_ = HAL::timeInMilliseconds() + menuAutoReturnDelayMs;
} // executeAction

void UIDisplay::executeMenuCommand(int action) {
    if (Printer::printJob.emergencyLocked()) return;
    // Direct entries are compile-time checked in UiMenu.h: no navigation,
    // non-command sentinel or restart key. A fault after selection denies the command.
    if (Printer::printJob.machineFaulted() || Printer::printJob.externalChangesBlocked()) return;
    executeCommandAction(action);
    refreshPage();
    autoReturnTime_ = HAL::timeInMilliseconds() + menuAutoReturnDelayMs;
}

// Physical arrows select one XY axis; the two bed keys use the bed's marked
// direction (bed-up is negative Z). A key change needs a neutral interval.
static int8_t maintenanceDirection(int action) {
    switch (action) {
    case UI_ACTION_BACK: return -1;
    case UI_ACTION_RIGHT: return 1;
    case UI_ACTION_NEXT: return 2;
    case UI_ACTION_PREVIOUS: return -2;
    case UI_ACTION_RF_HEAT_BED_UP: return -3;
    case UI_ACTION_RF_HEAT_BED_DOWN: return 3;
    default: return 0;
    }
}

bool UIDisplay::serviceMaintenanceKeys(int raw, millis_t started) {
    // A neutral release ISR may have cleared Leaving after the raw snapshot.
    // A sampled multi-key sentinel remains a non-action even after page exit.
    if (!maintenanceOpen()) return raw == UI_ACTION_DUMMY || jogKeys_.leaving();
    if (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked() ||
        (maintenanceFromPause_ ? !(Printer::pause.isSettled() || Printer::pause.manualExtrusionActive())
                               : !Printer::printJob.isIdle())) {
        leaveMaintenanceForHost();
        return true;
    }
    const int8_t direction = maintenanceDirection(raw);
    const bool settled = !Printer::panelJogActive() && !Printer::pause.manualExtrusionActive();
    if (pendingMaintenanceAction_) {
        // An approaching Play/Pause may cancel a second E click even on the
        // poll where the previous motor stroke finishes.
        const bool interruptExtrusion = isPanelExtrusionKey(pendingMaintenanceAction_) &&
                                       (raw == UI_ACTION_RF_PAUSE || raw == UI_ACTION_RF_CONTINUE);
        if (settled && !interruptExtrusion) {
            const int next = pendingMaintenanceAction_;
            pendingMaintenanceAction_ = 0;
            executeAction(next);
            return true;
        }
        // Once accepted, Pause and Play take precedence over E and navigation.
        // A later Pause can still supersede Play before the axes have stopped.
        return direction || raw == UI_ACTION_DUMMY || pendingMaintenanceAction_ == UI_ACTION_RF_PAUSE ||
               (pendingMaintenanceAction_ == UI_ACTION_RF_CONTINUE && raw != UI_ACTION_RF_PAUSE);
    }

    bool held = false;
    bool brake;
    int input = 0;
    const millis_t now = HAL::timeInMilliseconds();
    {
        InterruptProtectedBlock lock;
        if (raw != lastButtonAction || started != lastButtonStart) return true;
        brake = jogKeys_.braking();
        if (brake) jogKeys_.acknowledgeBrake();
        if (settled && (direction || !raw)) input = jogKeys_.take(raw, now - started, held);
    }
    if (brake) Printer::releasePanelJog();
    if (input) {
        const int8_t move = maintenanceDirection(input);
        if (move) {
            const int8_t sign = move < 0 ? -1 : 1;
            const uint8_t axis = move < 0 ? -move : move;
            Printer::startPanelJog(axis == 1 ? sign : 0, axis == 2 ? sign : 0,
                                  axis == 3 ? sign : 0, held);
            autoReturnTime_ = now + menuAutoReturnDelayMs;
            refreshPage();
        }
    }
    return direction || raw == UI_ACTION_DUMMY;
}

void UIDisplay::slowAction() {
    if(Printer::printJob.emergencyLocked()){refreshEmergencyPage();return;}
    millis_t time = HAL::timeInMilliseconds();
    uint8_t refresh = 0;

    // Update key buffer
    InterruptProtectedBlock noInts; //HAL::forbidInterrupts();

    if ((flags & UI_FLAG_SLOW_ACTION_RUNNING) == 0) {
        flags |= UI_FLAG_SLOW_ACTION_RUNNING;

        const int buttonAction = lastButtonAction;
        const millis_t buttonStart = lastButtonStart;
        noInts.unprotect();
        // A release and another press of the same key can occur between foreground polls.
        if (serviceMaintenanceKeys(buttonAction, buttonStart)) {
            // Jog edges and post-exit held keys must never enter menu autorepeat.
            lastAction = 0;
        } else if (lastAction != buttonAction || (buttonAction && acceptedButtonStart_ != buttonStart)) {
            // A local key acknowledges the panel, but a presentation/Stop
            // navigation key must never reopen a closed movement gate.
            if (!Printer::printJob.externalChangesBlocked())
                Printer::allowMovement();
            if (buttonAction == 0) {
                lastAction = 0;
            } else if (HAL::timeInMilliseconds() - buttonStart > keyDebounceMs)
            {
                acceptedButtonStart_ = buttonStart;
                lastAction = buttonAction;
                executeAction(lastAction);
                nextRepeat = time + keyFirstRepeatMs;
                repeatDuration = keyFirstRepeatMs;
            }
        } else if (lastAction < 1000 && lastAction && !maintenanceOpen()) // Repeatable menu key
        {
            if (static_cast<int32_t>(time - nextRepeat) >= 0) {
                executeAction(lastAction);
                repeatDuration -= keyRepeatReductionMs;
                if (repeatDuration < keyMinRepeatMs)
                    repeatDuration = keyMinRepeatMs;
                nextRepeat = time + repeatDuration;
            }
        }
        noInts.protect(); //HAL::forbidInterrupts();
        flags &= ~UI_FLAG_SLOW_ACTION_RUNNING;
    }
    noInts.unprotect(); //HAL::allowInterrupts();

    if (menuLevel > 0 && autoReturnTime_ && static_cast<int32_t>(time - autoReturnTime_) > 0) {
        if (menu[menuLevel] != &ui_menu_message || autoReturnMessage_) {
            lastSwitch = time;
            exitmenu();
            activeAction = 0;
            autoReturnMessage_ = false;
        }
        autoReturnTime_ = 0;
    }

    if (menuLevel == 0 && time > 4000) {
        if (time - lastSwitch > statusPageRedrawMs) {
            lastSwitch = time;
            refresh = 1;
        } else if (time - lastRefresh >= 1000)
            refresh = 1;
    } else if (time - lastRefresh >= (maintenanceOpen() ? 100U : 800U)) {
        refresh = 1;
    }

    if (refresh) {
        refreshPage();
        lastRefresh = time;
    }
} // slowAction

bool UIDisplay::needsFastKeyService(millis_t now) const {
    InterruptProtectedBlock lock;
    if (lastButtonAction) return true;
    const millis_t lastEdge = lastButtonStart;
    lock.unprotect();
    return now - lastEdge < 20000;
}

// Keep the clock and 32-bit jog timing off the common PWM interrupt path.
// The caller holds the same interrupt lock through the direct-stop check.
__attribute__((noinline)) void UIDisplay::recordButtonEdge(int16_t previous, int16_t next) {
    const millis_t now = HAL::timeInMilliseconds();
    if (jogKeys_.watching())
        jogKeys_.edge(previous, next, now - lastButtonStart, keyDebounceMs);
    lastButtonStart = now;
    lastButtonAction = next;
}

void UIDisplay::fastAction() {
    // The PWM ISR is the sole production caller and does not nest itself.
    // Keep an interrupt lock for the key snapshot and direct-stop operation,
    // but do not modify the foreground-only menu dispatch flag.
    InterruptProtectedBlock noInts;
    const int16_t nextAction = ui_check_keys();

    const int16_t previous = lastButtonAction;
    if (previous != nextAction)
        recordButtonEdge(previous, nextAction);

    if (jogKeys_.braking() && PrintLine::hasStoppableDirectMove())
        PrintLine::stopDirectMove();
} // fastAction

void UIDisplay::dismissRecoveryDialog() {
    if (menuLevel && menu[menuLevel] == &ui_menu_message &&
        messageLine2 == EEPROM::recoveryDialogTag())
        exitmenu();
}
void UIDisplay::exitmenu() {
    closeMaintenance();
    confirmationRows_ = 0;
    if (!UiInfoPage::keepOnExit(menuPos[0]))
        menuPos[0] = UiInfoPage::Main;
    else if (!menuLevel)
        return;
    menuLevel = 0;
    invalidatePage();
} // unlock

