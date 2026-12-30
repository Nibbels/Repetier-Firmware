"""X44 #2995, repeatable RX bound after a full terminal transport stop.

Use after wait_activelease on the same image. All prices and the permitted
foreground intervals must hold again in every window, not just at the cut.
"""
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activelease as lease

wire,term = lease.wire,lease.term
TX,STEP,R,READ = 84,wire.STEP,wire.R,wire.READ
T,B,O = term.TICKS,max(term.B),term.O
PERIOD = 4096
LINK = PERIOD-64


def handoff():
    """Empty RX on return. Do not silently drop B or O pending at the cut."""
    assert (TX,STEP,R,READ,T,B,O)==(84,640,82,33,149,740,85)
    assert term.B==(654,740,723,723) and term.COMMON.bit_count()==10196
    assert not any(term.COMMON&term.phase.visible(v,1531) for v in (2,4))
    end = 0
    for name,row in lease.transport(675).items():
        m = TX+lease.cut.TAILS[name]+675
        assert m in (1242,1246) and row['timer']==m+1 and row['third']==2*STEP
        slots = tuple(m+k for k in term.cut.OFFSETS+(17,))
        bad,worst = term.compare(slots,m+1,0)
        assert not bad and worst[-1]==0 and max(worst)+R<=2475
        end = max(end,wire.direct(lease.cut.CLI,m)['end'])
    assert end==2475
    return end-1532


