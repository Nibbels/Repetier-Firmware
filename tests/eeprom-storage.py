#!/usr/bin/env python3
"""Exercise the standard zoned storage, real owners and microstep admission."""
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"


def check_retired_hal_accessors():
    # Keep typed persistence behind the zoned transaction owner, including
    # host fixtures and current source-extraction/analysis tools.
    retired = re.compile(r"\bepr(?:Set|Get)(?:Int16|Int32|Float)\b")
    matches = []
    for directory in (FW, ROOT / "tests", ROOT / "tools"):
        for path in sorted(directory.rglob("*")):
            if path.suffix not in (".h", ".hpp", ".c", ".cpp", ".ino", ".inc", ".py", ".S", ".js", ".cjs"):
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if retired.search(line):
                    matches.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert not matches, "Retired raw HAL EEPROM accessors:\n" + "\n".join(matches)
    print("Retired typed HAL EEPROM accessors: no maintained source references", flush=True)


def check_retired_z_scale():
    # A full maintained-tree token audit, not a grep over selected callers.
    # Historical detached evidence is outside these directories.
    retired = re.compile(
        r"\b(?:ZMode|[zZ]DisplayMode|restoreZDisplayMode|toggleZDisplayMode|storeZDisplayMode|"
        r"Z_VALUE_MODE_\w+|DEFAULT_Z_SCALE_MODE|UI_ACTION_ZMODE|UI_TEXT_Z_MODE\w*|"
        r"ui_menu_z_mode|ui_text_z_mode_\w+|currentZPositionMM|tEPRZMode|F_RF_Z_MODE|"
        r"ReservedPanelModes|ReservedPanelOptions)\b|%zm"
    )
    matches = []
    for directory in (FW, ROOT / "tests", ROOT / "tools"):
        for path in sorted(directory.rglob("*")):
            if path == pathlib.Path(__file__).resolve() or path.suffix not in (".h", ".hpp", ".c", ".cpp", ".ino", ".inc", ".py", ".S", ".js", ".cjs"):
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if retired.search(line):
                    matches.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert not matches, "Retired Z-scale references:\n" + "\n".join(matches)
    print("Retired Z scale: no maintained source references", flush=True)


