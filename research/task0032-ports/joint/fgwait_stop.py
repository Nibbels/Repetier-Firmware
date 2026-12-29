"""X44 #2995. finishPrintStop with two guaranteed earlier selections."""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_fault as fault
from joint import fgwait, rx_tail, timer_retire

front = rx_tail.f
BEFORE = {0x27452:(4,5),0x27458:(2,),0x2745a:(1,)}
PAIRS = {(0xe7f4,0x27458),(0xe7f4,0x2745a),(0xe7f6,0x27452)}
REJECT = (320,321,322,326,328,330,332)


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in range(0x27452,0x2745e,2)]==[
        ('cli',''),('out','0x3e, r29'),('out','0x3f, r0'),('out','0x3d, r28'),
        ('in','r17, 0x3f'),('cli','')]
    assert [op(p) for p in (0x2745e,0x27462,0x27464,0x27486,0x2748a,0x2748c,
                             0x2748e,0x274e8,0x274ec,0x27520)]==[
        ('call','0x2ed92'),('and','r24, r24'),('breq','.+40'),('call','0x2ed92'),
        ('cpse','r24, r1'),('rjmp','.+52'),('out','0x3f, r17'),
        ('call','0x1ec84'),('call','0x273fe'),('out','0x3f, r17')]
    assert [op(p) for p in (0x2746e,0x27472,0x27474)]==[
        ('lds','r24, 0x0856'),('cpse','r24, r1'),('rjmp','.+24')]
    assert [op(p) for p in (0x2ed92,0x2ed96,0x2ee70,0x2ee72,0x2eed4,0x2eed8,
                             0x1ec68,0x1ec6c,0x1ec6e)]==[
        ('lds','r25, 0x0a9d'),('lds','r24, 0x0aa2'),('ori','r19, 0x02'),
        ('sts','0x006e, r19'),('lds','r22, 0x006e'),('sbrc','r22, 1'),
        ('lds','r18, 0x006e'),('andi','r18, 0xfd'),('sts','0x006e, r18')]
    assert [op(p) for p in (0x27406,0x27412,0x27416,*range(0x2741c,0x2742c,4))]==[
        ('sts',f'0x{v:04x}, r1') for v in (0x168f,0x168c,0x168b,*range(0x4ff,0x503))]
    assert [op(p) for p in range(0x27490,0x2749e,2)]==[
        ('subi','r28, 0xbf'),('sbci','r29, 0xff'),('in','r0, 0x3f'),('cli',''),
        ('out','0x3e, r29'),('out','0x3f, r0'),('out','0x3d, r28')]


