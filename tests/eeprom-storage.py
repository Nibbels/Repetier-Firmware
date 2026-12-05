#!/usr/bin/env python3
"""Exercise the standard zoned storage, real owners and microstep admission."""
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"


def main():
    preheat = (FW / "PreheatProfiles.cpp").read_text(encoding="utf-8")
    hal = (FW / "HAL.h").read_text(encoding="utf-8")
    ui = (FW / "UiSettings.cpp").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="eeprom-storage-") as temp:
        work = pathlib.Path(temp)
        extruder = (FW / "Extruder.h").read_text(encoding="utf-8")
        (work / "tool-offsets.inc").write_text(
            extruder[extruder.index("class ToolOffsets {"):extruder.index("class Extruder;")], encoding="utf-8")
        owner = preheat[preheat.index("namespace {"):]
        (work / "preheat-owner.inc").write_text(owner, encoding="utf-8")
        fan = (FW / "HAL.cpp").read_text(encoding="utf-8")
        modulator = fan.index("#define pulseDensityModulate(")
        state = fan[fan.index("uint8_t requestedFanSpeed ="):fan.index("// Non-release candidate:")]
        (work / "part-fan-state.inc").write_text(state, encoding="utf-8")
        settings = fan[fan.index("static void resetPartFanLocked("):modulator]
        pdm = fan[modulator:fan.index("/**", modulator)]
        tick = fan[fan.index("    if (fanMode == PART_FAN_MODE_PDM)"):fan.index("    /**\n    END PART FAN SPEED CONTROL")]
        (work / "part-fan.inc").write_text(settings + pdm, encoding="utf-8")
        (work / "part-fan-tick.inc").write_text(tick, encoding="utf-8")
        commands = (FW / "Commands.cpp").read_text(encoding="utf-8")
        gcode = (FW / "GCodeThermal.cpp").read_text(encoding="utf-8")
        (work / "part-fan-command.inc").write_text(
            commands[commands.index("void Commands::setFanSpeed("):commands.index("void Commands::emergencyStop()")]
            + "namespace GCodeCommands {\n"
            + gcode[gcode.index("void startPartFan("):gcode.index("// A stale conversion")]
            + "}\n", encoding="utf-8")
        live = (FW / "EepromZoneLive.cpp").read_text(encoding="utf-8")
        (work / "live-settings.inc").write_text(live.replace('#include "Repetier.h"\n', "", 1).replace('#include "StepExecutor.h"\n', "", 1), encoding="utf-8")
        runtime = (FW / "EepromZoneRuntime.cpp").read_text(encoding="utf-8")
        def section(first, last):
            start = runtime.index(first)
            return runtime[start:runtime.index(last, start)]
        (work / "runtime-menu.inc").write_text(
            section("bool idle() {", "bool persist(const Patch*")
            + section("bool EEPROM::settingsReady()", "void EEPROM::init()")
            + section("bool EEPROM::storePressureLimits(", "void EEPROM::storeMicrostepConfiguration("),
            encoding="utf-8")
        setup_exe = work / "fan-setup"
        subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-I", str(FW), str(ROOT / "tests" / "part-fan-setup.cpp"),
                        "-o", str(setup_exe)], check=True)
        subprocess.run([str(setup_exe)], check=True)
        zone_exe = work / "zones"
        subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-I", str(FW), str(ROOT / "tests" / "eeprom-zones.cpp"),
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
        persist = section("void EEPROM::storeMicrostepConfiguration(", "void EEPROM::storeCaseLight(")
        (work / "microstep-persist.inc").write_text(persist, encoding="utf-8")
        for tools in (1, 2):
            exe = work / "write-paths"
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra",
                            "-Wno-int-to-pointer-cast", "-I", str(FW), "-I", str(work),
                            f"-DNUM_EXTRUDER={tools}", str(ROOT / "tests" / "eeprom-write-paths.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
        for model in ('RF1000','RF2000','RF2000v2','RF2000-X44'):
            flags = ["-DMOTHERBOARD=DEVICE_TYPE_" + model.split("-")[0]]
            if model.endswith("-X44"):
                flags += ["-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]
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
            print(f"{model}: zoned factory, session and actual owner roundtrip PASS",flush=True)


if __name__ == "__main__":
    main()
