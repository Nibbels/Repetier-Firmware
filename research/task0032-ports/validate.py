"""Independent assertions on the complete AVR execution after five-command recovery."""

from unittest.mock import patch
import struct, hashlib


def frame(n):
    payload = struct.pack("<HHBfff", 0x1CD, n, 1, (n - 15) / 4, (n - 15) / 64, 3600.0)
    return payload + bytes(
        [sum(payload) % 255, sum((len(payload) - i) * x for i, x in enumerate(payload)) % 255]
    )


assert (
    hashlib.sha256(b"".join(frame(i) for i in range(16, 272))).hexdigest()
    == "eb2d4a3eecee390230768c2202edbfa71621fba8801f79ba8332acffc47e66ec"
)


def check(r, port, loss, stale, start):
    flags = bytes(64)
    sequence = list(range(16, 64))
    good = [frame(n) for n in sequence]
    more = flags + frame(47) + flags + frame(49) if stale else b""
    damaged = frame(48)[:-1] + bytes([frame(48)[-1] ^ 1])
    drop = b"" if loss else damaged
    prefix = b"".join(good[:32]) + drop + b"".join(good[33:37])
    wire = prefix + more + flags + b"".join(good[32:])
    p, c, e, h, a, rx, tx = [
        r[k]
        for k in (
            "actualPlanner",
            "actualCommands",
            "extrusion",
            "hostCredit",
            "actualPeripherals",
            "actualRx",
            "actualTx",
        )
    ]
    assert (
        bytes.fromhex(c["inputHex"]) == b"".join(good)
        and r["inputFrameSha256"] == hashlib.sha256(wire).hexdigest()
    )
    assert rx["udrReads"] == r["inputBytes"] == len(wire)
    assert (
        not rx["lostByteIds"] and not rx["firmwareLossFlags"] and not rx["dorEvents"] and not rx["suppressed"]
    )
    assert (
        rx["softwareRingConsumedBytes"] + rx["discarded"] == len(wire)
        and not rx["softwareRingRemainingBytes"]
    )
    assert bytes.fromhex(c["discarded"]) == prefix[627:] and rx["discarded"] == len(prefix) - 627
    rd = rx["byteReads"]
    assert bytes(v["value"] for v in rd) == wire
    assert all(
        v["id"] == i and v["status"] == 0 and 0 < v["readComplete"] - v["complete"] < 1280
        for i, v in enumerate(rd)
    )
    assert rx["fifo2Certificate"]["sufficient"]
    reply = (b"" if loss else b"Error:Wrong checksum\r\n") + b"\r\nResend:48\r\nok\r\n"
    ack = [b"ok %d\r\n" % n for n in sequence]
    before = b"".join(ack[:32]) + reply
    f = tx["completedFrames"]
    assert bytes(v["value"] for v in f) == before + b"".join(ack[32:])
    assert h["limit"] == 127 and h["peakReservedBytes"] == 114 and len(h["acknowledgements"]) == 48
    assert all(x["queued"] == h["commands"][32]["queued"] for x in h["commands"][32:37])
    assert (
        h["acknowledgements"][31]["receivedAt"]
        <= h["commands"][32]["queued"]
        < rd[len(prefix) - 1]["complete"]
        < c["rejectedAt"]
        < c["rearmAt"]
        < f[len(before) - 1]["complete"]
    )
    assert h["commands"][37]["queued"] >= h["acknowledgements"][36]["receivedAt"]
    resume = rd[len(prefix)]["start"]
    assert resume == max(start, f[len(before) - 1]["complete"] + 640)
    fresh = resume + len(more) * 640
    assert all(
        x["start"] == resume + i * 640
        for i, x in enumerate(rd[len(prefix) : len(prefix) + len(more) + 64 + 95])
    )
    if stale:
        cuts = c["rejections"]
        assert (
            len(cuts) == 3
            and cuts[0] == c["rejectedAt"]
            and resume < cuts[1] < cuts[2] < c["admissions"][32]["cycle"]
        )
    assert fresh + (64 + 19) * 640 - 24 <= c["admissions"][32]["cycle"]
    for k in ("admissions", "ackTimeline", "retirements"):
        assert [x["line"] for x in c[k]] == sequence
    assert [x["decoded"]["line"] for x in c["executions"]] == sequence
    assert [v["generation"] for v in p["publications"]] == sequence
    assert all(
        [x["generation"] for x in p[k]] == [-3, -2, -1] + sequence for k in ("retirements", "activations")
    )
    edges = [v for v in p["physicalXYZEdges"] if v["axis"] == "X" and v["value"]]
    intervals = r["armedPrimaryPeriods"]
    assert [x["generation"] for x in intervals] == [x["generation"] for x in edges]
    assert len(edges) == 3617 and sum(x["sign"] for x in edges) == 829
    assert all(y["cycle"] - x["cycle"] >= t["period"] > 0 for x, y, t in zip(edges, edges[1:], intervals[1:]))
    assert p["signedPhysicalXYZ"] == p["signedNominalXYZ"] == [829, 0, 0]
    assert e["nominalSteps"] == e["signedPhysicalSteps"] == sum(q["sign"] for q in e["pulses"]) == 210
    assert not e["finalPending"] and not e["finalLead"]
    assert all(q["fall"] - q["cycle"] >= 31 for q in e["pulses"])
    assert all(
        y["cycle"] - x["fall"] >= 31 and y["cycle"] - x["cycle"] >= 2305
        for x, y in zip(e["pulses"], e["pulses"][1:])
    )
    empty = [x["cycle"] for x in p["countEvents"] if x["count"] == 0]
    acts = p["activations"]
    transition = acts[34]["endRate"], acts[35]["startRate"]
    assert acts[34]["generation"] == 47 and acts[35]["generation"] == 48
    assert transition == ((0, 0) if start else (4167, 4167))
    assert len(empty) == 1 + bool(start) and empty[-1] > edges[-1]["cycle"]
    if start:
        assert empty[0] < resume
        assert sum(x["sign"] for x in e["pulses"] if x["cycle"] < resume) == 140
        assert all(x["fall"] < resume for x in e["pulses"] if x["cycle"] < resume)
        assert sum(1 for x in p["countEvents"] if x["kind"] == "warmup-publish") == 4
    grants = a["actualPoweredLease"]["grants"]
    assert all(x["duty"] == 255 for x in grants)
    assert (
        len(grants)
        == len(a["watchdogResetInstructions"])
        == r["actualForeground"]["thermalCompletions"]
        == (11 if start else 8)
    )
    assert (
        a["actualPoweredLease"]["minimumObservedLeaseLeftTicks"] > 4
        and not a["adc"]["lostResultsWhileLocked"]
    )
    assert not a["accessory"]["mainsOn"] and a["accessory"]["setting"] == (
        "X19 On" if port == "X19" else "X44 Auto"
    )
    return dict(
        rx=len(wire),
        tx=len(f),
        discarded=rx["discarded"],
        observedSlack=rx["fifo2Certificate"]["minimumObservedPairSlackCycles"],
        pulses=len(e["pulses"]),
        peak=e["maximumObservedPending"],
        transition=transition,
        empty=empty,
        Edrain=e["pulses"][-1]["cycle"] - empty[-1],
        grants=len(grants),
        stack=r["actualForeground"]["stackObserved"],
        releaseProof=False,
    )


def controls(row, args):
    p, c, e, rx, tx, a = [
        row[k]
        for k in ("actualPlanner", "actualCommands", "extrusion", "actualRx", "actualTx", "actualPeripherals")
    ]
    changes = [
        (rx["byteReads"][607], "value"),
        (tx["completedFrames"][226], "value"),
        (c["admissions"][32], "cycle"),
        (c["executions"][32]["decoded"], "line"),
        (p["retirements"][35], "generation"),
        (e["pulses"][-1], "sign"),
        (e, "finalPending"),
        (e, "finalLead"),
        (a["actualPoweredLease"]["grants"][2], "duty"),
        (a["accessory"], "mainsOn"),
        (rx, "discarded"),
        (row["armedPrimaryPeriods"][126], "period"),
    ]
    for el, k in changes:
        with patch.dict(el, {k: (10**9 if k == "period" else 0 if k == "cycle" else el[k] ^ 1)}):
            try:
                check(row, *args)
            except AssertionError:
                continue
            raise AssertionError(("missed fault", k))
    return len(changes)
