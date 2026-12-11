"""Replay standard profile owner, menu edits, labels and heater requests."""

import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first + len(start))]


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    settings = (firmware / "UiSettings.cpp").read_text(encoding="utf-8")
    actions = (firmware / "UiActions.cpp").read_text(encoding="utf-8")
    formatting = (firmware / "UiFormatting.cpp").read_text(encoding="utf-8")
    menu = (firmware / "UiMenu.h").read_text(encoding="utf-8")
    definitions = "\n".join((firmware / name).read_text(encoding="utf-8")
                            for name in ("Configuration.h", "Ui.h", "UiLang.h"))
    with TemporaryDirectory(prefix="rfx-preheat-") as directory:
        build = Path(directory)
        (build / "preheat-settings.inc").write_text("\n".join(re.findall(
            r"^#define UI_TEXT_PREHEAT_\w+\s+[^\n]+|^constexpr int UI_ACTION_PREHEAT_\w+ = \d+;",
            definitions, re.M)), encoding="utf-8")
        owner = (firmware / "PreheatProfiles.cpp").read_text(encoding="utf-8")
        runtime = (firmware / "EepromZoneRuntime.cpp").read_text(encoding="utf-8")
        (build / "preheat-firmware.inc").write_text(
            owner[owner.index("bool PreheatProfiles::readStored("):]
            + section(runtime, "void EEPROM::storePreheatProfiles()", "void EEPROM::meshTransferFault("),
            encoding="utf-8")
        (build / "preheat-panel.inc").write_text(
            "void edit(int action, int8_t increment) { switch (action) {\n"
            + section(settings, "    case UI_ACTION_PREHEAT_A_BED:", "    case UI_ACTION_FANSPEED:")
            + "} }\nvoid activate(int action) { switch (action) {\n"
            + section(actions, "    case UI_ACTION_PREHEAT_A:\n", "    case UI_ACTION_COOLDOWN:")
            + "} }\nvoid renderField(char c1, char c2) { switch (c1) {\n"
            + section(formatting, "        case 'v':", "        case 'a':")
            + "} }\n#define UI_MENU_ACTIONCOMMAND_FILTER(name, text, action, filter, nofilter) constexpr char name[] = text;\n"
            + section(menu, '#if UI_COLS <= 16\nUI_MENU_ACTIONCOMMAND_FILTER(ui_menu_quick_preheat_a', "UI_MENU_ACTIONCOMMAND_FILTER(ui_menu_quick_cooldown"),
            encoding="utf-8")
        # Change only profile cutoffs; preserve every actual board PID default.
        # The real BoardConfiguration resolves fitted profiles before PreheatProfiles.
        profile_header = build / "hotend-profile.inc"
        profile_header.write_text(r'''#include "Configuration.h"
#if MOTHERBOARD == DEVICE_TYPE_RF1000
#include "RF1000.h"
#else
#include "RF2000.h"
#endif
constexpr HotendProfile withTestCutoff(HotendProfile p, uint16_t cutoff) {
    return {cutoff,p.pidDriveMax,p.pidDriveMin,p.pidPGain,p.pidIGain,p.pidDGain,p.pidMax};
}
constexpr HotendProfile testHotend0=withTestCutoff(DEFAULT_HOTEND_PROFILE,TEST_CUTOFF_0);
constexpr HotendProfile testHotend1=withTestCutoff(DEFAULT_HOTEND_PROFILE,TEST_CUTOFF_1);
#define EXT0_HOTEND_PROFILE testHotend0
#define EXT1_HOTEND_PROFILE testHotend1
''', encoding="utf-8")
        # Retain all former geometry/tool combinations. Mixed orderings expose
        # an accidental E0-only rule; a lower absent E1 must not restrict E0.
        profiles = ((1,275,275,270),(2,275,275,270),(2,245,275,240),
                    (2,275,245,240),(1,275,245,270),(2,290,290,285))
        for columns in (16,20):
            for extruders, cutoff0, cutoff1, expected in profiles:
                executable = build / "preheat"
                board = "DEVICE_TYPE_RF1000" if columns==16 else "DEVICE_TYPE_RF2000"
                subprocess.run([
                    os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(build), "-I", str(firmware), f"-DUI_COLS={columns}",
                    "-D__AVR_ATmega2560__=1", f"-DMOTHERBOARD={board}",
                    f"-DNUM_EXTRUDER={extruders}", f"-DTEST_CUTOFF_0={cutoff0}",
                    f"-DTEST_CUTOFF_1={cutoff1}", f"-DEXPECTED_PREHEAT_MAX={expected}",
                    "-include", str(profile_header), str(tests / "preheat-profiles.cpp"),
                    "-o", str(executable),
                ], check=True)
                subprocess.run([str(executable)], check=True, timeout=10)
                print(f"Preheat profile replay passed at {columns} columns, {extruders} tools, "
                      f"cutoffs {cutoff0}/{cutoff1}, shared target {expected}", flush=True)


if __name__ == "__main__":
    main()
