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

// Panel interface and action identifiers; implemented across Ui.cpp and the Ui* modules.

#pragma once

#include "HAL.h"
#include "DisplayModes.h"

#include "GCode.h"

// ----------------------------------------------------------------------------
//                          Action codes
// 1-999     : Autorepeat
// 1000-1999 : Execute
// 2000-2999 : Write code
// 4000-4999 : Show menu
// Add UI_ACTION_TOPMENU to show a menu as top menu
// ----------------------------------------------------------------------------

// Vorsicht: Hier beim Topmenü wird extra das Bit abgefragt: Kein anderer Befehl sollte 2^13 drin haben, sonst siehe Panel-Aktionsdispatch :: UI_ACTION_TOPMENU -> Rückfall ins Hauptmenü.
constexpr int UI_ACTION_TOPMENU = 8192;

constexpr int UI_ACTION_NEXT = 1;
constexpr int UI_ACTION_PREVIOUS = 2;

constexpr int UI_ACTION_DUMMY = 10000;
constexpr int UI_ACTION_BACK = 1000;
constexpr int UI_ACTION_OK = 1001;
constexpr int UI_ACTION_HOME_ALL = 1021;
constexpr int UI_ACTION_HOME_X = 1022;
constexpr int UI_ACTION_HOME_Y = 1023;
constexpr int UI_ACTION_HOME_Z = 1024;
constexpr int UI_ACTION_PRINT_ACCEL_X = 1032;
constexpr int UI_ACTION_PRINT_ACCEL_Y = 1033;
constexpr int UI_ACTION_PRINT_ACCEL_Z = 1034;
constexpr int UI_ACTION_MOVE_ACCEL_X = 1035;
constexpr int UI_ACTION_MOVE_ACCEL_Y = 1036;
constexpr int UI_ACTION_MOVE_ACCEL_Z = 1037;
constexpr int UI_ACTION_MAX_JERK = 1038;
constexpr int UI_ACTION_MAX_ZJERK = 1039;
constexpr int UI_ACTION_HOMING_FEEDRATE_X = 1041;
constexpr int UI_ACTION_HOMING_FEEDRATE_Y = 1042;
constexpr int UI_ACTION_HOMING_FEEDRATE_Z = 1043;
constexpr int UI_ACTION_MAX_FEEDRATE_X = 1044;
constexpr int UI_ACTION_MAX_FEEDRATE_Y = 1045;
constexpr int UI_ACTION_MAX_FEEDRATE_Z = 1046;
constexpr int UI_ACTION_FEEDRATE_MULTIPLY = 1055;
constexpr int UI_ACTION_STEPPER_INACTIVE = 1056;
constexpr int UI_ACTION_PREHEAT_A = 1079;
constexpr int UI_ACTION_COOLDOWN = 1080;
constexpr int UI_ACTION_HEATED_BED_OFF = 1081;
constexpr int UI_ACTION_EXTRUDER0_OFF = 1082;
constexpr int UI_ACTION_EXTRUDER1_OFF = 1083;
constexpr int UI_ACTION_HEATED_BED_TEMP = 1084;
constexpr int UI_ACTION_EXTRUDER0_TEMP = 1085;
constexpr int UI_ACTION_EXTRUDER1_TEMP = 1086;
constexpr int UI_ACTION_DISABLE_STEPPER = 1090;
constexpr int UI_ACTION_SET_E_ORIGIN = 1091;

constexpr int UI_ACTION_PREHEAT_B = 1095;
constexpr int UI_ACTION_FLOWRATE_MULTIPLY = 1096;

constexpr int UI_ACTION_FANSPEED = 1106;
constexpr int UI_ACTION_LIGHTS_ONOFF = 1107;

constexpr int UI_ACTION_STOP_ACK = 1109;


constexpr int UI_ACTION_MAX_INACTIVE = 1114;

constexpr int UI_ACTION_230V_OUTPUT = 1122;
constexpr int UI_ACTION_EXTRUDER_OFFSET_X = 1124;
constexpr int UI_ACTION_EXTRUDER_OFFSET_Y = 1125;
constexpr int UI_ACTION_RESTORE_DEFAULTS = 1126;
constexpr int UI_ACTION_ACTIVE_EXTRUDER = 1127;
constexpr int UI_ACTION_ZOFFSET = 1128;
constexpr int UI_ACTION_RIGHT = 1129;
constexpr int UI_ACTION_ZMODE = 1130;

