"""Reproduce the panel/G-code Z-offset admission difference in b168c1a5's host replay."""

from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Fixture changed at {old!r}; review the overlay.")
    return text.replace(old, new)


root = Path(sys.argv[1]).resolve()
tests = root / "tests"
firmware = root / "Repetier"
homing = (firmware / "Homing.cpp").read_text()
guard = re.search(
    r"bool Printer::homeAxis\(bool xaxis, bool yaxis, bool zaxis\)\s*\{\s*"
    r"(if\s*\(\s*!EEPROM::settingsReady\(\)\s*\)\s*return false;)",
    homing,
)
if not guard:
    raise ValueError("Review the current homeAxis admission contract.")
panel = (firmware / "UiActions.cpp").read_text()
assert "startZOScan();" in panel.split("case UI_ACTION_RF_DO_MHIER_BED_SCAN:", 1)[1].split("break;", 1)[0]

with TemporaryDirectory(prefix="rfx-panel-settings-") as directory:
    overlay = Path(directory)
    (overlay / "Repetier").symlink_to(firmware)
    fixture_dir = overlay / "tests"
    fixture_dir.mkdir()
    for header in tests.glob("*.h"):
        (fixture_dir / header.name).symlink_to(header)
    fixture = (tests / "z-offset-scan.cpp").read_text()
    fixture = once(fixture, '#include "ScanSettings.h"',
                   'namespace EEPROM { bool settingsReady(); }\n#include "ScanSettings.h"')
    fixture = once(fixture, "bool settingsReady(){return true;}", "bool settingsReady(){return false;}")
    fixture = once(
        fixture, "bool homeAxis(bool x, bool y, bool z) {",
        "unsigned homeCalls = 0;\nbool homeAxis(bool x, bool y, bool z) {\n"
        "    ++homeCalls;\n    " + guard[1],
    )
    selection = "    workingMesh.selectSlot(1);\n"
    scenario = '''
    if (!std::strcmp(argv[1], "review-settings")) {
        GCode command;
        GCodeCommands::Calibration::configureZOffsetScan(&command);
        assert(!isAnyScanRunning());
        startZOScan();
        assert(isAnyScanRunning());
        for (int i = 0; i < 100; ++i) {
            handleScanWorkTasks(true);
            assert(isAnyScanRunning());
        }
        assert(!homedZ && negativeMoves == 0 && !eMotorPowered && Printer::homeCalls > 0);
        std::printf("G-code refused; panel active after 100 service ticks; "
                    "home calls %u; completed Z homes %u; negative moves %u; "
                    "extruder enable fixture %s.\\n", Printer::homeCalls, unsigned(homedZ),
                    negativeMoves, eMotorPowered ? "on" : "off");
        return 0;
    }
'''
    fixture = once(fixture, selection, selection + scenario)
    (fixture_dir / "z-offset-scan.cpp").write_text(fixture)
    # Use the repository's own source extraction, flags, and fixture setup.
    # Only replace the scenarios *after* the unmodified harness compile step.
    driver = (tests / "z-offset-scan.py").read_text()
    compile_line = "        subprocess.run([*compile_replay, str(executable)], check=True)"
    assert driver.count(compile_line) == 1
    driver = driver[:driver.index(compile_line) + len(compile_line)]
    driver += '\n        subprocess.run([str(executable), "review-settings"], check=True)\n\nmain()\n'
    script = fixture_dir / "z-offset-scan.py"
    script.write_text(driver)
    subprocess.run([sys.executable, str(script)], check=True)
