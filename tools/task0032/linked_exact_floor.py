#!/usr/bin/env python3
"""Exercise the actual linked exact floor-root owner on every board."""
import math, random, struct, statistics, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"avr-motion-diagnostics"))
from linked_motion import CPU
from linked_arithmetic_bounds import acyclic_bounds

def check_exact_floor(img):
    root,=[n for n in img.symbols if "HAL::integerSqrt(" in n and img.sizes[n]]
    # Full nonnegative signed 32-bit domain endpoints and a deterministic
    # spread across perfect squares, nearest-rounding transitions and
    # random inputs. The separate host recurrence covers all square
    # boundaries; this gate executes the actual ABI and instruction body.
    cap=0x7fffffff
    rng=random.Random(0x320039)
    roots=set(range(65))|{255,256,257,489,511,512,1023,1024,31249,31250,46339,46340}
    roots.update(rng.randrange(46341) for _ in range(128))
    cases={0,1,2,3,cap,cap-1,31250**2}
    for r in roots:
        cases.update(x for x in (r*r-1,r*r,r*r+1,r*r+r,r*r+r+1)
                     if 0<=x<=cap)
    cases.update(rng.randrange(cap+1) for _ in range(256))
    table,=[n for n in img.symbols if "ExactEnergyRoot::rootKnots" in n and img.sizes[n]]
    start=img.symbols[table]
    assert img.sizes[table]==386 and start+386<=65536,(img.board,table,start)
    expected=b"".join((math.isqrt(((i+64)<<24)-1)+1-32768).to_bytes(2,"little") for i in range(193))
    assert img.flash[start:start+386]==expected
    for shift in (1,2,3):
        for i in range(64,256):
            for f in (0,1,127,255):
                x=((i<<24)|(f<<16))>>(2*shift)
                cases.update(v for v in (x-1,x,x+1) if 0<=v<=cap)
    cases.update((1<<24)-1+k for k in range(4))
    cases.update((1<<30)-1+k for k in range(4))
    costs=[];stacks=[];groups={"fast":[],"fallback":[]}
    for x in sorted(cases):
        c=CPU(img)
        c.r[22:26]=struct.pack("<I",x)
        c.r[2:18]=bytes(range(2,18))
        c.r[28:30]=bytes((0x55,0xaa))
        c.sreg=128
        c.run(img.symbols[root],limit=1000)
        got=int.from_bytes(c.r[24:26],"little")
        assert got==math.isqrt(x),(x,got,math.isqrt(x))
        assert c.r[1]==0 and c.r[2:18]==bytes(range(2,18)) and c.r[28:30]==bytes((0x55,0xaa))
        assert c.flag(7) and not c.edges and not c.return_stack
        costs.append(c.cy);stacks.append(0x21ff-c.minsp)
        groups['fast' if (1<<24)<=x<(1<<30) else 'fallback'].append((c.cy,0x21ff-c.minsp))
    def stats(rows):
        return dict(cases=len(rows),cycles=dict(min=min(x[0] for x in rows),median=statistics.median(x[0] for x in rows),max=max(x[0] for x in rows)),
                    maxStackIncludingEntryPc=max(x[1] for x in rows))
    fast_owner,=[n for n in img.symbols if "ExactEnergyRoot::fastEnergyRoot(" in n and img.sizes[n]]
    fast_upper=acyclic_bounds(img,fast_owner)
    assert set(fast_upper)=={"fast"},(img.board,fast_upper)
    return dict(fastHelperSymbol=fast_owner,fastHelperBytes=img.sizes[fast_owner],
                fastHelperOwnCyclesUpper=fast_upper["fast"],tableSymbol=table,tableBytes=386,tableAddress=start,fast=stats(groups["fast"]),fallback=stats(groups["fallback"]),symbol=root,bytes=img.sizes[root],cases=len(cases),numericMismatches=0,
                ownCycles=dict(min=min(costs),median=statistics.median(costs),max=max(costs)),
                maxTestedStackIncludingEntryPc=max(stacks))