def graph_check(code,ins,irq,g,r,c):
    from pwm_sample_state import edge_cycles
    op = partial(fault.dms.axes.op,ins)
    step = partial(edge_cycles,ins,irq['cost'],irq['target'])
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x27456:'0x3f, r1',0x27462:'r24, r23',0x27472:'r24, r2',
        0x27486:'0x2ed96',0x2748a:'r24, r2',0x2ed96:'r24, 0x0aa1',
        0x2ee70:'r19, 0x01',0x2eed8:'r22, 0',0x1ec6c:'r18, 0xfe',
        0x27412:'0x168c, r2',0x27420:'0x0500, r24',0x27520:'0x3f, r1'})
    # The locked stop test is deterministic. Between both calls
    # neither byte nor SREG.I changes (solo_tx_fg_stop).
    assert {p for p in range(0x2ed92,0x2edac,2) if p in ins and op(p)[0]=='lds'}=={
        0x2ed92,0x2ed96}
    assert r[0x2ee72]=={0x2ee70} and r[0x2eed8]=={0x2eed4}
    assert r[0x1ec6e]=={0x1ec6c} and r[0x1ec6c]=={0x1ec68}
    assert [op(p)[0] for p in range(0x2749e,0x274a8,2)]==['pop']*5
    assert [irq['cost'](v) for v in ('cli','in','out','subi','sbci','pop')]==[1]*5+[2]
    assert all(r[p]=={p-2} for p in (0x27454,0x27456,0x27458,0x2745a,0x2745c))
    assert r[0x27472]=={0x2746e} and r[0x27476]=={0x27472}
    assert g[0x27474]=={0x2748e}
    assert r[0x27464]=={0x27462} and r[0x27462]=={0x2745e}
    assert [op(p) for p in (0x30eb0,0x30ed6,0x8b54,0x8b68,0x273fe,0x27402,
                             0x2741a,0x2742c)]==[
        ('in','r25, 0x3f'),('out','0x3f, r25'),('in','r18, 0x3f'),('out','0x3f, r18'),
        ('in','r24, 0x3f'),('in','r25, 0x3f'),('out','0x3f, r25'),('out','0x3f, r24')]
    # Enumerate call contexts through the two SREG restores. Track
    # an actual TIMSK0 arm by the first call inside drain. A second
    # attempt must then skip startTimer at 2eed8.
    CLEAR = (0x1ec6e,0x27406,0x27412,0x27416,*range(0x2741c,0x2742c,4))
    seen = set()
    @cache
    def walk(p,stack,armed,test,clears):
        seen.add(p)
        if p in (0x2748e,0x27520):
            assert not stack
            if p==0x27520:
                assert clears==255 and not armed
                return None
            assert not clears
            return 1
        name,operand = op(p)
        if p==0x27486:
            assert test and not clears
        if p==0x2748a:
            assert test and r[p]=={0x27486}
        if name=='sts':
            addr = int(operand.split(',')[0],16)
            assert addr!=0x856
            if addr==0x6e:
                assert p in (0x2ee72,0x1ec6e)
                armed = p==0x2ee72
            if addr in (0xa9d,0xaa2):
                assert p==0x274de and test
        if p in CLEAR:
            clears |= 1<<CLEAR.index(p)
        if name=='call':
            targets = (c[p],)
            stack += (p+ins[p][0],)
        elif name=='ret':
            targets,stack = (stack[-1],),stack[:-1]
        elif p==0x2748a:
            targets = (0x2748c,)
        elif armed and p==0x2eed8:
            targets = (0x2eeda,)
        else:
            assert g[p]
            targets = g[p]
        return max((step((p,),(q,))+t for q in targets
                    if (t:=walk(q,stack,armed,test or (p,q)==(0x27464,0x27466),clears))
                    is not None),default=None)

    limit = walk(0x2745c,(),False,False,0)
    assert limit==319 and {0x2748e,0x27520,0x2eed8,0x2ee72}<=seen
    assert not {p for p in seen if op(p)[0] in ('sei','reti','icall','ijmp')}
    assert {p for p in seen if op(p)[0]=='out' and op(p)[1].startswith('0x3f,')}=={
        0x8b68,0x2741a,0x2742c,0x2748e,0x27520,0x30ed6}
    assert {p for p in seen if op(p)[0] in ('st','std')}=={
        0x1ec90,0x1ec96,0x1ec98,0x1ec9a,0x1ec9c,0x1ec9e}
    assert tuple(limit+d for d in (1,2,3,7,9,11,13))==REJECT
    # On success the next eight instructions are plain nominal
    # coordinate stores. Peers cannot rearm or republish motion.
    assert [op(0x27522+4*i) for i in range(8)]==[
        ('sts',f'0x{0x6c0+i:04x}, r{reg}') for i,reg in enumerate((22,23,24,25,8,9,10,11))]
    protected = {0x168b,0x168c,0x168f,0x6e,*range(0x4ff,0x503)}
    assert {p for p in seen if op(p)[0]=='sts'
            and int(op(p)[1].split(',')[0],16) in protected}=={*CLEAR,0x2ee72}
    indirect = {p for p,t in fgwait.inhibit.objects.expected().items() if t&(protected|{0x856})}
    raw = fgwait.inhibit.irq
    for v in set(raw.VECTORS)-{17,21}:
        edges = {}
        pcs = raw.audit(code,v,edges=edges)[1]
        if v==22:
            fgwait.idle_anchors(ins)
            pcs = fgwait.restricted(edges,22,{0x22236:0x22240,0x22246:0x22254,0x22258:0x2223e})
        assert not indirect & pcs
        assert not {p for p in pcs if op(p)[0]=='sts' and op(p)[1].startswith('0x0856,')}
        assert not {p for p in pcs if op(p)[0]=='sts'
                    and int(op(p)[1].split(',')[0],16) in protected}
    return dict(rejectCLI=REJECT[0],clears=len(CLEAR),releaseProof=False)


