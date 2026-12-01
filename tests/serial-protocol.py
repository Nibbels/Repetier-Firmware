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
    commands = (firmware / "gcode.cpp").read_text(encoding="utf-8")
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
    command_loop = command_loop[command_loop.index("static bool serviceTransportFailure()"):command_loop.index("} // commandLoop")+len("} // commandLoop")]
    system = (firmware / "GCodeSystem.cpp").read_text(encoding="utf-8")
    dispatch = (firmware / "GCodeCommands.cpp").read_text(encoding="utf-8")
    legacy = system[system.index("__attribute__((noinline)) void reportRejectedJob("):system.index("void reportPosition()")]
    entry = dispatch[dispatch.index("void Commands::executeGCode("):]
    uart = (firmware / "UsbSerial.cpp").read_text(encoding="utf-8")
    communication = (firmware / "Communication.cpp").read_text(encoding="utf-8")
    configuration = (firmware / "Configuration.h").read_text(encoding="utf-8")
    names = set(re.findall(r"\bCom::(t\w+)\b", commands + receiver + entry + legacy)) | {"tError"}
    constants = {
        name: value for name, value in re.findall(r'^FSTRINGVALUE\(Com::(t\w+), ("[^"]*")\)', communication, re.M)
        if name in names
    }
    assert names == constants.keys()
    capacity = re.search(r"^#define GCODE_BUFFER_SIZE\s+(\d+)", configuration, re.M)[1]
    pressure = re.search(r"^#define EMERGENCY_PAUSE_DIGITS_MAX\s+(\d+)", configuration, re.M)[1]
    preheat = {p: re.search(r"^#define PREHEAT_"+p+r"_HOTEND_C\s+(\d+)", configuration, re.M)[1] for p in ("A","B")}
    retract = re.search(r"^#define SCRIPT_RETRACT_MM\s+(\d+)", configuration, re.M)[1]

    with TemporaryDirectory(prefix="rfx-serial-replay-") as directory:
        build = Path(directory)
        (build / "legacy-dispatch.inc").write_text("namespace GCodeCommands {\n" + legacy + "}\n" + entry, encoding="utf-8")
        (build / "gcode-settings.inc").write_text(f"#define GCODE_BUFFER_SIZE {capacity}\n#define EMERGENCY_PAUSE_DIGITS_MAX {pressure}\n#define SCRIPT_RETRACT_MM {retract}\n" + "".join(f"#define PREHEAT_{p}_HOTEND_C {v}\n" for p,v in preheat.items()), encoding="utf-8")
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
        for scenario in ('decimal32-wire', 'wire-ascii', 'wire-binary-v1', 'wire-binary-v2', 'wire-mixed', 'wire-unsupported-11', 'wire-unsupported-12', 'wire-unsupported-13', 'wire-unsupported-14', 'wire-unsupported-15', 'numbered', 'queue', 'display', 'idle', 'binary', 'overflow', 'frame-limit', 'binary-text', 'binary-text-clipped-80', 'binary-text-clipped-255', 'sustained', 'bounded-receive', 'emergency', 'stopping', 'internal-program-serial', 'soft-filament', 'hard-filament', 'output-program', 'post-stop-output', 'legacy-ascii', 'legacy-binary', 'legacy-during-stop', 'legacy-corrupt', 'inch-ascii', 'inch-binary', 'thermal-emergency', 'm206-syntax'):
            subprocess.run([str(replay), scenario], check=True, timeout=10)
        for scenario in ("stage-ring","stage-fe","stage-dor","stage-upe",
                         "stage-before","stage-after","stage-m110","stage-m112",
                         "stage-text","stage-full","stage-tx","stage-thermal-first",
                         "replay-ascii","replay-gap","replay-binary","replay-retries",
                         "replay-exhausted","replay-unidentified","replay-alias","replay-partial",
                         "replay-ack","replay-ack-stall","replay-marker-loss","replay-thermal",
                         "replay-dispatch-hold","replay-ack-hold"):
            subprocess.run([str(replay),scenario],check=True,timeout=10)
        uart_replay=build/"uart-replay"
        subprocess.run(compiler+[str(tests/"usb-serial.cpp"),"-o",str(uart_replay)],check=True)
        subprocess.run([str(uart_replay)],check=True,timeout=10)


if __name__ == "__main__":
    main()
