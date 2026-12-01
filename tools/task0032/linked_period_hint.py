#!/usr/bin/env python3
"""Measure exact linked queued quotient hint and its fallback, not WCET."""
import random, statistics, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"avr-motion-diagnostics"))
from linked_motion import CPU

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

def check_period_hint(img):
    hint,=[n for n in img.symbols if n.startswith("queuedEnergyPeriod(") and img.sizes[n]]
    full,=[n for n in img.symbols if n.startswith("PreparedDirectProfile::ceilEnergyPeriod(") and img.sizes[n]]
    rng=random.Random(0x320025)
    ds={0,1,2,488,489,490,8191,8192,8193,16383,16384,16385,32767,32768,32769,62500,65535}
    ds.update(rng.randrange(65536) for _ in range(128))
    groups={"accepted":[],"rejected":[]}
    full_costs={d:run_period(img,img.symbols[full],d) for d in ds}
    for d in sorted(ds):
        q=(32000000+d-1)//d if d else 0
        hs={0,1,4096,4097,65535}
        hs.update(h for h in range(q-8,q+9) if 0<=h<=65535)
        for h in sorted(hs):
            accepted=d>=8192 and 1<=h<=4096 and -65536<=h*d-32000000<=65535
            cost,stack=run_period(img,img.symbols[hint],d,h)
            ref,refstack=full_costs[d]
            groups["accepted" if accepted else "rejected"].append((cost,stack,cost-ref,refstack))
    def summarize(rows):
        assert rows
        return dict(cases=len(rows),cycles=dict(min=min(r[0] for r in rows),median=statistics.median(r[0] for r in rows),max=max(r[0] for r in rows)),
                    maxStackIncludingEntryPc=max(r[1] for r in rows),
                    deltaToFull=dict(min=min(r[2] for r in rows),median=statistics.median(r[2] for r in rows),max=max(r[2] for r in rows)),
                    fullMaxStackIncludingEntryPc=max(r[3] for r in rows))
    return dict(hintSymbol=hint,hintBytes=img.sizes[hint],fullSymbol=full,fullBytes=img.sizes[full],
                accepted=summarize(groups["accepted"]),rejected=summarize(groups["rejected"]),numericMismatches=0)
