#!/usr/bin/env python3
"""Measure the exact linked queued quotient and its fallback, not WCET."""
import math, random, statistics, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"avr-motion-diagnostics"))
from linked_motion import CPU
from linked_arithmetic_bounds import acyclic_bounds

def run_period(img,address,d,h=None):
    c=CPU(img)
    c.r[24:26]=d.to_bytes(2,"little")
    if h is not None:c.r[22:24]=h.to_bytes(2,"little")
    c.r[2:18]=bytes(range(2,18))
    c.r[28:30]=bytes((0x55,0xaa));c.sreg=128
    c.run(address,limit=3000)
    got=int.from_bytes(c.r[22:26],"little")
    expected=(32000000+d-1)//d if d else 0
    assert got==expected,(img.board,d,h,got,expected)
    assert c.r[1]==0 and c.r[2:18]==bytes(range(2,18)) and c.r[28:30]==bytes((0x55,0xaa))
    assert c.flag(7) and not c.edges and not c.return_stack
    return c.cy,0x21ff-c.minsp

def profile_costs(img, candidate, full, hinted):
    # Synthetic distance-domain ramps, not a workload arrival certificate.
    # Includes the four C25 acceleration rates, both directions, shorter
    # low-rate Z/E-like ranges. Every measured
    # call independently checks its exact quotient and ABI via run_period.
    profiles=[(31250,a) for a in (100000,228570,512000,1500000)]
    profiles.extend(((11520,128000),(7000,1680000),(1000,10000)))
    rows=[]
    cache={}
    def cost(sym,d,h):
        key=(sym,d,h)
        if key not in cache:cache[key]=run_period(img,img.symbols[sym],d,h)
        return cache[key]
    for vmax,acc in profiles:
        energies=[0]
        while energies[-1]<vmax*vmax:
            energies.append(min(vmax*vmax,energies[-1]+2*acc))
        for reverse in (False,True):
            roots=[math.isqrt(e) for e in energies]
            if reverse:roots.reverse()
            prev=0
            counts=0;total=0;total_full=0;stack=0;maximum=0;fast=0
            for a,b in zip(roots,roots[1:]):
                d=a+b
                assert d
                h=prev&65535 if hinted else None
                cycles,st=cost(candidate,d,h)
                fc,_=cost(full,d,None)
                total+=cycles;total_full+=fc;counts+=1
                stack=max(stack,st);maximum=max(maximum,cycles)
                fast+=d>=8192 and (not hinted or 1<=h<=4096 and -65536<=h*d-32000000<=65535)
                prev=(32000000+d-1)//d
            rows.append(dict(maximumRate=vmax,acceleration=acc,direction="decelerate" if reverse else "accelerate",
                slots=counts,fast=fast,cycles=total,fullCycles=total_full,meanCycles=total/counts,
                meanFullCycles=total_full/counts,maxCycles=maximum,maxStackIncludingEntryPc=stack))
    return rows

def check_period_hint(img):
    candidate,=[n for n in img.symbols if n.startswith("queuedEnergyPeriod(") and img.sizes[n]]
    full,=[n for n in img.symbols if n.startswith("PreparedDirectProfile::ceilEnergyPeriod(") and img.sizes[n]]
    profiles=profile_costs(img,candidate,full,False)
    table,=[n for n in img.symbols if "periodQuotientTable" in n and img.sizes[n]]
    start=img.symbols[table]
    assert img.sizes[table]==450 and 0<=start and start+450<=65536,(img.board,table,start)
    expected=b"".join((32000000//(8192+256*i)).to_bytes(2,"little") for i in range(225))
    assert img.flash[start:start+450]==expected,(img.board,table)
    rng=random.Random(0x320025)
    ds={0,1,2,488,489,490,8191,8192,8193,16383,16384,16385,32767,32768,32769,62500,65535}
    ds.update(d for i in range(225) for d in (8192+256*i-1,8192+256*i,8192+256*i+1) if 0<=d<=65535)
    ds.update(rng.randrange(65536) for _ in range(128))
    groups={"accepted":[],"rejected":[]}
    corrections=set()
    for d in sorted(ds):
        cost,stack=run_period(img,img.symbols[candidate],d)
        ref,refstack=run_period(img,img.symbols[full],d)
        groups["accepted" if d>=8192 else "rejected"].append((cost,stack,cost-ref,refstack))
        if d>=8192:
            a=32000000//(d&~255)
            b=32000000//((d&~255)+256)
            q=a-((a-b)*(d&255)//256)
            corrections.add(q-(32000000+d-1)//d)
    assert corrections=={-1,0,1},corrections
    def summarize(rows):
        assert rows
        return dict(cases=len(rows),cycles=dict(min=min(r[0] for r in rows),median=statistics.median(r[0] for r in rows),max=max(r[0] for r in rows)),
                    maxStackIncludingEntryPc=max(r[1] for r in rows),
                    deltaToFull=dict(min=min(r[2] for r in rows),median=statistics.median(r[2] for r in rows),max=max(r[2] for r in rows)),
                    fullMaxStackIncludingEntryPc=max(r[3] for r in rows))
    upper=acyclic_bounds(img,candidate,full)
    assert set(upper)=={"fast","fallback"},(img.board,upper)
    assert max(r[0] for r in groups["accepted"])<=upper["fast"]
    assert max(r[2] for r in groups["rejected"])<=upper["fallback"]
    return dict(acyclicOwnCycles=upper,algorithm="exact-corrected-reciprocal-table",hintSymbol=candidate,hintBytes=img.sizes[candidate],fullSymbol=full,fullBytes=img.sizes[full],
                tableSymbol=table,tableStart=start,tableBytes=450,profiles=profiles,
                accepted=summarize(groups["accepted"]),rejected=summarize(groups["rejected"]),numericMismatches=0)
