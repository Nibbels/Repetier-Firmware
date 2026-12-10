#pragma once

#include <stdint.h>

// One ordering for the status-page index and the near-Flash page pointers.
// Main must remain first: the static display starts with a zeroed menuPos[0].
#define UI_INFO_PAGES(X) \
    X(Main, ui_page1) \
    X(Adjustment, ui_page_mod) \
    X(Coordinates, ui_page2) \
    X(Temperatures, ui_page3) \
    X(Compensation, ui_page_mod2) \
    X(Wobble, ui_page_mod_wobble)

namespace UiInfoPage {
#define UI_INFO_PAGE_INDEX(name, record) name,
    enum Index : uint8_t { UI_INFO_PAGES(UI_INFO_PAGE_INDEX) Count };
#undef UI_INFO_PAGE_INDEX
    static_assert(Main == 0, "Main status page must remain first");

    // Full menu exit (including timeout) keeps only these information pages.
    // Ordinary Back from a submenu has a different, narrower rule.
    constexpr bool keepOnExit(uint8_t index) {
        return index == Main || index == Coordinates || index == Temperatures;
    }
}