def check(archive,root):
    build = fault.builds.inspect(archive)
    with patch.object(fault,'check_graph',partial(graph_check,build.flash[:build.text_size])):
        return fault.prepare(archive,root)


def tail(i,base):
    # After the successful stop A is disarmed. Before that cut at
    # most three selections precede the CLI, even with immediate OUT.
    assert 84+510+231+848+85+3*82 < 2470
    assert 2<=i<=6 and base<=945
    # Charge all three peers, even in zones excluding the overflow.
    # Up through RX6 at most 9-i new Timer1 openings are needed.
    bounds = tuple(84+base+rx_tail.SHORT[n+3-i-1]+231+848+85+n*82
                   for n in (4,5,6))
    assert bounds[0]<3200 and max(bounds)<3840<4096
    return bounds


class Proof(timer_retire.Proof):
    def timelines(self,case,key,split):
        assert key in PAIRS
        pc,p = key
        before = BEFORE[p]
        j = int(pc==0xe7f4)
        assert j+len(before)==2
        def row(values):
            return before+tuple(before[-1]+x for x in values[:7-len(before)])
        original = case[4][p]
        assert original==row(range(426,440,2)) and p not in case[5] and p not in split
        assert case[10][pc]=={j:505+j}
        # Rejection, including both drain attempts. Keep all A slots.
        rejected = (*case[:4],{p:row(REJECT)},*case[5:])
        yield from super().timelines(rejected,key,split)
        # A fresh T1 before the CLI can still see the original queue.
        # An immediate OUT at 27456 permits one extra pre-CLI choice.
        for line in super().timelines(case,key,split):
            if line[2][0] in (0,1,7):
                yield line
        if p in (0x27452,0x27458):
            # Also keep a selection before IN when the old interrupt
            # resumes the SPL write at 27458 itself.
            pre = (*before,before[-1],*original[len(before)+1:])
            branch = (*case[:4],{p:pre},*case[5:])
            for line in super().timelines(branch,key,split):
                # Only the extra choice consumes the age of five
                # or two here. Earlier fresh entries may instead
                # return to the full CLI (431 or 428 clocks).
                if line[2][0]==2:
                    yield line

    def rectangles(self,case,key,split,*,verify=False):
        result = super().rectangles(case,key,split,verify=verify)
        pc,p = key
        j = int(pc==0xe7f4)
        assert case[9]==(739,850,808,808) and case[6]==rx_tail.SHORT[:7]
        assert case[1] in (74,84) and not case[3][key]&~front.chain.COMMON
        assert not j or case[8][pc][0]==1
        # First T1 after the discard. Short entry to all seven
        # openings, even when A already ran before the foreground.
        old = case[10][pc][j]
        row = case[4][p]
        for i in range(2,7):
            base = old+row[i-j]
            times = (1,)*j + tuple(old+x for x in row[:i-j])
            times += tuple(base+x-2 for x in case[6][:7-i])
            when = i,base
            tail(*when)
            for region,b in zip(rx_tail.geometry(),case[9],strict=True):
                args = times,when,b-2,case[1],case[2],case[3][key]&region,7,231,85
                data = rx_tail.first_three(*args)
                if verify:
                    brute = rx_tail.orders(*args)
                    assert front.dominates(data,brute) and front.dominates(brute,data)
                for point,bits in data.items():
                    result[point] = result.get(point,0)|bits
        return result


if __name__=='__main__':
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(check(archive,root))
