#!/usr/bin/env python3
"""Compile actual tool-field and microstep owners against a finite hardware/session fixture.

No proposed production implementation is substituted. EEPROM Session, storage,
validation, defaults, UI proposals, field owner and apply bodies are actual source.
Board/CPU arithmetic, completed drains and thermal/hardware devices are fixture
premises, so this is not an AVR timing or physical E-service proof.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def function(text, signature):
    begin = text.index(signature)
    brace = text.index("{", begin)
    depth = 1
    at = brace + 1
    while depth:
        depth += (text[at] == "{") - (text[at] == "}")
        at += 1
    return text[begin:at]


def extract(source, out):
    fw = source / "Repetier"
    texts = {name: (fw / name).read_text() for name in (
        "Extruder.cpp", "Extruder.h", "Printer.cpp", "Printer.h", "Eeprom.h",
        "EepromZoneLive.cpp", "UiSettings.cpp", "Ui.h", "HAL.h", "RMathBounds.h", "EepromZoneRuntime.cpp")}
    assert "bool EEPROM::storeToolMotion(" in texts["EepromZoneRuntime.cpp"], "Candidate bool storeToolMotion is not available yet"
    getter = re.search(r"static\s+(?:(?:INLINE|inline)\s+)?float\s+motionJerk\(\)", texts["Extruder.h"])
    assert getter, "Candidate motionJerk getter is not available yet"
    definition = re.findall(r"^float Extruder::motionJerk_[^;]*;", texts["Extruder.cpp"], re.M)
    assert len(definition) == 1, definition
    runtime = texts["EepromZoneRuntime.cpp"]
    extruder_header = texts["Extruder.h"]
    tool_offsets = extruder_header[extruder_header.index("class ToolOffsets {"):extruder_header.index("class Extruder;")]
    ui_tool = function(texts["UiSettings.cpp"], "__attribute__((noinline)) void UIDisplay::changeExtruderSetting(")
    assert ui_tool.count("EEPROM::storeToolMotion(") == 5
    live = texts["EepromZoneLive.cpp"]
    start = live.index("    case ECalibration: {", live.index("bool LiveSettings::applyBlock("))
    parts = {
        "load-full.inc": function(runtime, "bool loadFull("),
        "m206.inc": function(runtime, "bool driveOnly(") + "\n" + function(runtime, "bool motionBlock(")
                   + "\n" + function(runtime, "bool EEPROM::update("),
        "publish-tool.inc": live[start:live.index("    case Hotend0:", start)],
        "apply-current.inc": function(texts["Extruder.cpp"], "void Extruder::applyCurrentSettings()"),
        "tool-offsets.inc": tool_offsets,
        "select-tool.inc": "#if NUM_EXTRUDER > 1\n" + function(texts["Extruder.cpp"], "__attribute__((noinline)) int32_t ToolOffsets::steps(")
                           + "\n" + function(texts["Extruder.cpp"], "static bool moveToolOffset(") + "\n#endif\n"
                           + function(texts["Extruder.cpp"], "bool Extruder::selectExtruderById("),
        "motion-jerk-getter.inc": function(texts["Extruder.h"], getter[0]),
        "motion-jerk-storage.inc": definition[0],
        "panel-e-steps.inc": function(texts["Printer.cpp"], "int32_t Printer::manualExtrusionSteps("),
        "apply-tool.inc": function(texts["Printer.h"], "    static void applyToolMotionSettings("),
        "apply-advance.inc": function(texts["Printer.cpp"], "void Printer::applyAdvanceSettings()"),
        "store-tool.inc": function(runtime, "bool EEPROM::storeToolMotion("),
        "store-microstep.inc": function(runtime, "bool EEPROM::storeMicrostepConfiguration("),
        "ui-microstep.inc": function(texts["UiSettings.cpp"], "__attribute__((noinline)) void UIDisplay::changeMicrostepSetting("),
        "persist-owner.inc": runtime[runtime.index("void revokeOutputs() {"):runtime.index("bool saveLive(")],
        "ui-tool.inc": ui_tool.replace("EEPROM::storeToolMotion(", "observeToolStore("),
    }
    macros = []
    macros.append('#include "RMathBounds.h"')
    macros.append('#include "UiSettingIncrement.h"')
    for token in ("EXTR_STEPS", "ADVANCE_L", "EXTR_ACCELERATION", "EXTR_MAX_FEEDRATE", "EXTR_START_FEEDRATE"):
        for index in (0, 1):
            name = "UI_ACTION_" + token + "_E" + str(index)
            macros.append(re.search(r"^constexpr int " + name + r" = \d+;", texts["Ui.h"], re.M)[0])
    for axis in ("XY", "E"):
        name = "UI_ACTION_MICROSTEPS_" + axis
        macros.append(re.search(r"^constexpr int " + name + r" = \d+;", texts["Ui.h"], re.M)[0])
    parts["clamps.inc"] = "\n".join(macros)
    for name, content in parts.items():
        (out / name).write_text(content + "\n")
    pinned = set(texts)
    pinned.update(path.name for path in fw.glob("EepromZone*.h"))
    pending = list(pinned | {"PhysicalEClock.h", "BoardConfiguration.h"})
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        path = fw / name
        if not path.is_file():
            continue
        pinned.add(name)
        pending.extend(re.findall(r'^\s*#\s*include\s+"([^"\n]+)"', path.read_text(), re.M))
    return {
        "sourcePins": {"Repetier/" + name: hashlib.sha256((fw / name).read_bytes()).hexdigest() for name in sorted(pinned)},
        "extractedPins": {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in sorted(parts)},
    }


def run(source, out, extract_only):
    out.mkdir(parents=True, exist_ok=True)
    result = extract(source, out)
    result.update(scope=__doc__, releaseProof=False, cases=[], sourceHead=subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip())
    harness = HERE / "task0032-tool-motion.cpp"
    result["harnessSha256"] = hashlib.sha256(harness.read_bytes()).hexdigest()
    result["runnerSha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if extract_only:
        print("Actual candidate fragments extracted")
        return
    compiler = shlex.split(os.environ.get("CXX", "c++"))
    assert compiler, "CXX must name a compiler"
    result["compilerCommand"] = compiler
    common = ["ui-c1-feed", "ui-high-feed", "ui-subunit-down", "ui-subunit-up", "panel-e-calibration", "repeat-apply",
              "cache-transition", "reject-invalid", "corrupt-stored", "transport-fault", "write-fault",
              "terminal-before-publish", "preflight-terminal", "thermal-during-apply", "unrepresentable-period",
              "companion-ui-corrupt", "companion-host-corrupt", "companion-mode-corrupt",
              "companion-ui-terminal", "companion-host-terminal", "companion-mode-terminal",
              "ui-wait-rejected", "ui-steps-busy", "ui-feed-busy-warm", "preexisting-terminal",
              "invalid-cache", "uninitialized-cache", "tool-switch", "tool-switch-wait-rejected",
              "tool-switch-hbs", "tool-switch-hbs-during-wait", "tool-switch-zos", "tool-switch-zos-during-wait"]
    for board in ("RF1000", "RF2000", "RF2000v2", "RF2000-X44"):
        binary = out / board
        flags = ["-DMOTHERBOARD=DEVICE_TYPE_" + board.split("-")[0]]
        if board.endswith("-X44"):
            flags += ["-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]
        command = [*compiler, "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                   "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
                   "-I", str(source / "Repetier"), "-I", str(out), *flags, str(harness), "-o", str(binary)]
        subprocess.run(command, check=True)
        microstep = ["micro-e-low-high", "micro-e-high-low", "micro-e-active1", "micro-e-down",
                     "micro-e-multistep", "micro-e-unequal-steps",
                     "micro-e-max-noop", "micro-e-min-noop", "micro-live-mode-mismatch",
                     "micro-xy", "micro-xy-max-noop", "micro-xy-min-noop", "micro-xy-multistep",
                     "micro-corrupt-first", "micro-corrupt-second", "micro-write-fault",
                     "micro-second-write-fault", "micro-read-fault", "micro-mesh-fault",
                     "micro-invalid-geometry", "micro-invalid-mode",
                     "micro-invalid-unknown", "micro-terminal-commit",
                     "micro-denied-busy", "micro-denied-paused", "micro-denied-queued",
                     "micro-denied-direct", "micro-denied-scan", "micro-denied-completion",
                     "micro-denied-blockall", "micro-denied-drain", "micro-e-second-calibration",
                     "micro-xy-second-calibration", "micro-xy-live-y-travel", "micro-xy-resolution"]
        cases = [(name, 0, 0) for name in common + microstep]
        for tool in (0, 1):
            # Test invalid live, persisted and shared pairs independently, plus the
            # first admissible binary32 neighbor on each affected publication path.
            cases += [("clock-legacy", tool, pair) for pair in (0, 3)]
            for path in ("ui-steps", "ui-feed", "mode", "host-steps", "host-feed", "host-advance"):
                for pair in ((1, 3) if path == "host-advance" else range(4)):
                    cases.append(("clock-" + path, tool, pair))
            for field in range(5):
                cases += [("store-field", tool, field), ("ui-field", tool, field), ("ui-fault-field", tool, field)]
        for name, tool, field in cases:
            row = json.loads(subprocess.check_output([str(binary), name, str(tool), str(field)], text=True))
            row["board"] = board
            result["cases"].append(row)
        print(board, "PASS", len(cases), "finite controls", flush=True)
    for path, digest in result["sourcePins"].items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, ("source changed during run", path)
    result["executedCases"] = sum(not row.get("skipped", False) for row in result["cases"])
    result["explicitAbsentCases"] = sum(row.get("skipped", False) for row in result["cases"])
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print("PASS", result["executedCases"], "actual-source cases;", result["explicitAbsentCases"], "explicit absent-tool cases")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE.parent,
                        help="source checkout (default: parent of this test's directory)")
    parser.add_argument("--out", type=Path,
                        help="retain fragments, executables and results here (default: temporary directory)")
    parser.add_argument("--extract-only", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve()
    if args.out is not None:
        run(source, args.out.resolve(), args.extract_only)
    else:
        with tempfile.TemporaryDirectory(prefix="rfx-task0032-tool-motion-") as temporary:
            run(source, Path(temporary), args.extract_only)


if __name__ == "__main__":
    main()
