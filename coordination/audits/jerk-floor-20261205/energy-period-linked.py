#!/usr/bin/env python3
"""Exact linked ABI and period comparison for every low-table denominator.
Compare the archived cadence-corrected implementation with this candidate.
No vector timing claim from leaf measurements alone.
"""
import argparse, importlib.util, json, statistics, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"tools/task0032"))
from linked_period_hint import run_period
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
def symbol(img):
    name,=[n for n in img.symbols if n.startswith("queuedEnergyPeriod(") and img.sizes[n]]
    return img.symbols[name]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    base=Path(__file__).parent/"cadence-evidence/candidate-inputs.zip"
    lt=load(ROOT/"research/task0032-step-output/linked_timer1.py","period_lt")
    mod=lt.load_interpreter()
    result={}
    for board in lt.BOARDS:
        before,after=mod.Image(base,board),mod.Image(a.candidate,board)
        addr1,addr2=symbol(before),symbol(after)
        table,=[n for n in after.symbols if "periodQuotientLowTable" in n and after.sizes[n]]
        knots=[d for lo,hi,w in ((512,1024,2),(1024,2048,8),(2048,4096,32),(4096,8193,64)) for d in range(lo,hi,w)]
        start=after.symbols[table]
        assert after.sizes[table]==1026 and start+1026<=65536
        assert after.flash[start:start+1026]==b"".join((32000000//d).to_bytes(2,"little") for d in knots)
        rows=[]
        for d in range(512,8192):
            new,stack=run_period(after,addr2,d)
            old,oldstack=run_period(before,addr1,d)
            rows.append((d,old,new,oldstack,stack))
        # Verify the retained high lookup at every knot and its neighbors,
        # and all low fallback inputs, on the same actual linked owner.
        for d in sorted(set(range(512)) | {d for i in range(225) for d in (8192+256*i-1,8192+256*i,8192+256*i+1) if 8192<=d<=65535}):
            run_period(after,addr2,d)
        result[board]={"count":len(rows),"oldCycles":[min(r[1] for r in rows),statistics.mean(r[1] for r in rows),max(r[1] for r in rows)],
                       "newCycles":[min(r[2] for r in rows),statistics.mean(r[2] for r in rows),max(r[2] for r in rows)],
                       "deltaCycles":[min(r[2]-r[1] for r in rows),statistics.mean(r[2]-r[1] for r in rows),max(r[2]-r[1] for r in rows)],
                       "oldStack":max(r[3] for r in rows),"newStack":max(r[4] for r in rows),"rows":rows}
        assert result[board]["deltaCycles"][1]<0
        print("PERIOD",board,json.dumps({k:v for k,v in result[board].items() if k!="rows"}),flush=True)
        a.output.write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
