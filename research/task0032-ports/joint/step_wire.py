"""X44 #2995, first RX deadline if E is full at a simultaneous Z slot.

Requires step_clock, step_gate, step_grant, step_capacity and step_retry.
Times start at TX selection. No outstanding read at that point.
"""
from collections import Counter
from functools import partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_capacity as e, step_gate as gate, step_grant as grant

s,g,f = gate.s,gate.g,gate.f
AGES = ((691,1523),(968,1206))
EARLY = (168,169,170,371)
PRE = 312
MAX_RX = 82
READ = 33


def check_orders(tx,fg,old,a=231):
    """Either RX wins immediately or A precedes one of the first three RX."""
    assert 61<=tx<=84 and 392<=fg<=516 and 0<old<=271 and 0<a<=231
    base = tx+old+fg
    required = 0
    last = 0
    for where in range(4):
        # Also check every read up to RX3 even if the chain ends earlier.
        for r in range(3):
            pulse = int(r>=where)
            choose = base+EARLY[r+pulse]+r*MAX_RX+pulse*a
            read = choose+READ
            if r==0 and where==0:
                required = max(0,read-1279)
            else:
                assert read<(r+2)*640
            last = max(last,choose+MAX_RX)
    assert last<=1719<3*640<2464<2531
    return required,last


def validate_entry(proof,case,split):
    """E request = 512. The old compare must win before a long grant ends."""
    assert e.next_compare()==(670,649)
    # From the last sample, +160 dominates 512. Even a match delayed
    # by four clocks is pending before the first post-grant opening.
    assert 670>512 and 160+4<392 and case[12]==13
    heads = set()
    for name,args in e.s.periods(proof,case,split,516,marked=255,mark_credit=2):
        prices,times,(index,start),slots,a,o = args
        if name=='zero' and not index:
            assert start in (271+392,271+516)
            assert slots==7 and a==231 and o==85
            heads.add(tuple(t-start for t in times[:4]))
    assert heads=={EARLY}
    return list(EARLY)


def boundary(proof,case,split,fg,old,mask,extra,verify):
    """Rebase the prefix search on a hypothetical first-byte offset.

    This independent control only tests the uniform offset. The direct
    proof also permits the same slack split over the following bytes.
    """
    assert 0<=extra<=25 and not mask&((1<<extra)-1)
    shifted = mask>>extra
    assert not shifted&~g.COMMON
    out = 0
    for k,args in e.s.periods(proof,case,split,fg,zero=old,marked=255,mark_credit=2):
        if k!='zero' or args[2][0]!=0:
            continue
        prices,times,when,slots,a,o = args
        for b,region in zip(prices,f.cost.geometry(),strict=True):
            current = shifted&region
            assert not (current<<extra)&~region
            call = times,when,b,case[1]-extra,1,current,slots,a,o
            bad = f.failures(*call)
            if verify:
                brute = f.independent(*call)
                assert f.dominates(bad,brute) and f.dominates(brute,bad)
            for value in bad.values():
                out |= value<<extra
    return out


def histories(rx_age,age,extra):
    """Necessary phases if the third subsequent wire end is too early."""
    assert 0<=extra<=25
    if not extra:
        return 0
    possible = gate.eligible(rx_age,age)
    geometry = f.cost.geometry()
    result = 0
    for q,cost in enumerate(gate.QUIET):
        # Two prior R. If B was already serviced before the NOP, O+R+R
        # fits only with a much older byte and always belongs to q=0.
        region = geometry[(q+1)%4]
        if rx_age+177+cost+2*s.R+extra>2*s.BYTE:
            # At the latest, B wins after both R. Counting back from the
            # target end, the earlier flag can be at most 2+2R past NOP.
            upper = 4096+2+2*s.R+rx_age+extra-2*s.BYTE-1
            result |= region & s.phase.visible(2,upper)
        if q==0:
            if rx_age+426+extra>2*s.BYTE:
                result |= region
            # Only one prior R, so O and B both ran after the NOP.
            # Neither could already be waiting before IN. If either won
            # there, the required pair of services cannot recur here.
            lower = 4096+64-min(age,PRE)-177-cost-s.R-s.O
            result |= region & ~s.phase.visible(2,lower-1)
    return possible & result


def profile(tx,old,rx_age,age):
    """Keep A flag, read deadline and Timer0 phase tied to the same history."""
    mask = gate.eligible(rx_age,age)
    assert not mask & (s.phase.visible(2,2527)|s.phase.visible(4,2463))
    missed = Counter()
    latest = 0
    need = 0
    for r in range(64):
        fg = grant.cap(tx,old,r)
        extra,_ = check_orders(tx,fg,old)
        bits = histories(rx_age,age,extra) & grant.residue_mask(r)
        if not bits:
            continue
        missed[extra] += bits.bit_count()
        first = tx+old+fg+EARLY[0]
        latest = max(latest,first-(first-r)%64)
        need = max(need,first)
    assert sum(missed.values())<=mask.bit_count()
    return dict(old=old,open=sum(missed.values()),extra=max(missed,default=0),
                requireSelection=need+1,requireFlag=latest+1,
                phasesByExtra=[[d,missed[d]] for d in sorted(missed)])


def qualify(proof,case,split,*,verify=True):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    name,tx,first = case[:3]
    assert name=='recent' and tx in (74,84) and first==1
    assert case[3][e.s.KEY]==g.COMMON
    head = validate_entry(proof,case,split)
    controls = partial(e.s.requirements,proof,case,split,marked=255,mark_credit=2,verify=verify)
    assert not any(controls(392).values())
    rows = controls(516)
    large = gate.eligible(*AGES[1])
    assert not gate.eligible(*AGES[0])&~large
    all_paths = gate.apply(rows,large)
    assert all(v==[1,0] for k,v in all_paths.items() if k!='zero')
    assert all_paths['zero']==[1040-(84-tx),4032]
    off,early,due = e.bounds()['zero']
    assert max(off+early)==241
    limits = []
    for old in (241,*due):
        for fg in (501,516):
            d,end = check_orders(tx,fg,old)
            check = partial(boundary,proof,case,split,fg,old,large,verify=verify)
            assert not check(d)
            if d:
                assert check(d-1)==large
            limits.append([old,fg,d,end])
    samples = []
    for rx,age in (*AGES,(223,1523),(224,1523),(0,0)):
        samples.append(dict(rx=rx,age=age,possible=gate.eligible(rx,age).bit_count(),
                            due=[profile(tx,old,rx,age) for old in due]))
    assert all(not profile(tx,241,*args)['open'] for args in AGES)
    return dict(tx=tx,newEntry=head,priorToWire=all_paths,limits=limits,
                conditions=samples,noSimultaneousRetry=0,conditional=True,
                firstGapOnly=True,releaseProof=False)