constexpr int UI_ACTION_EXTR_ACCELERATION_E0 = 1137;
constexpr int UI_ACTION_EXTR_MAX_FEEDRATE_E0 = 1138;
constexpr int UI_ACTION_EXTR_START_FEEDRATE_E0 = 1139;

constexpr int UI_ACTION_EXTR_ACCELERATION_E1 = 1140;
constexpr int UI_ACTION_EXTR_MAX_FEEDRATE_E1 = 1141;
constexpr int UI_ACTION_EXTR_START_FEEDRATE_E1 = 1142;

// Nibbels : nicht in processbutton sondern in executeaction!
constexpr int UI_ACTION_RF_DO_MHIER_BED_SCAN = 1666;

constexpr int UI_ACTION_EMERGENCY_PAUSE_MIN = 1670;
constexpr int UI_ACTION_EMERGENCY_PAUSE_MAX = 1671;
constexpr int UI_ACTION_EMERGENCY_ZSTOP_MIN = 1672;
constexpr int UI_ACTION_EMERGENCY_ZSTOP_MAX = 1673;

constexpr int UI_ACTION_CHOOSE_PID_ROBUST = 1674;
constexpr int UI_ACTION_CHOOSE_PID_DYNAMIC = 1675;
constexpr int UI_ACTION_BED_CUTOFF = 1676;
constexpr int UI_ACTION_EEPROM_RECOVERY = 1677;

constexpr int UI_ACTION_CHOOSE_DMIN = 1678;
constexpr int UI_ACTION_CHOOSE_DMAX = 1679;
constexpr int UI_ACTION_CHOOSE_PIDMAX = 1680;
constexpr int UI_ACTION_CHOOSE_SENSOR = 1681;
constexpr int UI_ACTION_CHOOSE_MOTOR_X = 1682;
constexpr int UI_ACTION_CHOOSE_MOTOR_Y = 1683;
constexpr int UI_ACTION_CHOOSE_MOTOR_Z = 1684;
constexpr int UI_ACTION_CHOOSE_MOTOR_E0 = 1685;
constexpr int UI_ACTION_CHOOSE_MOTOR_E1 = 1686;
constexpr int UI_ACTION_EXTR_STEPS_E0 = 1687;
constexpr int UI_ACTION_EXTR_STEPS_E1 = 1688;
constexpr int UI_ACTION_ADVANCE_L_E0 = 1689;
constexpr int UI_ACTION_ADVANCE_L_E1 = 1690;

constexpr int UI_ACTION_FAN_CARRIER = 1692;

constexpr int UI_ACTION_DIGIT_HOMING = 1699;
constexpr int UI_ACTION_DIGIT_COMPENSATION = 1700;
//1701 oben
constexpr int UI_ACTION_FLOW_MIN = 1702;
constexpr int UI_ACTION_FLOW_MAX = 1703;
constexpr int UI_ACTION_FLOW_DF = 1704;
constexpr int UI_ACTION_FLOW_DV = 1705;

constexpr int UI_ACTION_MICROSTEPS_XY = 1707;
constexpr int UI_ACTION_MICROSTEPS_E = 1709;

constexpr int UI_ACTION_SENSEOFFSET_DIGITS = 1710;
constexpr int UI_ACTION_SENSEOFFSET_MAX = 1711;
constexpr int UI_ACTION_SENSEOFFSET_AUTOSTART = 1712;

constexpr int UI_ACTION_WOBBLE_FIX_PHASEXY = 1713;
constexpr int UI_ACTION_WOBBLE_FIX_AMPX = 1715;
constexpr int UI_ACTION_WOBBLE_FIX_AMPY1 = 1716;
constexpr int UI_ACTION_WOBBLE_FIX_AMPY2 = 1717;

constexpr int UI_ACTION_FAN_PART_FAN_PWM_MIN = 1719;
constexpr int UI_ACTION_FAN_PART_FAN_PWM_MAX = 1720;
constexpr int UI_ACTION_PREHEAT_A_BED = 1721;
constexpr int UI_ACTION_PREHEAT_A_HOTEND = 1722;
constexpr int UI_ACTION_PREHEAT_B_BED = 1723;
constexpr int UI_ACTION_PREHEAT_B_HOTEND = 1724;

constexpr int UI_ACTION_FET1_OUTPUT = 2001;
constexpr int UI_ACTION_FET2_OUTPUT = 2002;




