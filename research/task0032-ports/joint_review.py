"""Independently verify the #2992 UART counterexample and both coincidences.

Give the directory of joint_z.py logs. A reproduced loss fails acceptance.
--expect-loss checks this historical failure as an explicit regression.
"""

import json
from pathlib import Path
import sys

from packet_check import WIRE

SOURCE = "357988099d0d52480b8ea785bb44b8549069eb46"
ELF = "5a61a5cf499e61e3be886b259613d2255e41f6de6c5faec9df590e7309bd25d8"
ZIP = "12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"


def records(directory, name, origin, phase, header, marker):
    lines = (directory / (name + ".log")).read_text().splitlines()
    assert [s for s in lines if s.startswith("INPUT ")] == [
        f"INPUT {SOURCE} {ELF} {ZIP} stream X44 Auto",
        f"INPUT RF2000-X44 v2-100 5880 {WIRE[98]}"]
    desc, = [s for s in lines if s.startswith("JOINT_SWEEP ")]
    assert desc.split()[1:5] == ["19", str(origin), str(phase), "149" if phase else "154"]
    assert [s for s in lines if s.startswith(("SPLIT ", "PACKET "))] == [header]
    result = {}
    for line in lines:
        if line.startswith(marker+" "):
            _, delay, body = line.split(" ", 2)
            delay = int(delay)
            assert delay not in result
            result[delay] = (list(map(int, body.split())) if marker == "READS"
                             else json.loads(body))
    assert set(result) == set(range(640))
    return result


def validate(r, at, full):
    loss = 17280900 <= at <= 17280935
    hold = max(0, min(24, 17282239-at-1280)) if at >= 17280900 else 0
    assert r["lost"] == ([[at + 1304, 2]] if loss else [])
    assert r["hold"] == hold
    ids = ([0] if loss else list(range(22))) if full else ([0,1,3,4] if loss else list(range(5)))
    assert [i for i,t,s in r["reads"]] == ids
    last = -1
    for i, t, status in r["reads"]:
        age = t - at - i*640
        assert t > last and age >= 33 and status == (8 if loss and i == 3 else 0)
        if i == 0 and at >= 17280900:
            assert t == 17282239
        else:
            assert age < 1280
        last = t
    if not full:
        assert r["first"] == at and r["firmware"] == (8 if loss else 0)
        assert r["now"] >= r["reads"][-1][1]
        assert r["marks"][0][2:] == [-555, [["Z",1,528],["Z",0,612]]]
        if loss:
            assert r["spans"][1:6] == [[17,17280258,17281388], [22,17281389,17281722],
                                      [17,17281723,17283857], [21,17281888,17282033],
                                      [25,17282206,17282288]]
    return loss


def verify(directory):
    normal = records(directory, "fault", 10368, 0, "SPLIT 17280000 17280001 110", "WITNESS")
    early, warm = [records(directory, name, origin, 0, "SPLIT 17279858 17279859 110", "BRANCH")
                   for name, origin in (("branch-14528",10368), ("branch-19",0))]
    assert early == warm
    for rows, base, full in ((normal,17280617,False),(early,17280475,True)):
        lost = sorted(d for d,r in rows.items() if validate(r, base+d, full))
        left = 17280900-base
        assert lost == list(range(left,left+36))
        assert rows[left+36]["hold"] == 23 and rows[left+58]["hold"] == 1
        assert rows[left+59]["reads"][0][1] == base+left+59+1280
        assert rows[left+60]["reads"][0][1] == base+left+60+1279
        print("COUNTEREXAMPLE", base, lost[0], lost[-1], "DOR", len(lost),
              "positive hold without DOR", sum(bool(r["hold"]) and not r["lost"] for r in rows.values()))
    for d in range(498):
        a,b = normal[d],early[d+142]
        assert a["lost"] == b["lost"] and a["hold"] == b["hold"]
        n = min(len(a["reads"]),len(b["reads"]))
        assert a["reads"][:n] == b["reads"][:n]
    assert early[0]["reads"][1][1] - (17280475+640) == 1206
    assert normal[283]["reads"][0][1]-normal[283]["first"] == 1339
    for phase, ack, expected in ((29,16760768,779),(91,16756800,774)):
        header = f"PACKET 149 wireACK {ack} queued 16767616 first 16767617 delay None"
        data = records(directory, f"sweep-{phase}", 10368, phase, header, "READS")
        peak = (-1,)
        for delay, times in data.items():
            assert len(times)==22 and all(a < b for a,b in zip(times,times[1:]))
            for i, t in enumerate(times):
                age = t - (16767617 + delay + 616 + 640*i)
                assert 33 <= age < 1280
                peak = max(peak,(age,-delay,i))
        assert peak == (expected,-23,14)
        print("COINCIDENCE", phase, "maximum", expected, "releaseProof=False")
    # Mutations must fail for an omitted loss, an incorrect firmware flag,
    # an extra read and an incorrect storage delay immediately after DOR.
    for index,key,value in ((283,"lost",[]),(318,"firmware",0),(283,"reads",normal[282]["reads"]),
                            (319,"hold",24)):
        try:
            validate(dict(normal[index],**{key:value}),17280617+index,False)
        except AssertionError:
            continue
        raise AssertionError((index,key))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)<2 or sys.argv[2:] not in ([],["--expect-loss"]):
        raise SystemExit("Supply log directory [--expect-loss] with assertions enabled")
    verify(Path(sys.argv[1]))
    if len(sys.argv)==2:
        raise SystemExit("H2 FAIL: UART overrun on the standard RF2000-X44 image")
    print("EXPECTED LOSS reproduced. H2 FAIL. releaseProof=False")
