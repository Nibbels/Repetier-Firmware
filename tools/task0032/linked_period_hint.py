#!/usr/bin/env python3
"""Measure the exact linked queued quotient and its fallback, not WCET."""
import hashlib, math, random, statistics, struct, sys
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
    assert c.flag(7) and not c.edges and not c.return_stack and c.sp==0x21ff
    return c.cy,0x21ff-c.minsp

def profile_costs(img, candidate, full, hinted, *, candidate_cache=None, fast_min=8192):
    # Synthetic distance-domain ramps, not a workload arrival certificate.
    # Includes the four C25 acceleration rates, both directions, shorter
    # low-rate Z/E-like ranges. Every measured
    # call independently checks its exact quotient and ABI via run_period.
    profiles=[(31250,a) for a in (100000,228570,512000,1500000)]
    profiles.extend(((11520,128000),(7000,1680000),(1000,10000)))
    rows=[]
    cache={}
    def cost(sym,d,h):
        if sym==candidate and h is None and candidate_cache is not None:
            if d not in candidate_cache:candidate_cache[d]=run_period(img,img.symbols[sym],d)
            return candidate_cache[d]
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
                if full is not None:
                    fc,_=cost(full,d,None)
                    total_full+=fc
                total+=cycles;counts+=1
                stack=max(stack,st);maximum=max(maximum,cycles)
                fast+=d>=fast_min and (not hinted or 1<=h<=4096 and -65536<=h*d-32000000<=65535)
                prev=(32000000+d-1)//d
            rows.append(dict(maximumRate=vmax,acceleration=acc,direction="decelerate" if reverse else "accelerate",
                slots=counts,fast=fast,cycles=total,fullCycles=total_full if full is not None else None,meanCycles=total/counts,
                meanFullCycles=total_full/counts if full is not None else None,maxCycles=maximum,maxStackIncludingEntryPc=stack))
    return rows

