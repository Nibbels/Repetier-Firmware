"""X44 #2995, queued settings fault at 0xe802 x 0x1168a.

Use after wait_activecut on the same image. All bounds start at TX selection.
Only the specified host routes inherit the dispatcher's unmarked TX bound.
"""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import heatwait_marker as marker, wait_activecut as cut

s,fault,queue = cut.s,marker.fault,marker.duty.heatwait
SET,FAIL,ACCEPT = s.SET,0x11674,0x1176e
MACHINE,EDIT,PERSIST = 0xaf78,0x1211a,0x11d34
FAILURES = {0x1171a,0x11768,0x1177c,0x12a9e,0x13488,0x1dbf8,0x3897c}
CHECKS = {0xca9a,0x11d6e,0x11f18,0x120d2,0x12ecc,0x132c0,0x137c6,0x144f8,
          0x1c480,0x1c662,0x1dcf0,0x1dfe8,0x1e05a,0x3890c,0x3893e,0x38cfe,0x38d32}
# Routine, admission call, conditional branch, return edge for false, protected calls.
IDLE = (
    (0x134c6,0x134ca,0x134ce,0x134d2,{0x134f0}),
    (0x38806,0x38848,0x3884e,0x38850,{0x3890c,0x3893e,0x3897c}),
    (0x38c24,0x38c4e,0x38c54,0x38c56,{0x38cfe,0x38d32}),
    (0x1db26,0x1dbce,0x1dbd4,0x1dbfc,{0x1dbf8,0x1dcf0,0x1dfe8,0x1e05a,0x1dff8}),
    (EDIT,0x12602,0x12608,0x1260a,{0x127fe}))
ROUTES = ((MACHINE,0xca9a),(MACHINE,0xcbc8),(EDIT,0x12a9e),
          (MACHINE,0xd090),(PERSIST,0x11d6e),(ACCEPT,0x1177c),(FAIL,SET))


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0x11678,0x1167c,0x11682,0x11684,0x11688,SET,
            0x11770,0x11774,0x11778,0x1177a,0x1177c,0x1171a)]==[
        ('lds','r25, 0x04be'),('cpse','r25, r1'),('ldi','r24, 0x01'),
        ('sts','0x04be, r24'),('in','r29, 0x3f'),('cli',''),
        ('lds','r28, 0x04be'),('cpse','r28, r1'),('and','r24, r24'),
        ('breq','.+14'),('call','0x11674'),('jmp','0x11674')]
    assert [op(p) for p in range(0x125a6,0x125be,2)]==[
        ('and','r17, r17'),('brne','.+2'),('rjmp','.-964'),('ldi','r24, 0xfa'),
        ('add','r24, r17'),('cpi','r24, 0x02'),('brcs','.+10'),('ldi','r24, 0xff'),
        ('add','r24, r17'),('cpi','r24, 0x02'),('brcs','.+2'),('rjmp','.+1246')]
    assert [op(p) for p in (0x12a9c,0x12a9e,0xca96,0xca9a,0xcbc8,0xd090)]==[
        ('mov','r24, r17'),('call','0x11674'),('call','0x11bc8'),
        ('call','0x1176e'),('call','0x1211a'),('call','0x11d34')]
    assert [op(p) for p in (0xdb4e,0xdb50,0xdbba,0xdbbe,0xdbc0,0xdbc2,0xdbc6,0xdc12)]==[
        ('ldi','r24, 0x01'),('sts','0x0809, r24'),('lds','r24, 0x088f'),
        ('and','r24, r24'),('breq','.+90'),('lds','r25, 0x0809'),
        ('cpse','r25, r1'),('sbis','0x18, 2')]


