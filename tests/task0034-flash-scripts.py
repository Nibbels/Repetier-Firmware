#!/usr/bin/env python3
"""Keep the surviving output-program ownership contract, no filament script."""
from pathlib import Path
import re
root=Path(__file__).resolve().parents[1]/"Repetier"
for board in ("RF1000","RF2000"):
    source=(root/(board+".h")).read_text()
    assert not re.search(r"#define\s+(?:UN)?MOUNT_FILAMENT_SCRIPT_HARD\b",source)
source=(root/"GCodeInput.cpp").read_text()
assert "if (flashScriptRunning || !internalProgramAdmitted())" in source
assert "flashScriptRunning = true;" in source
assert "const bool finished = runOutputProgram();" in source
assert "flashScriptRunning = false;" in source
assert "internalAxisMove(E_AXIS, -float(SCRIPT_RETRACT_MM), 0);" in source
assert "GCodeInput::runOutputProgram()" in source
assert "GCodeInput::executeOutputProgram()" in source
print("Surviving output program contract PASS; actual execution replay in serial-protocol")
