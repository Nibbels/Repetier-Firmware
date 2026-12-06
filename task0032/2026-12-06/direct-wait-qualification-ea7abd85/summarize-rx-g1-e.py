"""Reproduce the selected finite RX/G1/E metrics from an exact canonical ZIP."""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

path = Path(sys.argv[1])
expected = "12a1188b3c4b548ba896da8d5db0c02a57965b92bc3dcbacdf185e2bddd1a34e"
assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
rows = []
with zipfile.ZipFile(path) as z:
    summary = json.loads(z.read("summary.json"))
    assert summary["sha"] == "ea7abd851b00f75242888c5e1de279d19c561539"
    assert not summary["failures"]
    board = field = record = None
    with z.open("task0032/linked-advance-debt.json") as f:
        for line in f:
            if line.startswith(b'    "RF'):
                m = re.match(rb'^    "(RF[^"]+)": \{', line)
                if m:
                    board = m[1].decode()
            if line.startswith(b'      "'):
                m = re.match(rb'^      "([^"]+)": ', line)
                if m:
                    field = m[1].decode()
                    record = None
            if field != "jointSustainedRxCases":
                continue
            if line == b"        {\n":
                record = [line]
                continue
            if record is None:
                continue
            record.append(line)
            if not re.match(rb"^        \},?\s*$", line):
                continue
            v = json.loads(b"".join(record).strip().rstrip(b","))
            record = None
            p, rx, sch, ac = (v[k] for k in ("actualPlanner", "actualRx", "receiveSchedule", "actualCommands"))
            g = [x for x in ac["frameCalls"] if x["decoded"].get("g") == 1]
            assert len(g) == len(p["publications"]) == 1
            gbytes = len(bytes.fromhex(g[0]["rawFrameHex"]))
            assert len(ac["frameCalls"]) == len(ac["executions"]) == 12
            assert rx["udrReads"] == sch["frames"] == 1728
            assert not rx["lostByteIds"] and rx["fifo2Certificate"]["sufficient"]
            assert v["finalPending"] == 0
            cost = {x["kind"]: x["ownBodyCycles"] for x in p["completedCalls"]
                    if x["kind"] in ("PrintLine::prepareQueueMove(", "MotionPlanner::prepareCheckedMove(", "MotionPlanner::updateLookahead(")}
            assert len(cost) == 3
            rows.append(dict(board=board, mode=v["oldOcrEqualitySensitivity"]["mode"],
                offered=rx["offeredFrames"], read=rx["udrReads"],
                commentBytes=sch["commentBytes"], commandBytes=sch["checkedCommandBytes"],
                g1Bytes=gbytes, plannedMoves=len(p["publications"]),
                offeredBytesPerSecond=sch["nominalOfferedBytesPerSecond"],
                fifoSlack=rx["fifo2Certificate"]["minimumObservedPairSlackCycles"],
                consumerBacklog=v["sustainedRxObservation"]["udrToConsumerBacklogUpper"],
                maxAtomicPending=v["maximumAtomicPending"], maxAgeCycles=v["maximumOutstandingAgeCycles"],
                finalPending=v["finalPending"], prepareQueueCycles=cost["PrintLine::prepareQueueMove("],
                prepareCheckedCycles=cost["MotionPlanner::prepareCheckedMove("],
                lookaheadCycles=cost["MotionPlanner::updateLookahead("],
                budgetCycles=gbytes*16000000//20000))
assert len(rows) == 8
print(json.dumps(rows, indent=2))
