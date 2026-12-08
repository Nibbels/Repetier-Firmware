"""Task0043: real Z publication/settlement counterexamples.

Use the maintained Z-motion replay and its unchanged assertions first.
The added accessor and effect-site witness exist in a scratch source tree,
not in firmware. This is a fixed-context chronology experiment, not a
selected production gate, a physical force response or a timing proof.
"""
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-z-settle-") as directory:
        root = Path(directory)
        fw, ts = root / "Repetier", root / "tests"
        fw.mkdir()
        ts.mkdir()
        for source in firmware.iterdir():
            if source.name not in ("ZMotion.h", "BedMesh.cpp", "StrainGauge.h"):
                (fw / source.name).symlink_to(source, target_is_directory=source.is_dir())
        header = (firmware / "ZMotion.h").read_text(encoding="utf-8")
        anchor = "    bool correctionCleared() const {"
        header = replace_once(header, anchor,
            "    bool task0043CorrectionSettled() const { InterruptProtectedBlock lock; return correctionTarget_ == appliedCorrection_; }\n" + anchor)
        (fw / "ZMotion.h").write_text(header, encoding="utf-8")
        mesh = (firmware / "BedMesh.cpp").read_text(encoding="utf-8")
        anchor = "    Printer::zMotion.requestCorrection(result.zCorrectionSteps);"
        mesh = replace_once(mesh, anchor,
            anchor + "\n    task0043CmpPublication(Printer::zOffset.effectiveSteps());")
        (fw / "BedMesh.cpp").write_text(mesh, encoding="utf-8")
        for source in tests.iterdir():
            if source.name not in ("z-motion.cpp", "z-motion.py"):
                (ts / source.name).symlink_to(source, target_is_directory=source.is_dir())
        # Reuse the same ADC event candidate, device, block arithmetic
        # and existing simulated IRQ lock for the added joint replay.
        adc = runpy.run_path(str(tests / "task0043-adc-events.py"))
        gauge = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
        event_header, event_source = adc["candidate"](
            (firmware / "StrainGauge.h").read_text(encoding="utf-8"),
            gauge[gauge.index("namespace {"):])
        (fw / "StrainGauge.h").write_text(event_header, encoding="utf-8")
        (ts / "strain-gauge-firmware.inc").write_text(adc["instrument"](event_source), encoding="utf-8")
        device = (tests / "strain-gauge-device.h").read_text(encoding="utf-8")
        device = replace_once(device, "struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };\n", "")
        device += "\nvoid TwiTransfer::finishActive() { if(active_)active_->service(0); }\n"
        (ts / "z-adc-device.inc").write_text(device, encoding="utf-8")
        fresh = (tests / "task0043-fresh-window.cpp").read_text(encoding="utf-8")
        first = fresh.index("constexpr int cap=30, P=1500, allowance=500;")
        last = fresh.index("void controls() {", first)
        (ts / "fresh-block.inc").write_text(fresh[first:last].rstrip() + "\n", encoding="utf-8")
        case = (tests / "z-motion.cpp").read_text(encoding="utf-8")
        # Use the actual profile sink/interpolation in the added moving-mesh case.
        clear = mesh.index("void WorkingBedMesh::clearWorking() {")
        clear_end = mesh.index('\n#include "BedMeshGrid.h"', clear)
        (ts / "mesh-clear.inc").write_text(mesh[clear:clear_end], encoding="utf-8")
        case = replace_once(case, "struct { int32_t nominalStepsLocked(int) const { return 0; } } xyMotion;",
            "struct { int32_t x=0,y=0; int32_t nominalStepsLocked(int axis) const { return axis==X_AXIS?x:y; } } xyMotion;")
        case = replace_once(case, "bool bedMeshAvailable() { return Printer::meshAvailable; }",
            "#include \"task0043-mesh-lineage.inc\"\nstatic bool useLineageMesh=false;\nbool bedMeshAvailable() { return useLineageMesh?lineageMesh.available():Printer::meshAvailable; }")
        case = replace_once(case, "bool bedCalibrationReady() { return profileReady; }",
            "bool bedCalibrationReady() { return profileReady&&(!useLineageMesh||lineageMesh.profileReady()); }")
        case = replace_once(case, "int32_t bedMeshHighestZSteps() { return 100; }",
            "long bedMeshHighestZSteps() { return useLineageMesh?lineageMesh.highestZSteps():100; }")
        case = replace_once(case, "int16_t bedMeshLowestZSteps() { return 0; }",
            "int16_t bedMeshLowestZSteps() { return useLineageMesh?lineageMesh.lowestZSteps():0; }")
        case = replace_once(case, "static int32_t getZMeshShape(int32_t, int32_t) {",
            "static int32_t getZMeshShape(int32_t x, int32_t y) {\n    if(useLineageMesh)return lineageMesh.shapeCorrectionAt(x,y);")
        case = replace_once(case, '#include "z-motion-firmware.inc"',
            'void task0043CmpPublication(int32_t offset);\n#include "z-motion-firmware.inc"')
        case = replace_once(case, "int main() {",
            '#include "task0043-z-settle.inc"\n#include "task0043-mesh-case.inc"\n#include "task0043-mesh-tracking.inc"\n#include "task0043-mesh-expiry.inc"\n#include "task0043-z-adc.inc"\n\nint main() {')
        case = replace_once(case, "    correctionWaits();\n    scanTravel();\n}",
            "    correctionWaits();\n    scanTravel();\n    task0043Settlement();\n    task0043MeshLineage();\n    task0043TrackingEnvelope();\n    task0043PublicationExpiry();\n    task0043ZAdc();\n}")
        (ts / "z-motion.cpp").write_text(case, encoding="utf-8")
        (ts / "z-motion.py").write_text(
            (tests / "z-motion.py").read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.run([sys.executable, str(ts / "z-motion.py")], check=True)


if __name__ == "__main__":
    main()
