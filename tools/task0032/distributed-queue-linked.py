#!/usr/bin/env python3
"""Compare archived legacy and disposable split-slot AVR images.

The third arm forces a zero legacy packing threshold only in the
interpreter, as a full-ramp-per-physical-slot reference. It is not a
permitted firmware setting. All measurements are isolated CPU traces:
no competing interrupts, hardware experiment, or release decision.
"""
import argparse
import importlib.util
import itertools
import json
from pathlib import Path
import tempfile

def load(module, file):
    spec = importlib.util.spec_from_file_location(module,Path(__file__).with_name(file))
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--hybrid",action="store_true",help="Additional physical batch limits and synthetic chained acceleration/braking; require same production source baseline")
    a=p.parse_args()
    el=load("energy","current-direct-energy-linked.py")
    ch=load("chain","current-z-compare-linked.py")
    el.FAST_PROFILE=el.COMPACT=True
    report={"scope":__doc__,"boards":{},"images":{},"releaseProof":False}
    with tempfile.TemporaryDirectory() as d:
        arms={}
        for name,folder in (("legacy",a.baseline),("distributed",a.candidate)):
            archive=Path(d)/(name+".zip")
            sha,meta=el.sl.evidence(folder,archive)
            arms[name]=(el.load_interpreter(folder),archive)
            report["images"][name]={"sha":sha,"metadata":meta}
        assert report["images"]["legacy"]["sha"]!=report["images"]["distributed"]["sha"]
        cases=[
            ("X",(100,0,0,0),0,0,False),
            ("XY",(100,61,0,0),0,0,False),
            ("XYE",(100,61,0,23),0,0,False),
            ("XYE-Advance",(100,61,0,23),0,0,True),
            ("XYE-CMP-ECMP",(100,61,0,23),0.25,4,False),
            ("XYE-CMP-ECMP-Advance",(100,61,0,23),0.25,4,True),
            ("XYZE-control",(100,61,73,23),0.25,4,True),
            ("Z-control",(0,0,100,0),0,0,False),
        ]
        for board in el.sl.lt.BOARDS:
            images={name:mod.Image(archive,board) for name,(mod,archive) in arms.items()}
            rows=[]
            fixtures=[(*case,rate,negative,threshold,"cruise")
                      for case,rate,negative,threshold in itertools.product(cases,(2000,5000,10000,15238),(False,True),(3300,5000))]
            if a.hybrid:
                fixtures += [(*case,rate,negative,threshold,"ramp")
                             for case,rate,negative,threshold in itertools.product(cases[:6],(5000,10000,15238),(False,True),(3300,5000))]
            for name,delta,ratio,correction,advance,rate,negative,threshold,profile in fixtures:
                if name=="Z-control" and rate>11520:
                    continue
                by_mode={}
                modes=[("legacy","legacy",threshold,1),
                       ("distributed","distributed",threshold,1),
                       ("unpacked_full_ramp","legacy",0,1)]
                if a.hybrid and not delta[2] and rate>=5000:
                    modes += [(f"batch_{cap}","distributed",threshold,cap) for cap in (2,3,4)]
                for mode,arm,packing,cap in modes:
                    mod,_=arms[arm]
                    row=ch.chain(mod,el,images[arm],name,delta,rate,1,negative,ratio,
                        correction,advance,True,True,packing_override=packing,
                        distribution_expected=arm=="distributed",batch_limit=cap,profile=profile)
                    by_mode[mode]=row
                # Physical Z correction may legitimately take place at a
                # different point in the segment. Every arm independently
                # checks nominal geometry, E debt, compensation ledger and
                # electrical timing. Compare actual X/Y/E pulse counts.
                ref=by_mode["legacy"]
                for row in by_mode.values():
                    assert all(row["counts"][pin]==ref["counts"][pin] for pin in ("X","Y","E0"))
                    assert row["primary_rise_count"]==ref["primary_rise_count"]
                if delta[2]:
                    assert by_mode["distributed"]["split_slots"]==0
                if a.hybrid and not delta[2] and not correction:
                    # No physical Z admission/truncation: every hybrid arm
                    # must publish identical logical ramp/Advance boundaries.
                    for mode,row in by_mode.items():
                        if mode!="unpacked_full_ramp":
                            assert row["logical_profile_sha256"]==ref["logical_profile_sha256"],(board,name,profile,rate,negative,threshold,mode)
                rows.append({"name":name,"rate":rate,"negative":negative,"profile":profile,
                             "threshold":threshold,"modes":by_mode})
            report["boards"][board]=rows
            print(board,len(rows),"hybrid chained linked slot comparisons" if a.hybrid else "three-arm chained linked slot comparisons",
                  sum(row["modes"]["distributed"]["split_slots"] for row in rows),
                  "distributed slots",flush=True)
            a.out.write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":
    main()
