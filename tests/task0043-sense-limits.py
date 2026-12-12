"""Task0043: installed selection limits, panel/menu and saved-pair writers.

Compile actual source fragments without a controller/command overlay. The
persistence result is supplied; full record storage/load and retired-M3909
wire admission remain covered by their maintained independent runners.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    fragments = {
        "validation.inc": section((fw / "EepromZoneValidation.h").read_text(),
                                  "    case SenseOffset:", "    case Pressure:"),
        "menu.inc": section((fw / "UiSettings.cpp").read_text(),
                            "    case UI_ACTION_SENSEOFFSET_DIGITS: {", "\n\n    }\n}"),
        "actions.inc": section((fw / "UiActions.cpp").read_text(),
                               "void UIDisplay::senseOffsetUpAction()", "void UIDisplay::zOffsetPlusAction()"),
        "store.inc": section((fw / "EepromZoneRuntime.cpp").read_text(),
                             "void EEPROM::storeSenseOffsetSettings(", "bool EEPROM::storePressureLimits("),
    }
    with TemporaryDirectory(prefix="rfx-task0043-sense-limits-") as directory:
        build = Path(directory)
        for name, content in fragments.items():
            (build / name).write_text(content, encoding="utf-8")
        exe = build / "sense-limits"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-sense-limits.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
