#!/usr/bin/env python3
"""Replay the firmware's serial receiver with a byte stream and a test clock."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os
import re
import subprocess


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    commands = (firmware / "GCode.cpp").read_text(encoding="utf-8")
    receiver = (firmware / "GCodeInput.cpp").read_text(encoding="utf-8")
    def inject(old,new):
        nonlocal receiver
        assert receiver.count(old)==1,old
        receiver=receiver.replace(old,new)
    # Inject before admission, including immediate M110/M112 handling.
    signature="void GCodeInput::checkAndPushCommand(GCode& command,const ResendEnvelope& evidence) {"
    inject(signature,signature+"\n    researchBeforeCommit();")
    # Inject after actual publication for both healthy and recovered streams.
    inject("        commandQueue.publish();","        commandQueue.publish();\n        researchAfterCommit();")
    inject("    if(admitted)commandQueue.publish();",
           "    if(admitted){commandQueue.publish();researchAfterCommit();}")
    command_loop = (firmware / "Commands.cpp").read_text(encoding="utf-8")
    wait_owner = command_loop[command_loop.index("void MachineInactivity::WaitOwner::admit()"):
                              command_loop.index("bool Commands::waitForMotion(")]
    periodic = command_loop.split("void Commands::checkForPeriodicalActions(enum FirmwareState state) {", 1)[1]
    periodic = periodic.split("    const bool scanTickDue", 1)[0]
    motion = (firmware / "GCodeMotion.cpp").read_text(encoding="utf-8")
    dwell = motion[motion.index("void dwellMilliseconds("):motion.index("void homeAxes(")]
    thermal = (firmware / "GCodeThermal.cpp").read_text(encoding="utf-8")
    wait_heaters = thermal[thermal.index("void waitForTemperatures()"):thermal.index("void setBedTemperature(")]
    command_loop = command_loop[command_loop.index("bool Commands::panelJogEntryAllowed()"):command_loop.index("} // commandLoop")+len("} // commandLoop")]
    system = (firmware / "GCodeSystem.cpp").read_text(encoding="utf-8")
    dispatch = (firmware / "GCodeCommands.cpp").read_text(encoding="utf-8")
    legacy = system[system.index("__attribute__((noinline)) void reportRejectedJob("):system.index("void reportPosition()")]
    entry = dispatch[dispatch.index("void Commands::executeGCode("):]
    uart = (firmware / "UsbSerial.cpp").read_text(encoding="utf-8")
    communication = (firmware / "Communication.cpp").read_text(encoding="utf-8")
    configuration = (firmware / "Configuration.h").read_text(encoding="utf-8")
    heater = (firmware / "Extruder.h").read_text(encoding="utf-8")
    heater_policy = heater[heater.index("    static constexpr float minimumHeatingTargetC"):
                           heater.index("    enum class WaitMode")]
    heater_config = "\n".join(re.findall(
        r"^#define (?:MAX_ROOM_TEMPERATURE|TEMP_TOLERANCE)\s+[^\n]+", configuration, re.M))
    assert len(heater_config.splitlines()) == 2
    names = set(re.findall(r"\bCom::(t\w+)\b", commands + receiver + entry + legacy)) | {"tError"}
    constants = {
        name: value for name, value in re.findall(r'^FSTRINGVALUE\(Com::(t\w+), ("[^"]*")\)', communication, re.M)
        if name in names
    }
    assert names == constants.keys()
    capacity = re.search(r"^#define GCODE_BUFFER_SIZE\s+(\d+)", configuration, re.M)[1]
    retract = re.search(r"^#define SCRIPT_RETRACT_MM\s+(\d+)", configuration, re.M)[1]

    with TemporaryDirectory(prefix="rfx-serial-replay-") as directory:
        build = Path(directory)
        (build / "serial-periodic-prefix.inc").write_text(periodic, encoding="utf-8")
        (build / "serial-wait-owner.inc").write_text(wait_owner, encoding="utf-8")
        (build / "serial-blocking-waits.inc").write_text(dwell + wait_heaters, encoding="utf-8")
        (build / "serial-heater-policy.inc").write_text(heater_policy, encoding="utf-8")
        (build / "legacy-dispatch.inc").write_text("namespace GCodeCommands {\n" + legacy + "}\n" + entry, encoding="utf-8")
        (build / "gcode-settings.inc").write_text(f"#define GCODE_BUFFER_SIZE {capacity}\n#define SCRIPT_RETRACT_MM {retract}\n{heater_config}\n", encoding="utf-8")
        (build / "gcode-receiver.inc").write_text(
            (commands + "\n" + receiver + "\n" + command_loop).replace('#include "Repetier.h"\n', ""), encoding="utf-8",
        )
        (build / "usb-serial-firmware.inc").write_text(
            re.sub(r"^#include <avr/\w+\.h>\n", "", uart, flags=re.M), encoding="utf-8",
        )
        (build / "gcode-replies.inc").write_text(
            "".join(f"const char {name}[] = {value};\n" for name, value in sorted(constants.items())),
            encoding="utf-8",
        )
        compiler = [
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-fno-strict-aliasing", "-I", str(firmware), "-I", str(build),
        ]
        replay = build / "serial-replay"
        subprocess.run(compiler + [str(tests / "serial-protocol.cpp"), "-o", str(replay)], check=True)
        subprocess.run([str(replay), "z-offset-host-barrier"], check=True, timeout=10)
        subprocess.run([str(replay), "panel-motion-handoff"], check=True, timeout=10)
        for scenario in ("prime-serial-processing", "prime-serial-paused", "completion-serial-processing", "completion-serial-paused"):
            subprocess.run([str(replay), scenario], check=True, timeout=10)
        for case in ("prior-g-alias","prior-t-alias","prior-t-param-alias","prior-panel-domain-text","prior-ignored-primary","prior-repeat-n","prior-mixed-untagged","prior-m206","prior-m3009","prior-m3902","prior-m3904","prior-m206-alias","prior-m112-alias","reset-line-mode","reset-alias-mode","negative-reset-alias-mode","duplicate-mode","gap-before-stop","marked-bad-prior","binary-high-ext","alias-free","mixed-free","panel-free","false-xor-free","prior-g1", "prior-panel", "prior-binary", "prior-extensions", "bare-extension", "prior-v1", "prior-checked-binary-switch","prior-unchecked-binary-switch", "ordinary-m112-text-prefix", "alias-full","mixed-full", "scan-ascii", "scan-v2", "dwell", "heater", "borrowed", "partial",
                     "wrong-xor", "wrong-fletcher", "ascii-text", "binary-text", "comment",
                     "corrupt-prefix", "normal", "resend", "terminal"):
            subprocess.run([replay, "priority-" + case], check=True, timeout=10)
        for scenario in ('extension-fields', 'decimal32-wire', 'wire-ascii', 'wire-binary-v1', 'wire-binary-v2', 'wire-mixed', 'wire-unsupported-11', 'wire-unsupported-12', 'wire-unsupported-13', 'wire-unsupported-14', 'wire-unsupported-15', 'numbered', 'queue', 'display', 'idle', 'binary', 'overflow', 'frame-limit', 'binary-text', 'binary-text-clipped-80', 'binary-text-clipped-255', 'sustained', 'bounded-receive', 'emergency', 'stopping', 'post-stop-presentation-serial', 'post-stop-output', 'legacy-ascii', 'legacy-binary', 'legacy-during-stop', 'legacy-corrupt', 'inch-ascii', 'inch-binary', 'thermal-emergency', 'm206-syntax'):
            subprocess.run([str(replay), scenario], check=True, timeout=10)
        for scenario in ("stage-ring","stage-fe","stage-dor","stage-upe",
                         "stage-before","stage-after","stage-m110","stage-m112",
                         "stage-text","stage-full","stage-tx","stage-thermal-first",
                         "replay-ascii","replay-gap","replay-binary","replay-extensions-ascii","replay-extensions-binary","replay-retries",
                         "replay-exhausted","replay-unidentified","replay-alias","replay-partial",
                         "replay-ack","replay-ack-stall","replay-marker-loss","replay-thermal",
                         "replay-dispatch-hold","replay-ack-hold"):
            subprocess.run([str(replay),scenario],check=True,timeout=10)
        for scenario in ("id-g-alias", "id-m110-alias", "id-negative-reset-alias",
                         "id-m117-alias", "id-t-alias", "id-t-param-alias", "id-m206-t-alias",
                         "id-m112-alias", "id-oversized"):
            subprocess.run([str(replay),scenario],check=True,timeout=10)
        uart_replay=build/"uart-replay"
        subprocess.run(compiler+[str(tests/"usb-serial.cpp"),"-o",str(uart_replay)],check=True)
        subprocess.run([str(uart_replay)],check=True,timeout=10)


if __name__ == "__main__":
    main()
