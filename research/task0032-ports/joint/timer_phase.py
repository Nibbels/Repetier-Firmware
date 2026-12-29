"""X44 #2995, prior interrupt bound at PUSH before the Advance lock.

Standalone with source, observer, archive, verified .rx checkpoint.
Apply on top of joint.timer. Keep the existing 8N1 receiver, timer modes,
one-slot motion and valid-object/stack assumptions throughout.
"""
from functools import partial
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_cache as cache
import solo_auto_reentry as reentry
import solo_auto_uart as uart
import solo_timer_carry as carry
import solo_tx_final_arm as arm
from joint import timer

KEY = 0xec26,0x2715a
H = 60000


def count(g,pcs):
    """Count even unreachable combinations of branches on a single path."""
    dag = nx.condensation(g)
    total = {}
    for i in reversed(list(nx.topological_sort(dag))):
        group = dag.nodes[i]['members']
        seen = any(n[0] in pcs for n in group)
        if seen:
            u, = group
            assert not g.has_edge(u,u)
        total[i] = seen + max((total[j] for j in dag[i]),default=0)
    return max(total.values())


def irq_graph(code,v):
    edges = {}
    _,sites,_,exits,_ = timer.raw.audit(code,v,edges=edges)
    g = nx.DiGraph(edges)
    root = (timer.raw.VECTORS[v],())
    assert nx.descendants(g,root)|{root}==set(g)
    assert exits=={p for p,s in g if not g[p,s]}
    return g,sites


def pwm(g,ins,irq,report):
    op = partial(uart.dms.axes.op,ins)
    target = irq['target']
    def dom(p,q):
        nodes = [u for u in g if u[0]==p]
        end, = [u for u in g if u[0]==q]
        assert nodes and end not in nx.descendants(nx.restricted_view(g,nodes,[]),(0xde92,()))
    def chain(pcs):
        for p,q in zip(pcs,pcs[1:]):
            assert {u[0] for v in g if v[0]==q for u in g.pred[v]}=={p}
    assert [op(p) for p in (0xdee8,0xdeea,0xdeec)]==[
        ('in','r24, 0x28'),('subi','r24, 0xc0'),('out','0x28, r24')]
    chain((0xdee8,0xdeea,0xdeec))
    assert count(g,{0xdeec})==1
    for p,s in g:
        if not g[p,s]:
            dom(0xdeec,p)
    assert [op(p) for p in (0xe036,0xe03a,0xe03c,0xe34a,0xe102)]==[
        ('lds','r24, 0x04cd'),('subi','r24, 0xff'),('cpi','r24, 0x20'),
        ('sts','0x04cd, r24'),('sts','0x04cd, r1')]
    chain((0xe036,0xe03a,0xe03c,0xe03e,0xe040,0xe342,0xe346,0xe34a))
    assert op(0xe342)==('sts','0x04cf, r15') and op(0xe346)==('sts','0x04ce, r14')
    assert ins[0xe03e][1]=='brcc' and target(ins[0xe03e][2])==0xe042
    assert ins[0xe040][1]=='rjmp' and target(ins[0xe040][2])==0xe342
    chain((0xe03e,0xe042))
    dom(0xe042,0xe102)
    dom(0xde9a,0xe102)
    assert op(0xde9a)==('eor','r1, r1')
    reset, = [n for n in g if n[0]==0xe102]
    for p,s in nx.ancestors(g,reset):
        code,arg = op(p)
        assert not code.startswith(('mul','fmul')) and not (code=='movw' and arg.startswith('r0,'))
        if arg.split(',')[0]=='r1':
            assert code=='push' or p==0xde9a
    assert count(g,{0xe102,0xe34a})==1
    event=report['eventCostDiagnostic']
    assert event['eventSites']['adcPublication']=='0xe102'
    peak = [max(r['bodyCycles']+10 for r in event['pathClasses']
                if ('adcPublication' in r['events'])==b) for b in (False,True)]
    assert peak==[855,1567]
    # One carry and one free event. Each next match uses either the
    # preceding OCR increment or the one before that. The unwrapped
    # index is nondecreasing. Thus N services span at least (N-3)
    # increments of 4096 clocks even with a late OCR update.
    n = 3+H//4096
    assert n<32
    return n,(n-1)*peak[0]+peak[1]


