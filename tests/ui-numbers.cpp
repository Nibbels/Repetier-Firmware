#include <cassert>
#include <cstdint>
#include <cstring>
#include <limits>
#include <string>
#include "DecimalDigits.h"

#define PROGMEM
#define CHAR_SELECTED '*'
float pgm_read_float(const float* value) { return *value; }

using PGM_P = const char*;
#define pgm_read_byte(address) (*(address))
enum { X_AXIS = 0, Y_AXIS = 1, Z_AXIS = 2 };

namespace Printer {
bool uiError = false;
bool isAxisHomed(int axis) { return axis == X_AXIS; }
bool isUIErrorMessage() { return uiError; }
void setUIErrorMessage(bool error) { uiError = error; }
struct { bool isHomed() const { return false; } } zMotion;
}

struct UIDisplay {
    uint8_t col = 0;
    char printCols[UI_COLS + 1] = {};
    char statusMsg[UI_COLS + 1] = {};
    char confirmation_ = 0;
    const char* messageLine1 = nullptr;
    const char* messageLine2 = nullptr;
    const char* messageLine3 = nullptr;
    const char* messageLine4 = nullptr;
    void parse(const char* text, bool allowMessageExpansion = true);
    void renderField(char c1, char c2, bool allowMessageExpansion);
    void setStatusP(PGM_P text, bool error = false);
    void setStatus(const char* text, bool error = false);
    void addInt(int16_t value, uint8_t digits, char fillChar = ' ');
    void addLong(int32_t value, char digits, char fillChar = ' ');
    void addFloat(float number, char fixdigits, uint8_t digits);
};

#include "ui-numbers-firmware.inc"

std::string statusLine(UIDisplay& display) {
    char format[] = "%os";
    display.col = 0;
    display.parse(format);
    return display.printCols;
}

void testStatusText() {
    UIDisplay display;
    char hostText[] = "Ready 100%";
    display.setStatus(hostText);
    assert(statusLine(display) == "Ready 100%");
    char hostFields[] = "%os and %m1";
    display.setStatus(hostFields);
    assert(statusLine(display) == hostFields);
    display.setStatusP("Home X %hx");
    assert(statusLine(display) == "Home X %hx");
    display.setStatusP("Hold %");
    assert(statusLine(display) == "Hold %");
    display.setStatusP("Hold %x");
    assert(statusLine(display) == "Hold %x");

    std::string clipped(UI_COLS - 1, 'a');
    display.setStatusP((clipped + "%hx").c_str());
    assert(statusLine(display) == clipped + "%");

    char messagePage[] = "%m1";
    display.messageLine1 = "State %os";
    display.setStatusP("Home X %hx");
    display.col = 0;
    display.parse(messagePage);
    assert(std::string(display.printCols) == "State Home X %hx");

    // Even malformed firmware templates cannot recursively expand a message.
    display.messageLine1 = "Self %m1 end";
    display.col = 0;
    display.parse(messagePage);
    assert(std::string(display.printCols) == "Self  end");
    display.messageLine1 = "Cross %m2 %os";
    display.messageLine2 = "%m1";
    display.setStatusP("Home X %hx");
    display.col = 0;
    display.parse(messagePage);
    assert(std::string(display.printCols) == std::string("Cross  Home X %hx").substr(0, UI_COLS));
    display.setStatusP("%os%m1");
    assert(statusLine(display) == "%os%m1");

    // Homed menu labels remain dynamic Flash templates; only statuses are literal.
    display.col = 0;
    display.parse("Home X %hx");
    assert(std::string(display.printCols) == "Home X *");
    char partial[] = "%";
    display.col = 0;
    display.parse(partial);
    assert(std::string(display.printCols) == "%");
}

// Independent reference for the LCD sign/padding/clipping contract.
std::string padded(int32_t value, int width, char fill) {
    std::string number = std::to_string(value);
    const bool negative = value < 0;
    if (width > int(number.size())) {
        if (!fill) return negative ? "-" : "";
        number.insert(negative, width - number.size(), fill);
    }
    return number;
}

void testNumericFields() {
    for (int32_t value : {INT32_MIN, -1000000000, -32768, -10000, -9, -1, 0,
                          1, 9, 10, 32767, 65535, 65536, 1000000000, INT32_MAX}) {
        for (int width = 0; width <= 12; ++width) {
            for (unsigned prefix = 0; prefix <= UI_COLS; ++prefix) {
                UIDisplay display;
                std::memset(display.printCols, 'x', prefix);
                display.col = prefix;
                display.addLong(value, width);
                assert(std::string(display.printCols) ==
                    (std::string(prefix, 'x') + padded(value, width <= 11 ? width : 0, ' ')).substr(0, UI_COLS));
                assert(display.col == std::strlen(display.printCols));
                if (value >= INT16_MIN && value <= INT16_MAX) {
                    for (char fill : {' ', '0', '_', '\0'}) {
                        display = {};
                        std::memset(display.printCols, 'x', prefix);
                        display.col = prefix;
                        display.addInt(value, width, fill);
                        assert(std::string(display.printCols) ==
                            (std::string(prefix, 'x') + padded(value, width < 6 ? width : 0, fill)).substr(0, UI_COLS));
                        assert(display.col == std::strlen(display.printCols));
                    }
                }
            }
        }
    }
    uint32_t state = 0x00320000;
    for (unsigned i = 0; i < 20000; ++i) {
        state = state * 1664525u + 1013904223u;
        int32_t value;
        std::memcpy(&value, &state, sizeof(value));
        UIDisplay display;
        display.addLong(value, 0);
        assert(std::string(display.printCols) == std::to_string(value));
    }
}

int main() {
    testStatusText();
    testNumericFields();
    for (int32_t value = INT16_MIN; value <= INT16_MAX; ++value) {
        UIDisplay display;
        display.addInt(value, 0);
        assert(display.printCols == std::to_string(value));
    }
    for (const int32_t value : {INT32_MIN, -123456789, -1, 0, 1, 123456789, INT32_MAX}) {
        UIDisplay display;
        display.addLong(value, 0);
        assert(display.printCols == std::to_string(value));
    }

    UIDisplay display;
    display.addInt(-7, 4, '0');
    display.addLong(-42, 5);
    assert(std::strcmp(display.printCols, "-007-  42") == 0);

    display = {};
    std::memset(display.printCols, 'x', UI_COLS - 2);
    display.col = UI_COLS - 2;
    display.addLong(INT32_MIN, 0);
    assert(display.col == UI_COLS);
    assert(std::strcmp(display.printCols + UI_COLS - 2, "-2") == 0);

    display = {};
    display.addFloat(-12.25f, 2, 2);
    assert(std::strcmp(display.printCols, "-12.25") == 0);
    for (const float value : {2147483648.0f, std::numeric_limits<float>::infinity(),
                              std::numeric_limits<float>::quiet_NaN()}) {
        display = {};
        display.addFloat(value, 0, 2);
        assert(std::strcmp(display.printCols, "?") == 0);
    }
}

