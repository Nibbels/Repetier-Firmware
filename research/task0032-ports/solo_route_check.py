"""Reconstruct the cold-trip positions independently of the firmware counters.

Use one output of solo_endpoint.py per mode. --control is reserved for the
original mesh trace from solo_route.py on #2994. No controller connection.
"""
import argparse
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path

from solo_mesh_fixture import external_mesh, GRID

BATCHES = [
    "G28\n",
    "G1 Z0.2 F300\nG1 X35 F2400\nM400\nM114\n",
    "G1 X1 F2400\nM400\nM114\n",
]


HOT = [
    "G28\n",
    "M104 S160\nG1 Z0.2 F300\nG1 X35 F5880\nM400\nM114\n",
    "M105\n",
    "G1 X1 F5880\nM400\nM114\nM104 S0\n",
]


def serial(d):
    hot = d["mode"] == "heated"
    assert [s for _, s in d["sender"]] == (HOT if hot else BATCHES)
    wire = [[t + i * 640, b] for t, s in d["sender"] for i, b in enumerate(s.encode())]
    assert len(wire) == (sum(map(len, HOT)) if hot else 62) and d["received"] == wire
    assert d["tx"].count("ok 0\r\n") == (11 if hot else 8)
    return audit_wire(d, wire)


def audit_wire(d, wire):
    assert d["received"] == wire
    assert len(d["reads"]) == len(d["rows"]["25"]) == len(wire)
    ages = []
    for (end, b), (ready, read, value), (due, service, done) in zip(
            wire, d["reads"], d["rows"]["25"]):
        assert due == ready == end and value == b
        assert end <= service and service + 33 == read < done
        assert 33 <= read - end < 1280
        ages.append(read - end)
    return max(ages)


def clocks(d):
    pwm, overflow = d["rows"]["22"], d["rows"]["23"]
    for rows, period, pending in zip((overflow, pwm), (16384, 4096), d["t0pending"]):
        assert rows[0][0] == pending - len(rows) * period
        for i, (due, service, *_, end) in enumerate(rows):
            assert due == rows[0][0] + i * period and due <= service < end
        assert pending > d["states"][-1]["at"] - 1
    assert all(service < store < end and 0 < store - due < 4032
               for due, service, store, end in pwm)
    ovf = max(service + 5 - due for due, service, _ in overflow)
    assert 0 < ovf < 16384
    assert d["restarts"] == len(pwm) + 1 and d["polls"] == 2 * len(pwm)
    assert len(d["published"]) == len(pwm) // 32
    for i, (count, time, channel, _) in enumerate(d["published"]):
        assert count == 32 * (i + 1) and channel == i % 3
        assert pwm[count-1][1] < time < pwm[count-1][-1]
    return ovf


def path(d, *, print_count=None):
    positions = [[36, 28, 40]]
    times = []
    high = [None] * 3
    switches = []
    closed = [False] * 3
    cmd = d["commands"]
    expected = print_count if print_count is not None else (11 if d["mode"] == "heated" else 8)
    assert len(cmd) == expected and all(a < b for a, b in zip(cmd, cmd[1:]))
    for when, axis, positive, rise, _, n in d["pulses"]:
        assert not times or when > times[-1]
        assert n == bisect_right(cmd, when)
        assert 0 <= axis <= 2 and (high[axis] is None) == rise
        pos = positions[-1].copy()
        if rise:
            high[axis] = positive
            pos[axis] += 1 if positive else -1
            hit = pos[axis] <= 0 or (closed[axis] and pos[axis] < 3)
            if axis == 0 and d["mode"] == "stuck" and closed[axis]:
                hit = True
            if hit != closed[axis]:
                switches.append([when, axis, hit, *pos])
                closed[axis] = hit
        else:
            assert high[axis] == positive
            high[axis] = None
        positions.append(pos)
        times.append(when)
    assert high == [None] * 3 and switches == d["switches"]
    ends = [0, 1, 1, 7, 7, 11, 11] if d["mode"] == "heated" else [0, 1, 1, 5, 5, 8, 8]
    if print_count is not None:
        assert d["mode"] in ("print", "binary") and print_count in (14, 266)
        ends = [0, 1, 1, 7, 7, print_count, print_count]
    assert [s["commands"] for s in d["states"]] == ends
    for s in d["states"]:
        assert s["edges"] == bisect_right(times, s["at"])
        assert s["commands"] == bisect_right(cmd, s["at"])
        assert positions[s["edges"]] == s["xyz"]
        assert not (s["lines"] or s["queued"] or s["e"] or s["loss"] or s["terminal"])
    return times, positions


