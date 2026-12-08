#!/usr/bin/env python3
"""Owner retirement: no automatic filament service may remain in firmware."""
from pathlib import Path
import re
root=Path(__file__).resolve().parents[1]/"Repetier"
pattern=re.compile(
    r"\bcase\s+391[34]\s*:|\b(?:prepareFilamentProgram|(?:load|unload)Filament(?:Prepared|WithParameters)?|"
    r"(?:execute|run)(?:Soft|Hard)Filament|(?:begin|finish)FilamentService|FilamentService|checkAbortKeys|"
    r"UI_(?:ACTION|TEXT)_(?:UN)?MOUNT_FILAMENT(?:_SOFT|_HARD)?|"
    r"UI_SET_EXTRUDER_(?:TEMP_MOUNT|MIN_TEMP_UNMOUNT|MAX_TEMP_UNMOUNT)|"
    r"UI_MENU_(?:LOAD|UNLOAD|EXTRUDER_MOUNT_COND)|ui_(?:sub)?menu_extruder_(?:un)?mount\w*)\b")
for path in root.rglob("*"):
    if path.suffix not in (".cpp",".h",".ino",".c"):continue
    for hit in pattern.finditer(path.read_text()):
        raise AssertionError((path,hit.group()))
# Positive checks: manual E, editable preheat, M3912, normal thermal
# commands, the common completion owner and terminal job admission.
dispatch=(root/"GCodeCommands.cpp").read_text()
for anchor in ("case 3912:", "case 3079:", "case 104:", "case 109:", "case 3075:"):
    assert anchor in dispatch
menu=(root/"UiMenu.h").read_text()
for anchor in ("&ui_menu_ext_maintenance","&ui_menu_quick_preheat_a","&ui_menu_quick_preheat_b","&ui_menu_quick_cooldown"):
    assert anchor in menu
# Panel keys go through the two owners. An edit field or shortcut must not
# publish motion directly, including a move with a zero XYZ and nonzero E.
for path in root.glob("Ui*.cpp"):
    assert not re.search(r"\b(?:queueRelative\w*Coordinates|offsetRelativeStepsCoordinates|queueCartesianMove|prepareDirectMove)\s*\(", path.read_text()), path
actions=(root/"UiActions.cpp").read_text()
assert actions.count("Printer::pause.extrudeManually(")==1
assert (root/"Ui.cpp").read_text().count("Printer::startPanelJog(")==1
job=(root/"PrintJob.h").read_text()
assert "bool beginThermalEmergency()" in job and "bool beginStop(" in job
assert "void finishAndPresent()" in job and "bool requestPresentation()" in job
print("Automatic filament programs absent; retained print, preheat, jog and output entries present")
