#!/usr/bin/env python3
"""Actual-source Wobble menu edits and persisted validation, with legacy oracles."""
import collections
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"


def check_increment_producers():
    # The current action dispatcher has no rotary/multi-step edit producer.
    # A new producer needs a conscious review of the legacy endpoint behavior.
    expected = {
        "nextPreviousAction": [
            ("Ui.h", "int8_tnext"), ("Ui.cpp", "int8_tnext"),
            ("UiActions.cpp", "1"), ("UiActions.cpp", "-1")],
        "changeSwitchCase": [
            ("Ui.h", "intaction,int8_tincrement"),
            ("UiSettings.cpp", "intaction,int8_tincrement"),
            ("Ui.cpp", "action,-next")],
        "changeSetting": [
            ("Ui.h", "intaction,int8_tincrement"),
            ("UiSettings.cpp", "intaction,int8_tincrement"),
            ("UiSettings.cpp", "action,increment")],
    }
    found = {name: [] for name in expected}
    for path in sorted(FW.rglob("*")):
        if path.suffix not in (".h", ".hpp", ".c", ".cpp", ".ino", ".inc", ".S"):
            continue
        source = path.read_text(encoding="utf-8")
        source = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/', "", source)
        for name in expected:
            for match in re.finditer(r"\b" + name + r"\b", source):
                args = re.match(r"\s*\(([^()]*)\)", source[match.end():])
                assert args is not None, (path, name, "indirect reference")
                found[name].append((str(path.relative_to(FW)),
                                    re.sub(r"\s+", "", args.group(1))))
    for name in expected:
        assert collections.Counter(found[name]) == collections.Counter(expected[name]), (name, found[name])
    print("Wobble menu edit producers: NEXT/PREVIOUS only (+/-1), direct source inventory PASS", flush=True)


SOURCE = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "WobbleCorrection.h"
#include "UiSettingIncrement.h"
#include "EepromZoneValidation.h"
#include "actions.inc"

namespace Printer {
WobbleCorrection wobbleCorrection;
}

static unsigned writes;
static int writtenComponent;
static int16_t writtenValue;
void EEPROM::storeWobblePhase(int8_t value) {
    ++writes;
    writtenComponent = -1;
    writtenValue = value;
}
void EEPROM::storeWobbleAmplitude(uint8_t component, int16_t value) {
    ++writes;
    writtenComponent = component;
    writtenValue = value;
}

static void edit(int action, int8_t increment) {
    writes = 0;
    switch (action) {
#include "wobble-cases.inc"
    default: assert(false);
    }
    assert(writes == 1);
}

// Independent historical oracle, including values accepted by EEPROM but
// outside the ordinary edited ring; do not use the candidate's constants.
static int oldPhase(int phase, int increment) {
    int value = phase + increment;
    if (value > 101) value = 101;
    if (value < -100) value = -100;
    if (value == 101) value = -99;
    if (value == -100) value = 100;
    return value;
}
static int oldAmplitude(int amplitude, int increment) {
    const int value = amplitude + 5 * increment;
    return value < -995 ? -995 : value > 995 ? 995 : value;
}

using Profile = WobbleCorrection::Profile;
static int16_t Profile::* const members[] = {
    &Profile::xMicrometers, &Profile::yAtXMinMicrometers, &Profile::yAtXMaxMicrometers
};
static const int actions[] = {
    UI_ACTION_WOBBLE_FIX_AMPX, UI_ACTION_WOBBLE_FIX_AMPY1, UI_ACTION_WOBBLE_FIX_AMPY2
};
static void sameProfile(const Profile& a, const Profile& b) {
    assert(a.phase == b.phase);
    for (auto member : members) assert(a.*member == b.*member);
}

static bool accepted(const Profile& p) {
    using namespace EepromZones;
    uint8_t data[MaxPayload] = {};
    BlockEncoder encoder(Wobble, data, length(Wobble));
    encoder.u8(Field::F_RF_MOD_WOBBLE_FIX_PHASEXY, uint8_t(p.phase));
    encoder.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPX, uint16_t(p.xMicrometers));
    encoder.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPY1, uint16_t(p.yAtXMinMicrometers));
    encoder.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPY2, uint16_t(p.yAtXMaxMicrometers));
    assert(encoder.complete());
    return validBlock(Wobble, data, length(Wobble));
}

