"""Cross-check the window children against complete, unbranched replays.

Inputs are plain replay.py outputs. Read the independently selected 316
clock prefix from the previous 640-point sweeps, not from REFILL.
"""

import json
from pathlib import Path
import sys

from packet_check import CASES, load, sweep, full

PAIR = {"X19": (27288965, 27182278), "X44": (28185884, 28073562)}
NAMES = ("two", "one", "edge", "late", "zero", "relaxed", "three", "four")



def window(rows, zero):
    assert len(rows) == 193
    samples = {}
    for i, line in enumerate(rows):
        offset, ack, pub, depth, empty, reserve = map(int, line.split())
        assert offset == 500*i and 0 < reserve <= 1247
        assert zero-offset+14056 < ack < pub
        assert depth == int(offset >= 43500)
        if depth:
            assert not empty
        else:
            assert zero-offset <= empty < pub
        samples[offset] = (ack, pub, depth, empty, reserve)
    return samples


def guard(rows, port):
    boundary, third = PAIR[port]
    offsets = (-1, *range(0, 96001, 500), boundary-third)
    result = {}
    assert len(rows) == len(offsets) == 195
    for i, line in zip(offsets, rows, strict=True):
        a, ack, pub, prev, rate, slack, ts, ns, tc, nc = map(int, line.split())
        assert a == i and boundary-i+14056 < ack < ts < pub and 0 < slack <= 1247
        assert 2 <= prev <= ns <= 3 and 0 <= rate <= 31250
        if ns == 2:
            assert tc == nc == 0
        else:
            assert ts < tc < pub and prev <= nc <= ns
        assert bool(rate) == (nc == 3)
        result[i] = (ack, pub, prev, rate, ts, ns, nc, slack)
    first = 92000 if port == "X19" else 93500
    for lead, (_, _, depth, rate, _, _, _, _) in result.items():
        assert rate == (2533 if lead >= first else 0)
        assert depth == (3 if lead >= first else 2)
    assert sum(ns == 3 and nc == 2 for *_, ns, nc, slack in result.values()) == (
        31 if port == "X19" else 21
    )
    return result


def verify(m, port, name, samples, zero):
    line = {"X19": 230, "X44": 238}[port]
    start = {"X19": 23808001, "X44": 24608001}[port]
    assert (m["name"], m["port"], m["line"], m["releaseProof"]) == (name, port, line, False)
    first, done, ack, prepare, look, published = m["clocks"]
    assert m["gaps"] == [first-start, 64000, 128000, 320000, 240000]
    assert first + 14056 == done < ack < prepare < look < published
    assert ack < m["wireAck"] < m["hostAck"] and m["polls"] > 1
    assert m["last"] < m["retired"] < m["first"] < m["final"]
    assert published < m["first"] and m["innerMin"] >= 496
    assert m["stops"] == sorted(set(m["stops"]))
    assert all(16 <= i < 270 for i in m["stops"])
    if name in ("three", "four"):
        assert not any(i < line for i in m["stops"]) and m["steps"] == [30, 31]
        previous, current = m["join"]
        assert 0 < previous and 0 < current <= m["maxRate"]
        assert (previous, current) == ((2532, 2533) if name == "three" else (3036, 3037))
    else:
        assert m["stops"][0] == line-1
    depth = {"four": 4, "three": 3, "two": 2, "one": 1, "edge": 1, "late": 1,
             "zero": 0, "relaxed": 0}[name]
    assert m["depths"][:3] == [depth]*3
    if name == "late":
        assert m["depths"] == [1, 1, 1, 1, 0, 0]
    elif name == "relaxed":
        assert m["depths"] == [0, 0, 0, 0, 3 if port == "X19" else 4, 3]
    else:
        assert m["depths"] == [depth]*6
    if name in ("edge", "late"):
        offset = 43500 if name == "edge" else 43000
        assert zero-first == offset
        assert samples[offset][:4] == (ack, published, m["depths"][-1],
                                       0 if name == "edge" else m["retired"])
    if name == "relaxed":
        assert first-start == 4400000 and m["retired"] == zero
        assert len(m["warm"]) == 8
        events = m["warm"]
        for kind in ("warmup-publish", "warmup-retire"):
            assert sum(v["kind"] == kind for v in events) == 4
        assert m["reused"] == ([267,268,269,270] if port == "X19" else [])
        assert 0 < m["empty"] == events[0]["cycle"]-zero
    else:
        assert not m["warm"] and not m["reused"]
        assert m["empty"] == max(0, published - m["retired"])
        assert bool(m["empty"]) == (name in ("late", "zero"))
        if name == "late":
            assert m["hostAck"] < m["retired"] < published and m["depths"][-1] == 0
        if name == "zero":
            assert m["retired"] == zero == first - 1