def autonomous(ins,irq,g):
    """Short residuals are allowed at entry and after every arm."""
    op = partial(uart.dms.axes.op,ins)
    target = irq['target']
    assert arm.clocks(ins,irq)==(2321,2577)
    assert [op(0xd948+4*i) for i in range(4)]==[
        ('lds',f'r{24+i}, 0x{0xa3e+i:04x}') for i in range(4)]
    assert [op(p) for p in (0xd958,0xd95a,0xd95c)]==[
        ('sbiw','r24, 0x00'),('cpc','r26, r1'),('cpc','r27, r1')]
    for p,code,q in ((0xd95e,'brne',0xd962),(0xd960,'rjmp',0xda18),(0xd96e,'brcs',0xd978)):
        assert ins[p][1]==code and target(ins[p][2])==q
    assert [op(p) for p in range(0xd962,0xd96e,2)]==[
        ('movw','r20, r24'),('movw','r22, r26'),('cpi','r24, 0xff'),
        ('cpc','r25, r1'),('cpc','r26, r1'),('cpc','r27, r1')]
    assert [op(0xd970+2*i) for i in range(4)]==[
        ('ldi',f'r{20+i}, 0x{v:02x}') for i,v in enumerate((254,0,0,0))]
    assert [op(0xd978+2*i) for i in range(4)]==[
        ('sbc' if i else 'sub',f'r{24+i}, r{20+i}') for i in range(4)]
    assert [op(0xd980+4*i) for i in range(4)]==[
        ('sts',f'0x{0xa3e+i:04x}, r{24+i}') for i in range(4)]
    assert [op(p) for p in (0xd990,0xd992,0xd994)]==[
        ('in','r24, 0x26'),('subi','r24, 0xff'),('add','r24, r20')]
    # Same 48-cycle suffix as da80. The residual branch uses two
    # one-cycle arithmetic instructions instead of ADD and RJMP.
    assert sum(irq['cost'](ins[p][1]) for p in (0xd990,0xd992,0xd994))<=4
    # All cooldowns >=255 choose 254 and may leave a new residual.
    # A shorter value schedules itself and consumes the entire balance.
    for rem in range(1,256):
        chunk = min(rem,254)
        if 64*(chunk+1)+1-48<2300:
            assert rem-chunk==0
    # A pulse and a direction change both reset the residual.
    assert [op(0xdad8+4*i) for i in range(4)]==[
        ('sts',f'0x{0xa3e+i:04x}, r1') for i in range(4)]
    assert [op(p) for p in (0x1ec68,0x1ec6c,0x1ec6e)]==[
        ('lds','r18, 0x006e'),('andi','r18, 0xfd'),('sts','0x006e, r18')]
    arms = count(g,{0x2ee72})
    assert arms==3
    # Cut at every re-arm. In each piece the first service is free
    # and at most one later service can follow a short residual.
    return 2*(1+arms)+H//2300


