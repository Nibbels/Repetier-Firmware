#!/usr/bin/env python3
"""Check exact Q10 scaling and nominal ownership on actual AVR queue executor.

Isolated inner call: checks the full returned interval before Timer1's long
wait splitting. No assertion about real-time peripheral interference.
"""
import argparse
import importlib.util
import itertools
import json
from pathlib import Path
import re
import subprocess
import tempfile


def legacy_period(rate):
    if rate < 512:
        return 16000000 // max(rate, 10)
    width = 32 if rate < 8192 else 4096
    base = rate // width * width
    upper, lower = 16000000 // base, 16000000 // (base + width)
    return upper - (upper - lower) * (rate % width) // width


def scale_offset(elf):
    raw = subprocess.check_output(["readelf", "--debug-dump=info", str(elf)], text=True)
    records = re.split(r"^\s*<\d+><[0-9a-f]+>: Abbrev Number:", raw, flags=re.M)
    fields = [r for r in records if "(DW_TAG_member)" in r and
              re.search(r"DW_AT_name\s*:.*\bintervalScale_$", r, re.M)]
    assert fields, ("missing actual scale field", elf)
    offsets = {int(re.search(r"DW_OP_plus_uconst: (\d+)", r)[1]) for r in fields}
    assert offsets == {22}, (elf, offsets)
    return offsets.pop()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    spec = importlib.util.spec_from_file_location(
        "energy", Path(__file__).with_name("current-direct-energy-linked.py"))
    el = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(el)
    el.FAST_PROFILE = el.COMPACT = True
    mod = el.load_interpreter(a.evidence)
    rates = (10, 13, 16, 20, 32, 39, 61, 244, 245, 511, 512, 8191, 8192,
             12287, 12288, 15238, 16383, 16384, 31250, 65535)
    # 10239 and 11377 are the two binary32 regulator states at the
    # -90% saturated target; 65535 tests full type width, not an
    # asserted reachable controller output.
    scales = (0, 509, 512, 768, 1024, 1025, 2048, 4295, 8590, 10239, 11377, 65535)
    moves = {"X":(100,0,0,0), "Y":(0,100,0,0), "E":(0,0,0,100)}
    result = {"scope":__doc__,"boards":{}}
    with tempfile.TemporaryDirectory() as d:
        archive = Path(d)/"firmware.zip"
        result["candidate_sha"], result["metadata"] = el.sl.evidence(a.evidence,archive)
        for board in el.sl.lt.BOARDS:
            img = mod.Image(archive,board)
            offset = scale_offset(a.evidence/board/"build/Repetier.ino.elf")
            assert img.sizes["Printer::digitCompensation"] == offset+2
            assert img.sizes["PrintLine::queue"] == 2381
            rows = []
            fixed="StepExecutor::packingInterval_" not in img.sizes
            thresholds=(3300,) if fixed else (3300,5000)
            if fixed:
                assert "legacyPackingIntervalTicks = 3300" in (a.evidence/board/"build/sketch/StepExecutor.h").read_text()
            for name, rate, scale, threshold in itertools.product(moves, rates, scales, thresholds):
                c,pc,move,errors,o = mod.setup(img,owner=1,delta=moves[name],rate=rate,n=1,
                    phase="cruise",advance=False,ratio=0,zcor=0,remaining=100)
                assert o == -4
                period = max(512,legacy_period(rate))
                assert c.symget("StepExecutor::stepIntervalTicks",4) == period
                c.symput("Printer::digitCompensation",scale,2,offset)
                if not fixed:
                    c.symput("StepExecutor::packingInterval_",threshold,2)
                c.symput("motorWake",31,1,4)
                c.symput("motorWake",31,1,5)
                c.mem[0x6f] = 2
                actual = c.run(pc)
                # Independent mathematical reference (unbounded integer).
                scaled = period*scale//1024 if scale and name in ("X","Y") else period
                assert scaled > 0
                expected_group = max(1,(threshold+scaled-1)//scaled)
                expected_period = scaled*expected_group
                assert (actual,c.symget("StepExecutor::stepsPerTimerCall")) == (
                    expected_period,expected_group),(board,name,rate,scale,threshold,actual,expected_period)
                assert c.symget("StepExecutor::queuedRate",2) == rate
                assert c.symget("StepExecutor::stepIntervalTicks",4) == period
                assert c.get(move+98+o,4,signed=True) == 99
                assert [v for pin,v,t in c.edges if pin == ("E0" if name=="E" else name)] == [1,0]
                overflow = bool(scale and name in ("X","Y") and period*scale > 0xffffffff)
                rows.append(dict(move=name,rate=rate,scale=scale,threshold=threshold,
                                 interval=actual,nextGroup=expected_group,cycles=c.cy,
                                 oldProductOverflow=overflow))
            result["boards"][board] = rows
            print(board,len(rows),"exact linked Q10 cases; formerly overflowing products",
                  sum(row["oldProductOverflow"] for row in rows),flush=True)
            a.out.write_text(json.dumps(result,indent=2)+"\n")

if __name__ == "__main__":
    main()