def endpoints(d, times, positions, control):
    mode = d["mode"]
    states = d["states"]
    if mode == "stuck":
        assert "Error: Homing switch sequence failed" in d["tx"]
        assert d["tx"].count("G0/1: home axes first") == 3
        assert len(d["switches"]) == 1
        for s in states[1:]:
            assert s["xyz"] == [762, 28, 40] and s["edges"] == 1596
            assert not (s["xyref"] or s["zref"] or s["active"] or s["cmp"])
        return []
    if mode in ("blank", "corrupt"):
        message = ("Bed mesh has no valid slot selection." if mode == "blank"
                   else "Bed mesh profile unavailable.")
        assert message in d["tx"]
        assert d["tx"].count("Error:G0/1: select Off or scan bed") == 3
        assert d["tx"].count("X:0.00 Y:0.00 Z:0.00 E:0.00") == 3
        for s in states[1:]:
            assert s["xyz"] == [0, 0, 0] and s["z"] == [0] * 5 and not s["cmp"]
            assert s["edges"] == 7328 and s["xyref"] == 3 and s["zref"]
        return []
    assert states[1]["xyz"] == [0, 0, 0]
    shaped = mode in ("mesh", "delayed", "heated")
    for s in states[1:]:
        assert s["xyref"] == 3 and s["zref"] and s["active"] and s["cmp"]
        assert s["xyz"][:2] * 2 == s["xy"]
        assert s["xyz"][2] == s["z"][0] == s["z"][1] + s["z"][4]
    target = 248 if shaped else 256
    result = []
    out, back = (6, 10) if mode == "heated" else (5, 8)
    for index, n, x, z in ((3, out, 5333, target), (5, back, 152, 256)):
        dispatch = d["commands"][n - 1]
        steps = bisect_right(times, dispatch)
        first = z + int(control and n == 5)
        assert positions[steps] == [x, 0, first]
        for s, motor in zip(states[index:index+2], (first, z)):
            assert s["xyz"] == [x, 0, motor]
            assert s["z"] == [motor, 256, 0, motor - 256, motor - 256]
        last = states[index+1]["edges"]
        assert last - steps == 2 * (first-z)
        z_rise = max(t for t, axis, _, rise, *_ in d["pulses"][:last] if axis == 2 and rise)
        if control and n == 5:
            assert z_rise - dispatch == 176910
        else:
            assert z_rise < dispatch
        result.append(dispatch-z_rise)
    for x in ("35.00", "1.00"):
        assert d["tx"].count(f"X:{x} Y:0.00 Z:0.20 E:0.00\r\n") == 1
    return result


def heating(d):
    # The mock ADC remains cold. Check grant renewal and the output latch
    # only along this path. This is not a thermal plant or a fault proof.
    assert [level for _, level in d["x4"]] == [True, False]
    on, off = (t for t, _ in d["x4"])
    assert d["commands"][1] < on < d["commands"][5] < d["commands"][10] < off
    assert d["leaseMask"][-1][1] == 0
    assert len(d["grants"]) > 1
    grants = [t for t, _ in d["grants"]]
    assert grants[0] < on < grants[-1] < off
    assert all(0 < later - t < 12499 * 256 for t, later in zip(grants, grants[1:] + [off]))
    query = d["sender"][2][0]
    last_x = max(t for t, axis, direction, rise, *_ in d["pulses"] if axis == 0 and direction and rise)
    assert query == last_x + 640 and on < last_x < query < off
    reads = [r for r in d["reads"] if query <= r[0] <= query + 4 * 640]
    assert bytes(v for _, _, v in reads) == b"M105\n"
    assert reads[-1][1] < d["commands"][6]
    wraps = list(range(d["wrap"], off, 1 << 24))
    assert any(on < t < off for t in wraps)
    return dict(grants=len(grants), poweredWraps=sum(on < t < off for t in wraps),
                queryAge=max(r-t for t, r, _ in reads), lowAfterDispatch=off-d["commands"][10])


def check(d, control=False):
    mode = d["mode"]
    assert mode in ("mesh", "delayed", "level", "blank", "corrupt", "stuck", "heated")
    assert not control or mode == "mesh"
    expected = bytearray(external_mesh(mode == "level"))
    if mode == "blank":
        expected[:] = b"\xff" * len(expected)
    if mode == "corrupt":
        expected[GRID + 44] ^= 1
    assert d["external"] == sha256(expected).hexdigest()
    assert d["bank"] == "89cf95abae8575a674a2d9cdf9178e9f142b44c60f4a2d86cd9466761a173aa6"
    assert len(d["x44"]) == 1 and d["x44"][0][1]
    rx, ovf = serial(d), clocks(d)
    times, positions = path(d)
    margins = endpoints(d, times, positions, control)
    heat = heating(d) if mode == "heated" else {}
    return dict(case=mode, control=control, bytes=len(d["reads"]), maxRx=rx, maxOverflow=ovf, **heat,
                adc=len(d["published"]), lastZToM114=margins, releaseProof=False)


def controls(d):
    """Reject trace damage without changing the saved record."""
    assert d["mode"] == "mesh"
    check(d)
    cut = d["commands"][4]
    last = next(e for e in reversed(d["pulses"])
                if e[1] == 2 and not e[2] and e[3] and e[0] < cut)
    edits = [(d["reads"][0], 2, 0), (d["reads"][0], 1, d["reads"][0][0]+1280),
             (d["published"][0], 2, 2), (d["switches"][0], 2, False),
             (d["rows"]["23"][1], 0, d["rows"]["23"][0][0]),
             (last, 2, True), (last, 3, False), (last, 0, cut+1),
             (d["states"][3]["z"], 3, -7), (d["states"][3]["z"], 0, 249),
             (d["states"][4]["xyz"], 2, 249), (d["states"][5]["z"], 4, -1)]
    for row, index, changed in edits:
        old = row[index]
        assert changed != old
        row[index] = changed
        try:
            check(d)
        except AssertionError:
            pass
        else:
            raise AssertionError("altered trace accepted")
        finally:
            row[index] = old
    print(len(edits), "altered traces rejected")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", action="store_true")
    parser.add_argument("traces", type=Path, nargs="+")
    args = parser.parse_args()
    for trace in args.traces:
        data = json.loads(trace.read_bytes())
        print(json.dumps(check(data, args.control)))
        if args.control:
            try:
                check(data)
            except AssertionError:
                print("predecessor rejected by endpoint check")
            else:
                raise AssertionError("stale target accepted")
        elif data["mode"] == "mesh":
            controls(data)
