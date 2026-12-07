#!/usr/bin/env python3
"""CU-034 actual-source predecessor and host-only policy proposal.
Temporary comparison pending 0032 shared-hunk release; not a production qualification.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"
TEST = Path(__file__).with_suffix(".cpp")


def section(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a + len(start))]


def main():
    dispatch = (FW / "GCodeCommands.cpp").read_text()
    system = (FW / "GCodeSystem.cpp").read_text()
    receiver = (FW / "GCodeInput.cpp").read_text()
    commands = (FW / "Commands.cpp").read_text()
    printing = (FW / "GCode.cpp").read_text()
    communication = (FW / "Communication.cpp").read_text()
    rf = (FW / "RF.cpp").read_text()
    parts = {
        "dispatch.inc": dispatch[dispatch.index("namespace GCodeCommands {"):],
        "legacy.inc": section(system, "__attribute__((noinline)) void reportRejectedJob(", "void reportPosition()"),
        "print.inc": printing[printing.index("char GCode::extensionLetter("):],
        "state.inc": section(receiver, "class CommandQueue {", "static void emergencyReply("),
        "emergency-reply.inc": section(receiver, "static void emergencyReply(", "inline float parseFloatValue("),
        "helpers.inc": section(receiver, "inline float parseFloatValue(", "static void resetFromSerial()"),
        "stage.inc": section(receiver, "static void stageAck(", "struct ResyncTxSerial"),
        "admit.inc": section(receiver, "void GCodeInput::checkAndPushCommand(", "} // checkAndPushCommand") + "} // checkAndPushCommand\n",
        "retire.inc": section(receiver, "GCode* GCodeInput::peekCurrentCommand(", "namespace {\n// Recheck between every original command"),
        "parse.inc": receiver[receiver.index("bool GCodeInput::parseBinary("):],
        "loop.inc": section(commands, "bool Commands::panelJogEntryAllowed(", "// Shared by the command loop"),
        "keepalive.inc": section(receiver, "void GCodeInput::keepAlive(", "void GCodeInput::requestResend("),
        "idle.inc": "static void pollInactivity() {\n" + section(rf, "    // A preceding service may have recorded activity", "\n}\n\nvoid outputObject(") + "\n}\n",
    }
    names = set(re.findall(r"\bCom::(t\w+)\b", "\n".join(parts.values()))) | {"tError"}
    constants = {name: value for name, value in re.findall(
        r'^FSTRINGVALUE\(Com::(t\w+), ("[^"]*")\)', communication, re.M) if name in names}
    assert names == constants.keys(), names - constants.keys()
    parts["strings.inc"] = "".join(f"const char {name}[] = {value};\n" for name, value in sorted(constants.items()))
    with TemporaryDirectory(prefix="rfx-cu034-") as directory:
        build = Path(directory)
        # Exact reviewed hunk; production must still be the known predecessor.
        predecessor = """    case 21: break; // Millimeters are the only supported unit.
    case 28: homeAxes(com); break;
    case 90: selectAbsolutePositioning(com); break;
    case 91: selectRelativePositioning(com); break;
    case 92: setLogicalPosition(com); break;
    }"""
        proposal = """    case 21: return; // Millimeters are the only supported unit.
    case 28: homeAxes(com); break;
    case 90: return selectAbsolutePositioning(com);
    case 91: return selectRelativePositioning(com);
    case 92: return setLogicalPosition(com);
    default: return;
    }"""
        assert parts["dispatch.inc"].count(predecessor) == 1
        proposed_dispatch = parts["dispatch.inc"].replace(predecessor, proposal)
        for name, part in parts.items():
            (build / name).write_text(part)
        # Actual conditional dispatch branches, including both case-fan
        # options. RF2000-X44 has the RF2000 dispatcher; no pin behavior mocked.
        for candidate in (False, True):
            (build / "dispatch.inc").write_text(proposed_dispatch if candidate else parts["dispatch.inc"])
            for board, fan in ((1, 0), (2, 0), (2, 1), (3, 0), (3, 1)):
                exe = build / f"dispatch-{int(candidate)}-{board}-{fan}"
                subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                                "-Wall", "-Wextra", "-Werror", "-fno-strict-aliasing",
                                "-fsanitize=undefined", "-fno-sanitize=alignment",
                                "-fno-sanitize-recover=all", "-I", str(FW), "-I", str(build),
                                f"-DCU034_PROPOSAL={int(candidate)}",
                                "-DDEVICE_TYPE_RF1000=1", "-DDEVICE_TYPE_RF2000=2",
                                "-DDEVICE_TYPE_RF2000v2=3", f"-DMOTHERBOARD={board}",
                                f"-DX45_IS_CASE_FAN={fan}", str(TEST), "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
