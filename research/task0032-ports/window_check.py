"""Check four full ADC/mask runs and two bounded 640-phase UDR sweeps."""

import ast
from collections import namedtuple
from hashlib import sha256
import json
from pathlib import Path
import sys
from packet_check import CASES, SHA, ELF, ZIP, load, sweep, full
from rx_observer import FIRST, TARGET, EVENT_SITES, event_mask
from adc_phase import X44_EXCLUDED, X44_OFF_EDGE

Bounds = namedtuple("Bounds", "base caps idle keys")

# Independent reference for the two wire openings. Digest only the 640
# READS lines with LF, including the last LF. Ignore wall-clock progress.
PROBES = {
    "X19": (
        256,
        43253042,
        43253042,
        22,
        42,
        59,
        "a81c0f84ffdc83534b2a575434f41e94e289802d5984c2fda6580ed637d323dd",
    ),
    "X44": (
        223,
        24902919,
        29008001,
        110,
        57,
        44,
        "36b7d33e39b96b5533246e958d184740a4daffe364268b6b05662774891b1918",
    ),
}


def prices(lines):
    assert lines[0].startswith(f"INPUT {SHA} {ELF} {ZIP} intervals ")
    board = "RF2000-X44"

    def pick(label):
        (value,) = (x for x in lines if x.startswith(f"{label} {board} "))
        suffix = " releaseProof=False"
        assert value.endswith(suffix)
        return value.removesuffix(suffix)

    adc = pick("RX_ADC")
    stem, raw = adc.split(" {")
    caps = ast.literal_eval("{" + raw)
    gate, tail = stem.split(" tail ")
    assert ast.literal_eval(tail) == (0x12DF2, 215, 501)
    pre, resume = map(ast.literal_eval, gate.split(" gate ")[1].split(" resume "))
    assert pre == [172, 347, 430, 432, 434, 436]
    assert resume == [v - pre[0] for v in pre]
    masks, rows = pick("PWM_EVENTS").split(" rows by wraps ")
    base = dict(
        zip(ast.literal_eval(masks.split(" masks ")[1]), ast.literal_eval(rows)[0], strict=True)
    )
    idle = ast.literal_eval(pick("RX_IDLE").split(" ", 2)[2])
    assert base[12] == 756 and caps["wide"] is None
    assert idle["foreground"] == 379 and idle["residual"] == 454
    assert caps["nested"] == 431 and caps["foreground"] == 166
    keys = ast.literal_eval(pick("RX_KEYS").split(" ", 2)[2])
    tables = ast.literal_eval(pick("ADC_PHASE").split(" ", 2)[2].replace("} {", "}, {"))
    assert tables == (keys["plain"], keys["released"])
    assert keys["released"]["none"] == 572 < base[12]
    return Bounds(base, caps, idle, keys)


def check_pwm(record, adc, clocks, bounds):
    """Classify a complete COMPB trace before applying any conditional cost."""
    n = record["pwm"]
    # One 1.024 ms overflow per four COMPB periods. The first X19
    # directed and second X44 ADC cases execute OVF before COMPB.
    overflow_first = n in (5792, 6496)
    completed = (n - 1) // 4 + int(overflow_first)
    ms, fraction = divmod(128 * completed, 125)
    assert record["clockBefore"] == [ms, fraction]
    before = fraction - 3 if overflow_first else fraction
    assert 0 <= before and before + 3 < 125
    assert record["seed"] == 204 and record["phase"] == (204 + 2 * (n - 1)) % 256
    mask = event_mask(n, record["seed"])
    assert mask == (12 if adc else 0)
    pcs = record["pcs"]
    # The X44 sweep's COMPB is top-level. The boundary callback sees
    # its foreground return address before finish_peripheral clears
    # the service, even though that opcode is outside the COMPB time.
    if n == 6080:
        assert pcs[-1] == 0x3BC7A
        pcs = pcs[:-1]
    assert pcs[:2] == [22 * 4, 0x12486]
    assert pcs[-1] == 0x1286E
    sites = [pc for pc in pcs if pc in EVENT_SITES]
    assert sites == ([0x126F6, 0x1273E] if adc else [])
    if "case" in record:
        assert record["events"] == mask and record["sites"] == sites
    assert clocks <= bounds.base[mask]
    if adc:
        assert n % 39 and n % 391
        assert not set(pcs).intersection(X44_EXCLUDED + X44_OFF_EDGE)
        assert clocks <= bounds.keys["released"]["none"]
        assert len(pcs) == (334 if n == 10560 else 332)


