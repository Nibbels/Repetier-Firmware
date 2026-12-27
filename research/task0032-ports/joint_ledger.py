"""Cross-check full three-opening Solo replays. Use NAME.log per case."""
from ast import literal_eval
import json
from pathlib import Path
import sys

from joint_auto import REF_ELF
from joint_gate import BOARD, SHA, ARCHIVE
from joint_packet_log import IMAGE
from joint_three import TRACES, ALL_TRACES
from joint_z import projection


def read(name, path, image=None, entry="0x955c", *, refill=False):
    image = IMAGE if image is None else image
    lines = path.read_text().splitlines()
    assert not any("Traceback" in line for line in lines)
    assert lines.count(f"LOCAL DIAGNOSTIC {image} entry={entry} openings=3 releaseProof=False") == 1

    def section(tag, decode=json.loads):
        data, = [line[len(tag)+1:] for line in lines if line.startswith(tag+" ")]
        return decode(data)

    x, residue, q, phase = ALL_TRACES[name]
    origin = projection(residue, q) if residue is not None else 0
    z = section("JOINT_Z")
    adc = section("ADC_WINDOW")
    w = section("JOINT_WINDOWS")
    joint = section("JOINT RF2000-X44 v2-100 5880", literal_eval)
    e = section("SUSTAINED RF2000-X44 v2-100 5880", literal_eval)
    j = section("JUNCTION")
    assert (j["sha"], j["elf"], j["zip"]) == (SHA, REF_ELF, ARCHIVE)
    wire = j["wire"]
    assert all(r["releaseProof"] is False for r in (wire, w, joint, z, adc, e))
    assert (z["x"], z["origin"], z["compensation"]) == (x, origin, phase)
    assert adc["policy"] == f"batch-knot-{x}-t3-{origin}"
    assert z["epochs"] == sum(z["paths"].values())
    assert z["rises"] == adc["motion"]["z"] > 0
    assert z["lastStamp"] == adc["motion"]["lastZ"] + 26
    assert joint["rises"] == 9606 and e["net"] == adc["motion"]["base"] == 896
    if refill:
        # Only the deliberately interrupted N238 control can have a drain.
        assert name == "x19"
        gap = section("REFILL")
        assert gap["name"] == "relaxed" and gap["line"] == 238 and gap["port"] == "X44"
        assert gap["gaps"] == [4400000, 64000, 128000, 320000, 240000]
        assert gap["stops"] == [237] and gap["empty"] > 0 and not gap["releaseProof"]
        assert gap["last"] < gap["retired"] < gap["clocks"][0] < gap["first"]
    assert not z["violations"] and joint["emptyBeforeEnd"] == wire["earlyEmpty"] == int(refill)
    assert wire["board"] == BOARD and wire["bytes"] == joint["rx"] == 5632
    assert wire["udr"] == adc["rxAge"] == joint["worst"][0] <= z["rx"][0] < 1280
    assert wire["fifoSlack"] == 1280 - wire["udr"]
    assert joint["creditSlack"] == 1280 - z["rx"][0]
    assert joint["ovf"] == wire["ovf"] == adc["ovfLag"] < 16384
    assert joint["pwm"] == wire["pwm"] == adc["pwmLag"] < 4032
    assert joint["lease"] == wire["lowLease"] == adc["lease"] > 0
    assert w["maxMask"] == wire["icl"]
    assert adc["pwm"] == (adc["clocks"]-64)//4096
    assert adc["batches"] == adc["pwm"]//32
    assert adc["wrap"] == [a[2] for a in z["wraps"]] == [a["clear"] for a in w["windows"]]
    assert len(adc["wrap"]) == (adc["clocks"] + origin)//(1<<24)
    assert [a["b"] for a in w["windows"]] == [a[0] for a in z["wraps"]]
    for event in w["windows"]:
        assert sum(event["cpu"].values()) == event["clocks"]
    for row in j["motion"]:
        assert row["goal_mm_s"] == 98 and row["E_net_all"] == 896
        assert row["empty_before_tail"] == int(refill) and not row["earlier_than_armed"] and not row["above_vmax"]
    middle, = [r for r in j["motion"] if r["window"] == "N17-269"]
    elapsed, armed, extra = adc["motion"]["clocksN17to269"]
    assert elapsed == armed + extra and middle["rises"] == 7710
    return dict(case=name, epochs=z["epochs"], z=z["rises"], rx=wire["udr"],
                local=1280-joint["localCreditSlack"], bounded=z["rx"][0],
                mask=w["maxMask"], ePeak=e["peak"], ovf=joint["ovf"], pwm=joint["pwm"],
                samples=adc["pwm"], batches=adc["batches"], adcSlack=adc["adc"][1],
                wraps=len(adc["wrap"]), lease=adc["lease"], clocks=elapsed,
                xSpeed=round(middle["X_mm_s"], 3))


if __name__ == "__main__":
    roster = ALL_TRACES if sys.argv[-1] == "--with-cold" else TRACES
    if roster is ALL_TRACES:
        sys.argv.pop()
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply the directory with 14 logs, optionally --with-cold for 16")
    rows = [read(name, Path(sys.argv[1])/(name+".log")) for name in roster]
    for row in rows:
        print(json.dumps(row))
    print("TOTAL", {k:sum(r[k] for r in rows) for k in ("epochs","z","samples","batches","wraps")},
          "MAX", {k:max(r[k] for r in rows) for k in ("rx","bounded","mask","ePeak","ovf","pwm")},
          "MIN", {k:min(r[k] for r in rows) for k in ("adcSlack","lease")}, "releaseProof=False")
