// Actual SenseOffsetControl force-domain API, no generated controller overlay.
// Test the installed owner as well as the pure panel policy. The lock stub
// checks restoration; physical interrupt reachability belongs to linked tests.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <limits>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
static bool interruptsEnabled = true;
struct InterruptProtectedBlock {
    bool previous;
    InterruptProtectedBlock() : previous(interruptsEnabled) { interruptsEnabled = false; }
    ~InterruptProtectedBlock() { interruptsEnabled = previous; }
};
#include "SenseOffsetControl.h"

static void assertLimits(const SenseOffsetControl& control, int16_t p, int16_t s) {
    const auto selected = control.limits();
    assert(selected.thresholdDigits == p && selected.maxMicrometers == s);
}

static void writerDomain() {
    using Control = SenseOffsetControl;
    Control control{180};
    assertLimits(control, 7500, 180);
    for (int32_t p = -32768; p <= 32767; ++p) {
        control.beginSelection();
        assert(control.setThresholdDigits(1600));
        {
            InterruptProtectedBlock lock;
            assert(control.beginObservationLocked() && control.prepareObservationLocked());
        }
        const bool valid = p >= 500 && p <= 11000;
        assert(control.setThresholdDigits(p) == valid);
        assertLimits(control, valid ? int16_t(p) : 1600, 180);
        {
            InterruptProtectedBlock lock;
            assert(control.takeObservationLocked() == !valid);
            assert(!control.takeObservationLocked());
        }
    }
    for (int32_t p : {std::numeric_limits<int32_t>::min(), std::numeric_limits<int32_t>::max()}) {
        assert(!control.setThresholdDigits(p));
        assert(!control.publishStoredLimits(p, 180));
    }
    for (int32_t s = -32768; s <= 32767; ++s) {
        assert(control.publishStoredLimits(7500, 180));
        const bool valid = s >= 1 && s <= 300;
        assert(control.publishStoredLimits(1000, s) == valid);
        const auto stored = control.storedLimits();
        assert(stored.thresholdDigits == (valid ? 1000 : 7500));
        assert(stored.maxMicrometers == (valid ? s : 180));
    }
    assert(interruptsEnabled);
    std::puts("Task0043 actual owner writers: 65536 signed P, 65536 signed caps, int32 overflow rejection and invalid-write fence preservation PASS");
}

static void selectionAndFence() {
    SenseOffsetControl control{180};
    assert(control.publishStoredLimits(2400, 200));
    assertLimits(control, 2400, 200);
    assert(control.setThresholdDigits(1600));
    assert(control.publishStoredLimits(2600, 90));
    assertLimits(control, 1600, 90); // one cap, retained explicit P
    control.beginSelection();
    assertLimits(control, 2600, 90);
    for (unsigned event = 0; event < 4; ++event)
    for (bool prepared : {false, true}) {
        assert(control.setThresholdDigits(1600));
        {
            InterruptProtectedBlock lock;
            assert(control.beginObservationLocked());
            if (prepared) assert(control.prepareObservationLocked());
        }
        if (event == 0) {
            const auto selected = control.limits();
            const auto stored = control.storedLimits();
            assert(selected.thresholdDigits == 1600 && stored.thresholdDigits == 2600);
        } else if (event == 1) {
            assert(control.setThresholdDigits(1700) && control.setThresholdDigits(1600));
        } else if (event == 2) {
            assert(control.publishStoredLimits(2600, 90)); // same pair also revokes
        } else {
            control.beginSelection();
        }
        {
            InterruptProtectedBlock lock;
            if (!prepared) assert(control.prepareObservationLocked() == (event == 0));
            assert(!control.beginObservationLocked());
            assert(control.takeObservationLocked() == (event == 0));
            assert(!control.takeObservationLocked());
        }
    }
    {
        InterruptProtectedBlock lock;
        assert(control.beginObservationLocked());
        control.revokeObservationLocked();
        assert(!control.prepareObservationLocked() && !control.beginObservationLocked());
        control.discardObservationLocked();
        assert(control.beginObservationLocked() && control.prepareObservationLocked());
        control.revokeObservationLocked();
        assert(!control.takeObservationLocked());
    }
    assert(interruptsEnabled);
    std::puts("Task0043 actual owner selection: inherited/default and explicit P, shared cap, sticky same-value/ABA revocation and single consumption PASS");
}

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
    writerDomain();
    selectionAndFence();
}