def pwm_controls(record, bounds):
    # Test the shared PC classifier once. Leave the observed length,
    # clock counts and event sites intact while changing one interior PC.
    blocked = X44_EXCLUDED + X44_OFF_EDGE
    assert len(set(blocked)) == len(blocked) == 27
    for pc in blocked:
        changed = record["pcs"].copy()
        changed[2] = pc
        try:
            check_pwm(dict(record, pcs=changed), True, record["cost"]["22"], bounds)
        except AssertionError:
            continue
        raise AssertionError(f"unclassified COMPB PC {pc:#x} accepted")
    print("PWM_CONTROLS", len(blocked), "releaseProof=False")


def key_path(bounds, kind, clocks, elapsed, reads):
    """Compare only the three initial reads covered by the local chain."""
    idle = kind == "idle"
    mode = "idle" if idle else "move"
    budget = bounds.idle["residual"] if idle else bounds.caps[kind]
    # B is first in foreground, or second at the first new T1 gate.
    # For idle it is the first of two nested services, followed by OVF.
    i = int(kind == "nested")
    for suffix in ("normal", "fraction"):
        row = bounds.keys["paths"][mode + "_" + suffix]
        assert bounds.keys["released"]["none"] <= row["pwmLimit"] < bounds.base[12]
        assert all(
            t <= u < 1280 + j * 640
            for j, (t, u) in enumerate(zip(reads, row["reads"], strict=True))
        )
        # At completion two only the remaining PWM work competes.
        # The unfiltered mask-12 bound cannot certify these histories.
        assert 0 < clocks - elapsed <= row["carry"][i] <= budget < bounds.base[12] - elapsed
    return clocks, clocks - elapsed, budget, bounds.base[12] - elapsed


def windows(port, name, rows, bounds):
    first, second = map(json.loads, rows["RX_WINDOW"])
    ready = first["ready"]
    start, cli, top = rows["RX_CLI"][0].split()
    assert len(rows["RX_CLI"]) == 1 and int(start) == ready - 1 and cli == "0x12df2"
    assert 0 < int(top) < 65280
    (entry,) = map(int, rows["RX_T1"])
    assert rows["RX_SELECT"] == [f"{ready+first['ages'][0]-33} 0x28520"]
    assert entry == ready + (294 if port == "X19" else 770)
    (confirm,) = rows["CONFIRM"]
    delay, arrived, *ticks = map(int, confirm.split())
    assert ready == arrived == FIRST[port][0] and delay == 316
    stall, target, fg, age = TARGET[name][port]
    assert first["pwm"] == FIRST[port][1] and second["pwm"] == target
    assert second["cost"]["0"] == fg and second["ages"][0] == age and second["elapsed"] is None
    assert len(ticks) == 22
    for i, window in enumerate((first, second)):
        mask = window["masked"]
        cost = window["cost"]
        ages = window["ages"]
        assert window["port"] == port and window["case"] == name and window["releaseProof"] is False
        assert window["packet"] == (214 if port == "X19" else 222) + i
        check_pwm(window, i == 0 or name == "adc", cost["22"], bounds)
        assert cost["25"] == 33 and sum(cost.values()) == ages[0]
        assert len(ages) == 22 and min(ages) >= 33 and max(ages) < 1280
        assert all(x < y + 640 for x, y in zip(ages, ages[1:]))
        if i == 0:
            assert mask == 212 and cost["17"] == 550 and cost["23"] == 80 and cost["22"] == 554
            assert elapsed_matches(first, entry)
            assert all(ticks[j] == ready + 640 * j + ages[j] for j in range(22))
            kind = "nested" if port == "X19" else "foreground"
            key_path(bounds, kind, cost["22"], first["elapsed"], [t - ready for t in ticks[:3]])
        elif name == "adc":
            assert cost["22"] == 554 and cost["23"] == 80 and cost["0"] > 6
            if port == "X19":
                assert cost["0"] == 10 and mask == cost["17"] == 212
            else:
                assert mask == 50 and cost["0"] == 52 and cost["17"] == 165
        else:
            assert mask == (365 if port == "X19" else 208)
            assert cost == {"0": mask + 2, "22": 264, "25": 33}
    (refill,) = map(json.loads, rows["REFILL"])
    assert refill["gaps"] == [stall, 64000, 128000, 320000, 240000]
    assert refill["releaseProof"] is False and not refill["empty"]
    assert len(refill["depths"]) == 6 and len(refill["join"]) == 2
    wire, done, published, prepare, selection, commit = refill["clocks"]
    assert wire == (23808001 if port == "X19" else 24608001) + stall
    assert refill["line"] == second["packet"] + 15
    assert second["ready"] == wire + 616 and done == second["ready"] + 21 * 640
    assert done < published < prepare < selection < commit < refill["retired"]
    assert done + second["ages"][-1] < published
    assert min(refill["depths"]) > 2 and min(refill["join"]) > 0
    return [
        (v["events"], v["cost"]["22"], min(1280 - age for age in v["ages"]))
        for v in (first, second)
    ]


