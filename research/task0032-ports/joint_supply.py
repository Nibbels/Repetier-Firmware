"""Credit and refill controls for the same calibrated X19-mm Solo trace.

All cases use X44 Auto. N238 is the first delayed command. The only
external changes are the return of TX credit and pauses on the wire.
"""
from pathlib import Path
import json
import sys
from unittest.mock import patch

import joint_auto
import joint_three
import replay
import low_supply
from functools import partial
import solo_adc
from timer3_prefix import CANDIDATE, IMAGES

PACKET = 222
POLL = 24509473
HOLD = 3200000


def measure(row, name):
    host, p = row["hostCredit"], row["actualPlanner"]
    sent, ack = host["commands"], host["acknowledgements"]
    assert len(sent) == len(ack) == 256
    assert host["limit"] == 127 and host["peakReservedBytes"] == 110
    assert all(c["bytes"] == 22 for c in sent)
    assert all(c["queued"] >= a["receivedAt"] for c, a in zip(sent[5:], ack[:-5], strict=True))
    if name == "fixed":
        assert all(a["receivedAt"] == a["wireComplete"] + 640 for a in ack)
    events = p["countEvents"]
    assert all(0 <= e["count"] <= 40 for e in events)
    start = max(sent[222]["wireStart"] + 14080, sent[223]["queued"] + 1)
    pause = sent[223]["wireStart"] - start
    acts = {v["generation"]:v for v in p["activations"] if v["generation"] > 0}
    assert list(acts) == list(range(15, 271))
    stops = [i for i in range(16, 270) if not acts[i]["endRate"]]
    zeros = [e["cycle"] for e in events if not e["count"]]
    if name == "drain":
        assert len(zeros) == 2 and stops[0] == 237
        assert start == 24096003 and pause == 4400000
        assert start < zeros[0] < sent[223]["wireStart"]
        assert not acts[237]["endRate"] and not acts[238]["startRate"]
        return
    assert len(zeros) == 1
    assert pause == (HOLD if name == "hold" else 0)
    pub, = [v for v in p["publications"] if v["generation"] == 238]
    assert sent[223]["lastFrameComplete"] < pub["cycle"] <= acts[238]["cycle"]
    last, first = (func(v["cycle"] for v in p["physicalXYZEdges"] if v["value"]
                        and v["axis"] == "X" and v["generation"] == gen)
                   for func, gen in ((max,237), (min,238)))
    before = [e["count"] for e in events if e["cycle"] <= start][-1]
    low = min([before] + [e["count"] for e in events if start < e["cycle"] < pub["cycle"]])
    assert 0 < low <= before
    print("SUPPLY", json.dumps(dict(name=name, start=start, pause=pause, before=before, low=low,
        publish=pub["cycle"], stopped=stops, last=last, first=first, gap=first-last,
        final=zeros[-1], releaseProof=False)), flush=True)


def run(name):
    main, check = replay.main, solo_adc.check

    def options():
        assert sys.argv[-2:] == ["--ack", "batch"]
        if name == "drain":
            sys.argv[-2:] = ["--refill","relaxed"]
        elif name == "fixed":
            sys.argv[-1] = "fixed"
        elif name == "hold":
            sys.argv.extend(["--packet",str(PACKET),"--delay","316","--poll",str(POLL),"--stall",str(HOLD)])
        else:
            assert name == "batch"
        main()

    def inspect(row, *args, **kwargs):
        check(row, *args, **kwargs)
        measure(row, name)

    with patch.object(replay, "main", options), patch.object(solo_adc, "check", inspect):
        if name == "drain":
            # Use the measured 30-slot credit point in the 200 ms control.
            # The older reference starts from 32. Keep its checks intact.
            with patch.dict(low_supply.PORTS, {"X44":(PACKET,POLL,24096003)}), patch.object(
                    low_supply, "measure", partial(low_supply.measure, charged_depth=30)):
                joint_three.run("x19")
        else:
            joint_three.run("x19")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 7 or sys.argv[-1] not in ("fixed","batch","hold","drain"):
        raise SystemExit("Supply firmware, observer, archive, SHA-256, build root, fixed/batch/hold/drain")
    assert IMAGES[sys.argv[4]] is CANDIDATE
    name = sys.argv.pop()
    joint_auto.local_root = Path(sys.argv.pop()).resolve()
    run(name)
