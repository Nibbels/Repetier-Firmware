#!/usr/bin/env python3
"""Read the two exact canonical ZIPs; no new simulation."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import sys
import zipfile

manifest = json.loads(Path(__file__).with_name("manifest.json").read_text())
assert len(sys.argv) == 3
names = [x["board"] for x in manifest["boards"]]
for arg, inp in zip(sys.argv[1:], manifest["inputs"]):
    info = inp["canonical"]
    p = Path(arg)
    assert hashlib.sha256(p.read_bytes()).hexdigest() == info["zipSha256"]
    with zipfile.ZipFile(p) as z:
        def read(name):
            raw = z.read(name)
            assert hashlib.sha256(raw).hexdigest() == info["members"][name]
            return raw
        summary = json.loads(z.read("summary.json"))
        assert summary["sha"] == inp["tested"] and not summary["failures"]
        a = json.loads(read("task0032/advance-service.json"))
        e = json.loads(read("task0032/e-service-admission.json"))
        assert a["testedMerge"] == e["testedMerge"] == inp["tested"]
        raw = read("task0032/linked-advance-debt.json")
        # Limit JSON decoding to the four relevant arrays, not the 390MB report.
        marker = b'\n      "jointSustainedRxCases": ['
        board_marker = lambda name: b'\n    "' + name.encode() + b'": {'
        for expected in manifest["boards"]:
            board = expected["board"]
            at = raw.index(board_marker(board))
            k = raw.index(marker, at)
            assert max((raw.rfind(board_marker(name), 0, k), name) for name in names)[1] == board
            i = k + len(marker) - 1
            j = raw.index(b'\n      ]', i) + len(b'\n      ]')
            cases = json.loads(raw[i:j])
            assert len(cases) == 2
            for row in cases:
                p = row["actualPlanner"]
                calls = p["completedCalls"]
                def one(kind):
                    c, = [v for v in calls if v["kind"] == kind]
                    return c
                q = one("PrintLine::prepareQueueMove(")
                m = one("MotionPlanner::prepareCheckedMove(")
                l = one("MotionPlanner::updateLookahead(")
                cal = [v for v in calls if v["kind"] == "gcodeExtrusionCalibrated("]
                assert q["start"] < m["start"] < m["end"] < l["start"] < l["end"] < q["end"]
                assert all(v["end"] <= q["start"] for v in cal)
                assert q["countAtEntry"] == 1 and len(p["publications"]) == 1
                assert not row["actualRx"]["lostByteIds"] and row["nominalRetryCount"] == row["finalPending"] == 0
                measured = dict(prepareQueue=q["ownBodyCycles"], prepareChecked=m["ownBodyCycles"],
                    lookahead=l["ownBodyCycles"], prepareRemainder=q["ownBodyCycles"]-m["ownBodyCycles"]-l["ownBodyCycles"],
                    extrusionCalibrationChecks=sum(v["ownBodyCycles"] for v in cal),
                    atomicPending=row["maximumAtomicPending"], ageCycles=row["maximumOutstandingAgeCycles"],
                    observedCompareResponse=row["maximumCompareResponseCycles"])
                assert all(expected[k] == v for k,v in measured.items())
            v = a["boards"][board]
            I = e["boards"][board]["periodTicks"]
            C = v["ownInvocationUpperCycles"]
            L = v["pendingAdmission"]["pendingToSelectionUpperCycles"]
            assert I == expected["intervalTicks"] and C == expected["ownCompareUpper"] and L == expected["pendingResponseUpper"]
            assert e["boards"][board]["conditionalDensePlateau"]["5000-419430"]["conditionalSustainedSupplyTargets"]["sufficientCompareResponseTargetCycles"] == expected["responseTarget5000ECMP"]
            k = (I+253)//254
            print(inp["pr"], board, measured, "conditional busy slope",
                  float(Fraction(16000000,64*(I+2*k)+k*(C+L))), "physical ceiling",
                  float(Fraction(16000000,64*I+1)))
            assert summary["targets"][board]["flash_bytes"] == expected["flash"+str(inp["pr"])]
            assert summary["targets"][board]["global_sram_bytes"] == expected["staticSram"]
        del raw
        if inp["pr"] == 142:
            host = read("host/host-messages.txt")
            assert host.count(b" PASS") == 5 and host.count(b"Config:JerkZ:0.30") == 15
            assert host.count(b"Config:JerkZ:0.28") == 5 and host.count(b"[M119-aborted]") == 5
