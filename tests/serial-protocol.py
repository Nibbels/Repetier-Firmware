#!/usr/bin/env python3
"""Replay the firmware's serial receiver with a byte stream and a test clock."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os
import re
import resource
import subprocess


def prefix_mutations(receiver):
    """Independent faulty receivers must fail at the intended wire behavior."""
    def once(old, new):
        assert receiver.count(old) == 1, old
        return receiver.replace(old, new)

    missed = "completed emergency must be detected at this service visit"
    untrusted = "untrusted preceding frame must prevent emergency admission"
    scan_missed = ("scan-emergency", "scan preview must detect M112 behind a pending ACK")
    return (
        ("skip-split", once("            if (i + 1 == rx.size)\n                break;",
                            "            if (i + 1 == rx.size)\n                continue;"),
         (("prefix-split-tab", missed), ("prefix-split-nv2", missed))),
        ("no-decrement", once("        if (markerFreePrefix)\n            --markerFreePrefix;\n", ""),
         (("prefix-consume-refill", missed), ("prefix-aba", missed), scan_missed)),
        ("stale-size", once("    serialReceive.timeOfLastDataPacket = now;\n    previewedSize = 0;",
                            "    serialReceive.timeOfLastDataPacket = now;"), (scan_missed,)),
        ("no-discard-reset", once("    markerFreePrefix = 0;\n", ""),
         (("prefix-resync", missed),)),
        ("semantic-false", once("    if (prefixReplayEmergency)\n        resetFromSerial();",
                                "    if (prefixReplayEmergency)\n        resetFromSerial();\n"
                                "    else\n        markerFreePrefix = rx.size;"),
         (("prefix-preview-partial", missed),)),
        ("suffix-only", once("pendingEmergency(rx)",
                             "pendingEmergency(UsbSerial::ReceiveSnapshot{"
                             "uint8_t((rx.tail + markerFreePrefix) & UsbSerial::receiveCapacity), "
                             "uint8_t(rx.size - markerFreePrefix)})"),
         (("prefix-hostile-prefix", untrusted),
          ("priority-prior-unchecked-binary-switch",
           "wanted && !dispatchedCommands && replies==initialReplies && commandQueue.full()"))),
    )


def recovery_cases():
    yield "rx-full"
    yield "rx-text"
    for mode, size in (("ascii", 12), ("v1", 7), ("v2", 10)):
        for delay in (1999, 2000, 2001):
            for case in ("handoff", "rollover", "buffered"):
                yield f"rx-{mode}-{case}-{delay}"
        yield f"rx-{mode}-stalled-2000"
        for cut in range(1, size):
            for case in ("idle", "rest", "retry", "exhaust"):
                yield f"rx-{mode}-{case}-{cut}"
        for index in range(3 * size):  # FE, DOR and UPE at each byte
            for case in ("wire", "replaywire"):
                yield f"rx-{mode}-{case}-{index}"
        for case in ("ring", "replayring", "ordered", "wrap", "before", "after"):
            yield f"rx-{mode}-{case}-0"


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
    # Test-only deterministic RX-append and final-loss-fence probes.
    inject('    const auto rx = UsbSerial::snapshotReceive();', '    const auto rx = UsbSerial::snapshotReceive();\n    prefixReplayAfterSnapshot();')
    inject('    if (pendingEmergency(rx))\n        resetFromSerial();', '    const bool prefixReplayEmergency = pendingEmergency(rx);\n    prefixReplayAfterClassification();\n    if (prefixReplayEmergency)\n        resetFromSerial();')
    command_loop = (firmware / "Commands.cpp").read_text(encoding="utf-8")
    wait_owner = command_loop[command_loop.index("void MachineInactivity::WaitOwner::admit()"):
                              command_loop.index("bool Commands::waitForMotion(")]
    periodic = command_loop.split("void Commands::checkForPeriodicalActions(enum FirmwareState state) {", 1)[1]
    scan_periodic = periodic[:periodic.index("    serviceStrainGauge();")]
    periodic = periodic.split("    const bool scanTickDue", 1)[0]
    moves = (firmware / "Motion.cpp").read_text(encoding="utf-8")
    queue = (firmware / "MoveQueue.h").read_text(encoding="utf-8")
    move_wait = moves[moves.index("bool PrintLine::waitForFreeLine() {"):moves.index("} // waitForFreeLine")+1]
    move_capacity, = re.findall(r"static constexpr uint8_t capacity = \d+;", queue)
    motion = (firmware / "GCodeMotion.cpp").read_text(encoding="utf-8")
    dwell = motion[motion.index("void dwellMilliseconds("):motion.index("void homeAxes(")]
    thermal = (firmware / "GCodeThermal.cpp").read_text(encoding="utf-8")
    wait_result = thermal[thermal.index("static bool completeHeatWait("):thermal.index("static void noteHeatRequest(")]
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
        (build / "serial-periodic-scan.inc").write_text(scan_periodic, encoding="utf-8")
        (build / "serial-queue-capacity.inc").write_text(move_capacity, encoding="utf-8")
        (build / "serial-queue-wait.inc").write_text(move_wait, encoding="utf-8")
        (build / "serial-wait-owner.inc").write_text(wait_owner, encoding="utf-8")
        (build / "serial-blocking-waits.inc").write_text(wait_result + dwell + wait_heaters, encoding="utf-8")
        (build / "serial-heater-policy.inc").write_text(heater_policy, encoding="utf-8")
        (build / "legacy-dispatch.inc").write_text("namespace GCodeCommands {\n" + legacy + "}\n" + entry, encoding="utf-8")
        (build / "gcode-settings.inc").write_text(f"#define GCODE_BUFFER_SIZE {capacity}\n#define SCRIPT_RETRACT_MM {retract}\n{heater_config}\n", encoding="utf-8")
        def write_receiver(source):
            (build / "gcode-receiver.inc").write_text(
                (commands + "\n" + source + "\n" + command_loop).replace('#include "Repetier.h"\n', ""),
                encoding="utf-8",
            )
        write_receiver(receiver)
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
        subprocess.run([str(replay), "m3904-retired-wire"], check=True, timeout=10)
        subprocess.run([str(replay), "z-offset-host-barrier"], check=True, timeout=10)
        for case in ("scan-ack", "scan-emergency"):
            subprocess.run([replay, case], check=True, timeout=10)
        subprocess.run([str(replay), "panel-motion-handoff"], check=True, timeout=10)
        for scenario in ("prime-serial-processing", "prime-serial-paused", "completion-serial-processing", "completion-serial-paused"):
            subprocess.run([str(replay), scenario], check=True, timeout=10)
        for kind in ("v1", "nv1", "v2", "nv2", "tab", "space", "sign", "zero"):
            subprocess.run([replay, "prefix-split-" + kind], check=True, timeout=10)
        for case in ('prefix-preview-partial', 'prefix-binary-snapshot', 'prefix-consume-refill', 'prefix-aba', 'prefix-resync', 'prefix-append', 'prefix-loss', 'prefix-no-read', 'prefix-hostile-prefix'):
            subprocess.run([replay, case], check=True, timeout=10)
        subprocess.run([replay, "prefix-full-refill"], check=True, timeout=10)
        for size in (127, 128, 254, 255):
            for head in (0, 1, 127, 128, 254, 255):
                for mode in range(3):
                    for text in (0, 1):
                        case = f"backlog-{size}-{head}-{mode}-{text}"
                        subprocess.run([replay, case], check=True, timeout=10, stdout=subprocess.DEVNULL)
        print("Backlog: 144 ASCII/V1/V2 emergency cases and full refill PASS")
        for case in ("prior-g-alias","prior-t-alias","prior-t-param-alias","prior-panel-domain-text","prior-ignored-primary","prior-repeat-n","prior-mixed-untagged","prior-m206","prior-m3009","prior-m3902","prior-m3904","prior-m206-alias","prior-m112-alias","reset-line-mode","reset-alias-mode","negative-reset-alias-mode","duplicate-mode","gap-before-stop","marked-bad-prior","binary-high-ext","alias-free","mixed-free","panel-free","false-xor-free","prior-g1", "prior-panel", "prior-binary", "prior-extensions", "bare-extension", "prior-v1", "prior-checked-binary-switch","prior-unchecked-binary-switch", "ordinary-m112-text-prefix", "alias-full","mixed-full", "scan-ascii", "scan-v2", "dwell", "heater", "borrowed", "partial",
                     "wrong-xor", "wrong-fletcher", "ascii-text", "binary-text", "comment",
                     "corrupt-prefix", "normal", "resend", "terminal"):
            subprocess.run([replay, "priority-" + case], check=True, timeout=10)
        for scenario in ('extension-fields', 'decimal32-wire', 'wire-ascii', 'wire-binary-v1', 'wire-binary-v2', 'wire-mixed', 'wire-unsupported-11', 'wire-unsupported-12', 'wire-unsupported-13', 'wire-unsupported-14', 'wire-unsupported-15', 'numbered', 'queue', 'display', 'idle', 'binary', 'corrupt-ascii-report', 'overflow', 'frame-limit', 'binary-text', 'binary-text-clipped-80', 'binary-text-clipped-255', 'sustained', 'bounded-receive', 'emergency', 'stopping', 'post-stop-presentation-serial', 'post-stop-output', 'legacy-ascii', 'legacy-binary', 'legacy-during-stop', 'legacy-corrupt', 'inch-ascii', 'inch-binary', 'thermal-emergency', 'm206-syntax'):
            subprocess.run([str(replay), scenario], check=True, timeout=10)
        for scenario in ("heat-wait-terminal-heat", "heat-wait-terminal-motion"):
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
        for mode in ("good", "resend", "loss", "emergency"):
            subprocess.run([replay, "rx-move-" + mode], check=True, timeout=10)
        print("Full move queue and command FIFO: busy, ordered resend, DOR and M112 PASS")
        for version, size in (("v1", 19), ("v2", 22)):
            for cut in range(64 + 5 * size + 1):
                subprocess.run([replay, f"rx-{version}-window-{cut}"], check=True, timeout=10)
        print("Five numbered G1 after binary line wrap: 335 split positions PASS", flush=True)
        cases = tuple(recovery_cases())
        assert len(cases) == len(set(cases)) == 328
        for case in cases:
            subprocess.run([replay, case], check=True, timeout=10, stdout=subprocess.DEVNULL)
        print("Serial recovery partial frames, repeated faults, ACK order, wrap and handoff: 328 PASS", flush=True)
        uart_replay=build/"uart-replay"
        subprocess.run(compiler+[str(tests/"usb-serial.cpp"),"-o",str(uart_replay)],check=True)
        subprocess.run([str(uart_replay)],check=True,timeout=10)

        # Compile each actual-source fault separately. A timeout, compiler
        # failure or unrelated assertion cannot count as a rejected mutant.
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        rejected = 0
        for name, changed, cases in prefix_mutations(receiver):
            write_receiver(changed)
            mutant = build / ("prefix-mutant-" + name)
            subprocess.run(compiler + [str(tests / "serial-protocol.cpp"), "-o", str(mutant)], check=True)
            for case, assertion in cases:
                result = subprocess.run([str(mutant), case], capture_output=True, text=True, timeout=10)
                assert result.returncode and assertion in result.stderr, (name, case, result.stdout, result.stderr)
                rejected += 1
        assert rejected == 10
        print("Emergency prefix: 17 behavior cases, 2 scan cases and 10 compiled behavioral mutant rejections PASS")


if __name__ == "__main__":
    main()