// RF panel action IDs (repeatable and single-action ranges).
constexpr int UI_ACTION_RF_MIN_REPEATABLE = 500;

constexpr int UI_ACTION_RF_HEAT_BED_UP = 514;
constexpr int UI_ACTION_RF_HEAT_BED_DOWN = 515;
constexpr int UI_ACTION_RF_EXTRUDER_OUTPUT = 516;
constexpr int UI_ACTION_RF_EXTRUDER_RETRACT = 517;
constexpr int UI_ACTION_RF_SET_Z_MESH_HEAT_BED = 518;
constexpr int UI_ACTION_RF_SET_SCAN_DELTA_X = 520;
constexpr int UI_ACTION_RF_SET_SCAN_DELTA_Y = 521;
constexpr int UI_ACTION_RF_SCAN_START_HEIGHT = 530;

constexpr int UI_ACTION_RF_MAX_REPEATABLE = 600;

constexpr int UI_ACTION_RF_MIN_SINGLE = 1500;

constexpr int UI_ACTION_RF_PAUSE = 1518;
constexpr int UI_ACTION_RF_CONTINUE = 1519;
constexpr int UI_ACTION_RF_SCAN_HEAT_BED = 1520;
constexpr int UI_ACTION_RF_RESET = 1524;
constexpr int UI_ACTION_RF_RESET_ACK = 1525;
constexpr int UI_ACTION_RF_OUTPUT_OBJECT = 1526;
constexpr int UI_ACTION_RF_SET_SCAN_XY_START = 1529;
constexpr int UI_ACTION_RF_SET_SCAN_XY_END = 1530;

constexpr int UI_ACTION_RF_MAX_SINGLE = 1600;

// Load basic language definition to make sure all values are defined
#include "UiLang.h"

// Stock LCD geometry, with separate widths for the two panels.
#define UI_ROWS 4
#if MOTHERBOARD == DEVICE_TYPE_RF1000
#define UI_COLS 16
#define UI_SPACER ""
#endif // MOTHERBOARD == DEVICE_TYPE_RF1000

#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
#define UI_COLS 20
#define UI_SPACER "    "
#endif // MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2

//mtype usw.
constexpr int UI_MENU_TYPE_SUBMENU = 2;
constexpr int UI_MENU_TYPE_MODIFICATION_MENU = 3;

typedef struct
{
    const char* text;    // Menu text
    uint8_t menuType;    // 0 = info, 2 = submenu, 3 = direct action, 4 = modify action
    unsigned int action; // must be int so it gets 32 bit on arm!
    uint8_t filter;      // allows dynamic menu filtering based on active menu mode bits set.
    uint8_t nofilter;    // Hide if one of these bits are set

    bool showEntry() const;

} const UIMenuEntry;

typedef struct UIMenuData
{
    // 0 = info page
    // 2 = submenu
    // 3 = modification menu
    unsigned char menuType;
    int id; // Modification action; submenu: 0 or PID heater index + 1.
    uint8_t numEntries;

    // Info/action pages store Flash text pointers; submenus store entry pointers.
    // menuType selects the representation without per-row action/filter wrappers.
    const void* entries;

} const UIMenu;


// Key codes
#define UI_KEYS_INIT_BUTTON_LOW(pin) \
    SET_INPUT(pin); \
    PULLUP(pin, HIGH);

#define UI_KEYS_BUTTON_LOW(pin, action_) \
    if (READ(pin) == 0) \
        action = action_;


constexpr int UI_FLAG_SLOW_ACTION_RUNNING = 4;

#define MAX_MENU_LEVELS 6

#include "PanelJogKeys.h"

class UIDisplay {
    volatile uint8_t flags; // foreground menu dispatch only
    uint8_t col;                      // current col for buffer prefill
    uint8_t menuLevel;                // current menu level, 0 = info, 1 = group, 2 = groupdata select, 3 = value change
    uint8_t menuPos[MAX_MENU_LEVELS]; // Positions in menu
    void* menu[MAX_MENU_LEVELS];      // Menus active
    uint8_t menuTop[MAX_MENU_LEVELS]; // Top row in menu
    int activeAction; // action for ok/next/previous
    millis_t lastSwitch; // Last time display switched pages
    millis_t lastRefresh;
    millis_t nextRepeat;   // Time of next autorepeat
    int repeatDuration;    // Time beween to actions if autorepeat is enabled
    char printCols[UI_COLS + 1]; // One physical LCD row and its terminator.

public:
    UIDisplay();

