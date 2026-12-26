"""Recompute the nine selected phase sweeps and compare unbranched replays.

Read only the plain stdout of replay.py. One file per case and delay.
No simulator imports or reliance on the printed SWEEP minimum.
"""

import ast
import json
from pathlib import Path
import sys

SHA = "ce532c78757fd675aa8905cb166600bee2ee52e3"
ELF = "4d9df1aa1ee7299bbb3ae03a7d720a0e7e2b521ce3cb51d8ba35f0f36a251cdb"
ZIP = "d54c0c85719cac0ee9d306e1fd1dc7a2a3d04f938aa0f8cca69046e920d152ef"
WIRE = {
    98: "0262606d11c0fd8ca2093642265d6eacfccb26ecd7d1d676843e103e8150f613",
    99: "19e84a502b6069053946c2bf2c234d6aaa28731c048dbcae1d96e5b702ce5fcc",
}
# port, speed, ACK policy, packet, optional earlier poll, earliest nominal start
CASES = (
    ("X19", 98, "256", 227, 0, 24772001),
    ("X19", 98, "batch", 214, 0, 23728001),
    ("X19", 98, "batch", 214, 23722926, 23722931),
    ("X44", 98, "0", 133, 0, 15461506),
    ("X44", 98, "batch", 214, 0, 23712001),
    ("X44", 98, "batch", 222, 0, 24512002),
    ("X44", 98, "batch", 222, 24509473, 24509478),
    ("X19", 99, "batch", 194, 0, 21616002),
    ("X44", 99, "0", 102, 0, 12134115),
)


def load(directory, case, delay, stall=0, *, refill=None):
    port, speed, policy, packet, poll, begin = case
    suffix = f"-poll{poll}" if poll else ""
    if stall:
        suffix += f"-stall{stall}"
    kind = "sweep" if delay is None else str(delay)
    name = f"{port}-{speed}-{policy}-{packet}-{kind}{suffix}.log"
    if refill is not None:
        assert not stall and delay == 316 and speed == 98
        name = f"{port}-{refill}.log"
    records = {}
    for line in (directory / name).read_text().splitlines():
        key, _, body = line.partition(" ")
        records.setdefault(key, []).append(body)
    setting = "X19 On" if port == "X19" else "X44 Auto"
    assert records["INPUT"] == [f"{SHA} {ELF} {ZIP} stream {setting}",
                                 f"RF2000-X44 v2-100 {speed*60} {WIRE[speed]}"]
    assert len(records.get("RESUME", [])) == int(bool(stall)), (name, "missing or unexpected stall")
    assert len(records.get("REFILL", [])) == int(refill not in (None, "window", "guard"))
    header, = records["PACKET"]
    j, tag, ack, queued, now, first, start, label, actual = header.split()
    assert (tag, queued, first, label) == ("wireACK", "queued", "first", "delay")
    assert (int(j), int(start), actual) == (packet, begin, str(delay))
    assert int(ack) < int(now) < begin and (not poll or int(ack) < poll <= int(now))
    return records


def sweep(rows, packet, begin):
    assert len(rows) == 640
    minima, histories = [], set()
    for delay, line in enumerate(rows):
        index, *reads = map(int, line.split())
        assert index == delay and len(reads) == 22
        assert all(x < y for x, y in zip(reads, reads[1:]))
        histories.add(tuple(reads))
        # Last two bytes also use a hypothetical immediately following
        # packet. Any host gap can only delay those wire deadlines.
        ready = begin + delay + 616
        slacks = [ready + 640*(i+2) - t for i, t in enumerate(reads)]
        assert 0 < min(slacks) and max(slacks) <= 1247
        minima.append((min(slacks), delay, 22*packet + slacks.index(min(slacks))))
    assert len(histories) == 640
    return minima[0], min(minima), sum(m <= 100 for m, _, _ in minima)


