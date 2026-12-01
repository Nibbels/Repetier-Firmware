#!/usr/bin/env python3
"""Exercise the actual linked exact floor-root owner on every board."""
import math, random, struct, statistics, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"avr-motion-diagnostics"))
from linked_motion import CPU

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
    costs=[];stacks=[]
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
    return dict(symbol=root,bytes=img.sizes[root],cases=len(cases),numericMismatches=0,
                ownCycles=dict(min=min(costs),median=statistics.median(costs),max=max(costs)),
                maxTestedStackIncludingEntryPc=max(stacks))
