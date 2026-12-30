"""X44 #2995. Bound the first packet end relative to the stale reader timestamp."""
from fractions import Fraction
from functools import cache
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activecharge as charge, wait_activequota as other, wait_activestamp as stamp

packet,block = stamp.packet,stamp.block
FIRST = packet.budget(22)['firstEnd']
BUSY = packet.STEP+1
MIN_TIMER = 130


def reader(root,archive):
    with patch.object(block.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = block.fault.prepare(archive,root)
    img = block.boot.linked.Image(archive,block.x.BOARD)
    stamp.match(img.flash)
    rows = packet.linked(ins,irq,g,r,c)['profile']
    assert rows==[(18,4),(109,61),(131,72)]
    assert {p:c[p] for p in (0xf6ee,0x815e,0x6dd0,0x7a3a)}=={
        0xf6ee:0x815e,0x815e:0x6dc0,0x6dd0:stamp.SEND,0x7a3a:stamp.SEND}
    assert g[0x8162]=={0x7a38} and g[0x7a40]=={stamp.SEND}
    from pwm_sample_state import edge_cycles
    # Count executed instructions on the linked paths, not skipped words.
    @cache
    def path(p,q):
        if p==q:
            return 0
        if not g[p]:
            return None
        values = []
        for v in g[p]:
            if v<=p or v>q:
                continue
            count = path(v,q)
            if count is not None:
                assert edge_cycles(ins,irq['cost'],irq['target'],(p,),(v,))<=5
                values.append(1+count)
        return max(values) if values else None
    def linear(lo,hi):
        assert hi in g and all(p not in c for p in g if lo<=p<hi)
        return path(lo,hi)
    assert ins[0x6dda][1]==ins[0x2a0cc][1]=='ret' and irq['cost']('ret')==5
    assert g[0x6dd4]=={0x6dc6} and g[0x6dce]=={0x6dd0,0x6dd6}
    assert g[0x2a088]=={0x2a076,0x2a08a} and g[0x2a07c]=={0x2a092}
    assert g[0x2a070]=={0x2a092} and g[0x2a07a]=={0x2a07c,0x2a07e}
    wrapper = (2+linear(0x6dc0,0x6dc6)+4*(path(0x6dc6,0x6dd4)+1)
               +path(0x6dc6,0x6dda)+1+4)
    prefix = max(linear(stamp.SEND,0x2a076),linear(stamp.SEND,0x2a070)+1)
    suffix = linear(0x2a092,0x2a0cc)+1
    success = linear(0x2a076,0x2a07c)+1
    stale = linear(0x2a07a,0x2a088)+1
    assert (wrapper,prefix,suffix,success,stale)==(45,9,20,3,6)
    return dict(wrapper=wrapper,prefix=prefix,suffix=suffix,success=success,stale=stale,
                profile=rows)


def spin():
    """Complete foreground slots with visible UDRE, before any TX and RX."""
    assert charge.PERIODS==other.PERIOD and charge.ARM==other.ARM
    assert all(x<=y for x,y in zip(other.BASE,charge.CARRY,strict=True))
    assert all(x<=y for x,y in zip(other.COST,charge.COSTS[-1],strict=True))
    charge.exclude(98,charge.COSTS[-1])
    # At most 97 completed slots. Drop RX from both time and count.
    rate = charge.RATE
    assert rate==226 and other.BASE[:3]==(1,2,2)
    terms = list(zip(other.BASE[:3],other.PERIOD[:3],(231,850,85),strict=True))
    slope = sum(Fraction(c+rate,p) for b,p,c in terms)
    assert slope<1
    t = int((5*97+sum((c+rate)*b for b,p,c in terms))/(1-slope))
    h = sum(other.quota(t)[0][:3])
    assert (t,h)==(6967,8)
    return dict(readyTicks=t,h=h,readyCalls=h//4,busyCalls=BUSY//MIN_TIMER)


def parts(info):
    step = spin()
    one = sum(info[k] for k in ('prefix','suffix','stale','success'))+2
    assert one==40
    limits = []
    for i,(own,n) in enumerate(info['profile']):
        sends = 6 if i==2 else 0
        fg = n+(info['wrapper']+sends*one if sends else 0)
        calls = fg+sends*(step['readyCalls']+step['busyCalls'])
        # 9 masked cycles at the start are already inside the reader price.
        assert own<=5*n
        fixed = 5*fg+(64+2*sends)*84+sends*(BUSY+97*5)
        limits.append(dict(slots=fg,calls=calls,fixed=fixed,allows=FIRST-1-demand(FIRST,fixed)))
    assert [r['calls'] for r in limits]==[4,61,393]
    assert limits[-1]['allows']==2377308
    return limits


def demand(t,fixed):
    # All executed arms are charged to Timer1. No RX before the first byte end.
    return fixed+sum(other.quota(t)[1][:3])


def close(row,timer):
    """Integer descent after ruling out a first end later than FIRST."""
    if type(timer) is not int or not 0<=timer<=row['allows']:
        raise ValueError('Insufficient first-end budget')
    t = FIRST
    while True:
        u = timer+demand(t,row['fixed'])
        if u==t:
            break
        assert u<t
        t = u
    ms = packet.millis(t+packet.budget(22)['tail'])
    assert ms<=200
    return dict(firstBy=t,ms=ms)


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    info = reader(root,archive)
    rows = parts(info)
    assert all(close(r,r['allows'])['ms']<=200 for r in rows)
    with ZipFile(archive) as image:
        q = json.loads(image.read('task0032/irq-cpu.json'))['boards']['RF2000-X44']['17']
    costs = q['conditionalOwnCpuBudget']
    assert costs['closedConditionalGraph'] and not costs['includesNestedIrqTime']
    assert costs['completedSlotBound']['maximumCompletedSlots']==1
    assert costs['bodyUpperCyclesByAssumedMaxGroup']=={'1':12925}
    generic = 12925+10+3*231
    return dict(archive=block.fault.m.ARCHIVE,reader=info,rows=rows,spin=spin(),
                noWait=[close(r,r['calls']*generic) for r in rows[:2]],
                minTimer=MIN_TIMER,first=FIRST,conditional=True,runHistory=False,
                physicalAcceptance=False,unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
