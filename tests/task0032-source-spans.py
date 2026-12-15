#!/usr/bin/env python3
"""Check reviewed queue/ACK/E-clock/slow-E sources before linked replays."""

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
from advance_service import review_elapsed_arrival_source

slow_spec = importlib.util.spec_from_file_location("slow_e_overflow", TOOLS / "slow-e-overflow.py")
slow = importlib.util.module_from_spec(slow_spec)
slow_spec.loader.exec_module(slow)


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
    limits = "static constexpr uint16_t receiveBufferSize"
    cases = (
        ("implicit host window expansion", "UsbSerial.h", limits,
         (("hostReceiveCredit = 127;", "hostReceiveCredit = receiveCapacity;"),)),
        ("implicit visit expansion", "UsbSerial.h", limits,
         (("receiveVisitLimit = 127;", "receiveVisitLimit = receiveCapacity;"),)),
        ("bypass visit limit", "GCodeInput.cpp", "void GCodeInput::readFrame()",
         (("budget = UsbSerial::receiveVisitLimit;", "budget = UsbSerial::receiveCapacity;"),)),
        ("stale preview after read", "GCodeInput.cpp", "void GCodeInput::readFrame()",
         (("serialReceive.timeOfLastDataPacket = now;\n    previewedSize = 0;",
           "serialReceive.timeOfLastDataPacket = now;"),)),
        ("stale preview after discard", "GCodeInput.cpp", "static void discardUnadmittedFrame()",
         (("    markerFreePrefix = 0;\n    previewedSize = 0;", "    markerFreePrefix = 0;"),)),
        ("preview during frame admission", "GCodeInput.cpp", raw_scan,
         (("rx.size == previewedSize || admittingFrame", "rx.size == previewedSize"),)),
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
    assert len(cases) == 17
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


def check_elapsed_arrival_dependencies(root):
    """The read-only balance snapshot does not relax E-clock source review."""
    class SourceArchive:
        def read(self, name):
            return (root / name).read_bytes()

        def namelist(self):
            return [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]

    archive = SourceArchive()
    baseline = review_elapsed_arrival_source(archive, "")
    assert baseline["reviewed"] and baseline["linkedOwnershipStillRequired"]
    assert not baseline["releaseProof"] and len(baseline["sourceSpanSha256"]) == 6
    cases = (
        ("ExtrusionOutput.h", "class ExtrusionOutput {",
         "int32_t nominalBalanceLocked() const { return int32_t(pendingSteps_) - leadSteps_; }",
         "int32_t nominalBalanceLocked() { clearSteps(); return 0; }"),
        ("ExtrusionOutput.h", "class ExtrusionOutput {",
         "cooldownRemaining_ = wait;", "cooldownRemaining_ = 0;"),
        ("ExtrusionOutput.h", "class ExtrusionOutput {",
         "advanceDirectionDelay = 40;", "advanceDirectionDelay = 39;"),
        ("HAL.cpp", "// Compute the full-width bookkeeping before sampling",
         "cooldownRemaining_ = stepInterval_;", "cooldownRemaining_ = 0;"),
        ("HAL.cpp", "// Compute the full-width bookkeeping before sampling",
         "    TIFR0 = _BV(OCF0A);\n    const uint8_t counter = TCNT0;",
         "    const uint8_t counter = TCNT0;"),
    )
    for filename, start, before, after in cases:
        path = root / filename
        original = path.read_text()
        assert original.count(before) == 1, (filename, before)
        try:
            path.write_text(original.replace(before, after, 1))
            try:
                review_elapsed_arrival_source(archive, "")
            except AssertionError as error:
                # Each owner mutation must fail its own exact source span.
                assert len(error.args) == 1 and isinstance(error.args[0], tuple), error
                assert error.args[0][1:3] == (filename, start), error
            else:
                raise AssertionError(("unreviewed E-clock owner accepted", filename, start))
        finally:
            path.write_text(original)

    # A new raw/alias writer outside all selected spans must independently
    # fail the complete register-owner inventory, not merely a fingerprint.
    extra = root / "UnreviewedArrivalWriter.cpp"
    assert not extra.exists()
    for register in ("OCR0A", "EXTRUDER_OCR"):
        assignment = register + " = 0;"
        try:
            extra.write_text("void unreviewedArrivalWriter() { " + assignment + " }\n")
            try:
                review_elapsed_arrival_source(archive, "")
            except AssertionError as error:
                assert len(error.args) == 1 and isinstance(error.args[0], tuple), error
                assert error.args[0][0] == "" and len(error.args[0]) == 2, error
                assert (extra.name, assignment) in error.args[0][1], error
            else:
                raise AssertionError(("unreviewed E-clock register writer accepted", register))
        finally:
            extra.unlink()
    assert review_elapsed_arrival_source(archive, "") == baseline
    return len(cases) + 2


def check_slow_epoch_dependencies(root):
    """The maintained plateau premise binds complete sources and PWM owners."""
    board = "RF1000"
    prefix = board + "/build/sketch/"

    class SourceArchive:
        def read(self, name):
            assert name.startswith(prefix)
            path = root / name[len(prefix):]
            # Match Arduino's generated provenance line, retaining every
            # original source byte. Run the actual archive verifier below.
            return ('#line 1 "' + path.as_posix() + '"\n').encode() + path.read_bytes()

        def namelist(self):
            return [prefix + p.relative_to(root).as_posix()
                    for p in root.rglob("*") if p.is_file()]

    archive = SourceArchive()
    required = {
        "HAL.cpp", "TemperatureAdcDomain.h", "HAL.h", "RMathBounds.h",
        "PartFanControl.h", "TemperatureReading.h", "StepExecutor.cpp",
        "ExtrusionOutput.h", "CompareDeadline.h", "FirmwareMain.cpp", "Motion.h",
        "ManualMotion.h", "PrintJob.h", "MoveQueue.h", "ZMotion.cpp", "ZMotion.h",
        "PreparedQueuedProfile.h", "ExtrusionCompensation.h", "ComparePhaseClock.h",
        "ExactQueuedPeriod.h", "PreparedDirectProfile.h", "StepExecutor.h",
        "SenseOffsetControl.h", "SenseOffsetMinimum.h",
    }

    def checked_identity():
        actual = slow.source_identity(archive, board)
        assert set(actual) == required, ("slow-E required sources", required - set(actual),
                                         set(actual) - required)
        return actual

    baseline = checked_identity()
    assert len(baseline) == 24
    cases = (
        ("SenseOffsetControl.h", "++positiveSteps_;", "Printer::extrusionOutput.addSteps(1);"),
        ("SenseOffsetControl.h",
         "if (observation_ != Observation::Idle) observation_ = Observation::Revoked;",
         "Printer::extrusionOutput.clearSteps();"),
        ("SenseOffsetMinimum.h", "Change activate(PrintLine& move,int32_t executedZ){",
         "Change activate(PrintLine& move,int32_t executedZ){move.delta[X_AXIS]=0;"),
        ("StepExecutor.cpp", "Printer::senseOffsetControl.positiveBaseStepLocked();",
         "Printer::extrusionOutput.addSteps(dir);"),
        ("ExtrusionOutput.h",
         "int32_t nominalBalanceLocked() const { return int32_t(pendingSteps_) - leadSteps_; }",
         "int32_t nominalBalanceLocked() { clearSteps(); return 0; }"),
    )
    for filename, before, after in cases:
        path = root / filename
        original = path.read_text()
        assert original.count(before) == 1, (filename, before)
        try:
            path.write_text(original.replace(before, after, 1))
            try:
                checked_identity()
            except AssertionError as error:
                assert len(error.args) == 1 and isinstance(error.args[0], tuple), error
                assert error.args[0][:2] == (board, "re-review source epoch"), error
                actual = error.args[0][2]
                assert set(actual) == required, error
                assert {name for name in actual if actual[name] != baseline[name]} == {filename}, error
            else:
                raise AssertionError(("unreviewed slow-E side effect accepted", filename))
        finally:
            path.write_text(original)

    # A callee must not disappear from review while all remaining pins pass.
    for filename in ("SenseOffsetControl.h", "SenseOffsetMinimum.h"):
        pin = slow.PINS.pop(filename)
        try:
            try:
                checked_identity()
            except AssertionError as error:
                assert error.args == (("slow-E required sources", {filename}, set()),), error
            else:
                raise AssertionError(("missing slow-E callee pin accepted", filename))
        finally:
            slow.PINS[filename] = pin

    # An unpinned file must still fail the complete three-site register
    # inventory. Test the raw register and its supported alias independently.
    extra = root / "UnreviewedPwmOwner.cpp"
    assert not extra.exists()
    for register in ("OCR0B", "PWM_OCR"):
        assignment = register + " = 0;"
        try:
            extra.write_text("void unreviewedPwmOwner() {\n    " + assignment + "\n}\n")
            try:
                checked_identity()
            except AssertionError as error:
                assert len(error.args) == 1 and isinstance(error.args[0], tuple), error
                assert error.args[0][:2] == (board, "re-review PWM register ownership"), error
                assert (extra.name, assignment) in error.args[0][2], error
            else:
                raise AssertionError(("unreviewed PWM owner accepted", register))
        finally:
            extra.unlink()
    assert checked_identity() == baseline
    return len(cases) + 4


def main():
    firmware = ROOT / "Repetier"
    queue = review.review_prepared_queue_source(firmware)
    assert queue["reviewed"] and not queue["releaseProof"]
    assert review.review_ack_only_source(firmware) > 0
    assert queue["sourceSpanSha256"]["GCodeFields.h:namespace GCodeFields {"] == (
        "d9b08265e138b83aaf30ddd6affea9ed0a7e96a424bc3dcbad6345fbd3bba4e5")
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
        # A change in the mode bit or the energy-transfer guard must
        # invalidate the ordinary, unpaired prepared-slot review.
        for name, anchor, mutation in (
                ("Motion.h", "FLAG_JOIN_GRID = 64", "FLAG_JOIN_GRID = 32"),
                ("StepExecutor.cpp", "if (!(move.joinFlags & FLAG_JOIN_GRID))",
                 "if (move.joinFlags & FLAG_JOIN_GRID)")):
            path = root / name
            contents = path.read_text()
            assert contents.count(anchor) == 1
            path.write_text(contents.replace(anchor, mutation))
            expect_rejection(review.review_prepared_queue_source, root, name)
            path.write_text(contents)
        assert review.review_prepared_queue_source(root) == queue
        prefix_controls = check_prefix_mutations(root)
        observer_controls = check_observer_dependencies(root)
        arrival_controls = check_elapsed_arrival_dependencies(root)
        slow_controls = check_slow_epoch_dependencies(root)
        assert review.review_prepared_queue_source(root) == queue
    print("Queue and ACK source spans, independent EOF/field mutation controls PASS")
    print(f"Emergency-prefix source spans: 21 pins, {prefix_controls} targeted mutation controls PASS")
    print(f"Queue source dependencies: {len(queue['sourceSpanSha256'])} pins, "
          f"{observer_controls} new activation/callee/flag mutation controls PASS; no linked-cost proof")
    print(f"E-clock arrival source: 6 exact pins, {arrival_controls} owner/register mutation controls PASS; "
          "linked ownership and foreground-mask bounds still required")
    print(f"Slow-E epoch source: 24 exact pins, 3 PWM sites, {slow_controls} side-effect/pin/owner "
          "mutation controls PASS; unchanged epoch and actual linked costs still required")


if __name__ == "__main__":
    main()