def elapsed_matches(first, entry):
    # The overflow service runs first on X19. On X44 the PWM is the
    # foreground service, with two clocks before the new T1.
    start = entry + 165 if first["port"] == "X19" else entry - 2 - first["cost"]["22"]
    return first["elapsed"] == first["ready"] + 640 - start


def path_zero(port, witness, ready, ticks, bounds):
    """Relate the first phase to the local path costs, never to the entire stream."""
    water = port == "X19"
    assert witness["port"] == port and witness["releaseProof"] is False
    n = witness["pwm"]
    assert n == (10560 if water else 6080) and witness["tov3"] == []
    idle = bounds.idle
    start, end = witness["edges"]
    assert start[0] == ready and start[2] == "cli"
    assert 0 <= start[3] <= end[3] < 65529
    assert all(t // 256 % 65536 == counter for t, _, _, counter in (start, end))
    assert end[0] - ready == (365 if water else 212)
    spans = witness["spans"]
    assert all(ready < b and a < ticks[2] and a < b for _, a, b, _ in spans)
    roles = sorted((v, nested) for v, _, _, nested in spans)
    assert (
        roles == [(17, False)] * (1 if water else 2) + [(22, water), (23, True)] + [(25, True)] * 3
    )
    ((t1, stop),) = [(a, b) for v, a, b, _ in spans if v == 17 and a >= ready]
    ((pwm, done),) = [(a, b) for v, a, b, _ in spans if v == 22]
    ((overflow, back),) = [(a, b) for v, a, b, _ in spans if v == 23]
    reads = sorted((a, b) for v, a, b, _ in spans if v == 25)
    selected = reads[0][0]
    for (a, b), t in zip(reads, ticks[:3], strict=True):
        assert t == a + 33 < b <= min(a + 86, stop)
    assert all(x[1] < y[0] for x, y in zip(reads, reads[1:]))
    assert ready < pwm < ready + 640 < done < overflow < back < selected < ticks[0]
    grant = idle["grant"]
    assert done - pwm == (557 if water else 554)
    check_pwm(witness, True, done - pwm, bounds)
    assert back - overflow == 80 <= grant["overflow"]
    step = witness["step"]
    assert step["entry"] == t1 and step["wait"] == 0
    assert step["age"] == (0xFFFFFF if water else 12477439)
    assert step["idle"] == int(water) and step["xRise"] is (not water)
    current, target = step["correction"]
    assert current == target == 173
    if water:
        assert start[1] == grant["cli"] and end[1:3] == [grant["restore"], "out"]
        assert witness["heat"] == {"channel": 0, "duty": 255, "requested": [255, 0]}
        assert not witness["previousTop"]
        assert t1 == end[0] < pwm
        assert t1 - ready + 2 <= grant["alone"] and pwm - t1 <= idle["pre"][0]
        assert selected - t1 - (done - pwm) - (back - overflow) <= idle["pre"][2]
        assert selected - done - (back - overflow) <= idle["resumed"][2]
    else:
        assert start[1] == "0x12df2" and end[1:3] == ["0x12c96", "reti"] and not witness["heat"]
        (top,) = witness["previousTop"]
        assert 0 < top < 65280
        assert [b for v, a, b, _ in spans if v == 17 and a < ready] == [end[0]]
        assert end[0] < pwm and done < t1 < overflow
        assert selected - t1 - (back - overflow) <= 347
    elapsed = ready + 640 - pwm
    return key_path(
        bounds,
        "idle" if water else "foreground",
        done - pwm,
        elapsed,
        [t - ready for t in ticks[:3]],
    )


def uart(port, lines, header, bounds):
    packet, begin, prior, credit, margin, tight, digest = PROBES[port]
    assert len(lines) == 646 and lines[:3] == header
    assert lines[-1] == f"UART_SWEEP {port} 640 releaseProof=False"
    tag, setting, number, now, old, start, outstanding = lines[3].split()
    assert tag == "UART_SPLIT" and setting == port and int(number) == packet
    assert (int(old), int(start), int(outstanding)) == (prior, begin, credit)
    assert begin - 4000 <= int(now) < begin <= prior
    assert lines[4].startswith("UART_PATH ")
    records = lines[5:-1]
    assert all(line.startswith("READS ") for line in records)
    rows = [line.removeprefix("READS ") for line in records]
    first, worst, count = sweep(rows, packet, begin)
    assert first == worst == (margin, 0, 22 * packet) and count == tight
    ticks = list(map(int, rows[0].split()[1:]))
    path = json.loads(lines[4].removeprefix("UART_PATH "))
    carry = path_zero(port, path, begin + 616, ticks, bounds)
    # Pin even a plausible one-clock change away from the limiting read.
    assert sha256(("\n".join(records) + "\n").encode()).hexdigest() == digest
    return worst, count, carry


def check_uart(directory, port, reference, bounds):
    header = [f"INPUT {s}" for s in reference["INPUT"]] + [f"PACKET {reference['PACKET'][0]}"]
    raw = (directory / f"{port}-uart.log").read_text().splitlines()
    lines = [s for s in raw if not s.startswith("G1 stream progress ")]

    def verify(data):
        return uart(port, data, header, bounds)

    worst, count, carry = verify(lines)
    print(
        "UART_CHECK",
        port,
        "640x22",
        "worst",
        worst,
        "atMost100",
        count,
        "PWM mask 12 total/remaining/budget/broad remaining",
        carry,
        "releaseProof=False",
    )
    controls = 0

    def reject(data, check=verify):
        nonlocal controls
        try:
            check(data)
        except AssertionError:
            controls += 1
        else:
            raise AssertionError("altered UART sweep accepted")

    reject(lines[:-1])
    reject([*lines[:5], *lines[6:]])
    reject([*lines[:5], lines[6], *lines[6:]])
    reject([*lines[:3], lines[3] + "0", *lines[4:]])
    for key, bad in (
        ("tov3", [1]),
        ("clockBefore", [1, 122]),
        ("age", 0),
        ("correction", [0, 1]),
        ("wait", 1),
    ):
        changed = json.loads(lines[4].split(" ", 1)[1])
        target = changed if key in changed else changed["step"]
        target[key] = bad
        reject([*lines[:4], "UART_PATH " + json.dumps(changed), *lines[5:]])
    # Test the strict deadline in isolation, before the margin and
    # digest checks. Keep reads increasing even at the 1280-clock tie.
    packet, begin = PROBES[port][:2]
    records = [s.removeprefix("READS ") for s in lines[5:-2]]
    final = lines[-2].split()
    for i, age in [(i, 1280) for i in range(22)] + [(0, 32)]:
        bad = final.copy()
        read = begin + 639 + 616 + 640 * i + age
        bad[2 + i] = str(read)
        if age == 1280 and i < 21:
            bad[3 + i] = str(read + 1)
        times = list(map(int, bad[2:]))
        assert all(a < b for a, b in zip(times, times[1:]))
        reject([*records, " ".join(bad[1:])], lambda rows: sweep(rows, packet, begin))
    # An otherwise admissible one-clock alteration must fail the digest.
    final[-1] = str(int(final[-1]) + 1)
    reject([*lines[:-2], " ".join(final), lines[-1]])
    return controls


def main(directory, previous, log):
    bounds = prices(log.read_text().splitlines())
    controls = 0
    uart_controls = 0
    for case in (CASES[2], CASES[6]):
        port = case[0]
        phases = load(previous, case, None)["READS"]
        _, worst, _ = sweep(phases, case[3], case[-1])
        reads = list(map(int, phases[316].split()[1:]))
        for name in ("adc", "mask"):
            rows = load(directory, case, 316, refill=name)
            result = full(rows, case, reads, worst, refill=name)
            summary = windows(port, name, rows, bounds)
            if port == "X19" and name == "adc":
                pwm_controls(json.loads(rows["RX_WINDOW"][0]), bounds)
            for i, key, val in (
                (0, "masked", 0),
                (0, "elapsed", 0),
                (1, "ready", 0),
                (1, "ages", [1280] * 22),
                (0, "events", 4),
                (0, "sites", [0x126F6]),
                (1, "seed", 0),
                (1, "phase", -1),
                (0, "clockBefore", [1, 122]),
            ):
                damaged = rows["RX_WINDOW"].copy()
                damaged[i] = json.dumps({**json.loads(damaged[i]), key: val})
                try:
                    windows(port, name, dict(rows, RX_WINDOW=damaged), bounds)
                except AssertionError:
                    controls += 1
                else:
                    raise AssertionError("altered RX window accepted")
            print(
                "WINDOW_CHECK",
                port,
                name,
                "mask/PWM/min slack",
                summary,
                json.dumps(result, sort_keys=True),
            )
        uart_controls += check_uart(directory, port, rows, bounds)
    assert controls == 36 and uart_controls == 66
    print("WINDOW_CONTROLS", controls, "releaseProof=False")
    print("UART_CONTROLS", uart_controls, "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("Supply directed logs, the earlier sweeps and the intervals log")
    main(*(Path(t) for t in sys.argv[1:]))