def budget(code,ins,irq,q,archive):
    op = partial(uart.dms.axes.op,ins)
    carry.signatures(code)
    carry.anchors(ins)
    graph,motion = irq_graph(code,17)
    assert len(graph)==22101
    bgraph,_ = irq_graph(code,22)
    peers,_ = reentry.clock.wait.nested(ins,irq,archive)
    def stores(addr):
        return {p for p in motion|peers if ins[p][1]=='sts' and
                int(op(p)[1].split(',')[0],16)==addr}
    assert not any(stores(p) for p in (*range(0xa3a,0xa3e),0xc0,0xc2,0xc4,0xc5,0x66a))
    assert stores(0x66b)=={0x29f44} and stores(0xc1)=={0x29f18}
    assert stores(0x4cd)=={0xe102,0xe34a}
    assert stores(0x6e)=={0xd9de,0xdaf8,0x1ec6e,0x2ee72}
    for i in range(4):
        assert stores(0xa3e+i)=={p+4*i for p in (0xd980,0xd9e2,0xda6e,0xdaa4,0xdad8,0x1ec72,0x2ee56)}
    assert not any(stores(p) for p in (0x84,0x85))
    assert stores(0x6f)=={0xe618,0xe786}
    assert [op(p) for p in (0xd9d8,0xd9dc,0xd9de,0xdaf2,0xdaf6,0xdaf8)]==[
        ('lds','r18, 0x006e'),('andi','r18, 0xfd'),('sts','0x006e, r18'),
        ('lds','r24, 0x006e'),('andi','r24, 0xfd'),('sts','0x006e, r24')]
    assert stores(0x71)<={0xd914,0xdb64,0xdc66}
    assert op(0xdb64)==op(0xd914)==('sts','0x0071, r1')
    assert op(0xdb90)==('call','0xdb4e')
    pc=0xdb4e
    while pc<0xdb64:
        assert ins[pc][1] in ('ldi','sts','st','std','cbi')
        pc+=ins[pc][0]
    assert pc==0xdb64
    assert [op(p) for p in (0xdc5e,0xdc62,0xdc64,0xdc66)]==[
        ('lds','r18, 0x0071'),('com','r28'),('and','r28, r18'),('sts','0x0071, r28')]
    # Normal speed, UBRR=3, 8N1. Five of eight data bits already
    # require 320 clocks. Allow four earlier buffered/in-flight bytes.
    assert [op(p) for p in (0x2a0d4,0x2a0d8,0x2a0dc,0x2a0de,0x2a0e2,0x2a0e4)]==[
        ('sts','0x00c0, r1'),('sts','0x00c5, r1'),('ldi','r24, 0x03'),
        ('sts','0x00c4, r24'),('ldi','r24, 0x06'),('sts','0x00c2, r24')]
    assert 5*16*(1+3)==320
    # Every UDRE until the possible final empty service retires
    # one byte. No producer runs in this interval.
    assert [op(p) for p in (0x29f06,0x29f0a,0x29f16,0x29f18,0x29f42,0x29f44)]==[
        ('lds','r24, 0x066b'),('lds','r25, 0x066a'),('andi','r24, 0xdf'),
        ('sts','0x00c1, r24'),('andi','r24, 0x3f'),('sts','0x066b, r24')]
    assert [op(p) for p in (0x29f0e,0x29f40)]==[('cpse','r24, r25'),('subi','r24, 0xff')]
    assert q['17']['conditionalOwnCpuBudget']['closedConditionalGraph']
    assert not q['17']['conditionalOwnCpuBudget']['includesNestedIrqTime']
    assert q['17']['conditionalOwnCpuBudget']['bodyUpperCyclesByAssumedMaxGroup']=={'1':12925}
    assert q['17']['pendingAdvanceGate']['entryBeforeGateUpperCycles']==390
    assert [q[str(v)]['ownCpuBodyCycles']+10 for v in (21,22,23,32)]==[262,1567,87,111]
    n,b = pwm(bgraph,ins,irq,q['22'])
    a = autonomous(ins,irq,graph)
    total = 12925+10 + a*262 + b + (2+H//16384)*87 + (4+H//320)*82 + 64*84 + 2*111
    assert (a,n,total)==(34,17,58785) and total<H
    return total


def opening(ins,irq,code):
    """Either a fresh flag, or one service before the second PUSH."""
    op = partial(uart.dms.axes.op,ins)
    _,_,rev,_ = timer.timer_wait.entry.fg.graph(code)
    assert rev[0x2715a]=={0x27158} and rev[0x27158]=={0x27156}
    assert [op(p) for p in (0x27156,0x27158,0x2715a,0x2715c)]==[
        ('push','r28'),('push','r29'),('in','r29, 0x3f'),('cli','')]
    assert irq['cost']('push')==2
    assert [op(p) for p in (0xe784,0xe786,0xe78a,0xe78c,0xe78e,0xe792)]==[
        ('andi','r24, 0xfd'),('sts','0x006f, r24'),('ldi','r24, 0x48'),
        ('ldi','r25, 0xee'),('sts','0x0089, r25'),('sts','0x0088, r24')]
    # An earlier Timer1 selection acknowledges the old compare. All
    # other services have lower priority and cannot enable OCIE1A.
    # Include minor flag skew, the resumed PUSH and the full new entry.
    assert 4+max(H,1567)+2+10+390 < 61000 == 0xee48
    assert 13+636>107+231+204


def linked(g,start,ins,irq,archive):
    """Reuse the Timer1 graph of solo_tx_phase and its checked WAIT inputs."""
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    code=build.flash[:build.text_size]
    with ZipFile(archive) as z:
        q=json.loads(z.read('task0032/irq-cpu.json'))['boards'][timer.m.BOARD]
    prior=budget(code,ins,irq,q,archive)
    opening(ins,irq,code)
    blocked=irq['admission_blocked_states'](g,ins)
    # Disarm changes the residual only while OCIE0A is clear.
    # The re-arm transaction is closed all the way through TIMSK.
    points=(0x1ec72,0x1ec76,0x1ec7a,0x1ec7e,0x2ee56,0x2ee5a,0x2ee5e,0x2ee62,
            0x2ee66,0x2ee68,0x2ee6a,0x2ee6c,0x2ee6e,0x2ee70,0x2ee72)
    assert {u[0] for u in g if u[0] in points}==set(points)
    assert all(u in blocked for u in g if u[0] in points)
    via = [u for u in g if u[0]==0xe792]
    wait, = [u for u in g if u[0]==0xec26]
    assert via and not nx.has_path(nx.restricted_view(g,via,[]),start,wait)
    possible()
    print('PRIOR_T1',prior,'horizon',H,'releaseProof=False',flush=True)
    return prior


class Audit(reentry.Audit):
    """Recheck the WAIT alternatives on the original control-flow graph."""
    def __init__(self,archive):
        super().__init__()
        self.archive = archive

    def graph(self,g,start,ins,irq,slots):
        super().graph(g,start,ins,irq,slots)
        linked(g,start,ins,irq,self.archive)

    def __call__(self,ins,irq,price,pos,homed):
        super().__call__(ins,irq,price,pos,homed)
        for extra,expected in (({},(617,618)),({0xec8a:0xecc4},(596,591)),
                               ({0xec8a:0xec8c,0x2842e:0x28440},(610,611))):
            assert tuple(price(choice|extra|{0x31090:-1}) for choice in (pos,homed))==expected


def possible():
    """Check all old lengths of interest, both positions of the late LDS."""
    # The longest ordinary WAIT is L=625. At L-2 and above the final
    # sample begins more than 500 clocks after CLI. The clear comparison
    # flag excludes a CTC restart after the effective temporary TOP.
    for old in (623,624,625):
        for skew in (-2,-1,0,1,2):
            top = old-113+skew+128
            assert top>=636 and 107+231+204-13<top
    # Old <=622 needs no discount, old 625 excludes saturation as well.
    assert max(622,624-2,625-5)==622


class Proof(timer.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            if key==KEY and case[10][key[0]]=={0:625}:
                i,t=when
                if i==1 and times[i]-t==201:
                    assert times[0]==626 and t<=625+107 and a==231
                    assert not case[3][key] & ~timer.frontier.chain.COMMON
                    assert 84+626<1532 and case[1] in (74,84)
                    # Only A or RX can intervene. Timer1 cannot see a
                    # second compare before its new high TOP is installed.
                    # Prior WAIT logic already removed one clock.
                    times = times[:1]+tuple(x-2 for x in times[1:])
            yield prices,times,when,slots,a,o


def prepare(archive,root,clock):
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert type(clock) is timer.Proof and clock.caps[KEY[1]]==(1,107,109)
    audit = Audit(archive)
    uart.prepare(archive,root,observe=audit)
    assert audit.ready
    return Proof(clock.caps)


def main(root,observer,archive,checkpoint):
    clock = timer.prepare(archive,root,observer)
    phase = prepare(archive,root,clock)
    cases,split = cache.load(checkpoint)
    for name in ('broad','recent'):
        case = cases[name,84,1]
        assert case[3][KEY]==timer.frontier.chain.COMMON
        initial=clock.rectangles(case,KEY,split,verify=True)
        assert any(bits==case[3][KEY] for bits in initial.values())
        assert not phase.rectangles(case,KEY,split,verify=True)
        print('T1_PHASE',name,*map(hex,KEY),case[3][KEY].bit_count(),'releaseProof=False')


if __name__=='__main__':
    if len(sys.argv)!=5 or not __debug__:
        raise SystemExit(__doc__)
    main(*(Path(p).resolve() for p in sys.argv[1:]))
