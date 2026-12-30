"""X44 #2995. Expiry is allowed, but not every branch to the failure handler."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activewire as wire

cut,s,term = wire.cut,wire.s,wire.term
fault,rev = s.fault,s.stop.faults.revoke
CLEAR = {0xdbf0:{0xdbf4},0xdc12:{0xdc14}}
DUTY = dict(any={},bedZero={0xdbfa:{0xdc1c}},hotendZero={0xdbd8:{0xdbf4}},
            bothZero={0xdbfa:{0xdc1c},0xdbd8:{0xdbf4}})


def safe(before,after):
    """Timer ticks from clear flag to sample, then through the flag test.

    Include one tick of pending visibility at the start. In the future,
    conservatively allow a flag exactly at equality with the deadline.
    """
    if any(type(n) is not int or n<0 for n in (before,after)):
        raise ValueError('Expected unsigned elapsed timer ticks')
    return before+1<65536-12500 and after<5


def clock():
    # Allow a whole 16-bit Timer1 turn before the UDRE selection and
    # the complete direct mask after it. Use a separate bound AFTER
    # each counter observation, never the duration since Timer1 entry.
    before = 65536+84+501+795
    after = 296
    a,b = [max((t+p)//256 for p in range(256)) for t in (before,after)]
    assert (a,b)==(262,2) and safe(a,b)
    for left in range(65536):
        assert s.stop.fits(left)==(5<=left<=12500)
        if s.stop.fits(left):
            assert left>b and 65536-left>a+1
    return dict(toSample=a,fromSample=b)


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0xe604,0xdb4e,0xdb50,0xdb5c,0xdb5e,0xdb60,0xdb62,0xdb64)]==[
        ('call','0xdb4e'),('ldi','r24, 0x01'),('sts','0x0809, r24'),
        ('ldi','r30, 0xec'),('ldi','r31, 0x07'),('st','z, r1'),('std','z+1, r1'),
        ('sts','0x0071, r1')]
    assert [op(p) for p in (0xe430,0xe432,0xe434,0xe56a,0xe56c,0xe570,0xe572)]==[
        ('ldi','r16, 0x02'),('cpse','r24, r1'),('ldi','r16, 0x04'),('st','x, r11'),
        ('lds','r24, 0x0071'),('or','r16, r24'),('sts','0x0071, r16')]
    assert [op(p) for p in (0xdbd8,0xdbee,0xdbf0,0xdbf2,0xdbfa,0xdc10,0xdc12,0xdc14)]==[
        ('breq','.+26'),('brcc','.+38'),('sbic','0x18, 1'),('rjmp','.+34'),
        ('breq','.+32'),('brcc','.+4'),('sbis','0x18, 2'),('rjmp','.+6')]


def reprice(ins,irq,g,r,c):
    charge,calls = s.charges(ins,irq,g,r,c)
    assert g[0xdbf0]=={0xdbf2,0xdbf4} and g[0xdc12]=={0xdc14,0xdc16}
    # Out-of-range deadlines can still fail, including on the SECOND
    # test. Only filter the flag tests when reached after passing.
    assert g[0xdbee]=={0xdbf0,0xdc16} and g[0xdc10]=={0xdc12,0xdc16}
    assert g[0xdc14]=={0xdc1c} and c[0xdc16]==0xdb4e
    def cost(rules):
        body = rev.solve(ins,irq,g|rules,c,0xdc9c,tight=True,recent=False)
        return charge(0xdc98,sub={0xdc9c:body+irq['cost']('ret')})
    out = {}
    for mode,rules in DUTY.items():
        old = cost(rules)
        assert old==s.stop.FEES[mode][0]
        new = cost(rules|CLEAR)
        methods = calls(mode)
        # One copy of the double revoke, in the first of the three calls.
        methods[0x2b444] = charge(0x2b444,sub={0x1ebce:25,0x1ec1e:55,0xdc98:new})
        settings = charge(cut.SET,{0x11694:0x11696,0x1169c:0x1169e},methods,0x116b2)
        direct = [charge(cut.CLI,route|{0x27836:0x27838},methods|{term.cut.REJECT:0},
                         term.cut.END) for route in cut.direct.ROUTES]
        assert [settings,*direct]==[fee-old+new for fee in (s.fees()[mode],*cut.direct.fees()[mode])]
        out[mode] = [settings,*direct]
    assert out==dict(any=[711,717,718,794],bedZero=[669,675,676,752],
                     hotendZero=[699,705,706,782],bothZero=[647,653,654,730])
    assert cost(DUTY['bedZero']|{0xdc12:{0xdc14}})==255
    return out


def ownership(ins,g,r,c):
    """Mask/duty at observable boundaries under the ordinary locked writers."""
    op = partial(fault.dms.axes.op,ins)
    chain = s.stop.duty.chain
    assert [op(p) for p in (0xe438,0xe454,0xe40c,0xe412,0xdc9c,0xdcaa)]==[
        ('cli',''),('out','0x3f, r10'),('cli',''),('out','0x3f, r16'),
        ('cli',''),('out','0x3f, r28')]
    assert r[0xdc1e]=={0xe40e,0xdca0,0xdca6}=={p for p in c if c[p]==0xdc1e}
    chain(r,0xe40c,0xe40e,0xe412)
    chain(r,0xdc9c,0xdc9e,0xdca0,0xdca4,0xdca6,0xdcaa)
    chain(r,0xdb5c,0xdb5e,0xdb60,0xdb62,0xdb64)
    assert [op(p) for p in (0xd90c,0xd910)]==[('sts','0x07ec, r1'),('sts','0x07ed, r1')]
    # Command-call preservation of r16, the channel number, and the saved
    # SREGs is required. No SREG restore on a path from CLI to the store.
    duty = s.stop.duty
    region = duty.region((None,g,r,c),0xe438,duty.ARM)
    assert 0xe454 not in region and all(ins[p][1] not in ('sei','out') or
        p==0xe52c and op(p)==('out','0x18, r16') for p in region)
    # After clearing the mask at dc66, the channel is zeroed before return.
    until_zero = duty.local(g|{0xdc7c:set()},[0xdc66])
    assert 0xdc7c in until_zero and all(g[p] for p in until_zero)
    assert not until_zero&c.keys() and all(ins[p][1] not in ('sei','out') for p in until_zero)
    for mask in range(256):
        for dutybits in range(4):
            if (dutybits<<1)&~mask:
                continue
            for channel in (0,1):
                bit = 1<<channel
                assert not ((dutybits|bit)<<1)&~(mask|(bit<<1))
                assert not ((dutybits&~bit)<<1)&~(mask&~(bit<<1))
            # At the Timer1 entry test either all requests are cleared
            # or neither active channel has a pending flag.
            for flags in (0,2,4,6):
                assert flags&mask&6 or not (flags&(dutybits<<1))


def linked(code,ins,irq,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0xe604:'0xdb50',0xdb60:'z, r24',0xe572:'0x0071, r24',
                                     0xdbf0:'0x18, 2',0xdc12:'0x18, 1',0xdbee:'.+36'})
    s.anchors(ins)
    term.anchors(ins)
    s.stop.anchors(ins)
    s.stop.prices(code,ins,irq,g,r,c)
    assert s.foreground(code,ins,irq)['fees']==s.fees()
    assert cut.direct.foreground(code,ins,irq)['fees']==cut.direct.fees()
    term.foreground(ins,irq,code)
    graph = None,g,r,c
    s.stop.duty.anchors(ins)
    s.stop.duty.passive(ins,code,graph)
    s.stop.duty.chain(r,0xe404,0xe406,0xe408,0xe430,0xe432,0xe434)
    assert r[0xe436]=={0xe432,0xe434} and g[0xe408]=={0xe430}
    assert s.stop.duty.origins(code,graph,0xe570,16)=={0xe430,0xe434}
    assert g[0xe572]=={0xe576} and g[0xe576]=={0xe454}
    s.stop.duty.chain(r,0xe56a,0xe56c,0xe570,0xe572)
    ownership(ins,g,r,c)
    watched = {0x90,0x91,0x94,0x95,0x98,0x99,0x9a,0x9b}
    assert not any(watched&v for v in s.stop.duty.objects.expected().values())
    op = partial(fault.dms.axes.op,ins)
    def writes(seq):
        return {p for p in seq if ins[p][1] in ('sts','out','sbi','cbi')
                and int(op(p)[1].split(',')[0],16)+(0 if ins[p][1]=='sts' else 32) in watched}
    owners = {p for p,(_,name,_) in ins.items() if name=='sts'
              and op(p)[1].startswith('0x0071,')}
    assert owners=={0xd914,0xdb64,0xdc66,0xe572,0x35a36,0x360ee}
    assert all(op(p)[1]=='0x0071, r1' for p in owners-{0xdc66,0xe572})
    for v in (17,21,22,23,25,26):
        edges = {}
        seq = set(s.stop.duty.objects.irq.audit(code,v,edges=edges)[1])
        if v==21:
            for a,b in ((0xd90c,0xd910),(0xd910,0xd914)):
                assert {u[0] for u in edges for w in edges[u] if w[0]==b}=={a}
        else:
            assert 0xd914 not in seq
        assert not writes(seq) and 0xe56a not in seq
        assert owners&seq<={0xd914,0xdb64,0xdc66},(v,list(map(hex,owners&seq)))
    for p,end in ((cut.SET,{0x116b2,0x116b6}),(cut.CLI,{term.cut.END,term.cut.REJECT})):
        seq = fault.ticket.reachable(graph,p,end)
        assert not writes(seq) and 0xe56a not in seq
    return reprice(ins,irq,g,r,c)


def transport(price):
    if price!=675 or type(price) is not int:
        raise ValueError('Expected bed-off transport')
    out = {}
    for name in ('clock','unsplit'):
        m = 84+cut.TAILS[name]+price
        row = wire.direct(cut.CLI,m)
        assert row['lateThird']==1280 and row['lateTimer']==m+1
        slots = tuple(m+k for k in term.cut.OFFSETS+(17,))
        assert not term.compare(slots,m+1,0)[0]
        assert term.compare(slots,m,0)[0]==term.COMMON
        out[name] = dict(read=m+33,timer=m+1,third=1280)
    return out


def run(root,archive):
    if not __debug__:
        raise ValueError('Active assertions required')
    build = fault.builds.inspect(archive)
    with patch.object(fault,'check_graph',lambda *args:args):
        inputs = fault.prepare(archive,root)
    prices = linked(build.flash[:build.text_size],*inputs)
    return dict(archive=fault.m.ARCHIVE,clock=clock(),prices=prices,
                transport=transport(prices['bedZero'][1]),conditional=True,
                firstGapOnly=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVELEASE',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