def full(records, case, reads, worst, *, refill=None):
    _, speed, policy, packet, _, begin = case
    margin, delay, byte = worst
    confirm, = records["CONFIRM"]
    d, arrival, *actual = map(int, confirm.split())
    assert d == delay and arrival == begin + delay + 616 and actual == reads

    def decode(key):
        text, = records[key]
        if key in ("JOINT", "SUSTAINED"):
            board, mode, feed, payload = text.split(" ", 3)
            assert (board, mode, int(feed)) == ("RF2000-X44", "v2-100", speed * 60)
            return ast.literal_eval(payload)
        return json.loads(text)

    j, e, v, h, phase, ack = map(decode, ("JOINT", "SUSTAINED", "V2", "JUNCTION", "PHASE", "ACKPHASE"))
    wire = h["wire"]
    assert (h["sha"], h["elf"], h["zip"]) == (SHA, ELF, ZIP)
    assert v["sha"] == SHA and v["sha256"] == WIRE[speed]
    assert all(r["releaseProof"] is False for r in (j, e, v, wire, ack))
    assert ack["policy"] == policy and j["rx"] == v["bytes"] == wire["bytes"] == 5632
    assert (v["firstN"], v["lastN"], v["creditPeak"]) == (15, 270, 110)
    assert ("REFILL" in records) == (refill is not None)
    if refill is not None:
        info, = map(json.loads, records["REFILL"])
        assert (info["port"], info["name"]) == (case[0], refill)
    expected = int(refill in ("late", "zero", "relaxed"))
    assert j["emptyBeforeEnd"] == wire["earlyEmpty"] == expected and wire["ringUpper"] <= 110
    assert e["net"] == v["netE"] == v["forward"] - v["reverse"] == 896
    assert e["pulses"] == v["forward"] + v["reverse"]
    if "RESUME" not in records and refill is None:
        assert e["pulses"] == 910
    assert e["peak"] == ack["e"]["peak"] <= e["pendingBound"] <= 22
    assert e["longest"] == ack["e"]["multiple"] < e["epochBound"]
    assert j["ovf"] == v["ovf"] == wire["ovf"] < 16384
    assert j["pwm"] == v["pwm"] == wire["pwm"] < 4032
    assert j["adc"] > 0 and j["lease"] > 0
    elapsed, pos, cpu = j["worst"]
    assert elapsed == sum(cpu.values()) == phase["read"] - phase["ready"]
    assert cpu[25] == 33 and phase["id"] == pos
    slack = 1280 - elapsed
    assert 0 < slack == ack["rx"]["actual"] == phase["slack"] <= margin
    assert slack <= v["fifoSlack"] == wire["fifoSlack"]
    if pos // 22 == packet:
        assert phase["read"] == reads[pos % 22] and slack == margin
        assert phase["ready"] == arrival + (pos % 22) * 640
    assert reads[byte % 22] + margin == arrival + 640*(byte % 22 + 2)
    mid, = (r for r in h["motion"] if r["window"] == "N17-269")
    assert len(h["motion"]) == 3 and v["peakQueue"] == 40
    for m in h["motion"]:
        assert (m["goal_mm_s"], m["ACKs_all"], m["E_net_all"]) == (speed, 256, 896)
        assert m["earlier_than_armed"] == m["above_vmax"] == 0
        assert m["empty_before_tail"] == expected
    approach, *short = h["segments"]
    assert len(short) == 255 and (approach[0], approach[1], approach[4]) == (1402, 4, 3)
    assert all(n in (30, 31) and delta in (3, 4) and gain == {30: 152, 31: 147}[n]
               for n, delta, _, period, gain in short)
    if speed == 98:
        assert approach[3] >= 1072 and min(r[3] for r in short) >= 2179
        assert mid["vmax_max"] <= 7344 and e["cap"] <= 17
    return dict(slack=slack, byte=pos, wire=v["fifoSlack"], cpu=cpu, x=mid["X_mm_s"],
                pulses=e["pulses"], reverse=v["reverse"], switches=v["directionChanges"],
                xEnd=v["xEnd"], minPeriod=min(r[3] for r in short), lead=e["cap"],
                fastest=mid["fastest_mm_s"], extra=mid["max_extra_us"], lag=j["lag"],
                adc=j["adc"], lease=j["lease"], ovf=j["ovf"], pwm=j["pwm"],
                pending=e["peak"], multiple=e["longest"], single=ack["e"]["singleton"])


def controls(rows, case, reads, worst, report):
    # Missing phase, substituted phase index, late final read, mismatch
    # after branching, and mutated downstream evidence must all fail.
    def rejects(fn, *args):
        try:
            fn(*args)
        except AssertionError:
            return
        raise AssertionError("altered phase evidence accepted")

    packet, begin = case[3], case[-1]
    rejects(sweep, rows[1:], packet, begin)
    rejects(sweep, [rows[1], *rows[1:]], packet, begin)
    late = rows[0].rsplit(" ", 1)[0] + " " + str(begin + 616 + 23*640)
    rejects(sweep, [late, *rows[1:]], packet, begin)
    rejects(full, report, case, [*reads[:-1], reads[-1] + 1], worst)
    for key, field, bad in (("V2", "netE", 895), ("PHASE", "read", 0), ("V2", "pwm", 4032)):
        replacement = json.loads(report[key][0])
        replacement[field] = bad
        rejects(full, {**report, key: [json.dumps(replacement)]}, case, reads, worst)


def check(directory, case):
    _, _, _, packet, _, begin = case
    record = load(directory, case, None)
    rows = record["READS"]
    base, worst, tight = sweep(rows, packet, begin)
    assert record["SWEEP"] == [f"{packet} 640 640 baseline {base} worst {worst} releaseProof=False"]
    report = load(directory, case, worst[1])
    reads = list(map(int, rows[worst[1]].split()[1:]))
    result = full(report, case, reads, worst)
    controls(rows, case, reads, worst, report)
    follow = [begin + worst[1] + 616 + (i+2)*640 - reads[i]
              for i in range(worst[2] % 22, min(worst[2] % 22 + 3, 22))]
    print(case, base, worst, "atMost100", tight, "next", follow, result, flush=True)
    if case[4]:
        for stall in (800000, 2400000):
            held = load(directory, case, worst[1], stall)
            summary, = held["RESUME"]
            successor, start, resume, end, depth, minimum, final = map(int, summary.split())
            assert successor == packet + 1 and resume - start == stall
            assert start >= begin + worst[1] + 22*640 and end > resume + 22*640 - 24
            assert 0 < minimum <= min(depth, final) <= max(depth, final) <= 40
            recovered = full(held, case, reads, worst)
            assert recovered["slack"] == result["slack"] and depth == 32
            assert recovered["pending"] == result["pending"] == 2
            assert minimum == (28 if stall == 800000 else {"X19": 12, "X44": 13}[case[0]])
            pairs = 0 if stall == 800000 else {"X19": 2, "X44": 1}[case[0]]
            assert recovered["reverse"] == result["reverse"] + pairs
            assert recovered["switches"] == result["switches"] + 2*pairs
            print("RESUME", case[0], stall, summary, recovered, flush=True)
    return result


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Pass the directory of 22 complete sweep and replay logs")
    results = [check(Path(sys.argv[1]), case) for case in CASES]
    assert [results[2]["slack"], results[6]["slack"]] == [61, 59]
    assert min(r["slack"] for r in results[:7]) == 59
    assert [r["slack"] for r in results[-2:]] == [56, 2]
    print("CHECKED", len(results)*640, "packet phases,", len(results), "full runs plus four stalls, releaseProof=False")
