"""X44 #2995, the three residual broad pairs at the last CLI of an inner X.

Use after wait_activeall on the same image. All bounds start at TX and
end at the first RX gap. A foreground shutdown changes Timer1 ownership.
"""
from functools import partial
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activegap as gap, wait_direct as direct, wait_resume as resume

active,s,term = gap.active,direct.s,direct.term
IN,CLI,SET,END = direct.IN,direct.CLI,s.SET,active.CLI
R,READ,FRAME = term.R,term.READ,term.wire.STEP
REASONS = ('settings','transport','diagnostic','heatWait')
TAILS = dict(full=501,noSample=359,settled=224,clock=487,unsplit=483)


def clock(tx):
    """Sufficient CTC inputs for a broad floor. Four ticks of sampling slack."""
    if type(tx) is not int or tx not in (74,84):
        raise ValueError('Expected the 74 or 84 clock TX class')
    floor = tx+1381
    counter = 2996-floor
    order = resume.bound(END,floor,counter)
    assert order==dict(top=3000,minOrder=3000,maxAge=3002)
    total = counter+order['maxAge']
    assert total==5998-floor
    # From TX selection to P the old handler cannot reopen. At any reached
    # positive sample, B + P < K, and no idle reset or saturation is due.
    age = total+tx+gap.TAIL+resume.d.SKEW
    assert age==5122<resume.d.ticks(0)==6002<0x18e92<1<<24
    return dict(floor=floor,counter=counter,agePlusCounter=total,ageAtProbe=age)


