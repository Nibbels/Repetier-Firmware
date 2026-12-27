"""Cross-check the four Solo supply profiles on the X=19 mm mesh.

Use supply-NAME.log with NAME in fixed, batch, hold, drain. Only the
explicit host interruption admits the stop and early drain at N237.
"""
from ast import literal_eval
import json
from pathlib import Path
from struct import pack, unpack
import sys

from joint_ledger import BOARD, SHA, ARCHIVE, REF_ELF, IMAGE


def elapsed(name, row, adc, motion):
    """Two cuts of the same stream. Do not equate command and motion time."""
    # From the first X rise in N17 through the last in N269.
    total, armed, extra = adc["motion"]["clocksN17to269"]
    reference = {
        "fixed": (25804686, 19649873, 6154813),
        "batch": (25281088, 19199639, 6081449),
        "hold": (26235796, 20165936, 6069860),
        "drain": (27538328, 20478698, 7059630),
    }
    assert (total, armed, extra) == reference[name]
    assert total == armed + extra and armed > extra > 0
    assert len(row["segments"]) == 256
    assert sum(s[0] for s in row["segments"][2:-1]) == motion["rises"] == 7710
    assert motion["over_1ms"] == (4 if name == "drain" else 0)
    assert abs(motion["extra_pct"] - 100 * extra / total) < 1e-8
    scale, = unpack("<f", pack("<f", 152.38))
    distance = (motion["rises"] - 1) / scale
    assert abs(motion["X_mm_s"] - distance * 16000000 / total) < 1e-8

    # End of command 64 to end of command 192. Charge nested vectors
    # once. The 'taggedX' set in the underlying report is a different
    # cut and must never be added to this interval or subtracted from it.
    w = row["work"]
    assert w["releaseProof"] is False and w["generationRange"] == [41, 175]
    assert w["calls"]["25"] == 128 * 22
    assert sum(w["timer1"].values()) == w["irq"]["17"]
    assert sum(w["exclusiveG1"].values()) == w["g1"]
    costs = (w["irq"]["17"], w["g1"], sum(w["irq"].values()) - w["irq"]["17"], w["foregroundOther"])
    expected = ((5812310, 3864692, 1512741, 1598123) if name == "fixed" else
                (5784933, 3868267, 1508988, 1597607))
    assert costs == expected and sum(costs) == w["elapsed"] == w["end"] - w["start"]
    return dict(motionClocks=[total, armed, extra], distanceMm=distance,
                rateFromArmedIntervals=distance * 16000000 / armed,
                commandWindowClocks=w["elapsed"], exclusiveClocks=costs)


def read(name, path, *, image=IMAGE, entry="0x955c"):
    lines = path.read_text().splitlines()
    assert not any("Traceback" in line for line in lines)
    assert lines.count(f"LOCAL DIAGNOSTIC {image} entry={entry} openings=3 releaseProof=False") == 1

    def section(tag, decode=json.loads):
        value, = (line[len(tag)+1:] for line in lines if line.startswith(tag + " "))
        return decode(value)

    drain = name == "drain"
    adc, z = section("ADC_WINDOW"), section("JOINT_Z")
    row = section("JUNCTION")
    joint = section("JOINT RF2000-X44 v2-100 5880", literal_eval)
    e = section("SUSTAINED RF2000-X44 v2-100 5880", literal_eval)
    assert (row["sha"], row["elf"], row["zip"]) == (SHA, REF_ELF, ARCHIVE)
    wire = row["wire"]
    assert all(r["releaseProof"] is False for r in (wire, adc, z, joint, e))
    assert (z["x"], z["origin"], z["compensation"]) == (19, 10368, 0)
    assert not z["violations"] and z["rises"] == adc["motion"]["z"] > 0
    assert wire["board"] == BOARD and wire["bytes"] == joint["rx"] == 5632
    assert adc["rxAge"] == wire["udr"] <= z["rx"][0] < 1280
    assert wire["ovf"] == adc["ovfLag"] < 16384 and wire["pwm"] == adc["pwmLag"] < 4032
    assert joint["rises"] == 9606 and adc["motion"]["base"] == e["net"] == 896
    assert wire["earlyEmpty"] == joint["emptyBeforeEnd"] == int(drain)
    for r in row["motion"]:
        assert r["empty_before_tail"] == int(drain)
        assert not r["earlier_than_armed"] and not r["above_vmax"]
        assert r["E_net_all"] == 896 and r["ACKs_all"] == 256 and r["reserved_peak_all"] == 110
    mid, = (r for r in row["motion"] if r["window"] == "N17-269")
    if drain:
        change = section("REFILL")
        assert change["line"] == 238 and change["gaps"][0] == 4400000
        assert change["clocks"][0] == 24096003 + 4400000
        assert change["name"] == "relaxed" and change["port"] == "X44"
        assert change["stops"] == [237] and change["empty"] > 0
        assert len(change["warm"]) == 8 and change["last"] < change["retired"] < change["first"]
    else:
        change = section("SUPPLY")
        assert change["name"] == name and change["stopped"] == []
        assert change["low"] > 0 and change["gap"] == change["first"] - change["last"]
        if name == "hold":
            assert (change["start"], change["before"], change["pause"], change["low"]) == (24096003, 30, 3200000, 4)
        else:
            assert not change["pause"]
    return dict(name=name, timing=elapsed(name, row, adc, mid), rises=z["rises"], rx=wire["udr"], ovf=wire["ovf"], pwm=wire["pwm"],
                speed=round(mid["X_mm_s"], 3), variation=round(mid["cv8_pct"], 3),
                maxGapUs=mid["max_us"], crossing=change["first"]-change["last"],
                stopped=change["stops" if drain else "stopped"],
                empty=change.get("empty", 0), final=change["final"], releaseProof=False)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply directory containing four supply-NAME.log files")
    for mode in ("fixed", "batch", "hold", "drain"):
        print(json.dumps(read(mode, Path(sys.argv[1]) / ("supply-" + mode + ".log"))))
