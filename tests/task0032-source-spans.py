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


def expect_rejection(check, root, filename):
    try:
        check(root)
    except AssertionError as error:
        # The mutation must reach the exact source pin, not some unrelated
        # preliminary check. CompareDeadline's terminator is also a guard.
        assert filename in str(error) or (filename == "CompareDeadline.h" and not str(error)), error
    else:
        raise AssertionError(("source mutation accepted", filename, check.__name__))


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
    print("Queue and ACK source spans, independent EOF/field mutation controls PASS")


if __name__ == "__main__":
    main()
