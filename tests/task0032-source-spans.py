#!/usr/bin/env python3
"""Check reviewed queue/ACK source spans before expensive linked replays."""

import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools/task0032"
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location("joint_chain_window", TOOLS / "joint-chain-window.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def expect_rejection(check, root, filename, start=None):
    try:
        check(root)
    except AssertionError as error:
        # The mutation must reach the exact source pin, not some unrelated
        # preliminary check. CompareDeadline's terminator is also a guard.
        assert filename in str(error) or (filename == "CompareDeadline.h" and not str(error)), error
        if start is not None:
            assert len(error.args) == 1 and isinstance(error.args[0], tuple), error
            assert error.args[0][:2] == (filename, start), error
    else:
        raise AssertionError(("source mutation accepted", filename, check.__name__))


def check_prefix_mutations(root):
    """Every ownership fault must hit its own pin, not an earlier source check."""
    decrement = "        if (markerFreePrefix)\n            --markerFreePrefix;\n"
    raw_scan = "__attribute__((noinline)) static bool pendingEmergency"
    cases = (
        ("missing read decrement", "GCodeInput.cpp", "void GCodeInput::readFrame()",
         ((decrement, ""),)),
        ("decrement after binary sync continues", "GCodeInput.cpp", "void GCodeInput::readFrame()",
         ((decrement, ""),
          ("        if (frame.append(byte, asciiOnly)) {",
           decrement + "        if (frame.append(byte, asciiOnly)) {"))),
        ("missing discard reset", "GCodeInput.cpp", "static void discardUnadmittedFrame()",
         (("    markerFreePrefix = 0;\n", ""),)),
        ("nonempty initial prefix", "GCodeInput.cpp", "struct ReceiveFrame {",
         (("uint8_t markerFreePrefix = 0;", "uint8_t markerFreePrefix = 1;"),)),
        ("missing reset before replay", "GCodeInput.cpp", "static void discardUnadmittedFrame()",
         (("    discardUnadmittedFrame();\n    binarySyncZeros=0;", "    binarySyncZeros=0;"),)),
        ("cache semantic false", "GCodeInput.cpp", raw_scan,
         (("    if (pendingEmergency(rx))\n        resetFromSerial();",
           "    if (pendingEmergency(rx))\n        resetFromSerial();\n"
           "    else\n        markerFreePrefix = rx.size;"),)),
        ("classify suffix only", "GCodeInput.cpp", raw_scan,
         (("pendingEmergency(rx)",
           "pendingEmergency(UsbSerial::ReceiveSnapshot{"
           "uint8_t((rx.tail + markerFreePrefix) & UsbSerial::receiveCapacity), "
           "uint8_t(rx.size - markerFreePrefix)})"),)),
        ("wrong replay tail", "UsbSerial.cpp", "bool UsbSerial::tryWriteResendSpan(",
         (("    rx_.tail=rx_.head;", "    rx_.tail=rx_.next(rx_.head);"),)),
        ("read skips byte", "UsbSerial.cpp", "bool UsbSerial::available()",
         (("    rx_.tail=rx_.next(tail);", "    rx_.tail=rx_.next(rx_.next(tail));"),)),
        ("overwrite unread RX", "UsbSerial.cpp", "inline void UsbSerial::receiveInterrupt()",
         (("    if (next == rx_.tail) {", "    if (false && next == rx_.tail) {"),)),
        ("HAL reads twice", "HAL.h", "    static inline bool serialByteAvailable()",
         (("        return UsbSerial::read();", "        UsbSerial::read();\n        return UsbSerial::read();"),)),
    )
    assert len(cases) == 11
    for name, filename, start, replacements in cases:
        path = root / filename
        original = path.read_text()
        changed = original
        for before, after in replacements:
            assert changed.count(before) == 1, (name, before, changed.count(before))
            changed = changed.replace(before, after, 1)
        assert changed != original, name
        try:
            path.write_text(changed)
            expect_rejection(review.review_ack_only_source, root, filename, start)
        finally:
            path.write_text(original)
    assert review.review_ack_only_source(root) == 21
    return len(cases)


def check_observer_dependencies(root):
    """New learning callees must not escape the conditional queue proof."""
    activation = "void StepExecutor::initializeQueuedPath(PrintLine& move) {"
    cases = (
        ("StepExecutor.cpp", activation, activation,
         activation + "\n    move.delta[X_AXIS] = 0;"),
        ("SenseOffsetMinimum.h", None, "move.joinFlags&=~FLAG_JOIN_FIRST_LAYER;",
         "move.joinFlags=0;"),
        ("SenseOffsetControl.h", None, "++positiveSteps_;", "--positiveSteps_;"),
        ("Motion.h", "constexpr int FLAG_JOIN_EXTRUDING",
         "FLAG_JOIN_STEP_PROFILE_READY = 1;", "FLAG_JOIN_STEP_PROFILE_READY = 32;"),
    )
    for filename, start, before, after in cases:
        path = root / filename
        original = path.read_text()
        assert original.count(before) == 1, (filename, before)
        try:
            path.write_text(original.replace(before, after, 1))
            try:
                review.review_prepared_queue_source(root)
            except AssertionError as error:
                # Reject at the newly bound span, not an unrelated old pin.
                assert len(error.args) == 1 and isinstance(error.args[0], tuple), error
                assert error.args[0][1:3] == (filename, start), error
            else:
                raise AssertionError(("unbound learning dependency", filename, start))
        finally:
            path.write_text(original)
    return len(cases)


def main():
    firmware = ROOT / "Repetier"
    queue = review.review_prepared_queue_source(firmware)
    assert queue["reviewed"] and not queue["releaseProof"]
    assert review.review_ack_only_source(firmware) > 0
    assert queue["sourceSpanSha256"]["GCodeFields.h:namespace GCodeFields {"] == (
        "303908a246730739bfadfe1abaabd041213b55b634be9ddd97f9762a5c1e33db")
    with tempfile.TemporaryDirectory(prefix="rfx-source-spans-") as directory:
        root = Path(directory) / "Repetier"
        shutil.copytree(firmware, root)
        fields = root / "GCodeFields.h"
        original = fields.read_text()
        assert original.endswith("} // namespace GCodeFields\n")
        # A second newline must not be silently trimmed as in the old
        # CompareDeadline exception. Also reject a real definition change.
        for changed in (original + "\n", original.replace("IIndex, JIndex", "JIndex, IIndex", 1),
                        original.replace("maxReceiveFrameBytes = 96", "maxReceiveFrameBytes = 97", 1)):
            assert changed != original
            fields.write_text(changed)
            expect_rejection(review.review_prepared_queue_source, root, fields.name)
            expect_rejection(review.review_ack_only_source, root, fields.name)
        fields.write_text(original)
        # A partial receiver migration or loss of the post-Stop host fence
        # must fail the exact ACK source review, independently of queue math.
        receiver = root / "GCodeInput.cpp"
        old_receiver = receiver.read_text()
        assert old_receiver.count("Printer::printJob.hostCommandsBlocked()") == 2
        receiver.write_text(old_receiver.replace("Printer::printJob.hostCommandsBlocked()",
                                                  "Printer::printJob.commandsBlocked()", 1))
        expect_rejection(review.review_ack_only_source, root, receiver.name)
        receiver.write_text(old_receiver)
        job = root / "PrintJob.h"
        old_job = job.read_text()
        assert old_job.count("return commandsBlocked() || phase_ == Phase::PresentingStopped;") == 1
        job.write_text(old_job.replace("return commandsBlocked() || phase_ == Phase::PresentingStopped;",
                                       "return commandsBlocked();", 1))
        expect_rejection(review.review_ack_only_source, root, job.name)
        job.write_text(old_job)
        assert review.review_ack_only_source(root) > 0
        deadline = root / "CompareDeadline.h"
        old = deadline.read_text()
        assert old.endswith("\n\n")
        deadline.write_text(old[:-1])
        expect_rejection(review.review_prepared_queue_source, root, deadline.name)
        deadline.write_text(old)
        assert review.review_prepared_queue_source(root) == queue
        prefix_controls = check_prefix_mutations(root)
        observer_controls = check_observer_dependencies(root)
        assert review.review_prepared_queue_source(root) == queue
    print("Queue and ACK source spans, independent EOF/field mutation controls PASS")
    print(f"Emergency-prefix source spans: 21 pins, {prefix_controls} targeted mutation controls PASS")
    print(f"Queue source dependencies: {len(queue['sourceSpanSha256'])} pins, "
          f"{observer_controls} new activation/callee/flag mutation controls PASS; no linked-cost proof")


if __name__ == "__main__":
    main()