    int16_t ui_check_keys() const;
    bool needsFastKeyService(millis_t now) const;
    bool maintenanceOpen() const { return jogKeys_.active(); }
    bool maintenanceHoldCurrentLocked() const { return jogKeys_.holding(lastButtonAction); }
    void leaveMaintenanceForHost();
    void initialize(); // Initialize display and keys
    void beginBootEye();
    void serviceBootEye();
    void finishBootEye();
    void refreshPage();
    void refreshEmergencyPage();
    void serviceDisplay(); // bounded foreground LCD transfer
    // Foreground-only ownership; keep the outer panel owner set across
    // nested homing and diagnostic waits. Fast key sampling and display
    // refresh do not use this flag. No interrupt mask is held by the scope.
    class ScopedActionExclusion {
    public:
        explicit ScopedActionExclusion(UIDisplay& display)
            : display_(display), owns_(!(display.flags & UI_FLAG_SLOW_ACTION_RUNNING)) {
            if (owns_) display_.flags |= UI_FLAG_SLOW_ACTION_RUNNING;
        }
        ~ScopedActionExclusion() {
            if (owns_) display_.flags &= ~UI_FLAG_SLOW_ACTION_RUNNING;
        }
        ScopedActionExclusion(const ScopedActionExclusion&) = delete;
        ScopedActionExclusion& operator=(const ScopedActionExclusion&) = delete;
    private:
        UIDisplay& display_;
        const bool owns_;
    };
    void slowAction();


    void fastAction();
    void showMessage(const void* line1, const void* line2, const void* line3, const void* line4);
    void scheduleMessageReturn(millis_t deadline);
    void setStatusP(PGM_P txt, bool error = false);
    void setStatus(char* txt, bool error = false);
    void exitmenu();

private:
    static void waitWithEmergencyInput(uint8_t tenMsIntervals);
    int lastAction;
    PanelJogKeys jogKeys_;
    int32_t jogOrigin_[3];
    int pendingMaintenanceAction_ = 0;
    bool maintenanceFromPause_ = false;
    bool serviceMaintenanceKeys(int raw, millis_t started);
    void closeMaintenance();
    void captureJogOrigin();
    float maintenanceMM(uint8_t axis) const;
    volatile int lastButtonAction;
    volatile millis_t lastButtonStart;

    void addInt(int16_t value, uint8_t digits, char fillChar = ' '); // Print int into printCols
    void addLong(int32_t value, char digits);
    void addFloat(float number, char fixdigits, uint8_t digits);
    void addStringP(FSTRINGPARAM(text));
    void ui_init_keys();
    void menuEsc();
    void okAction();
    void rightAction();
    void backAction();
    void nextPreviousAction(int8_t next);
    void senseOffsetUpAction();
    void senseOffsetDownAction();
    void zOffsetPlusAction();
    void zOffsetMinusAction();
    void createChar(uint8_t location, const uint8_t charmap[]);
    void initializeLCD(bool normal = true);
    void printRow(uint8_t r, const char* txt); // Print one completed row on display
    void printRowP(uint8_t r, PGM_P txt);
    // Only shipped Flash templates expand fields; stored status text is literal.
    void parse(const char* txt, bool allowMessageExpansion = true);
    void executeAction(int action);
    void finishAction(int action);
    void pressPlay();
    void changeSwitchCase(int action, int8_t increment);
    void mainSwitchCase(int action);
    void pushMenu(void* men);
    void adjustMenuPos();

    void renderNormalRow(uint8_t row);
    void renderEmergencyRow(uint8_t row);
    void serviceLcdReset();
    void loadNormalCharacter(uint8_t slot);
    void showConfirmation();
    void invalidatePage();
    bool rowNeedsFormatting_ = false;
    uint8_t nextRow_ = 0;
    uint8_t transmitColumn_ = 0;
    uint8_t rowsRemaining_ = 0;
    uint8_t confirmationRows_ = 0;
    uint8_t resetPhase_ = 0;
    bool emergencyPage_ = false;
    millis_t resetStartedAt_ = 0;
    void renderField(char c1, char c2, bool allowMessageExpansion, int& ivalue, float& fvalue);
    void renderTemperatureField(char c1, char c2, float& fvalue);
    void renderPositionField(char c1, char c2, float& fvalue);
    void renderExtruderField(char c1, char c2);
    void renderCalibrationField(char c1, char c2);
    void renderCompensationField(char c1, char c2);
    void executeCommandAction(int action);
    void executeMenuCommand(int action);
    void finishBedCutoff();
    void acknowledgeRecoveryDialog();
    void changeSetting(int action, int8_t increment);
    void changeMicrostepSetting(int action, int8_t increment);
    void changeMotionSetting(int action, int8_t increment);
    void changeExtruderSetting(int action, int8_t increment);
    void changePressureSetting(int action, int8_t increment);
    uint8_t pidMenuHeater() const; // NUM_TEMPERATURE_LOOPS if no valid heater context
    void changeHeaterSetting(int action, int8_t increment);
    void navigateMenuItems(UIMenuEntry** entries, uint8_t count, int8_t next);