def rejects(test, *args):
    try:
        test(*args)
    except AssertionError:
        return
    raise AssertionError("accepted altered refill record")


def check(directory, previous, case):
    port = case[0]
    zero = {"X19": 27703312, "X44": 28600478}[port]
    rows = load(directory, case, 316, refill="window")
    marker, = rows["SPLIT"]
    label, entered, end = marker.split()
    assert label == port and zero-100000 <= int(entered) < zero-96000 and int(end) == zero
    assert rows["WINDOW"] == [f"{port} 193 43500 43000 releaseProof=False"]
    samples = window(rows["SLICE"], zero)
    rejects(window, rows["SLICE"][1:], zero)
    rejects(window, [rows["SLICE"][1], *rows["SLICE"][1:]], zero)
    rejects(window, [rows["SLICE"][0].rsplit(" ",1)[0]+" 0", *rows["SLICE"][1:]], zero)
    early = [a for a, (ack, _, _, drain, _) in samples.items() if ack < drain]
    print(port, "empty despite ACK publication", len(early), "min packet reserve",
          min(s[-1] for s in samples.values()))

    probe = load(directory, case, 316, refill="guard")
    mark, = probe["SPLIT"]
    leg, instant, reference = mark.split()
    boundary, third = PAIR[port]
    assert leg == port and int(reference) == boundary and boundary-120000 <= int(instant) < third
    assert probe["GUARD"] == [f"{port} 195 releaseProof=False"]
    offers = guard(probe["SLICE"], port)
    rejects(guard, probe["SLICE"][:-1], port)
    rejects(guard, [probe["SLICE"][1], *probe["SLICE"][1:]], port)
    bad = probe["SLICE"][-1].split()
    bad[4] = "0"
    rejects(guard, [*probe["SLICE"][:-1], " ".join(bad)], port)
    for reason in ((2, 0), (3, 2), (3, 3)):
        hits = [a for a, fields in offers.items() if fields[5:7] == reason]
        print(port, "selection / commit", reason, len(hits), min(hits), max(hits))
    print(port, "positive entry at depth 2", sum(prev == 2 and rate > 0
           for _, _, prev, rate, *_ in offers.values()), "min reserve", min(v[-1] for v in offers.values()))
    sweep_rows = load(previous, case, None)["READS"]
    _, worst, _ = sweep(sweep_rows, case[3], case[-1])
    assert worst[1] == 316
    reads = list(map(int, sweep_rows[316].split()[1:]))
    results = {}
    for name in NAMES:
        run = load(directory, case, 316, refill=name)
        summary = full(run, case, reads, worst, refill=name)
        m, = map(json.loads, run["REFILL"])
        verify(m, port, name, samples, zero)
        for key, value in (("line",0), ("empty",-1), ("innerMin",495),
                           ("depths", [9]*6), ("retired",0), ("polls",0)):
            rejects(verify, dict(m, **{key:value}), port, name, samples, zero)
        results[name] = m
        if name in ("two", "three"):
            first, _, ack, _, look, pub = m["clocks"]
            rate = m.get("join", [0, 0])[1]
            assert offers[boundary-first][:6] == (ack, pub, m["depths"][-1], rate, look, m["depths"][4])
        assert summary["slack"] == worst[0]
        assert m["final"] == json.loads(run["V2"][0])["retired"]
        print("CHECK", port, name, json.dumps(summary, separators=(",", ":")))

    assert results["edge"]["hostAck"] == results["late"]["hostAck"]
    assert results["edge"]["retired"] == results["late"]["retired"]


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Pass refill and original packet-sweep directories")
    for case in (CASES[2], CASES[6]):
        check(Path(sys.argv[1]), Path(sys.argv[2]), case)
    print("16 full runs, 776 partial runs, 108 negative controls PASS")