int main() {
    unsigned long phaseCases = 0, ampCases = 0, storageCases = 0;
    // All byte values, not just factory values or the edited ring.
    for (int phase = -128; phase <= 127; ++phase) {
        assert(accepted({int8_t(phase), 0, 0, 0}) == (phase >= -100 && phase <= 101));
        ++storageCases;
    }
    // All signed 16-bit representations, independently for all three fields.
    for (auto member : members)
        for (int32_t amplitude = -32768; amplitude <= 32767; ++amplitude) {
            Profile profile{0, 0, 0, 0};
            profile.*member = int16_t(amplitude);
            assert(accepted(profile) == (amplitude >= -995 && amplitude <= 995));
            ++storageCases;
        }

    for (int phase = -100; phase <= 101; ++phase)
        for (int increment = -128; increment <= 127; ++increment) {
            const Profile initial{int8_t(phase), 12, 23, 34};
            Printer::wobbleCorrection.setProfile(initial);
            edit(UI_ACTION_WOBBLE_FIX_PHASEXY, int8_t(increment));
            Profile expected = initial;
            expected.phase = int8_t(oldPhase(phase, increment));
            sameProfile(Printer::wobbleCorrection.profile(), expected);
            assert(writtenComponent == -1 && writtenValue == expected.phase && accepted(expected));
            ++phaseCases;
        }
    for (unsigned component = 0; component < 3; ++component)
        for (int amplitude = -995; amplitude <= 995; ++amplitude)
            for (int increment = -128; increment <= 127; ++increment) {
                Profile expected{17, 12, 23, 34};
                expected.*members[component] = int16_t(amplitude);
                Printer::wobbleCorrection.setProfile(expected);
                edit(actions[component], int8_t(increment));
                expected.*members[component] = int16_t(oldAmplitude(amplitude, increment));
                sameProfile(Printer::wobbleCorrection.profile(), expected);
                assert(writtenComponent == int(component) &&
                       writtenValue == expected.*members[component] && accepted(expected));
                ++ampCases;
            }

    // Ordinary 200-value ring, both directions, and persisted legacy endpoints.
    assert(oldPhase(100, 1) == -99 && oldPhase(-99, -1) == 100);
    assert(oldPhase(-100, 1) == -99 && oldPhase(101, -1) == 100);
    // A hypothetical four-step edit loses overshoot; preserve rather than
    // silently introduce different physical phase for old persisted profiles.
    assert(oldPhase(99, 4) == -99);
    assert(WobbleCorrection::phaseAfterIncrement(99, 4) == -99);

    printf("%lu phase edits, %lu amplitude edits, %lu stored-domain cases PASS\n",
           phaseCases, ampCases, storageCases);
}
'''


def main():
    check_increment_producers()
    ui = (FW / "UiSettings.cpp").read_text(encoding="utf-8")
    first = ui.index("    case UI_ACTION_WOBBLE_FIX_PHASEXY:")
    last = ui.index("    case UI_ACTION_CHOOSE_DMIN:", first)
    cases = ui[first:last]
    assert cases.count("case UI_ACTION_WOBBLE_FIX_") == 4
    actions = re.findall(r"^constexpr int UI_ACTION_WOBBLE_FIX_(?:PHASEXY|AMPX|AMPY1|AMPY2) = \d+;",
                         (FW / "Ui.h").read_text(encoding="utf-8"), flags=re.M)
    assert len(actions) == 4
    with TemporaryDirectory(prefix="rfx-wobble-") as directory:
        work = Path(directory)
        (work / "wobble-cases.inc").write_text(cases, encoding="utf-8")
        (work / "actions.inc").write_text("\n".join(actions) + "\n", encoding="utf-8")
        source = work / "replay.cpp"
        source.write_text(SOURCE, encoding="utf-8")
        for board in ("RF1000", "RF2000", "RF2000v2", "RF2000-X44"):
            flags = ["-DMOTHERBOARD=DEVICE_TYPE_" + board.split("-")[0]]
            if board.endswith("-X44"):
                flags += ["-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]
            exe = work / "replay"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", "-I", str(FW),
                            "-I", str(work), *flags, str(source), "-o", str(exe)], check=True)
            print(board, end=": ", flush=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