    void drawBootEye(uint16_t elapsed, uint16_t previous, bool first);
    void loadStartupCharacters();
    void loadNormalCharacters();

    bool normalCharacters_ = false;
    // Both status setters clip at the physical display width.
    char statusMsg[UI_COLS + 1];
    const void* messageLine1;
    const void* messageLine2;
    const void* messageLine3;
    const void* messageLine4;
    static constexpr millis_t menuAutoReturnDelayMs = 120000;
    millis_t autoReturnTime_ = 0;
    bool autoReturnMessage_ = false;
    char confirmation_ = 0;
    uint8_t bedCutoffCandidate_ = 0;
    millis_t acceptedButtonStart_ = 0;
};

extern UIDisplay uid;

#if UI_COLS == 16
#define UI_LINE_OFFSETS \
    { 0, 0x40, 0x10, 0x50 } // 4x16
#elif UI_COLS == 20
#define UI_LINE_OFFSETS \
    { 0, 0x40, 0x14, 0x54 } // 4x20 with HD44780
#else
#error Unknown combination of rows/columns - define UI_LINE_OFFSETS manually.
#endif // UI_COLS==16

#define UI_STATUS(status) uid.setStatusP(PSTR(status));
#define UI_STATUS_UPD(status) \
    { \
        uid.setStatusP(PSTR(status)); \
        uid.refreshPage(); \
    }
#define UI_STATUS_UPD_RAM(status) \
    { \
        uid.setStatus(status); \
        uid.refreshPage(); \
    }

// PanelMessages.cpp: shared flash-resident labels and message pages.
extern const char ui_text_error[] PROGMEM;
extern const char ui_text_warning[] PROGMEM;
extern const char ui_text_set_origin[] PROGMEM;
extern const char ui_text_information[] PROGMEM;
extern const char ui_text_heat_bed_scan[] PROGMEM;
extern const char ui_text_output_object[] PROGMEM;
extern const char ui_text_pause[] PROGMEM;
extern const char ui_text_home[] PROGMEM;
extern const char ui_text_z_compensation[] PROGMEM;
extern const char ui_text_x_axis[] PROGMEM;
extern const char ui_text_y_axis[] PROGMEM;
extern const char ui_text_z_axis[] PROGMEM;
extern const char ui_text_extruder[] PROGMEM;
extern const char ui_text_autodetect_pid[] PROGMEM;
extern const char ui_text_temperature_manager[] PROGMEM;
extern const char ui_text_home_unknown[] PROGMEM;
extern const char ui_text_operation_denied[] PROGMEM;
extern const char ui_text_emergency_pause[] PROGMEM;
extern const char ui_text_emergency_stop[] PROGMEM;
extern const char ui_text_invalid_mesh[] PROGMEM;
extern const char ui_text_mesh_save_failed[] PROGMEM;
extern const char ui_text_min_reached[] PROGMEM;
extern const char ui_text_max_reached[] PROGMEM;
extern const char ui_text_temperature_wrong[] PROGMEM;
extern const char ui_text_timeout[] PROGMEM;
extern const char ui_text_manual[] PROGMEM;
extern const char ui_text_saving_success[] PROGMEM;

extern void showIdle(void);
extern void showError(const void* line2, const void* line3 = NULL, const void* line4 = NULL);
extern void showWarning(const void* line2, const void* line3 = NULL, const void* line4 = NULL);
extern void showInformation(const void* line2, const void* line3 = NULL, const void* line4 = NULL);
extern void showMyPage(const void* line1, const void* line2 = NULL, const void* line3 = NULL, const void* line4 = NULL);
