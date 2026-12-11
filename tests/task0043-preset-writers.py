"""Installed settings writers revoke the actual observation authority.

The optional automatic-P writer experiment is preserved at fb4244c8/e52c0d7.
There is no generated controller, AutoStart or activation queue here. Actual
panel/menu/store/decode source executes with supplied durable-write outcomes.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review Task0043 writer anchor {old!r}")
    return source.replace(old, new, 1)


def settings_fragments(fw):
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    return {
        "actions.inc": section(read("UiActions.cpp"), "void UIDisplay::senseOffsetUpAction()", "void UIDisplay::zOffsetPlusAction()"),
        "menu.inc": section(read("UiSettings.cpp"), "    case UI_ACTION_SENSEOFFSET_DIGITS: {", "\n\n    }\n}"),
        "persist.inc": section(read("EepromZoneRuntime.cpp"), "void EEPROM::storeSenseOffsetSettings(", "\nbool EEPROM::storePressureLimits("),
        "load.inc": section(read("EepromZoneLive.cpp").split("bool LiveSettings::applyBlock(", 1)[1], "    case SenseOffset: {", "    case Pressure: {"),
    }


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    # Partial retirement must fail; reserved record bytes are separately
    # checked by standard-selection and do not restore a callable setting.
    for name in ("UiActions.cpp", "UiSettings.cpp", "Ui.h", "Eeprom.h", "EepromZoneRuntime.cpp"):
        source = (fw / name).read_text()
        assert "UI_ACTION_SENSEOFFSET_AUTOSTART" not in source, name
        assert "storeSenseAutoStart(" not in source, name
    with TemporaryDirectory(prefix="rfx-task0043-preset-writers-") as temp:
        build = Path(temp)
        for name, content in settings_fragments(fw).items():
            (build / name).write_text(content, encoding="utf-8")
        exe = build / "writers"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), str(tests / "task0043-preset-writers.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