def tails(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    def motion(rules):
        return nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h = motion(active.RULES)
    pulse = {u for u in nx.descendants(h,start) if u[0]==active.X}
    assert len(pulse)==3
    following = set().union(*(nx.descendants(h,u) for u in pulse))
    origins = {u for u in following-blocked if u[0]==END}
    assert len(origins)==1 and END==resume.LONG==0xe802
    def measure(view,omit):
        row = active.tails(view,origins,blocked,cost,ins,omit)[END]
        assert set(row)=={0}   # no opening through RETI
        return row[0]
    op = partial(active.top.late.op,ins)
    assert op(0x30f8e)[0]=='brne' and irq['target'](ins[0x30f8e][2])==0x30fb0
    assert op(0x31008)==('lds','r12, 0x0084')
    assert [op(k) for k in range(0x28408,0x28412,2)]==[
        ('cpi','r18, 0x92'),('sbci','r19, 0x8e'),('sbci','r20, 0x01'),
        ('cpc','r21, r1'),('brcc','.+58')]
    assert op(0x31052)==('brlt','.+8')
    assert active.UNSPLIT=={0x31090,0xe818,0xe85c,0xe866}
    clear = active.UNSPLIT-{0xe818}
    assert measure(h,clear)==492 and measure(h,active.UNSPLIT)==488
    # At 28404 a direction change may still branch to the slow level.
    assert 0x28410 not in active.RULES
    limited = motion(active.RULES|{0x28410:0x28412})
    result = dict(full=measure(h,set()),noSample=measure(h,{0x31008}),
                  settled=measure(h,{0x30fb0}),clock=measure(limited,clear|{0x31054}),
                  unsplit=measure(limited,active.UNSPLIT|{0x31054}))
    assert result==TAILS and result['full']==gap.TAIL
    return result


def linked(root,archive,g,start,ins,irq,*_):
    """Reprice the old X, the three masks and the actual post-cut handler."""
    gap.linked(g,start,ins,irq)
    resume.linked(g,start,ins,irq,archive)
    s.anchors(ins)
    prices = tails(g,start,ins,irq)
    assert term.linked(g,start,ins,irq,archive=archive)['terminal']==149
    build = s.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    s.stop.prices(code,ins,irq,*s.fault.fg.graph(code)[1:])
    assert s.foreground(code,ins,irq)['fees']==s.fees()
    assert direct.foreground(code,ins,irq)['fees']==direct.fees()
    assert term.cut.check(archive,root)['txM116']==74
    return prices


def before(tx):
    """The IN executes first. Charge even the longest HeatWait shutdown."""
    t = clock(tx)['floor']
    off,charges = gap.later.booking.heat.PROOF['off']
    assert (R,READ,FRAME,term.TICKS)==(82,33,640,149)
    assert term.B==tuple(b-2 for b in charges)==(654,740,723,723) and term.O==85
    assert term.COMMON.bit_count()==10196 and len(term.ORDERS)==336
    assert not any(term.COMMON&term.phase.visible(e,1531) for e in (2,4))
    regions = term.wire.g.f.cost.geometry()
    assert not any(term.COMMON&mask&term.phase.visible(4,3839) for mask in regions[1:])
    # No-cut paths admit even an immediate A, at most once. Two RX
    # selections among the first three suffice. On a full cut, A is
    # disabled at the first opportunity following the direct CLI.
    short,with_a = {},{}
    a_cost = 231
    for p in (SET,IN,CLI):
        first,second,third = off[p][:3]
        selection = tx+gap.TAIL+second+R
        assert first<second and selection<t and selection+R<2*FRAME
        short[hex(p)] = selection+R
        assert second<third<=114
        with_a[hex(p)] = tx+gap.TAIL+third+a_cost+2*R
        assert with_a[hex(p)]<2*FRAME<t
    f = tx+gap.TAIL+1
    price = max(direct.fees()['any'])
    assert term.cut.OFFSETS==(0,1,2,7,9,11,12) and price==795
    slots = (f,)+tuple(f+price+k for k in term.cut.OFFSETS)
    assert f+READ<1280 and slots[1]+R<t<=1532
    # At most one B and O. Outside the first B region no O can
    # intervene by 3839. No second T after OCIE1A was cleared.
    paid = max(term.B[0]+term.O,*term.B)+term.TICKS
    assert paid==889
    assert slots[-1]+paid+2*R+READ<4*FRAME
    assert slots[-1]+paid+5*R<5*FRAME<3839
    assert slots[-1]+term.TICKS+term.O+4*R<4*FRAME
    bad,worst = term.compare(slots,t,0)
    assert not bad and worst==[tx+i for i in (502,1379,2358,2442,2525)]
    # Maximal prices are a conservative model. An earlier entry
    # that fails this test is not a measured loss.
    assert not term.compare(slots,t-1,0)[0]
    below = term.compare(slots,t-2,0)[0].bit_count()
    assert below==4*tx-8
    return dict(shortReturns=short,shortWithOneA=with_a,earliestAForIN=f+1,
                selections=worst,thirdRead=worst[2]+READ,
                lastReturn=worst[-1]+R,openTwoClocksEarlier=below)


def continuous(tx,tail,price,pc):
    """At a direct CLI A is disabled. Three RX selections precede T, B and O."""
    if pc not in (CLI,SET) or type(tail) is not int or tail not in TAILS.values():
        raise ValueError('Unknown CLI or tail')
    if type(price) is not int or not 1<=price<=(712 if pc==SET else 795):
        raise ValueError('Invalid masked cost')
    floor = clock(tx)['floor']
    first = tx+tail+price
    if first+READ>=2*FRAME:
        return None
    offsets = s.offsets(pc)[:3]
    assert offsets==((0,2,4) if pc==SET else (0,1,2))
    seq = [first+offset+i*R for i,offset in enumerate(offsets)]
    assert seq[2]<floor<1532 and seq[1]+READ<3*FRAME and seq[2]+R<3*FRAME
    return seq


def scenarios(tx):
    """For each tail and mask, list exactly the supported price classes."""
    result = {}
    for name,value in TAILS.items():
        by_reason = {}
        for i,reason in enumerate(REASONS):
            pc = SET if not i else CLI
            matches = []
            for key,setting in s.fees().items():
                if 'Long' in key:  # no I >= 40 shortcut
                    continue
                price = setting if not i else direct.fees()[key][i-1]
                if continuous(tx,value,price,pc):
                    matches.append(key)
            by_reason[reason] = matches
        result[name] = by_reason
    assert all('any' in result['noSample'][r] for r in REASONS)
    assert all('bedZero' in result['unsplit'][r] for r in REASONS[:3])
    assert all('bedZeroValidIdle' in result['full'][r] for r in REASONS[:3])
    assert ('bothZeroNoDirIdle' in result['unsplit']['heatWait'])==(tx==74)
    assert result['full']['heatWait']==(['failedNoDir','failedNoDirIdle'] if tx==74 else [])
    return result


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    rows = []
    def inspect(*args):
        rows.append(linked(root,archive,*args))
    resume.d.solo_tx_phase.run(root,archive,follow=inspect)
    prices, = rows
    models = {n:dict(clock=clock(n),atIN=before(n),atCLI=scenarios(n)) for n in (74,84)}
    return dict(archive=s.fault.m.ARCHIVE,tails=prices,models=models,
                firstGapOnly=True,conditional=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('wait_activecut.py SOURCE ARDUINO_2995_ZIP')
    print('WAIT_ACTIVECUT',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
