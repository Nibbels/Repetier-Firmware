#pragma once
#include "CalibrationScan.h"

#ifdef __AVR__
#include <avr/pgmspace.h>
#define RF_SCAN_STORAGE PROGMEM
#else
#define RF_SCAN_STORAGE
#endif

struct ScanFaultText {
    const char* description;
    const char* hint;
};

// One copy for panel and history. The external inline function shares its
// local statics across translation units. Keep the pointers in flash too.
inline ScanFaultText scanFaultText(uint8_t code) {
#define RF_SCAN_TEXT(name, value, wire, text, hint) \
    static const char name##_text[] RF_SCAN_STORAGE = text; \
    static const char name##_hint[] RF_SCAN_STORAGE = hint;
    RF_SCAN_FAULTS(RF_SCAN_TEXT)
#undef RF_SCAN_TEXT
    static const ScanFaultText descriptions[] RF_SCAN_STORAGE = {
#define RF_SCAN_ROW(name, value, wire, text, hint) \
        {name##_text, sizeof(hint)>1 ? name##_hint : nullptr},
        RF_SCAN_FAULTS(RF_SCAN_ROW)
#undef RF_SCAN_ROW
    };
    // Index by the persisted wire code, never by the enum ordinal.
    constexpr uint8_t first=scanFaultCode(ScanAbort::StartPressure);
    constexpr uint8_t codes[] = {
#define RF_SCAN_CODE(name, value, wire, text, hint) wire,
        RF_SCAN_FAULTS(RF_SCAN_CODE)
#undef RF_SCAN_CODE
    };
#define RF_SCAN_CHECK(name, value, wire, text, hint) \
    static_assert(codes[wire-first]==wire,"scan fault texts must follow wire code order");
    RF_SCAN_FAULTS(RF_SCAN_CHECK)
#undef RF_SCAN_CHECK
    const uint8_t index=uint8_t(code-first);
    if (index>=sizeof(descriptions)/sizeof(descriptions[0]))
        return {nullptr,nullptr};
#ifdef __AVR__
    return {reinterpret_cast<const char*>(pgm_read_word(&descriptions[index].description)),
            reinterpret_cast<const char*>(pgm_read_word(&descriptions[index].hint))};
#else
    return descriptions[index];
#endif
}

#undef RF_SCAN_STORAGE
