"""X44 #2995, latest first three RX reads after A won at STEP.

Use after step_third and step_third_clock. No stronger TOP, E reserve
or Z age is required for these conditional wire deadlines.
"""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_third_clock as clock

h,s = clock.third,clock.s
DMS = 0x93aa
ALL = (DMS,*clock.SITES)
READ = clock.peers.wire.READ


def arrivals(times,when,tx,kind):
    """Three consecutive R after A. Return by the first gap, inclusive."""
    assert times[0]==175 and tx in (74,84)
    i,t = when
    assert 1<=i<=7 and READ==33
    out = []
    for r in range(1,4):
        paid = tx+s.A+(r-1)*s.R
        if kind=='long' and r==i and clock.CLOCK+t+paid+4<3000:
            # No T1 yet. The no-entry row still charges all 386 clocks.
            break
        tick = times[r]+paid
        assert tick+s.R<3*s.BYTE and (r==1 or tick+READ<(r+1)*s.BYTE)
        out.append(tick+READ)
    return out


def bounds(proof,case,split,p):
    """Worst read across return and re-entry cases, including no re-entry."""
    assert p in ALL and case[0]=='recent' and case[2]==1
    tx = case[1]
    result = {}
    seen = set()
    for kind,(_,times,when,slots,a,o) in h.periods(proof,case,(h.THIRD,p),split,clear=p==DMS):
        assert a==s.A and o==s.O
        if times[0]!=175 or not slots:
            # At the extra opportunity A wins and RX then wins at STEP.
            # When A cannot win at STEP, RX goes first.
            assert times[:2]==(9,177) or not slots
            clock.at_step(tx)
            continue
        row = result.setdefault(kind,[0,0,0])
        if when[0]==7:
            seen.add(kind)
        for r,t in enumerate(arrivals(times,when,tx,kind)):
            row[r] = max(row[r],t)
    assert set(result)==({'marked','zero'} if p==DMS else {'marked','zero','long','flag','age'})
    assert ('marked' if p==DMS else 'long') in seen
    assert all(min(row)>0 for row in result.values())
    return result


def qualify(proof,case,split,*,verify=True):
    """Verify every profile first, then isolate the four residual addresses."""
    table = h.grant_clock.restrict(case)
    tx = case[1]
    latest = clock.at_step(tx)[1]
    limit = h.limits()
    grid = h.ready_grid.possible(h.THIRD,s.BO_AGE)
    keep = grid & ~s.phase.visible(2,limit['withoutA']-1)
    assert keep.bit_count()==6192 and not keep & s.phase.visible(4,2251)
    assert 3*s.BYTE==1920<2252<2316<s.ready.GAP
    data = {}
    checked = []
    for p in h.SITES:
        key = h.THIRD,p
        if key not in case[3]:
            continue
        checked.append(hex(p))
        bad = h.requirements(proof,table,key,split,verify=verify)
        live = set()
        for kind,row in bad.items():
            for (x,y),mask in row.items():
                assert not mask&grid or x<limit['withA']
                if mask&keep:
                    assert x==latest and kind!='revoked'
                    live.add(kind)
        if live:
            assert p in ALL
            reads = bounds(proof,table,split,p)
            assert live<=reads.keys()
            first = max(row[0] for row in reads.values())
            z = max((row[0] for k,row in reads.items() if k in ('age','flag','long')),default=0)
            data[hex(p)] = dict(read=reads,thirdByte=first+1,zOnly=z+1 if z else None,
                                branches=sorted(live))
    assert set(data)==set(map(hex,ALL))
    assert max(r['thirdByte'] for r in data.values())<=tx+1397
    assert max(r['zOnly'] or 0 for r in data.values())<=tx+1342
    return dict(sites=checked,bounds=data,earliestB=2316,earliestO=2252,
                aFlag=list(clock.at_step(tx)),firstGapOnly=True,releaseProof=False)
