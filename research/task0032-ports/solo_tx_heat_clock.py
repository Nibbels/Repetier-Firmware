"""X44 #2995, duration of a live Timer3 grant vs. a second overflow.
Same three inputs and assumptions as solo_tx_fg_stop. No new ADC lead.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_fg_stop as prior
import solo_tx_fg_wrap as wrap

chain,dms = prior.chain,prior.dms


def clock(ins,labels,contexts,closed,sites,cost,target,cumulative):
    op = partial(dms.axes.op,ins)
    # Normal Timer3, /256, exclusive ownership as in solo_m400_ownership.
    # A and B have the same fail-off handler. Only e572 can add enables.
    assert [op(p) for p in (0x3611e,0x36120,0x36122,0x36124)] == [
        ('ldi','r25, 0x0f'),('out','0x18, r25'),('ldi','r25, 0x04'),('sts','0x0091, r25')]
    def writes(addr):
        return {p for p in ins if ins[p][1]=='sts' and int(op(p)[1].split(',')[0],16)==addr}
    assert writes(0x71)=={0xd914,0xdb64,0xdc66,0xe572,0x35a36,0x360ee}
    assert all(op(p)[1]=='0x0071, r1' for p in writes(0x71)-{0xdc66,0xe572})
    assert [op(p) for p in (0xdc5e,0xdc62,0xdc64,0xdc66)]==[
        ('lds','r18, 0x0071'),('com','r28'),('and','r28, r18'),('sts','0x0071, r28')]
    assert [writes(p) for p in range(0x98,0x9c)]==[
        {0xe524,0x3611a},{0xe520,0x36116},{0xe57c,0x36112},{0xe578,0x3610e}]
    assert {p for p in ins if ins[p][1] in ('out','sbi','cbi') and
            int(op(p)[1].split(',')[0],16)==0x18}=={0xd1fa,0xe52c,0x35a4e,0x36120}
    assert op(0xd1f8)==('ldi','r24, 0x01') and op(0xd1fa)==('out','0x18, r24')
    for p,q in ((0x80,0xdb6a),(0x84,0xdb6a),(0xdb90,0xdb4e),(0xe450,0xdb4e),
                (0xe478,0xde4e),(0xe538,0xd252),(0xe540,0xe450)):
        assert target(ins[p][2])==q
    assert [ins[p][1] for p in sorted(ins) if 0xdb6a<=p<0xdb90]==[
        'push','push','in','push','eor','in']+['push']*13
    # Positive grant. The timer snapshot must return true. On an old
    # active channel the old flag is never cleared. Otherwise the mask
    # used in the W1C is the one belonging to the selected channel.
    assert [op(p) for p in (0xe430,0xe432,0xe434,0xe47c,0xe4d4,0xe4d8,0xe4e0,0xe4e2,
                            0xe4e4,0xe4e6,0xe4e8,0xe528,0xe52c,0xe56c,0xe570,0xe572)]==[
        ('ldi','r16, 0x02'),('cpse','r24, r1'),('ldi','r16, 0x04'),('and','r24, r24'),
        ('lds','r14, 0x0094'),('lds','r15, 0x0095'),('ldi','r31, 0x2c'),('sub','r14, r31'),
        ('ldi','r31, 0xcf'),('sbc','r15, r31'),('and','r17, r17'),('cpse','r9, r1'),
        ('out','0x18, r16'),('lds','r24, 0x0071'),('or','r16, r24'),('sts','0x0071, r16')]
    assert (0x10000-0xcf2c)==12500
    assert target(ins[0xe47e][2])==0xe454 and target(ins[0xe4ea][2])==0xe520
    assert target(ins[0xe4f0][2])==0xe578 and target(ins[0xe53e][2])==0xe542
    c = contexts[0xe3de,1]
    h = c['graph']
    def node(pc):
        u, = (u for u in h if u[0][0]==pc)
        return u
    end = node(0xe572)
    cut = nx.ancestors(h,end) & nx.descendants(h,node(0xe438))
    assert not any(u[1] for u in cut|{end})
    for pc in (0xe478,0xe47e,0xe4d4,0xe4e0,0xe4e6,0xe4ea,0xe538,0xe53e):
        assert node(pc) in cut and not nx.has_path(nx.restricted_view(h,[node(pc)],[]),c['entry'],end)
    assert [op(p) for p in (0xde66,0xde6a,0xde84,0xde8e)]==[
        ('sbic','0x18, 0'),('ldi','r24, 0x01'),('sbis','0x18, 0'),('ldi','r24, 0x00')]
    assert [op(p) for p in (0xd160,0xd164,0xd17c,0xd18a,0xd18e,0xd1a8)]==[
        ('lds','r24, 0x0071'),('sbrs','r24, 1'),('sbis','0x18, 1'),
        ('lds','r24, 0x0071'),('sbrs','r24, 2'),('sbic','0x18, 2')]
    assert target(ins[0xd17e][2])==0xd1ac and target(ins[0xd1aa][2])==0xd22e
    # Even granting one extra tick for the compare flag and a full
    # protected grant on either side cannot span two TOV3 observations.
    assert closed[wrap.SNAP] == 557
    assert 691+(12500+1)*256+closed[wrap.SNAP] < 65536*256
    # The hotend read after the old lease check is in the same CLI.
    # At least 5 ticks remained, so OCF3A cannot become set by d17c.
    assert [op(p) for p in (0xdbca,0xdbd2,0xdbe2,0xdbe6,0xdbea,0xdbec,0xdbf0,0xd158)]==[
        ('lds','r20, 0x0094'),('lds','r25, 0x07ec'),('subi','r18, 0x05'),
        ('sub','r18, r20'),('cpi','r18, 0xd0'),('sbci','r19, 0x30'),
        ('sbic','0x18, 1'),('lds','r24, 0x07ec')]
    assert target(ins[0xdbee][2])==target(ins[0xdbf2][2])==0xdc16
    assert 691 < 4*256
    print('HEAT_CLOCK',closed[wrap.SNAP],12500,flush=True)


def refine(solve,merge,common,one,failed):
    # If two synchronizations occur, neither can find a live compare.
    # The old sample and reservation both fail after these updates.
    dual = solve(common|{0xd17c:0xd180,0xd1a8:0xd1aa,0xe48c:0xe48e,0x1f47a:0x1f47c},True)
    assert (dual[0xe438][0],dual[0x1f414][0])==(428,297)
    out = {}
    for name in ('broad','recent'):
        reset = {0xd1ec:0xd1f0} if name=='recent' else {}
        sensor,grant = [dual],[dual,failed]
        for test in ({0xde54:0xde5a},{0xde66:0xde6a}):
            sensor.append(solve(common|test|reset,True))
            # The stale path clears r13 and cannot reach the grant.
            for age in ({0xe4c4:0xe454},{0xe50e:0xe4a6}):
                grant.append(solve(one|test|reset|age|{0xd17c:0xd17e},False))
        a,b = merge(sensor),merge(grant)
        out[name] = {p:a[p] if p>=0x1f40e else b[p] for p in wrap.START}
        print('HEAT_CURVE',name,[(hex(p),v) for p,v in out[name].items()],flush=True)
    assert [(v[0xe438][0],v[0x1f414][0]) for v in out.values()]==[(546,322),(541,317)]
    return out


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert adjusted.keys().isdisjoint(proof[name])
    caps = {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in proof[name].items()}
    rest = {k:b for k,b in remaining.items() if k[1] not in caps}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        group = {k:b for k,b in remaining.items() if (k[0] in dms.NULL)==empty and k[1] in caps}
        result = chain.check(group,rows,prices,caps,*entry,costs,gap,pending,
            allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        rest.update({k:b&group[k] for k,b in result.items() if b&group[k]})
    print('HEAT_RESULT',name,tx,first,chain.counts(rest),sum(b.bit_count() for b in rest.values()),
          [(hex(p),hex(q)) for p,q in sorted(remaining.keys()-rest.keys())],'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table|caps,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    fg,proofs = wrap.foreground,[]
    def collect(*args):
        clock(*args)
        return fg(*args,inspect=lambda *s:proofs.append(refine(*s)))
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(wrap,'foreground',collect):
        prior.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
