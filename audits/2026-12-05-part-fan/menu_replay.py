#!/usr/bin/env python3
"""Replay the panel's terminal part-fan maximum fault on the audited RFx000 commit.

Run with Python 3, Git, tar and a host C++ compiler. Pass the checkout directory
as the sole argument. The replay builds the committed source in temporary
storage and uses the repository's in-memory EEPROM and simulated heater.
"""

import argparse
from pathlib import Path
import subprocess
import tempfile


COMMIT = "69cfd0908e7cef870f4c5d36960b38db72ad66d6"
PROFILES = {
    "RF1000": ["-DMOTHERBOARD=DEVICE_TYPE_RF1000"],
    "RF2000": ["-DMOTHERBOARD=DEVICE_TYPE_RF2000"],
    "RF2000v2": ["-DMOTHERBOARD=DEVICE_TYPE_RF2000v2"],
    "RF2000-X44": [
        "-DMOTHERBOARD=DEVICE_TYPE_RF2000",
        "-DNUM_EXTRUDER=1",
        "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN",
    ],
}

REPLAY_MAIN = r"""
int main() {
    for (uint8_t heater = 0; heater < NUM_TEMPERATURE_LOOPS; ++heater) {
        tempController[heater] = &simulatedHeaters[heater];
    }
    FactoryDefaults factory(1.0f, 5, true, false);
    auto eeprom = session();
    Inspection state;
    assert(eeprom.restore(factory, state) == Result::Ok);
    loaded = true;
    outputsAdmitted = true;
    simulatedHeaters[0].targetTemperatureC = 185;

    unsigned validIncrements = 0;
    for (int value = PART_FAN_PWM_MAX + 1; value <= 254; ++value) {
        changeFanMaximum(1);
        assert(HAL::partFanMaxDuty() == value);
        assert(!settingsFaultLatched && !Printer::blockAll && !Printer::locked);
        ++validIncrements;
    }
    assert(HAL::partFanMaxDuty() == 254);
    assert(simulatedHeaters[0].targetTemperatureC == 185);
    const unsigned writesBefore = menuDevice.programs;

    // This final edit is the defect under audit. Check both live and durable state.
    changeFanMaximum(1);
    assert(HAL::partFanMaxDuty() == 255);
    assert(settingsFaultLatched && Printer::blockAll && Printer::locked);
    assert(!loaded && !outputsAdmitted);
    assert(simulatedHeaters[0].targetTemperatureC == 0);

    uint8_t payload[MaxPayload];
    uint32_t alerts = 0;
    assert(eeprom.read(PartFan, payload, length(PartFan), alerts) == Result::Ok);
    BlockDecoder durable(PartFan, payload, length(PartFan));
    const uint8_t storedMaximum = durable.u8(Field::F_RF_PART_FAN_PWM_MAX);
    assert(durable.good() && storedMaximum == 254);
    assert(menuDevice.programs == writesBefore);

    printf("startMax=%d validPlusBeforeFault=%u liveMax=%d storedMax=%d "
           "blockAll=%d locked=%d target=%.0f faultWriteCount=%u PASS\n",
           PART_FAN_PWM_MAX, validIncrements, HAL::partFanMaxDuty(), storedMaximum,
           Printer::blockAll, Printer::locked, simulatedHeaters[0].targetTemperatureC,
           menuDevice.programs - writesBefore);
}
"""


def section(source, first, after):
    start = source.index(first)
    return source[start:source.index(after, start)]


def source_line(source, prefix):
    matches = [line for line in source.splitlines() if line.startswith(prefix)]
    if len(matches) != 1:
        raise ValueError(f"Expected one line beginning {prefix!r}, found {len(matches)}")
    return matches[0] + "\n"


def make_replay(snapshot):
    firmware = snapshot / "Repetier"
    fixture = (snapshot / "tests/eeprom-zone-defaults.cpp").read_text(encoding="utf-8")
    runtime = (firmware / "EepromZoneRuntime.cpp").read_text(encoding="utf-8")
    hal = (firmware / "HAL.cpp").read_text(encoding="utf-8")
    hal_header = (firmware / "HAL.h").read_text(encoding="utf-8")
    panel = (firmware / "UiSettings.cpp").read_text(encoding="utf-8")
    panel_header = (firmware / "Ui.h").read_text(encoding="utf-8")

    # The existing host fixture declares HAL as a namespace. Reuse its
    # adapter and keep the function bodies from the production HAL class.
    hal_functions = section(hal, "uint8_t HAL::partFanMinDuty()", "void HAL::setPartFanDivisor(")
    return "".join([
        fixture[:fixture.index('#include "runtime-menu.inc"')],
        section(runtime, "void revokeOutputs() {", "bool saveLive(uint32_t mask)"),
        source_line(runtime, "void EEPROM::storeFanDuty("),
        source_line(hal_header, "#define constrain("),
        source_line(panel, "#define INCREMENT_MIN_MAX("),
        source_line(panel_header, "#define UI_ACTION_FAN_PART_FAN_PWM_MAX "),
        "namespace HAL {\n",
        section(hal, "volatile uint8_t requestedDuty[", "volatile uint8_t fanKickstart = "),
        source_line(hal, "uint8_t fanMinDuty = "),
        source_line(hal, "uint8_t fanMaxDuty = "),
        hal_functions.replace("HAL::", ""),
        "}\n",
        "void changeFanMaximum(int increment) {\n",
        "    switch (UI_ACTION_FAN_PART_FAN_PWM_MAX) {\n",
        section(panel, "    case UI_ACTION_FAN_PART_FAN_PWM_MAX:", "    case UI_ACTION_ZOFFSET:"),
        "    }\n}\n",
        REPLAY_MAIN,
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Checkout of the audited RFx000 commit")
    repository = parser.parse_args().repository.resolve()
    head = subprocess.check_output(
        ["git", "-C", repository, "rev-parse", "HEAD"], text=True
    ).strip()
    if head != COMMIT:
        parser.exit(2, f"Expected RFx000 HEAD {COMMIT}, found {head}.\n")

    with tempfile.TemporaryDirectory(prefix="rfx000-fan-menu-") as directory:
        work = Path(directory)
        # Read the named Git objects so working tree edits cannot change the replay.
        snapshot = work / "original.tar"
        subprocess.run([
            "git", "-C", repository, "archive", "-o", snapshot, COMMIT,
            "Repetier", "tests/eeprom-zone-defaults.cpp",
        ], check=True)
        subprocess.run(["tar", "-xf", snapshot, "-C", work], check=True)

        cpp = work / "menu_replay.cpp"
        cpp.write_text(make_replay(work), encoding="utf-8")
        binary = work / "menu_replay"
        for profile, flags in PROFILES.items():
            subprocess.run([
                "c++", "-std=c++11", "-O2", "-I", work / "Repetier",
                *flags, cpp, "-o", binary,
            ], check=True)
            print(profile, end=" ", flush=True)
            subprocess.run([binary], check=True)


if __name__ == "__main__":
    main()
