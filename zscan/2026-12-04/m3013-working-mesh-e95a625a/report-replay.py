"""Run the active M3013 handler against the repository's mesh and EEPROM fixture."""
from pathlib import Path
import subprocess, sys, tempfile
src=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as d:
 root=Path(d); (root/'Repetier').symlink_to(src/'Repetier'); tests=root/'tests'; tests.mkdir()
 s=(src/'tests/bed-mesh.py').read_text().replace('commands.index("void adjustBedMesh(")','commands.index("void reportBedMesh(")')
 (tests/'bed-mesh.py').write_text(s)
 t=(src/'tests/bed-mesh.cpp').read_text()
 t=t.replace('void disableCMPnow(bool wait) { assert(wait); }','bool cmp=false; void disableCMPnow(bool wait) { assert(wait); cmp=false; }')
 t=t.replace('struct GCode {','const char *ui_text_z_compensation="cmp", *ui_text_invalid_mesh="invalid";\nvoid showError(void*,void*){}\nstruct GCode {\n    enum { P=0 }; bool hasP() const {return false;}')
 t=t.replace('int main() {','''void WorkingBedMesh::report(char) const {}
int main() {
    storeMesh(2,2);
    assert(workingMesh.reload());
    assert(workingMesh.saveSlot(2));
    GCode shift{-0.1f,0,true,false,false};
    GCodeCommands::Calibration::adjustBedMesh(&shift);
    assert(workingMesh.hasUnsavedChanges());
    const short dirtyDepth=workingMesh.entry(2,2);
    GCode reportCurrent{0,0,false,false,false};
    Printer::cmp=true;
    GCodeCommands::Calibration::reportBedMesh(&reportCurrent);
    assert(workingMesh.hasUnsavedChanges() && workingMesh.entry(2,2)==dirtyDepth && Printer::cmp);
    GCode reportOther{0,2,false,false,false};
    const unsigned previous=writes;
    GCodeCommands::Calibration::reportBedMesh(&reportOther);
    assert(workingMesh.activeSlot()==1 && !workingMesh.hasUnsavedChanges() && workingMesh.entry(2,2)!=dirtyDepth && !Printer::cmp && writes>previous);
    scanning=true;
    workingMesh.beginScanGrid();
    workingMesh.recordScanPoint(2,2,22,777);
    assert(!workingMesh.available() && workingMesh.entry(2,2)==777);
    GCodeCommands::Calibration::reportBedMesh(&reportCurrent);
    assert(scanning && workingMesh.available() && workingMesh.entry(2,2)!=777);
    puts("M3013 current/foreign and active panel-scan partial grid effects reproduced.");
    return 0;''')
 (tests/'bed-mesh.cpp').write_text(t)
 subprocess.run([sys.executable,str(tests/'bed-mesh.py')],check=True)
