"""X44 #2995, independent old Timer1 and heater paths for a pending RX."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import faults, grant_clock, later_again, timer, timer_warm

PRE,CLI = grant_clock.PRE,grant_clock.CLI
OFF = (0xf08c,0x2b4f8)
Z = later_again.WAIT
WARM = later_again.WARM
SITES = tuple(sorted((*timer_warm.BASE,Z)))
OLD = {p:faults.TAIL[p] for p in SITES}
STAGES = ('quiet','noClock','settled','quietDue','due','noWarm')
f = timer.frontier


def price(pc,stage):
    if stage not in STAGES or pc not in OLD:
        raise ValueError('Unexpected Z return condition')
    if stage=='noClock':
        return later_again.NO_CLOCK[pc]
    if stage=='settled':
        return later_again.SETTLED[pc]
    if stage=='noWarm':
        assert pc==WARM
        return 281
    if stage in ('due','quietDue'):
        assert pc==Z
        return 618
    return OLD[pc]


def linked(g,start,ins,irq,*_):
    """Reconnect each cost alternative to the linked graph and callers."""
    proof = later_again.linked(g,start,ins,irq)
    timer_warm.linked(g,start,ins,irq)
    assert grant_clock.linked(ins,irq)==[392,501,516]
    assert OLD=={0xe7f6:505,0xe802:499,Z:625,WARM:550}
    assert [price(pc,'noClock') for pc in SITES]==[365,359,522,420]
    assert [price(pc,'settled') for pc in SITES]==[230,224,431,285]
    return proof


def configure(case,key,stage):
    pc,q = key
    old = price(pc,stage)
    assert q in (PRE,CLI,*OFF) and case[2]==1 and case[1] in (74,84)
    assert set(case[10][pc])=={0} and old<=case[10][pc][0]<=OLD[pc]
    assert case[3][key] and not case[3][key]&~f.chain.COMMON
    assert q not in case[5]
    table = case[4].copy()
    if stage in ('quiet','quietDue') and q in (PRE,CLI):
        # The old joint proof allows either synchronization. Restrict
        # only the heater foreground. Keep the full cost of a later B.
        (l,_),(r,_) = timer.heat.variants(case,key)
        assert l[4][q]==table[q] and r[9]==case[9]
        start = int(q==PRE)
        assert r[4][q][start]==392+start
        table[q]=r[4][q]
    return (*case[:4],table,*case[5:10],case[10]|{pc:{0:old}},*case[11:])


def replay(case,split,key,stage):
    alt = configure(case,key,stage)
    bad = faults.independent(timer.Proof({}).rectangles,alt,key,split,verify=True)
    assert all(v and not v&~alt[3][key] for v in bad.values())
    points = f.sufficient(f.corners(bad))
    for a,t in points:
        assert f.covered(bad,a,t)
        if a>1:
            assert not f.covered(bad,a-1,t)
        if t>1:
            assert not f.covered(bad,a,t-1)
    return [list(z) for z in points]


def table(case,split,model):
    name,tx,first = case[:3]
    assert first==1 and tx in (74,84)
    checked = grant_clock.restrict(case)
    out = {}
    for p,q,n,curve in model['timerBounds']['byPair']:
        key = pc,fg = int(p,16),int(q,16)
        if pc not in SITES or fg not in (PRE,CLI,*OFF):
            continue
        assert n<=checked[3][key].bit_count()
        stages = ['quiet','noClock','settled']
        if pc==Z:
            stages.extend(['due','quietDue'])
        if pc==WARM:
            stages.append('noWarm')
        byMode = {s:replay(checked,split,key,s) for s in stages}
        out.setdefault(p,{})[q] = byMode
    assert set(out)==set(map(hex,SITES))
    for p,items in out.items():
        assert hex(CLI) in items
        if int(p,16)!=Z:
            assert all(any(a<=1409 and t==1 for a,t in v['noClock']) for v in items.values())
            assert any(a<=1396 and t==1 for a,t in items[hex(CLI)]['quiet'])
        if int(p,16)==WARM:
            assert all(any(a<=1409 and t==1 for a,t in v['noWarm']) for v in items.values())
    grant = out[hex(Z)][hex(CLI)]
    delta = tx-84
    expected = [[1095,1496],[1179,1179],[1464,1095]]
    assert grant['quietDue']==[[x+delta,y+delta] for x,y in expected]
    return out


def horizon():
    # Until old RETI there is no other selection for the charged
    # zero-opening suffixes. At PRE the extra IN can admit RX.
    # An immediate T1 would supply three openings before CLI.
    assert f.chain.COMMON.bit_count()==10196
    assert all(not f.chain.COMMON&f.chain.phase.visible(tag,1531) for tag in (2,4))
    end = 84+max(OLD.values())+1+82+179
    assert end==971<1025 and end<1409
    # If T wins at PRE, the pending RX gets three openings in T.
    nested = 84+max(OLD.values())+1+206+2*82
    assert nested==1080<1409 and nested+33<1280 and nested+82<1920
    for phase in range(256):
        assert (65536-65531)*256-phase>end
    return dict(lastTest=end,clearAtTX=65531,minA=1409)


def rows(data,report):
    cases,split,_ = data
    result = []
    for model in report['models']:
        key = tuple(model['model'])
        if key[2]!=1:
            continue
        a,b = cases[key]
        assert a[:3]==b[:3]==key and b[10][Z]=={0:618}
        reportRow = table(a,split,model['regular'])
        result.append(dict(model=list(key),prices=reportRow))
    assert len(result)==4
    return dict(rows=result,horizon=horizon(),conditional=True,releaseProof=False)
