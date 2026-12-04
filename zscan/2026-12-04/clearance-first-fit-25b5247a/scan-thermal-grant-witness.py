#!/usr/bin/env python3
"""Exercise the actual scheduler, thermal pass and grant gates with modeled events."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected one fixture seam: {old!r}")
    return text.replace(old, new, 1)


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--fit-cycles", type=int, default=1078867,
                    help="declared modeled fit elapsed time, rounded up to Timer3 ticks")
args = parser.parse_args()
root = args.repo.resolve()
fit_ticks = (args.fit_cycles + 255) // 256
if not 18 <= fit_ticks < 6256:
    parser.error("modeled fit must reach the second thermal flag from a live first lease")
fixture_path = root / "tests/temperature-control-replay.py"
fixture = fixture_path.read_text()
fixture = replace_once(fixture, 'FW = Path(__file__).resolve().parents[1] / "Repetier"',
                       f"FW = Path({str(root / 'Repetier')!r})")
fixture = replace_once(fixture, "namespace Printer {\n    static uint8_t flag0;",
                       "static bool zscanPostTemperatureAfterCheck;\nnamespace Printer {\n    void zscanPostDueFromGauge();\n    static uint8_t flag0;")
fixture = replace_once(fixture,
    "    struct { void service(millis_t, unsigned mode) { assert(mode==0); } } strainGauge;",
    """    struct {
        void service(millis_t, unsigned mode) {
            assert(mode==0);
            if (zscanPostTemperatureAfterCheck) {
                assert(!HAL::temperatureTickPending());
                zscanPostTemperatureAfterCheck = false;
                zscanPostDueFromGauge();
            }
        }
    } strainGauge;""")
fixture = replace_once(fixture, '#include "scheduler.inc"', r'''#include "scheduler.inc"

void Printer::zscanPostDueFromGauge() { temperatureTick = true; }

static void zscanThermalGrantWitness(bool agedTicket, bool checkRace) {
    constexpr uint16_t nominalPeriod = 6256;
    constexpr uint16_t fitDuration = FIT_TICKS;
    constexpr uint16_t fitStart = 2 * nominalPeriod - fitDuration + 1;
    static_assert(fitDuration < nominalPeriod && fitStart > nominalPeriod,
                  "fixture must cross the second tick during its granted case");
    for (auto* controller : tempController)
        if (controller != &bed) controller->targetTemperatureC = 0;
    scanActive = true;
    TCNT3 = 54000;
    publishAdc();
    temperatureTick = true;
    Commands::checkForPeriodicalActions(NotBusy);
    assert(HAL::outputDuty(bed.pwmIndex) && watchdogFeeds == 1);
    const uint16_t firstHeaterDeadline = leaseDeadline(bed.pwmIndex);
    const uint16_t firstProgressDeadline = OCR5A;
    uint16_t elapsed = 0;
    const auto advanceTo = [&](uint16_t at) {
        assert(at >= elapsed);
        const uint16_t delta = at - elapsed;
        if (delta >= uint16_t(0 - TCNT3)) TIFR3.bits |= _BV(TOV3);
        if (delta >= uint16_t(leaseDeadline(bed.pwmIndex) - TCNT3))
            TIFR3.bits |= leaseMask(bed.pwmIndex);
        if (delta >= uint16_t(OCR5A - TCNT5)) TIFR5.bits |= _BV(OCF5A);
        TCNT3 += delta;
        TCNT5 += delta;
        elapsed = at;
        now = uint32_t(at) * 16 / 1000;
    };
    const auto publishBed = [&](uint16_t startAge) {
        synchronizeHeaterSamples();
        heaterBatchStart = TCNT3 - startAge;
        heaterBatchPrevious = startAge > TCNT3;
        heaterBatchValid = true;
        publishHeaterSample(bed.sensorPin, temperatureAdcValues[bed.sensorPin]);
        temperatureAdcPublishedAt[bed.sensorPin] = now;
        temperatureAdcReady[bed.sensorPin] = true;
    };

    if (agedTicket) {
        advanceTo(16);
        publishBed(512);
    }
    advanceTo(nominalPeriod);
    if (!agedTicket) publishBed(512);
    uint16_t raw = 0;
    assert(HAL::temperatureAdcSample(bed.sensorPin, raw) && raw == 102);
    if (checkRace) {
        zscanPostTemperatureAfterCheck = true;
    } else {
        temperatureTick = true;
    }
    Commands::checkForPeriodicalActions(NotBusy);
    assert(HAL::outputDuty(bed.pwmIndex) && !HAL::heaterLeaseFault());
    if (checkRace) assert(temperatureTick && !zscanPostTemperatureAfterCheck);
    else assert(!temperatureTick);
    const bool renewedAtFirstFlag = !agedTicket && !checkRace;
    assert((watchdogFeeds == 2) == renewedAtFirstFlag);
    assert((leaseDeadline(bed.pwmIndex) != firstHeaterDeadline) == renewedAtFirstFlag);
    assert((OCR5A != firstProgressDeadline) == renewedAtFirstFlag);

    const uint16_t entry = checkRace ? nominalPeriod : fitStart;
    advanceTo(entry);
    const uint16_t leaseAge = uint16_t(TCNT3 - (leaseDeadline(bed.pwmIndex) - heaterLeaseDuration));
    const uint16_t progressAge = uint16_t(TCNT5 - (OCR5A - watchdogProgressDuration));
    assert(leaseAge == progressAge && watchdogProgressLive());
    if (!checkRace) {
        advanceTo(2 * nominalPeriod);
        temperatureTick = true;
    }
    // The scheduler is not called during the modeled first numerical advance.
    advanceTo(entry + fitDuration);
    assert(temperatureTick);
    assert(bool(TIFR3.bits & leaseMask(bed.pwmIndex)) == agedTicket);
    assert(bool(TIFR5.bits & _BV(OCF5A)) == agedTicket);
    publishBed(512);
    const unsigned feedsBeforeReturn = watchdogFeeds;
    const uint16_t oldHeaterDeadline = leaseDeadline(bed.pwmIndex);
    const uint16_t oldProgressDeadline = OCR5A;
    Commands::checkForPeriodicalActions(NotBusy);
    assert(HAL::heaterLeaseFault() == agedTicket);
    assert(bool(HAL::outputDuty(bed.pwmIndex)) != agedTicket);
    assert((watchdogFeeds == feedsBeforeReturn + 1) != agedTicket);
    assert((leaseDeadline(bed.pwmIndex) != oldHeaterDeadline) != agedTicket);
    assert((OCR5A != oldProgressDeadline) != agedTicket);
    std::printf("grant-witness %u %u %u %u %u %u %u %u %u\n",
                unsigned(NUM_EXTRUDER), agedTicket, checkRace, renewedAtFirstFlag,
                unsigned(entry), unsigned(leaseAge), unsigned(progressAge),
                unsigned(elapsed), !agedTicket);
}
'''.replace("FIT_TICKS", str(fit_ticks)))
fixture = replace_once(fixture, '#ifdef RF_THERMAL_EMERGENCY_EXPERIMENT\n    if (!std::strcmp(name,"bed-limit"))',
                       '''if (!std::strncmp(name, "zscan-thermal-", 14)) {
        zscanThermalGrantWitness(!std::strcmp(name, "zscan-thermal-aged"),
                                 !std::strcmp(name, "zscan-thermal-race"));
        return 0;
    }
#ifdef RF_THERMAL_EMERGENCY_EXPERIMENT
    if (!std::strcmp(name,"bed-limit"))''')
fixture = replace_once(fixture, "                for scenario in selected:",
                       '''                for scenario in ("zscan-thermal-fresh", "zscan-thermal-aged", "zscan-thermal-race"):''')
with TemporaryDirectory(prefix="rfx-zscan-thermal-grant-") as temporary:
    patched = Path(temporary) / fixture_path.name
    patched.write_text(fixture)
    results = subprocess.run([sys.executable, patched], capture_output=True, text=True)
    if results.returncode:
        raise SystemExit(results.stdout + results.stderr)

names = ("hotends", "aged_ticket", "flag_after_check", "renewed_at_first_flag",
         "fit_entry_ticks", "heater_age_at_fit_ticks", "progress_age_at_fit_ticks",
         "return_ticks", "renewed_after_fit")
rows = [dict(zip(names, map(int, line.split()[1:]))) for line in results.stdout.splitlines()
        if line.startswith("grant-witness ")]
assert len(rows) == 9, results.stdout
files = (fixture_path, *(root / "Repetier" / name for name in (
    "Commands.cpp", "HAL.cpp", "HAL.h", "TemperatureControl.cpp", "TemperatureSensors.cpp")))
report = {
    "source_head": subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"],
                                           text=True).strip(),
    "source_sha256": {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                      for path in files},
    "modeled_fit_cycles": args.fit_cycles,
    "modeled_fit_ticks": fit_ticks,
    "timer_tick_us": 16,
    "rows_in_rf1000_rf2000_dual_rf2000_single_order": rows,
    "scope": "Actual source scheduler, temperature control and grant gates under declared abstract ADC, flag and clock stimuli. No AVR timing, moving scan, or production reachability proof for the aged-ticket control."
}
args.out.write_text(json.dumps(report, indent=2) + "\n")