def geometry():
    """Fresh windows may start at ANY phase of the ordinary Timer0 grid."""
    assert term.phase.PERIOD==4*PERIOD
    groups = term.wire.g.f.cost.geometry()
    assert len(groups)==4 and sum(x.bit_count() for x in groups)==4*PERIOD
    for o in range(1,4*PERIOD+1):
        b = 1+(o+63)%PERIOD
        group = ((b-o-64)//PERIOD)%4
        assert groups[group]>>(o-1)&1
        # Both *first* arrivals inside a span strictly below 4032.
        if abs(b-o)<LINK:
            assert b-o==64 and group==0
    return term.B[0]+O


def window(pending,pair,h,extra,carry):
    """Bound each possible prefix before the next free opening.

    h*n+extra caps total foreground cycles over n intervals. The first
    interval follows either the handoff or a free slot with optional TX.
    """
    if (type(pending) is not bool or any(type(x) is not int or x<0
            for x in (pair,h,extra,carry)) or not h or pair not in (term.B[0]+O,B+O)):
        raise ValueError('Bad window')
    reads = [0]*3
    end = 0
    for b,o,t,r in product(range(2),range(2),range(1+pending),range(4)):
        n = 1+b+o+t+r
        both = pair if b and o else b*B+o*O
        now = TX+both+t*T+r*R+n*h+extra
        end = max(end,now)
        # Induct on the number of completed services. With prior prices
        # already valid, no second B/O is ready at this opening. If the
        # second of B and O wins here its joint price now also applies.
        if now+carry>=(LINK if pair<B+O else PERIOD):
            return None
        if r==3:
            if now>=3*STEP:    # a fourth RX might be eligible
                return None
        else:
            reads[r] = max(reads[r],now+READ)
            if now+READ>=(r+2)*STEP:
                return None
    return dict(reads=reads,end=end,intervals=6+int(pending))


def guard(ins):
    def op(p):
        return lease.fault.dms.axes.op(ins,p)
    assert op(0x2b04a)==('ld','r24, y')
    assert all(ins[p][1]=='push' for p in range(0xe3de,0xe3f8,2))
    assert [op(p) for p in range(0xe3f8,0xe406,2)]==[
        ('in','r28, 0x3d'),('in','r29, 0x3e'),('cpi','r24, 0x02'),('brcc','.+20'),
        ('movw','r14, r20'),('mov','r11, r22'),('mov','r17, r24')]
    assert [op(p) for p in (0xdbd2,0xdbd6,0xdbf4,0xdbf8)]==[
        ('lds','r25, 0x07ec'),('and','r25, r25'),('lds','r25, 0x07ed'),('and','r25, r25')]
    assert [op(p) for p in (0x27844,0x27846,0x2784a,0x27868,0x2786a,0x2786e)]==[
        ('out','0x3f, r28'),('call','0x2b4ca'),('call','0x24546'),('out','0x3f, r28'),
        ('pop','r29'),('ret','')]
    assert [op(p) for p in (0x2b048,0x2b04c,0xe406,0xe40a,0xe40c,0xe40e,0xe412,0xe414)]==[
        ('ldi','r22, 0x00'),('call','0xe3de'),('cpse','r22, r1'),('in','r16, 0x3f'),
        ('cli',''),('call','0xdc1e'),('out','0x3f, r16'),('pop','r0')]
    assert [op(p) for p in (0x2b00e,0x2b010,0x2b012,0x2b016,0x2b018)]==[
        ('in','r17, 0x3f'),('cli',''),('call','0x1ebce'),('out','0x3f, r17'),
        ('std','y+18, r1')]


def foreground(ins,irq,g,r,c):
    """From the first call after the cut through the terminal return only."""
    from pwm_sample_state import edge_cycles
    guard(ins)
    lease.fault.reject_changes(guard,ins,{0x2b048:'r22, 0x01',0xe412:'0x3f, r17',
                              0x2b016:'0x3f, r16',0x2784a:'0x24572'})
    lease.anchors(ins)
    chain = lease.s.stop.duty.chain
    chain(r,0x2b048,0x2b04a,0x2b04c)
    chain(r,*range(0xe3de,0xe408,2))
    chain(r,0xdbd2,0xdbd6,0xdbd8)
    chain(r,0xdbf4,0xdbf8,0xdbfa)
    chain(r,0x2b00e,0x2b010,0x2b012,0x2b016)
    chain(r,0xe40a,0xe40c,0xe40e,0xe412)
    assert g[0x27846]=={0x2784a} and g[0x2784a]=={0x2784e} and g[0x2784e]=={0x27868}
    assert [g[p] for p in (0x27868,0x2786a,0x2786c,0x2786e)]==[{0x2786a},{0x2786c},{0x2786e},set()]
    # setHeaterDuty(…,0,…) plus the two still-zero demands. No other
    # caller of the former is reachable. Keep both channel numbers.
    gates = {0xe406:0xe40a,**{p:next(iter(v)) for p,v in lease.DUTY['bothZero'].items()}}
    assert all(q in g[p] for p,q in gates.items())
    h = g|{p:{q} for p,q in gates.items()}
    body = lease.fault.ticket.reachable((None,h,r,c),0x27846,set())
    assert len(body)==383 and body&r[0xe3de]=={0x2b04c}
    assert {p for p in body if ins[p][1] in ('cli','sei','out','bset','bclr','reti')}=={
        0xe40c,0xe412,0x2b010,0x2b016,0x27868}
    assert not {p for p in body if ins[p][1]=='sts' and
                lease.fault.dms.axes.op(ins,p)[1].startswith('0x005f,')}
    assert max(edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
               for p in body for q in h[p])<=5 and irq['cost']('ret')==5
    charge,_ = lease.s.charges(ins,irq,g,r,c)
    masks = {}
    for start,out in ((0x2b010,0x2b016),(0xe40c,0xe412)):
        end = out+2
        assert h[out]=={end}
        masks[hex(start)] = charge(start,gates,end=end)
        # Even if the instruction after the restore is fully blocked,
        # at least six further ordinary intervals precede the next CLI.
        p = end
        for _ in range(7):
            assert p not in c and ins[p][1] in ('std','lds','ldi','pop','cpi')
            p, = h[p]
    assert masks=={'0x2b010':36,'0xe40c':119}
    assert window(True,B+O,5,max(masks.values())-5,943)==dict(
        reads=[1225,1312,1399],end=1453,intervals=7)
    return dict(addresses=len(body),masks=masks,through='0x2786e',extra=114)


def check():
    if not __debug__:
        raise ValueError('Active assertions required')
    carry = handoff()
    assert carry==943
    joined = geometry()
    assert joined==739
    rows = {}
    for name,pair in (('separate',B+O),('grid',joined)):
        for pending in (False,True):
            n = 3+int(pending)
            room = 2*STEP-1-TX-pair-T*pending-READ
            h,extra = room//n,room-5*n
            uniform = window(pending,pair,h,0,carry)
            burst = window(pending,pair,5,extra,carry)
            assert uniform and burst
            assert window(pending,pair,h+1,0,carry) is None
            assert window(pending,pair,5,extra+1,carry) is None
            rows[name+('/pending' if pending else '/off')] = dict(
                each=h,uniform=uniform,extra=extra,burst=burst)
    return dict(archive=lease.fault.m.ARCHIVE,maxCarry=carry,rows=rows,
                conditional=True,fullForegroundVerified=False,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


def run(root,archive):
    result = check()
    with patch.object(lease.fault,'check_graph',foreground):
        result['local'] = lease.fault.prepare(archive,root)
    return result


if __name__=='__main__':
    print('WAIT_ACTIVEAFTER',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
