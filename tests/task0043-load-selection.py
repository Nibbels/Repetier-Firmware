"""Task0043: full-load selection boundary versus partial publication.

Reuse the actual thermal EEPROM fixture and single-P selection comparison.
Session transport, other blocks and late owner events remain supplied.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    standard = runpy.run_path(str(tests / "task0043-standard-selection.py"))
    once = runpy.run_path(str(tests / "task0043-selection-epoch.py"))
    replace, section = shared["replace"], shared["section"]
    header = once["once_per_epoch"](standard["single_threshold_header"](
        (fw / "SenseOffsetControl.h").read_text(), shared), replace)
    # Reuse the existing fixture builder without running its compiler again.
    source = tests / "thermal-emergency-eeprom.py"
    marker, script = "\nwith tempfile.TemporaryDirectory() as d:", source.read_text()
    assert script.count(marker) == 1
    env = {"__file__": str(source)}
    exec(compile(script.split(marker)[0], str(source), "exec"), env)
    pre, actual, original = (env[key] for key in ("pre", "actual", "main"))
    live = (fw / "EepromZoneLive.cpp").read_text()
    decode = section(live.split("bool LiveSettings::applyBlock(", 1)[1],
                     "    case SenseOffset: {", "    case Pressure: {")
    decode = replace(decode, "        Printer::senseOffsetControl.setMaxMicrometers(limit);Printer::senseOffsetControl.setAutoStart(d.u8(Field::F_RF_MOD_SENSEOFFSET_AUTOSTART));\n", "")
    projection = (tests / "eeprom-storage.cpp").read_text(encoding="utf-8")
    encode = section(projection, "    case SenseOffset: {", "    case Pressure: {")
    encode = replace(encode, "Printer::senseOffsetControl.autoStart()", "0")
    pre = replace(pre, "struct LiveSettings{", '#include "selection-fixture.inc"\nstruct LiveSettings{')
    pre = replace(pre, "++applied;return true;}", "++applied;return id!=EepromZones::SenseOffset || decodeSelection(data,n);}")
    pre = replace(pre, "bool applyBlock(uint8_t,const uint8_t*,uint8_t,uint32_t)", "bool applyBlock(uint8_t id,const uint8_t* data,uint8_t n,uint32_t)")
    pre = replace(pre, "            const uint8_t data=0;\n            if(!consumer(id,&data,1,s.alerts))return Result::Invalid;",
                  "            if(storageFailureAt==id)return Result::TransportFault;\n"
                  "            uint8_t data[EepromZones::MaxPayload]{};uint8_t n=1;\n"
                  "            if(id==EepromZones::SenseOffset)n=encodeSelection(data);\n"
                  "            if(!consumer(id,data,n,s.alerts))return Result::Invalid;")
    motion = section(live, "void LiveSettings::finishMotion() {", "\n}\n}")
    motion = replace(motion, "void LiveSettings::finishMotion() {", "void finishMotion(){assert(!terminal&&!outputsAdmitted);")
    pre = replace(pre, "void finishMotion(){assert(!terminal&&!outputsAdmitted);++motionFinished;faultPoint();}",
                  motion + "\n        ++motionFinished;faultPoint();\n    }")
    actual = replace(actual, "    loaded=true;\n    outputsAdmitted=!(pending&OrdinaryAlerts) && !Printer::blockAll;", """    {
        InterruptProtectedBlock lock;
        if (Printer::blockAll || Printer::printJob.emergencyLocked()) return false;
        resetSelectionAtLoadLocked();
        loaded=true;
        outputsAdmitted=!(pending&OrdinaryAlerts) && !Printer::blockAll;
    }""")
    # Supply a fault immediately before the final locked publication. This
    # is a defensive control, not a claim that the actual GPIO code pumps.
    actual = replace(actual, "    {\n        InterruptProtectedBlock lock;\n        if (Printer::blockAll || Printer::printJob.emergencyLocked()) return false;",
                     "    injectLateLoadBoundary();\n    {\n        InterruptProtectedBlock lock;\n        if (Printer::blockAll || Printer::printJob.emergencyLocked()) return false;")
    original = replace(original, "    resetWithAlerts=alerts;heatedBedController.cutoff=100;parkResets=0;lateReportFault=transitionActive=false;",
                       "    resetWithAlerts=alerts;heatedBedController.cutoff=100;parkResets=0;lateReportFault=transitionActive=false;\n    seedSelection();")
    original = replace(original, "int main(){", "static void originalThermalUnwind(){")
    with TemporaryDirectory(prefix="rfx-task0043-load-selection-") as temp:
        build = Path(temp)
        (build / "SenseOffsetControl.h").write_text(header, encoding="utf-8")
        (build / "selection-decode.inc").write_text(decode, encoding="utf-8")
        (build / "selection-encode.inc").write_text(encode, encoding="utf-8")
        (build / "selection-fixture.inc").write_text((tests / "task0043-load-selection.inc").read_text(), encoding="utf-8")
        cpp = build / "load.cpp"
        cpp.write_text(pre + actual + original + '\n#include "' + str(tests / "task0043-load-selection-cases.inc") + '"\n', encoding="utf-8")
        exe = build / "load"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
