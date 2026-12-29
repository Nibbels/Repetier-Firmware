"""X44 #2995, prior Timer3 compare or shared overflow in the repeated TX proof."""
from functools import partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_balance_cut as balance
from joint import later_quiet as q

later,again,pwm = q.later,q.again,q.pwm
heat = later.booking.heat
GRANT = 0xe438


def latch(ins,irq):
    op = partial(later.late.op,ins)
    target = irq['target']
    assert later.late_clock.timer3(ins,irq)==111
    assert {p for p in ins if op(p)[0]=='sts' and op(p)[1].startswith('0x0809,')}=={0xd900,0xdb50}
    for p in (0xd900,0xdb50):
        assert op(p-2)==('ldi','r24, 0x01') and op(p)==('sts','0x0809, r24')
    assert [op(p) for p in (0xdbba,0xdbbe,0xdbc2,0xdbc6,0xdc1a,0xdc1c)]==[
        ('lds','r24, 0x088f'),('and','r24, r24'),('lds','r25, 0x0809'),
        ('cpse','r25, r1'),('ldi','r24, 0x00'),('ret','')]
    assert [op(p) for p in (0xe438,0xe43a,0xe43e,0xe440,0xe444,0xe448,0xe44c,
                             0xe450,0xe454,0xe458)]==[
        ('cli',''),('call','0xdbba'),('mov','r13, r24'),('lds','r24, 0x04d6'),
        ('and','r24, r24'),('call','0xd294'),('cpse','r24, r1'),('call','0xdb4e'),
        ('out','0x3f, r10'),('and','r13, r13')]
    for p,name,dest in ((0xdbc0,'breq',0xdc1c),(0xdbc8,'rjmp',0xdc1a),(0xe446,'breq',0xe450),
                        (0xe44e,'rjmp',0xe458),(0xe45a,'breq',0xe454)):
        assert op(p)[0]==name and target(ins[p][2])==dest
    assert op(0xe456)[0]=='rjmp'
    # All three calls occur at most once. Even count both RETs of
    # d294, both mutually exclusive arms and the unused test at e458.
    def total(lo,hi):
        ticks = 0
        while lo<hi:
            w,name,arg = ins[lo]
            if name in ('breq','brcc','cpse'):
                ticks += 3
            else:
                assert name in ('ldi','lds','sts','st','std','cbi','and','rjmp','ret','sbiw',
                                'sub','sbc','cpi','sbci','in','lsr','andi','eor','cli','call',
                                'mov','out')
                ticks += irq['cost'](name)
            lo += w
        assert lo==hi
        return ticks
    assert all(not op(p)[1].startswith('r13,') for p in ins if 0xd294<=p<0xd2c0)
    assert op(0xd2ae)[0]=='brcc' and target(ins[0xd2ae][2])==0xd2bc
    upper = sum(total(a,b) for a,b in ((0xdb4e,0xdb6a),(0xdbba,0xdbca),(0xdc1a,0xdc1e),
                                       (0xd294,0xd2c0),(0xe438,0xe45c)))
    assert upper<=120
    assert balance.cap(ins,irq)==(188,164)
    return dict(latchedCLI=upper,latchedA=164-again.timer.RESERVE)


class Latched(again.timer.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            assert a==231
            yield prices,times,when,slots,162,o


def needed(case,key,split,tail,mask,*,sync=False,third=False):
    pc,p = key
    assert set(case[10][pc])=={0} and tail<=case[10][pc][0]
    table = case[4].copy()
    if p in (0xe436,GRANT) and (sync or third):
        # A previous B sync forbids foreground continuity. A previous
        # Timer3 compare forces the failed arm already included in caps.
        assert p not in case[5]
        table[p] = tuple(map(min,table[p],heat.PROOF['heat'][0][p]))
        if third and p==GRANT:
            table[p] = (120,*table[p][1:])
    alt = (*case[:4],table,*case[5:10],case[10]|{pc:{0:tail}},*case[11:])
    proof = (Latched if third else again.timer.Proof)({})
    bad = again.faults.independent(proof.rectangles,alt,key,split,verify=True)
    return 1+max((a for (a,_),bits in bad.items() if mask&bits),default=0)


def examine(case,key,split,peer):
    pc,p = key
    site = peer['sites'][hex(pc)]
    top = peer['offerBounds'][hex(pc)]['lastWithA']['maxElapsed']
    # Previous B and current heater share at most one overflow with
    # continuity, as in booking.previous. Never use a longer RX tail here.
    assert 0<top<=2681 and top+2560+1567+691 < 8192
    assert 691+12501*256+8192 < 65536*256
    allowed = case[3][key] & ~pwm.phase.visible(2,4096-top)
    raw = site['earliestA']['offeredWithA']
    # First try the same independent tail even with the longest
    # foreground and no additional credit from the previous B.
    baseline = needed(case,key,split,again.SETTLED[pc],allowed)
    if baseline<=raw:
        return []
    rows = []
    for sync,third in ((False,False),(True,False),(True,True)):
        # Third covers both possible B prices at the full price.
        for other in ([False,True] if pc==q.WARM else [False]):
            tail = 281 if other else again.SETTLED[pc]
            gap = raw
            if pc in q.OWN and not other:
                bound = q.deadline(q.OWN[pc],case[1],sync=sync,third=third)
                gap = max(gap,bound['earliestA'])
            elif sync:
                # The last A and at most one B, one O and four RX
                # occupy at most seven mandatory openings. If A ends
                # before this suffix its first slot is at or before 681.
                assert (top+case[1]-1)//640<=4
                age = 681-(75+121)+q.TAIL[pc][7]+111+850+4*82
                gap = max(gap,later.AFTER-age)
            else:
                gap = max(gap,q.suffix(pc,case[1],top)['earliestA'])
            need = needed(case,key,split,tail,allowed,sync=sync,third=third)
            rows.append([sync,third,other,gap,need])
    return rows


def qualify(case,split,peer,rows,ordered):
    """Union with B before A or absent. Never add counts across branches."""
    assert tuple(peer['model'])==case[:3] and case[2]==1
    base = later.residual(rows,peer['sites'],'offeredWithA')
    remaining = set(tuple(row[:2]) for row in ordered)
    audits = []
    for s,t,n in base:
        key = pc,p = int(s,16),int(t,16)
        if key==(later.STEP,GRANT):
            assert peer['stepBookingA']==[1450,1295]
            assert peer['sites'][s]['maxElapsed']+2560+1567+691 < 8192
            # Reuse the two verified cases of later.summarize.
            continue
        if pc not in again.SETTLED:
            remaining.add((s,t))
            continue
        tests = examine(case,key,split,peer)
        if any(need>gap for *_,gap,need in tests):
            remaining.add((s,t))
        if tests:
            audits.append([s,t,tests])
    if case[0]=='recent':
        assert not remaining,sorted(remaining)
    return dict(withA=len(base),remaining=sorted(remaining),bounds=audits,
                anyOrder=True,quietZ=True,releaseProof=False)
