#!/usr/bin/env python3
"""Repair exact #310 forward-composed #1279 fixture and dispatch defects.

Run only after current-p0-reconcile has succeeded. Preserve existing
safety assertions and compact queue, and reject any unexpected source.
"""
import argparse
from pathlib import Path


def replace(path, old, new, count=1):
    s=path.read_text()
    assert s.count(old)==count,(str(path),old,s.count(old))
    path.write_text(s.replace(old,new))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    root=p.parse_args().root
    # Actual late terminal admission defect, not a harness relaxation.
    replace(root/"Repetier/Commands.cpp",
        "    if (!GCodeInput::peekCurrentCommand())\n        Printer::printJob.servicePendingOutput",
        "    if (!Printer::printJob.emergencyLocked() && !GCodeInput::peekCurrentCommand())\n        Printer::printJob.servicePendingOutput")
    # Keep every original ring-origin/occupancy race assertion with the
    # real compact queue capacity (24), not a duplicated constant.
    fixture=root/"tests/pause-sense-offset.cpp"
    assert "static constexpr uint8_t capacity = 24;" in (root/"Repetier/MoveQueue.h").read_text()
    replace(fixture,"MOVE_CACHE_SIZE","MoveQueue::capacity",3)

    # Construct the same real prepared ordinary-direct profile as the
    # firmware. The guarded cases must still use their original profiles.
    fixture=root/"tests/task0034-guarded-drive.cpp"
    replace(fixture,"    m.task = DIRECT_PREPARED;\n    if (axis == Z_AXIS)",
        """    if (guard == GuardedStop::Normal) {
        m.directProfile = PreparedDirectProfile::prepare(5000,5000,128000);
        assert(m.directProfile.valid);
    }
    m.task = DIRECT_PREPARED;
    if (axis == Z_AXIS)""")
    replace(fixture,"    // Normal direct movement retains the legacy packing count; each\n",
        "    // Ordinary direct energy profile emits one slot per compare; each\n")
    # Firmware selectors were retired on P0. Keep the actual thermal and
    # transport terminal routines and all ordering/idempotence assertions.
    fixture=root/"tests/task0034-terminal-stop.py"
    replace(fixture,'body="#ifdef RF_THERMAL_EMERGENCY_EXPERIMENT\\n"+src[','body=src[')
    # Reinstate test-only UART fault injection from the historical actual-source
    # receiver replay. No production hook and no mocked safety decision.
    fixture=root/"tests/serial-protocol.py"
    replace(fixture,'    command_loop = (firmware / "Commands.cpp").read_text(encoding="utf-8")',
        '''    def inject(old,new):
        nonlocal receiver
        assert receiver.count(old)==1,old
        receiver=receiver.replace(old,new)
    # Inject before admission, including immediate M110/M112 handling.
    signature="void GCodeInput::checkAndPushCommand(GCode& command,const ResendEnvelope& evidence) {"
    inject(signature,signature+"\\n    researchBeforeCommit();")
    # Inject after actual publication for both healthy and recovered streams.
    inject("        commandQueue.publish();","        commandQueue.publish();\\n        researchAfterCommit();")
    inject("    if(admitted)commandQueue.publish();",
           "    if(admitted){commandQueue.publish();researchAfterCommit();}")
    command_loop = (firmware / "Commands.cpp").read_text(encoding="utf-8")''')
    # Stage2 tests inspect the hardware TX ring themselves. The legacy
    # wrappers intentionally drain TX into replies and must not be used here.
    # Preserve the individual wire, pending-ACK and terminal assertions.
    fixture=root/"tests/serial-protocol.cpp"
    source=fixture.read_text()
    start=source.index("void promotedQuarantine() {")
    end=source.index("void numberedLines() {",start)
    raw=source[start:end]
    assert "void stageLoss(" in raw and "void replayDispatchHold(" in raw
    assert raw.count("canonicalRead();")>5 and raw.count("canonicalLoop();")>5
    raw=raw.replace("canonicalRead();","GCodeInput::readFromSerial();")
    raw=raw.replace("canonicalLoop();","Commands::commandLoop();")
    fixture.write_text(source[:start]+raw+source[end:])
    print("Forward composition repairs: terminal dispatch, actual queue capacity, prepared normal-direct profile, retired test anchor")


if __name__=="__main__":
    main()