def callers(ins,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    assert r[FAIL]==FAILURES and r[ACCEPT]==CHECKS
    assert {p for p in c if c[p]==FAIL}==FAILURES-{0x1171a}
    assert {p for p in c if c[p]==ACCEPT}==CHECKS
    assert marker.writes(op,ins,0x4be)=={0x11684}
    marker.chain(r,0x11680,0x11682,0x11684,0x11688,SET)
    assert g[0x1167c]=={0x1167e,0x11680} and SET not in marker.local(g,[0x1167e])
    assert r[EDIT]=={0xcbc8} and r[0x12dd2]=={0x134f0,0x360d0}
    assert r[0x11720]=={0x127fe,0x1332e,0x1dff8}
    assert r[0x11710]=={0xa5e4,0xc5bc,0x2e74a,0x2e7e6,0x2e9c2,0x2ebe2,0x2ed88}
    marker.chain(r,0x125a6,0x125a8,0x125ac,0x125ae,0x125b0,0x125b2,0x125b4,
                 0x125b6,0x125b8,0x125ba,0x125bc,0x12a9c,0x12a9e)
    assert [v for v in range(8) if v and (v-6)%256>=2 and (v-1)%256>=2]==[3,4,5]


def occupied(ins,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    for start,load,false,ret in ((0x117e8,0x1180c,0x117f0,0x11836),
                                 (0x10908,0x10936,0x10910,0x10912)):
        assert [op(load),op(load+4),op(false),op(ret)]==[
            ('lds','r24, 0x168f'),('cpse','r24, r1'),('ldi','r24, 0x00'),('ret','')]
        marker.chain(r,load,load+4,load+6)
        assert g[load+6]=={false}
        rows = marker.local(g,[start],{load+4:load+6})
        assert {p for p in rows if not g[p]}=={ret}
        assert marker.local(g|{false:set()},[start],{load+4:load+6}).isdisjoint({ret})
        assert marker.local(g,[false])<={false,false+2,ret}
        assert queue.PUBLISH not in fault.ticket.reachable(graph,start,set())
    for start,call,branch,zero,sites in IDLE:
        assert c[call]==(0x10908 if start==0x1db26 else 0x117e8)
        if branch==call+4:
            assert op(branch)==('cpse','r24, r1') and zero==branch+4
            marker.chain(r,call,branch)
        else:
            assert op(branch-2)==('and','r24, r24')
            assert op(branch)[0]==('breq' if start==0x1db26 else 'brne')
            assert (branch+2==zero)==(op(branch)[0]=='brne')
            marker.chain(r,call,branch-2,branch)
        # Reopening each gate separately must bring its paths back.
        assert not sites&marker.local(g,[start],{branch:zero})
        assert sites<=marker.local(g,[start])
        assert queue.PUBLISH not in fault.ticket.reachable(graph,branch,set())
        for end in sites:
            rows = marker.local(r|{start:set()},[end])
            assert call in rows and start in rows and all(r[p] for p in rows)
            assert not (rows-{start}) & set(c.values())
    return sum(len(sites) for *_,sites in IDLE)


def unmarked(graph):
    _,g,r,c = graph
    counts = []
    for lo,hi in ROUTES:
        # Keep whole helper bodies, including temperature and emergency
        # service. The endpoint call itself continues in the next region.
        rows = marker.local(r|{lo:set()},[hi])
        assert lo in rows and all(r[p] for p in rows)
        assert not (rows-{lo})&set(c.values())
        for p in rows&c.keys()-{hi}:
            rows |= fault.ticket.reachable(graph,c[p],set())
        assert not {marker.MARK,0x1037c,marker.PUMP,queue.PUBLISH}&rows
        counts.append(len(rows))
    return counts


def reprice(ins,irq,graph):
    _,g,r,c = graph
    charge,_ = s.charges(ins,irq,g,r,c)
    # No outstanding sample reservation. The first call unconditionally
    # zeros hotend duty, and any local failure latches 0x0809.
    first = {0xdc2c:0xdc36,0xdc80:0xdc90,0xdc4e:0xdc50}
    second = {0xdc2c:0xdc2e,0xdc32:0xdc34,0xdc80:0xdc82,0xdc84:0xdc94,
              0xdbd8:0xdbf4,0xdc4e:0xdc50}
    passed = {0xdbee:0xdbf0,0xdbf0:0xdbf4,0xdc10:0xdc12,0xdc12:0xdc14}
    assert all(v in g[p] for p,v in (first|passed).items())
    assert all(v in g[p] for p,v in second.items())
    op = partial(fault.dms.axes.op,ins)
    body = fault.ticket.reachable(graph,0xdc98,set())
    assert not marker.writes(op,body,0x88f)
    assert marker.writes(op,body,0x809)=={0xdb50}
    assert {p for p in body if op(p)[0] in ('st','std')}=={0xdb60,0xdb62,0xdc56,0xdc5c,0xdc7c}
    assert c[0xdc16]==0xdb4e and r[0xdb50]=={0xdb4e}
    assert g[0xdbc0]=={0xdbc2,0xdc1c} and g[0xdbc6]=={0xdbc8,0xdbca}
    assert g[0xdbfa]=={0xdbfc,0xdc1c}
    assert SET not in s.stop.faults.revoke.live(graph)
    wrapper = charge(0xdc98,sub={0xdc1e:0})
    def price(gates):
        return charge(0xdc1e,gates)
    a,b = price(first),price(second)
    ok,ok2 = price(first|passed),price(second|passed)
    latched = price(second|{0xdbc6:0xdbc8})
    hot = price(first|{0xdc10:0xdc12,0xdc12:0xdc14})
    assert (wrapper,a,b,ok,ok2,latched,hot)==(24,153,146,126,119,94,137)
    fixed = s.fees()['any']-s.stop.FEES['any'][0]+wrapper
    zero = first|{0xdbd8:0xdbf4}
    no_hot = fixed+max(price(zero)+latched,price(zero|passed)+ok2)
    assert (price(zero),price(zero|passed))==(141,114)
    prices = (fixed+ok+ok2,fixed+hot+latched,fixed+a+latched,fixed+ok+b,no_hot)
    assert prices==(685,671,687,712,675)
    return prices


def residual():
    """Only a successful first bed check followed by a failure is expensive."""
    # A short prefix is covered even with the longest F1. Otherwise at
    # least two timer ticks precede the first sample. All bed tests fit
    # through the fourth tick (including the entire pair for the bound).
    limit = 2*cut.FRAME-cut.READ-1
    assert (limit,cut.TAILS['clock'],cut.TAILS['unsplit'])==(1246,487,483)
    # 1244 is the smallest M among the rows that use this exclusion.
    budget = min(limit,74+cut.TAILS['unsplit']+687)
    lo = budget-s.fees()['any']+1
    hi = 84+cut.TAILS['clock']+152+296
    assert (lo,hi)==(533,1019)
    assert min((lo+k)//256 for k in range(256))==2
    assert max((hi+k)//256 for k in range(256))==4
    # At the first successful bed counter read 5..12500 ticks
    # remain. Through tick four there cannot be a new compare match.
    fits = s.stop.fits
    assert all(fits(d)==(5<=d<=12500) for d in range(65536))
    left = [d for d in range(65536) if any(fits(d-i) and not fits(d-j)
            for i in range(2,5) for j in range(i,5))]
    assert left==[7,8]
    return left


def timing():
    assert (cut.END,SET)==(0xe802,0x1168a)
    out = {}
    assert s.fees()['bedZero']==671
    for key,tx,tail,price in (('bedValid',74,487,685),('firstFaultOrPass',74,483,687),
                              ('unrestricted',74,487,712),('unrestrictedUnsplit',74,483,712),
                              ('bedZero',84,487,671),('hotZeroOutside',84,487,675),
                              ('outside',84,487,687),('outsideUnsplit',84,483,687)):
        m = tx+tail+price
        row = s.check(SET,m)
        assert row['third']==max(1280,m+34) and row['timer']==m+85
        top = cut.resume.bound(cut.END,row['timer'],row['tcnt1'])
        assert top['minOrder']==3000 and row['tcnt1']+top['maxAge']==row['agePlusCounter']
        assert row['agePlusCounter']+tx+501+4<6002
        out[key] = row
    assert [row['shift'] for row in out.values()]==[0,0,27,23,0,0,12,8]
    assert cut.continuous(74,487,686,SET) is None
    assert cut.continuous(84,487,685,SET) is None
    assert cut.continuous(74,483,687,SET)==[1244,1328,1412]
    return out


def linked(code,ins,irq,g,r,c):
    graph = None,g,r,c
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x11684:'0x04be, r1',0x125ac:'r24, 0xfb',
                                    0xca9a:'0x11674',0xdbc0:'.+2',0xdb50:'0x0809, r1'})
    # Reuse the dispatch, queue, IRQ, phase and ring ownership checks,
    # not the M116-specific conclusion about a later service pump.
    assert marker.check_graph(code,ins,irq,g,r,c)['markerExcluded']
    callers(ins,graph)
    # A missing check or an extra helper leading back to the resend
    # producer would invalidate the TX class even at the last call.
    for site in (0xca96,0x1259a,0x11d6a):
        assert site in c
        try:
            unmarked((None,g,r,c|{site:marker.MARK}))
        except AssertionError:
            continue
        raise AssertionError('Resend route not detected')
    count = occupied(ins,graph)
    regions = unmarked(graph)
    s.anchors(ins)
    s.stop.prices(code,ins,irq,g,r,c)
    prior = s.foreground(code,ins,irq)
    assert prior['intro']==152 and prior['fees']['any']==712
    assert s.stop.zmove_wait.linked(ins,irq)['paths']==[61,74,78,84]
    return dict(guardedCalls=count,dispatchRegions=regions,fees=reprice(ins,irq,graph))


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    build = fault.builds.inspect(archive)
    with patch.object(fault,'check_graph',lambda *args:args):
        inputs = fault.prepare(archive,root)
    details = linked(build.flash[:build.text_size],*inputs)
    return dict(**details,archive=fault.m.ARCHIVE,bedDifferences=residual(),bounds=timing(),
                conditional=True,firstGapOnly=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    root,archive = (Path(arg).resolve() for arg in sys.argv[1:])
    print('WAIT_ACTIVESETTINGS',json.dumps(check(root,archive),sort_keys=True))