def main():
    check_retired_hal_accessors()
    check_retired_z_scale()
    preheat = (FW / "PreheatProfiles.cpp").read_text(encoding="utf-8")
    hal = (FW / "HAL.h").read_text(encoding="utf-8")
    ui = (FW / "UiSettings.cpp").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="eeprom-storage-") as temp:
        work = pathlib.Path(temp)
        extruder = (FW / "Extruder.h").read_text(encoding="utf-8")
        (work / "tool-offsets.inc").write_text(
            extruder[extruder.index("class ToolOffsets {"):extruder.index("class Extruder;")], encoding="utf-8")
        owner = preheat[preheat.index("bool PreheatProfiles::readStored("):]
        (work / "preheat-owner.inc").write_text(owner, encoding="utf-8")
        fan = (FW / "HAL.cpp").read_text(encoding="utf-8")
        settings = fan[fan.index("static uint8_t scaledPartFanDuty("):fan.index("/**\nThis timer is called")]
        tick = fan[fan.index("    const uint8_t fanDuty = requestedDuty[partFanChannel]"):fan.index("    /**\n    END PART FAN SPEED CONTROL")]
        (work / "part-fan.inc").write_text(settings.replace("void HAL::", "void "), encoding="utf-8")
        (work / "part-fan-tick.inc").write_text(tick, encoding="utf-8")
        commands = (FW / "Commands.cpp").read_text(encoding="utf-8")
        command = commands[commands.index("void Commands::setFanSpeed("):commands.index("void Commands::emergencyStop()")]
        (work / "part-fan-command.inc").write_text(command.replace("void Commands::", "void "), encoding="utf-8")
        thermal = (FW / "GCodeThermal.cpp").read_text(encoding="utf-8")
        (work / "part-fan-gcode.inc").write_text(thermal[thermal.index("void startPartFan("):thermal.index("void waitForHotend(")], encoding="utf-8")
        printer_header = (FW / "Printer.h").read_text(encoding="utf-8")
        (work / "axis-calibration.inc").write_text(
            printer_header[printer_header.index("    static float stepsPerMm("):printer_header.index("    static float mmPerStep(")],
            encoding="utf-8")
        live = (FW / "EepromZoneLive.cpp").read_text(encoding="utf-8")
        (work / "live-settings.inc").write_text(live.replace('#include "Repetier.h"\n', "", 1).replace('#include "StepExecutor.h"\n', "", 1), encoding="utf-8")
        lighting_start = live.index("    case Ports:\n")
        (work / "lighting-apply.inc").write_text(
            live[lighting_start:live.index("    case PartFan:\n", lighting_start)], encoding="utf-8")
        sense_start = live.index("    case SenseOffset: {\n")
        (work / "sense-offset-apply.inc").write_text(
            live[sense_start:live.index("    case Pressure: {\n", sense_start)], encoding="utf-8")
        runtime = (FW / "EepromZoneRuntime.cpp").read_text(encoding="utf-8")
        def section(first, last):
            start = runtime.index(first)
            return runtime[start:runtime.index(last, start)]
        printer = (FW / "Printer.cpp").read_text(encoding="utf-8")
        start = printer.index("void Printer::beginSenseOffsetSelection()")
        selection = printer[start:printer.index("void Printer::loseSenseOffsetReferenceLocked()", start)]
        (work / "runtime-menu.inc").write_text(
            selection + section("Field at(", "bool saveLive(")
            + section("void reportRecovery()", "bool readBlockChecked(")
            + section("bool driveOnly(", "const char zonePreheatABed")
            + section("bool EEPROM::settingsReady()", "void EEPROM::init()")
            + section("bool EEPROM::restoreEEPROMSettingsFromConfiguration()", "void EEPROM::writeSettings()")
            + section("bool EEPROM::update(", "bool EEPROM::storePidCalibration(")
            + section("bool EEPROM::storePressureLimits(", "bool EEPROM::storeMicrostepConfiguration(")
            + section("void EEPROM::storePortMode(", "void EEPROM::storeScanPoint("),
            encoding="utf-8")
        for tools in (1, 2):
            zone_exe = work / "zones"
            subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            f"-DNUM_EXTRUDER={tools}", "-I", str(FW),
                            str(ROOT / "tests" / "eeprom-zones.cpp"),
                            "-o", str(zone_exe)], check=True)
            subprocess.run([str(zone_exe)], check=True)
        setters = hal[hal.index("    static inline void eprSetByte("):hal.index("    // Faster version of InterruptProtectedBlock.")]
        (work / "hal-eeprom.inc").write_text(setters, encoding="utf-8")
        # Replay the production helper itself after splitting its stack lifetime
        # from the common settings dispatcher. Keep the fixture's class context.
        start = ui.index("void UIDisplay::changeMicrostepSetting(")
        end = ui.index("\n__attribute__((noinline)) void UIDisplay::changeMotionSetting", start)
        micro = ui[start:end].replace("UIDisplay::changeMicrostepSetting", "edit", 1)
        (work / "microstep-ui.inc").write_text(micro, encoding="utf-8")
        # Extract the real grouped feedrate cases, not a copied policy.
        motion = ui[ui.index("void UIDisplay::changeMotionSetting("):ui.index("void UIDisplay::changeExtruderSetting(")]
        start = motion.index("    case UI_ACTION_HOMING_FEEDRATE_X:")
        end = motion.index("\n    }\n}", start)
        (work / "feedrate-ui.inc").write_text(motion[start:end], encoding="utf-8")
        persist = section("bool EEPROM::storeMicrostepConfiguration(", "void EEPROM::storeCaseLight(")
        (work / "microstep-persist.inc").write_text(persist, encoding="utf-8")
        for tools in (1, 2):
            exe = work / "write-paths"
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra",
                            "-Wno-int-to-pointer-cast", "-I", str(FW), "-I", str(work),
                            f"-DNUM_EXTRUDER={tools}", str(ROOT / "tests" / "eeprom-write-paths.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
        profile_header = work / "hotend-profile.inc"
        profile_header.write_text(r'''#include "Configuration.h"
#if MOTHERBOARD == DEVICE_TYPE_RF1000
#include "RF1000.h"
#else
#include "RF2000.h"
#endif
constexpr HotendProfile withTestCutoff(HotendProfile p, uint16_t cutoff) {
    return {cutoff,p.pidDriveMax,p.pidDriveMin,p.pidPGain,p.pidIGain,p.pidDGain,p.pidMax};
}
constexpr HotendProfile testHotend0=withTestCutoff(DEFAULT_HOTEND_PROFILE,TEST_CUTOFF_0);
constexpr HotendProfile testHotend1=withTestCutoff(DEFAULT_HOTEND_PROFILE,TEST_CUTOFF_1);
#define EXT0_HOTEND_PROFILE testHotend0
#define EXT1_HOTEND_PROFILE testHotend1
''', encoding="utf-8")
        cases=[(model,None) for model in ('RF1000','RF2000','RF2000v2','RF2000-X44')]
        cases += [('RF2000',(245,275,240)),('RF2000',(275,245,240)),
                  ('RF2000-X44',(275,245,270)),('RF2000',(290,290,285))]
        for model, cutoffs in cases:
            flags = ["-DMOTHERBOARD=DEVICE_TYPE_" + model.split("-")[0]]
            if model.endswith("-X44"):
                flags += ["-DNUM_EXTRUDER=1"]
            if cutoffs is None:
                cuts = work / "port-cuts"
                subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                                "-I", str(FW), *flags, str(ROOT / "tests" / "eeprom-port-cuts.cpp"),
                                "-o", str(cuts)], check=True)
                subprocess.run([str(cuts)], check=True)
            if cutoffs:
                cutoff0,cutoff1,expected=cutoffs
                flags += [f"-DTEST_CUTOFF_0={cutoff0}",f"-DTEST_CUTOFF_1={cutoff1}",
                          f"-DEXPECTED_PREHEAT_MAX={expected}","-include",str(profile_header)]
            default_exe = work / "zone-defaults"
            subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-I", str(FW), "-I", str(work), *flags, str(ROOT / "tests" / "eeprom-zone-defaults.cpp"),
                            "-o", str(default_exe)], check=True)
            subprocess.run([str(default_exe)], check=True)
            exe = work / "replay"
            subprocess.run(["c++", "-std=c++17", "-I", str(FW), "-I", str(work),
                            *flags, str(ROOT / "tests" / "eeprom-storage.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
            print(f"{model}, cutoffs {cutoffs or 'stock'}: zoned factory, session and actual owner roundtrip PASS",flush=True)


if __name__ == "__main__":
    main()
