// Actual SenseOffsetControl force-domain API, no generated controller overlay.
// The IRQ stub is only needed to parse the legacy owner in this isolated test;
// the tested operations are pure integer policy and take no lock.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <limits>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"

int main() {
    using Control = SenseOffsetControl;
    static_assert(Control::minimumThresholdDigits == 500, "owner minimum");
    static_assert(Control::standardThresholdDigits == 7500, "owner standard");
    static_assert(Control::validSelectionDigits(7500), "factory P valid");
    static_assert(!Control::validSelectionDigits(0), "no public off");
    static_assert(!Control::validSelectionDigits(1), "reject P1");
    static_assert(!Control::validSelectionDigits(499), "reject P499");
    static_assert(Control::validSelectionDigits(500), "accept P500");
    static_assert(!Control::validSelectionDigits(11001), "reject above stored P domain");

    for (int32_t p = -32768; p <= 32767; ++p)
        assert(Control::validSelectionDigits(p) == (p >= 500 && p <= 11000));
    assert(!Control::validSelectionDigits(std::numeric_limits<int32_t>::min()));
    assert(!Control::validSelectionDigits(std::numeric_limits<int32_t>::max()));
    for (int32_t p = 500; p <= 11000; ++p) {
        const int32_t step = p >= 2000 ? 250 : 100;
        const int32_t up = p + step > 11000 ? 11000 : p + step;
        const int32_t down = p - step < 500 ? 500 : p - step;
        assert(Control::thresholdAfterPanelStep(int16_t(p), true) == up);
        assert(Control::thresholdAfterPanelStep(int16_t(p), false) == down);
        assert(Control::validSelectionDigits(up) && Control::validSelectionDigits(down));
    }
    assert(Control::thresholdAfterPanelStep(500, false) == 500);
    assert(Control::thresholdAfterPanelStep(11000, true) == 11000);
    std::puts("Task0043 actual owner P domain: 65536 signed inputs, two int32 endpoints, 21002 panel transitions PASS");
}