def unified_period_details(img, *, exhaustive_high=False):
    """Actual shared dispatcher; no synthetic standalone division reference.

    The shared dispatcher tail-jumps to the full divider below 512. All low/fallback
    denominators are executed, and the final fastroot gate executes the
    entire uint16 input domain plus the original full ramp profiles.
    The high-table acyclic bound is still a static linked CFG bound;
    the IRQ inventory separately bounds the fixed low-index/division
    loops in their real vector contexts. Do not equate finite costs with
    nested-interrupt response or a global timing certificate.
    """
    owner,=[n for n in img.symbols if n.startswith('queuedEnergyPeriod(') and img.sizes[n]]
    high=list(range(8192,65537,256))
    low=[d for a,b,w in ((512,1024,2),(1024,2048,8),(2048,4096,32),(4096,8193,64)) for d in range(a,b,w)]
    assert len(high)==225 and len(low)==513
    tables={}
    for needle,knots in (('periodQuotientTable',high),('periodQuotientLowTable',low)):
        table,=[n for n in img.symbols if needle in n and img.sizes[n]]
        start=img.symbols[table];size=2*len(knots)
        assert img.sizes[table]==size and 0<=start and start+size<=65536
        assert img.flash[start:start+size]==b''.join((32000000//d).to_bytes(2,'little') for d in knots)
        tables[needle]=dict(start=start,bytes=size,knots=len(knots))

    # Actual AVR ABI has r1=0 and the uint16 divisor in r25:r24.
    # This reviewed entry sequence preserves both, then performs an
    # unsigned comparison against 0x2000. All high inputs take BRCC.
    # No low-domain loop or libgcc call is reachable on that branch.
    start=img.symbols[owner]
    # The shared divider is now outlined. The linked compare uses the
    # call-clobbered r18 with no register saves before the high branch.
    prefix=(('cp',('r24','r1')),('ldi',('r18','0x20')),('cpc',('r25','r18')),
            ('brcc',('.+2',)),('rjmp',('.+96',)),('ldi',('r30','0xE0')),
            ('add',('r30','r25')),('ldi',('r31','0x00')))
    actual=tuple(img.code[start+2*i][1:3] for i in range(len(prefix)))
    assert all(img.code[start+2*i][0]==2 for i in range(len(prefix))) and actual==prefix,(img.board,actual)
    # The other branch must enter the unsigned comparison against 512,
    # then reach the full divider for smaller inputs by a direct tail jump.
    low_entry=start+10+96
    low_prefix=(('cp',('r24','r1')),('ldi',('r20','0x02')),('cpc',('r25','r20')),
                ('brcc',('.+2',)),('rjmp',('.+222',)))
    assert tuple(img.code[low_entry+2*i][:3] for i in range(len(low_prefix)))==tuple(
        (2,op,args) for op,args in low_prefix),img.board
    # LTO gives this single entry two aliases on the production images.
    fallback,={img.symbols[n] for n in img.symbols
               if n.startswith('PreparedDirectProfile::ceilEnergyPeriod(') and img.sizes[n]}
    width,op,args=img.code[low_entry+10+222][:3]
    assert (width,op)==(4,'jmp') and len(args)==1 and int(args[0],0)==fallback,img.board
    upper=acyclic_bounds(img,owner,required_branches={start+6:True})
    assert set(upper)=={'fast'},(img.board,upper)

    rng=random.Random(0x320025)
    high_probes={d for k in high for d in (k-1,k,k+1) if 8192<=d<=65535}
    high_probes.update(rng.randrange(8192,65536) for _ in range(128))
    if exhaustive_high:
        high_inputs=range(8192,65536)
    else:
        high_inputs=sorted(high_probes)
    domains={'fallback':range(512),'low':range(512,8192),'high':high_inputs}
    cache={}
    groups={}
    for name,ds in domains.items():
        rows=[]
        for d in ds:
            cy,stack=run_period(img,start,d)
            cache[d]=(cy,stack)
            rows.append((d,cy,stack))
        report=dict(cases=len(rows),cycles=dict(min=min(r[1] for r in rows),
            mean=statistics.mean(r[1] for r in rows),median=statistics.median(r[1] for r in rows),
            max=max(r[1] for r in rows)),
            maxStackIncludingEntryPc=max(r[2] for r in rows),
            rowsSha256=hashlib.sha256(b''.join(struct.pack('<HHH',*r) for r in rows)).hexdigest())
        if not exhaustive_high:
            report['rows']=rows
        groups[name]=report
    assert groups['low']['cases']==7680 and groups['fallback']['cases']==512
    assert groups['high']['cycles']['max']<=upper['fast']
    # Preserve the old three correction directions and their exact
    # high-domain mathematical oracle, independent of linked execution.
    corrections=set()
    for d in range(8192,65536):
        a,b=32000000//(d&~255),32000000//((d&~255)+256)
        q=a-((a-b)*(d&255)//256)
        corrections.add(q-(32000000+d-1)//d)
    assert corrections=={-1,0,1},corrections

    result=dict(symbol=owner,bytes=img.sizes[owner],tables=tables,groups=groups,
                highAcyclicOwnCyclesUpper=upper['fast'],numericMismatches=0,
                allDenominatorsExecuted=exhaustive_high,
                linkedLowFallbackScope='exhaustive finite ABI entry probes; loop bounds in independent IRQ inventory',
                separateFullDivisionReference=None,releaseProof=False)
    if exhaustive_high:
        assert len(cache)==65536
        result['profiles']=profile_costs(img,owner,None,False,candidate_cache=cache,fast_min=512)
        result['historicalFullComparison']='The fallback shares the production divider. Retain historical comparisons separately.'
    return result


def check_period_hint(img):
    if any('periodQuotientLowTable' in n and img.sizes[n] for n in img.symbols):
        return unified_period_details(img,exhaustive_high=True)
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
