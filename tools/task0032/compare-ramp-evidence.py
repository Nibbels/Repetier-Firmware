#!/usr/bin/env python3
"""Compare exact same-image firmware evidence for whole ramp costs.

No release proof: own cycles from isolated linked vector replays, A73
conditional diagnostics and arithmetic helper bounds are distinct.
"""
import argparse,hashlib,json,statistics,zipfile
from pathlib import Path

BOARDS=("RF1000","RF2000","RF2000v2","RF2000-X44")

def load(path,digest):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        def read(name):return json.loads(z.read(name))
        summary=read("summary.json")
        assert not summary["failures"] and set(summary["targets"])==set(BOARDS)
        energy=read("task0032/linked-energy.json")
        arithmetic=read("task0032/linked-fastroot98.json")
        a73=read("a73-linked.json")
        sha=summary["sha"]
        assert energy["candidate_sha"]==arithmetic["testedMerge"]==a73["merge"]==sha
        for b in BOARDS:
            t=summary["targets"][b]
            actual=hashlib.sha256(z.read(b+"/build/Repetier.ino.elf")).hexdigest()
            assert actual==t["elf_sha256"]==energy["boards"][b]["metadata"]["elf_sha256"]==arithmetic["boards"][b]["elfSha256"]
        return dict(sha=sha,targets=summary["targets"],energy=energy["boards"],arithmetic=arithmetic["boards"],a73=a73["boards"])

def resource(t,a):
    return dict(rawFlash=t["recovery_layout_retry"]["probe_used"],paddedFlash=t["flash_bytes"],
                staticSRAM=t["global_sram_bytes"],conditionalA73Free=a["conditionalFreeBytes"],
                reviewedA73Free=a["reviewedConditionalFreeBytes"],
                conditionalLeaseCycles=a["conditionalLeaseResponse"]["fromCompareEqualityCycles"])

def summary_cost(v):
    assert v
    return dict(calls=len(v),mean=statistics.mean(v),maximum=max(v),minimum=min(v))

def qkey(x):
    return tuple(x["delta"]),x["maximum"],x["acceleration"],x["initialScale"],x["paused"]

def dkey(x):
    return tuple(x["delta"]),x["rate"],x["start"],x["acceleration"],x["stop_after"],x["negative"]

def costs(x,field):
    return summary_cost([r[field] for r in x["trace"] if r["kind"]=="slot"])

def match(a,b,key):
    aa={key(x):x for x in a};bb={key(x):x for x in b}
    assert len(aa)==len(a) and len(bb)==len(b)
    return [(k,x,bb[k]) for k,x in aa.items() if k in bb],list(aa.keys()-bb.keys()),list(bb.keys()-aa.keys())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline",type=Path);p.add_argument("baselineSha256")
    p.add_argument("candidate",type=Path);p.add_argument("candidateSha256")
    args=p.parse_args()
    a=load(args.baseline,args.baselineSha256);b=load(args.candidate,args.candidateSha256)
    out=dict(baselineMerge=a["sha"],candidateMerge=b["sha"],baselineZip=args.baselineSha256,
             candidateZip=args.candidateSha256,releaseProof=False,boards={})
    for board in BOARDS:
        aa=a["energy"][board];bb=b["energy"][board]
        r=dict(resources=[resource(s["targets"][board],s["a73"][board]) for s in (a,b)],
               arithmetic=[{k:s["arithmetic"][board][k] for k in ("exactEnergyFloor","exactPeriodHint")} for s in (a,b)])
        rows,missing,added=match(aa["queueEnergy"],bb["queueEnergy"],qkey)
        r["queueFixtureDifference"]=dict(baselineOnly=missing,candidateOnly=added)
        r["queue"]=[]
        for k,x,y in rows:
            # Logical pulse completion schedule must match; compare/wait
            # ticks may improve as actual execution cost changes.
            def completed(t):
                return [(v["kind"],v["remaining"],v["scale"]) for v in t["trace"] if v["kind"] in ("slot","retire")]
            assert completed(x)==completed(y),(board,k)
            r["queue"].append(dict(fixture=k,fullSlotCosts=[costs(t,"cycles") for t in (x,y)],
                phases=[t.get("profileCosts") for t in (x,y)],
                vectorMax=[t["maxCycles"] for t in (x,y)],stack=[t["stack"] for t in (x,y)],
                maxMask=[t["maxMask"] for t in (x,y)],minimumArmedSlack=[t["minimumArmedSlack"] for t in (x,y)]))
        rows,missing,added=match(aa["paths"],bb["paths"],dkey)
        r["directFixtureDifference"]=dict(baselineOnly=missing,candidateOnly=added)
        r["direct"]=[]
        for k,x,y in rows:
            for field in ("pulses","tail","peak_energy","request_energy"):
                assert x[field]==y[field],(board,k,field)
            r["direct"].append(dict(fixture=k,phaseCosts=[t["costs"] for t in (x,y)],
                vectorMax=[t["max_cycles"] for t in (x,y)],stack=[t["stack_bytes"] for t in (x,y)],
                maxMask=[t["max_mask"] for t in (x,y)],elapsed=[t["elapsed_ticks"] for t in (x,y)],
                shortGaps=[t["short_gaps"] for t in (x,y)],lateCalls=[t["late_calls"] for t in (x,y)]))
        rows,missing,added=match(aa.get("queueJoins",[]),bb.get("queueJoins",[]),lambda x:x["mode"])
        r["joinFixtureDifference"]=dict(baselineOnly=missing,candidateOnly=added)
        r["joins"]=[]
        for k,x,y in rows:
            assert x["joined"]==y["joined"] and x["nominalEntry"]==y["nominalEntry"] and x["nominalExit"]==y["nominalExit"]
            def completed(t):
                return [(v["slot"],v["remaining"],v["rate"]) for v in t["trace"] if v["kind"]=="slot"]
            assert completed(x)==completed(y),(board,k)
            r["joins"].append(dict(fixture=k,fullSlotCosts=[costs(t,"ownCycles") for t in (x,y)],vectorMax=[t["maxCycles"] for t in (x,y)]))
        out["boards"][board]=r
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
