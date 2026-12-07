"""Task0043/CU-060: compare actual boundary consumers with a test-only fix.

No production files changed; remove this generated-candidate comparator when
its intended endpoint regression is migrated to the shared shipping tests.
EEPROM field decoding/commit and queue dispatch are host fixtures here.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

POLICY = '''// Single persisted domain; zero has separate activation semantics.
namespace SenseOffsetSettings {
constexpr int16_t maximumDigits = EMERGENCY_PAUSE_DIGITS_MAX;
constexpr int16_t minimumMicrometers = 1;
constexpr int16_t maximumMicrometers = 300;
constexpr bool validStoredDigits(int32_t value) {
    return value >= 0 && value <= maximumDigits;
}
constexpr bool validMicrometers(int32_t value) {
    return value >= minimumMicrometers && value <= maximumMicrometers;
}
}
'''


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review SenseOffset limits anchor {old!r}")
    return source.replace(old, new, 1)


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    header = (fw / "SenseOffsetControl.h").read_text(encoding="utf-8")
    command = section((fw / "GCodeMotion.cpp").read_text(encoding="utf-8"),
                      "void setSenseOffsetParameters(", "\nvoid setDigitFlowParameters(")
    validation = section((fw / "EepromZoneValidation.h").read_text(encoding="utf-8"),
                         "    case SenseOffset:", "    case Pressure:")
    menu = section((fw / "UiSettings.cpp").read_text(encoding="utf-8"),
                   "    case UI_ACTION_SENSEOFFSET_DIGITS: {", "\n\n    }\n}")
    candidate_header = replace_once(header,"// First-layer pressure learning.",
                                    POLICY+"\n// First-layer pressure learning.")
    candidate_header = replace_once(candidate_header,
        "storedDigits_ > 0 && storedDigits_ < EMERGENCY_PAUSE_DIGITS_MAX",
        "storedDigits_ > 0 && SenseOffsetSettings::validStoredDigits(storedDigits_)")
    candidate_header = replace_once(candidate_header,
        "storedMicrometers_ > 0 && storedMicrometers_ < 300",
        "SenseOffsetSettings::validMicrometers(storedMicrometers_)")
    candidate_command = replace_once(command,
        "pCommand->P >= 0 && pCommand->P < EMERGENCY_PAUSE_DIGITS_MAX",
        "SenseOffsetSettings::validStoredDigits(pCommand->P)")
    candidate_command = replace_once(candidate_command,
        "pCommand->S > 0 && pCommand->S <= 300",
        "SenseOffsetSettings::validMicrometers(pCommand->S)")
    candidate_validation = replace_once(validation,
        "rangeU16(d.u16(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX),1,300)",
        "SenseOffsetSettings::validMicrometers(d.u16(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX))")
    candidate_validation = replace_once(candidate_validation,
        "d.u16(Field::F_RF_MOD_SENSEOFFSET_DIGITS)<=EMERGENCY_PAUSE_DIGITS_MAX",
        "SenseOffsetSettings::validStoredDigits(d.u16(Field::F_RF_MOD_SENSEOFFSET_DIGITS))")
    candidate_menu = replace_once(menu, "100, 500, EMERGENCY_PAUSE_DIGITS_MAX)",
                                  "100, 500, SenseOffsetSettings::maximumDigits)")
    candidate_menu = replace_once(candidate_menu, "10, 10, 300)",
                                  "10, 10, SenseOffsetSettings::maximumMicrometers)")
    with TemporaryDirectory(prefix="rfx-task0043-sense-limits-") as directory:
        for index, sources in enumerate([(header,command,validation,menu),
                (candidate_header,candidate_command,candidate_validation,candidate_menu)]):
            build=Path(directory)/str(index); build.mkdir()
            for name, content in zip(("SenseOffsetControl.h","command.inc","validation.inc","menu.inc"),sources):
                (build/name).write_text(content,encoding="utf-8")
            exe=build/"sense-limits"
            subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror",
                "-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(build),"-I",str(fw),
                *(["-DLIMIT_CANDIDATE"] if index else []),str(tests/"task0043-sense-limits.cpp"),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True,timeout=30)


if __name__ == "__main__":
    main()
