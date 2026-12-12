#include <cassert>
#include <cstdint>
#include <cstdio>
#include <vector>
#include <algorithm>
#include <cstdlib>

// The driver extraction increments these only at real trigger submission,
// publication and retry. They are never used by the event implementation.
static unsigned oracleStarts = 0, oraclePublications = 0, oracleRetries = 0;
#include "strain-gauge-device.h"

#include "task0043-multisample.inc"

int main(int argc,char** argv) {
    if(argc==2)return multisample::run(unsigned(std::atoi(argv[1])));
    (void)argv;assert(argc==1);
    using Mode = StrainGauge::TriggerMode;
    using Availability = StrainGauge::Availability;
    StrainGauge gauge;
    uint32_t now = UINT32_MAX - 900;
    adc.readyAt = now + 39;
    gauge.begin(now);
    unsigned classes[8]{};
    unsigned faultWhileFault = 0, adjacentRecovery = 0;
    bool sawFault = false, haveSample = false;
    bool stuckInjected = false, wrongConfigInjected = false;
    uint16_t lastSequence = 0;
    for (unsigned i = 0; i < 60000; ++i, ++now) {
        // Mode changes, slower ADC, busy/timeouts, lost bus and wrong config.
        // Compare every effect with the pre-cutover trace.
        if (i == 5000) gauge.setSampleRateHz(1);
        if (i == 9500) gauge.setSampleRateHz(8);
        if (i == 15000) adc.conversionMs = 180;
        if (i == 20000) adc.conversionMs = 125;
        if (i == 25000) adc.disconnected = true;
        if (i == 26200) adc.disconnected = false;
        if (i == 32000) adc.stuckBusy = false;
        const Mode mode = i < 11000 || i >= 22000 ? Mode::Free
            : (i < 16000 ? Mode::Hold : Mode::Ready);
        const auto oldStarts = oracleStarts;
        const auto oldPublications = oraclePublications;
        const auto oldRetries = oracleRetries;
        const auto oldConfirmations = oracleConfirmations;
        StrainGauge::Sample pre{};
        const auto before = gauge.latest(now, pre);
        const uint8_t events = gauge.service(now, mode);
        assert(oracleStarts - oldStarts <= 1);
        assert(oraclePublications - oldPublications <= 1);
        assert(oracleRetries - oldRetries <= 1);
        const uint8_t expected =
            (oracleStarts != oldStarts ? 1 : 0) |
            (oraclePublications != oldPublications ? 2 : 0) |
            (oracleRetries != oldRetries ? 4 : 0) |
            (oracleConfirmations != oldConfirmations ? 8 : 0);
        assert(events == expected);
        assert(oracleConfirmations - oldConfirmations <= 1);
        assert(!(events & StrainGauge::Confirmed) || events == StrainGauge::Confirmed);
        // Fault injection must respect the bus model: set busy/config only
        // after the trigger has been accepted, never on an idle trigger slot.
        if ((expected & 1) && i >= 31000 && i < 32000 && !stuckInjected) {
            adc.stuckBusy = true;
            stuckInjected = true;
        }
        if ((expected & 1) && i >= 42000 && !wrongConfigInjected) {
            adc.continuous = true;
            wrongConfigInjected = true;
        }
        // Keep the entire pre-Confirmed acquisition trace comparable while
        // the independent effect oracle above checks all four event bits.
        ++classes[expected & 7];
        assert(!(expected & 2) || !(expected & 4));
        StrainGauge::Sample latest{}, history{};
        const auto status = gauge.latest(now, latest);
        const bool present = gauge.history(0, history);
        if (expected & 4) {
            assert(status == Availability::Fault);
            if (before == Availability::Fault)
                ++faultWhileFault;
            sawFault = true;
        }
        if (expected & 2) {
            assert(present && status == Availability::Ready);
            assert(history.readAtMs == now);
            if (haveSample) {
                assert(uint16_t(history.sequence - lastSequence) == 1);
                if (sawFault)
                    ++adjacentRecovery;
            }
            sawFault = false;
            haveSample = true;
            lastSequence = history.sequence;
            // Keep the scanner's yield after a publication intact.
            if (mode != Mode::Free)
                assert(!(expected & 1));
        }
        // All visits, exact output comparison, not only a summary hash.
        std::printf("%u,%lu,%u,%u,%u,%u,%lu,%lu,%u,%d,%u,%u,%u,%lu,%u,%u,%d,%d\n",
            i, static_cast<unsigned long>(now), unsigned(expected & 7), unsigned(status),
            unsigned(gauge.latestForScan(now, latest)), unsigned(present),
            static_cast<unsigned long>(history.startedAtMs),
            static_cast<unsigned long>(history.readAtMs), unsigned(history.sequence),
            int(history.rawDigits), adc.requests, adc.configurations, unsigned(adc.triggers.size()),
            static_cast<unsigned long>(adc.readyAt), unsigned(adc.continuous),
            unsigned(adc.checkedReady), int(adc.result), int(adc.nextResult));
    }
    assert(classes[0] && classes[1] && classes[2] && classes[3] && classes[4]);
    assert(oracleConfirmations > 0 && oracleConfirmations <= oracleStarts);
    assert(faultWhileFault && adjacentRecovery && stuckInjected && wrongConfigInjected);
    std::printf("ADC events PASS: start=%u publish=%u retry=%u combined=%u repeat-fault=%u adjacent-recovery=%u\n",
        oracleStarts, oraclePublications, oracleRetries, classes[3],
        faultWhileFault, adjacentRecovery);
}
