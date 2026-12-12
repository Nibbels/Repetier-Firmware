#!/usr/bin/env python3
"""Check exact Q10 target energy, bounded ramp and period on linked AVR.

The single-slot distance executor publishes an armed boundary, not a
scaled legacy reciprocal or a packing threshold. Test the actual arm
function with a wide integer oracle; physical delivery is checked by
current-direct-energy-linked.py and current-queue-pack-linked.py.
"""
import printline_layout as pl
import argparse
import importlib.util
import itertools
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile


def scale_offset(elf):
    raw = subprocess.check_output(["readelf", "--debug-dump=info", str(elf)], text=True)
    records = re.split(r"^\s*<\d+><[0-9a-f]+>: Abbrev Number:", raw, flags=re.M)
    fields = [r for r in records if "(DW_TAG_member)" in r and
              re.search(r"DW_AT_name\s*:.*\bintervalScale_$", r, re.M)]
    assert fields, ("missing actual scale field", elf)
    offsets = {int(re.search(r"DW_OP_plus_uconst: (\d+)", r)[1]) for r in fields}
    assert offsets == {21}, (elf, offsets)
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
    el.FAST_PROFILE = el.COMPACT = el.QUEUE_ENERGY = True
    mod = el.load_interpreter(a.evidence)
    rates = (1, 2, 3, 5, 9, 10, 13, 16, 20, 32, 39, 61, 244, 245, 511, 512, 8191, 8192,
             12287, 12288, 15238, 16383, 16384, 31250)
    # Only centrally admitted Q10 values. Invalid former width injections
    # belong to ingress/domain validation, not an already admitted slot.
    scales = (0, 1024, 1025, 2048, 4295, 8590, 10239, 11377, 20480)
    moves = {"X":(100,0,0,0), "Y":(0,100,0,0), "E":(0,0,0,100)}
    result = {"scope":__doc__,"boards":{}}
    with tempfile.TemporaryDirectory() as d:
        archive = Path(d)/"firmware.zip"
        result["candidate_sha"], result["metadata"] = el.sl.evidence(a.evidence,archive)
        for board in el.sl.lt.BOARDS:
            img = mod.Image(archive,board)
            offset = scale_offset(a.evidence/board/"build/Repetier.ino.elf")
            assert img.sizes["Printer::digitCompensation"] == offset+2
            assert img.sizes["PrintLine::queue"] == pl.QUEUE_SIZE
            rows = []
            arm=img.symbols["StepExecutor::armQueuedEnergy(PrintLine&)"]
            assert "StepExecutor::stepsPerTimerCall" not in img.sizes
            for name, rate, scale, phase in itertools.product(moves, rates, scales, ("rest","cruise","tail")):
                c,pc,move,errors,o = mod.setup(img,owner=1,delta=moves[name],rate=rate,n=1,
                    phase="cruise",advance=False,ratio=0,zcor=0,remaining=100)
                assert o == pl.SLOT_SIZE-103
                accel=228570;drop=2*accel;ceiling=rate**2
                horizon=(ceiling+drop-1)//drop
                left=1 if phase=="tail" else max(100,horizon+1)
                before=0 if phase=="rest" else min(ceiling,drop*left)
                c.put(move+pl.ACCELERATION,accel,4)
                c.put(move+pl.REMAINING,left,4)
                clock=img.addr("StepExecutor::stepClocks")+11
                c.put(clock,before,4);c.put(clock+4,horizon,4)
                c.put(clock+8,math.isqrt(before),2);c.put(clock+10,0)
                c.symput("Printer::digitCompensation",scale,2,offset)
                c.symput("StepExecutor::queuedCadenceScale",65535,2)
                applied=scale if name in ("X","Y") else 0
                target=rate*1024//applied if applied else rate
                low=max(0,before-drop)
                high=min(ceiling,before+drop,drop*(left-1))
                assert low<=high
                end=max(low,min(high,target**2))
                denom=math.isqrt(before)+math.isqrt(end)
                if denom:
                    expected=(32000000+denom-1)//denom
                else:
                    peak=math.isqrt(min(ceiling,accel))
                    numerator=31250*(applied or 1024)
                    expected=max((32000000+peak-1)//peak,(numerator+rate-1)//rate)
                old_debt=c.symget("Printer::extrusionOutput",2,0,signed=True)
                old_rate=c.symget("StepExecutor::queuedRate",2)
                old_errors=bytes(c.mem[errors:errors+16])
                c.setpair(24,move);c.sreg=128;c.run(arm)
                actual=int.from_bytes(c.r[22:26],"little")
                assert actual==expected,(board,name,rate,scale,phase,actual,expected)
                assert c.get(clock,4)==end and c.get(clock+8,2)==math.isqrt(end)
                assert c.get(clock+4,4)==horizon and c.get(clock+10)==0
                assert c.symget("StepExecutor::queuedCadenceScale",2)==applied
                assert c.symget("StepExecutor::queuedCadencePeriod",2)==target
                assert c.symget("StepExecutor::stepIntervalTicks",4)==expected
                assert c.symget("StepExecutor::queuedRate",2)==old_rate
                assert c.symget("Printer::extrusionOutput",2,0,signed=True)==old_debt
                assert c.get(move+pl.REMAINING,4)==left and bytes(c.mem[errors:errors+16])==old_errors
                assert not c.edges and c.sp==0x21ff and c.flag(7)
                rows.append(dict(move=name,rate=rate,scale=scale,phase=phase,
                    target=target,before=before,end=end,interval=actual,cycles=c.cy))
            result["boards"][board] = rows
            print(board,len(rows),"exact linked Q10 energy and period cases",flush=True)
            a.out.write_text(json.dumps(result,indent=2)+"\n")

if __name__ == "__main__":
    main()
