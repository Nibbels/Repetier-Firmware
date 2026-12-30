"""X44 #2995, both direct masks without an earliest next Timer1 when Z agrees."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activereturn as old

cut,s,term = old.cut,old.cut.s,old.cut.term
SITES = (cut.SET,cut.CLI)


def anchors(ins):
    op = partial(s.fault.dms.axes.op,ins)
    for base,r,addr in ((0x30f66,20,0x46e),(0x30f76,24,0x46a)):
        assert [op(base+4*i) for i in range(4)]==[
            ('lds',f'r{r+i}, 0x{addr+i:04x}') for i in range(4)]
    assert [op(p) for p in range(0x30f86,0x30f96,2)]==[
        ('cp','r20, r24'),('cpc','r21, r25'),('cpc','r22, r26'),('cpc','r23, r27'),
        ('brne','.+32'),('ldi','r22, 0x00'),('ldi','r23, 0x00'),('movw','r24, r22')]
    assert [op(p) for p in range(0xe808,0xe824,2)]==[
        ('movw','r8, r12'),('movw','r10, r14'),('cp','r12, r1'),('ldi','r17, 0xff'),
        ('cpc','r13, r17'),('cpc','r14, r1'),('cpc','r15, r1'),('brcs','.+10'),
        ('mov','r8, r1'),('ldi','r18, 0x80'),('mov','r9, r18'),('mov','r10, r1'),
        ('mov','r11, r1'),('movw','r18, r8')]
    assert [op(p) for p in (0xe82c,0xe83c,0xe840,0xe844,0xe846,0xe848,0xe84a,
                             0xe84c,0xe84e,0xe850,0xe854)]==[
        ('breq','.+12'),('lds','r24, 0x0084'),('lds','r25, 0x0085'),
        ('subi','r24, 0x80'),('sbci','r25, 0xff'),('cp','r24, r18'),
        ('cpc','r25, r19'),('brcc','.+2'),('movw','r24, r18'),
        ('sts','0x0089, r25'),('sts','0x0088, r24')]


def full(pc,m):
    """Charge T even at the first opportunity; until RX3, no B/O can intervene."""
    if type(pc) is not int or pc not in SITES or type(m) is not int or m<=0:
        raise ValueError('Bad mask or first opportunity')
    times = s.offsets(pc)
    t = s.gap.TICKS[s.gap.P] if pc==cut.SET else term.TICKS
    assert (term.R,term.READ,cut.FRAME)==(82,33,640)
    assert (t,times[:4])==((227,(0,2,4,6)) if pc==cut.SET else (149,(0,1,2,7)))
    # With T before RX(i), consume the next foreground slot. Otherwise
    # RX(i) comes earlier. B/O is excluded up to each selection in turn.
    selected = [m+times[i+1]+t+82*i for i in range(3)]
    if not all(x<1532 and x+33<(i+2)*640 for i,x in enumerate(selected)):
        return None
    assert selected[-1]+82<3*640 and selected[-1]+82<3000-4
    return dict(first=m,timer=t,read=selected[0]+33,selections=selected,end=selected[-1]+82)


def short(pc,tail):
    # Alternatives: ordinary nested openings, no new Timer1, or one
    # closed return with <=227 cycles. Allow one independent A.
    points = cut.gap.later.booking.heat.PROOF['off'][0][pc][:4]
    assert cut.gap.SLOTS==(204,205,206,409)
    fresh = cut.active.receive(points,cut.gap.SLOTS,84,tail,231,False)
    assert fresh['covered']
    end = 84+tail+points[-1]+227+231+2*82
    assert end<1280
    return dict(regular=fresh,closedEnd=end)


def rows():
    assert old.TAILS['settled']==(217,213) and old.TAILS['noProbe']==(352,348)
    prices = [s.fees()['any'],*cut.direct.fees()['any']]
    assert prices==[712,718,719,795]
    result = {}
    for i,fee in enumerate(prices):
        pc = cut.CLI if i else cut.SET
        result[cut.REASONS[i]] = full(pc,84+217+fee)
    assert [x['read'] for x in result.values()]==[1275,1202,1203,1279]
    assert max(x['end'] for x in result.values())==1498
    for pc,limit in zip(SITES,(1017,1096),strict=True):
        assert full(pc,limit)['read']==1279 and full(pc,limit+1) is None
    # Also handle no sample for a different reason. A zero heater
    # demand here is checked on the actual shutdown path.
    extra = {}
    for key,tx in (('bothZero',84),('bedZeroValidIdle',84),('bedZeroValid',74)):
        fee = cut.direct.fees()[key][0]
        extra[key] = full(cut.CLI,tx+352+fee)
    assert [x['read'] for x in extra.values()]==[1272,1278,1274]
    assert full(cut.CLI,84+352+cut.direct.fees()['bedZeroValid'][0]) is None
    return dict(settled=result,noProbeTransport=extra,
                short={hex(pc):short(pc,352) for pc in SITES})


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    original = old.linked
    def verify(g,start,ins,irq):
        anchors(ins)
        s.fault.reject_changes(anchors,ins,{0x30f66:'r20, 0x046a',0x30f8a:'r22, r27',
            0x30f8e:'.+28',0xe80e:'r17, 0xfe',0xe81a:'r18, 0x08',0xe84c:'.+4'})
        return original(g,start,ins,irq)
    with patch.object(old,'linked',verify):
        paths = old.run(root,archive)['linked']['paths']
    assert all(x['probe'] is None for name in ('settled','noProbe') for x in paths[name])
    assert not any(term.COMMON&term.phase.visible(v,1531) for v in (2,4))
    return dict(archive=s.fault.m.ARCHIVE,**rows(),phases=term.COMMON.bit_count(),
                firstGapOnly=True,conditional=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVESETTLED',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
