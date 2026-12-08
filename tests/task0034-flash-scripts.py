#!/usr/bin/env python3
"""The retired interpreter must not reappear beside the completion owner."""
from pathlib import Path
import re
root=Path(__file__).resolve().parents[1]/"Repetier"
for board in ("RF1000","RF2000"):
    source=(root/(board+".h")).read_text()
    assert not re.search(r"#define\s+(?:UN)?MOUNT_FILAMENT_SCRIPT_HARD\b",source)
obsolete=re.compile(r"\b(?:flashScriptRunning|flashScriptActive|executeOutputProgram|runOutputProgram|internalAxisMove|finishInternalStep|internalProgramAdmitted|queueInternalAxisMove|outputObject)\b")
for path in root.rglob("*"):
    if path.suffix not in (".h",".cpp",".ino",".c"):continue
    for hit in obsolete.finditer(path.read_text()):
        raise AssertionError((path,hit.group()))
dispatch=(root/"GCodeCommands.cpp").read_text()
ui=(root/"UiActions.cpp").read_text()
job=(root/"PrintJob.cpp").read_text()
assert "case 3079: return Printer::printJob.finishAndPresent();" in dispatch
assert "Printer::printJob.requestPresentation()" in ui
assert job.count("void PrintJob::presentObject(")==1
# Actual lifecycle, E/XYZ admission, receiver and motor endpoint oracles
# replace the old eight-op script replay. This inventory is not those tests.
print("Retired output/filament interpreters absent; common completion owner retained")
