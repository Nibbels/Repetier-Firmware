"""X44 #2995, bound TCNT1 at TX in the final opening of the entry gate.

Before replaying the linked graph, check the predecessor's maximum
nominal request on the exact source with nominal(root).
"""
from functools import partial
from hashlib import sha256
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_retry as retry
import solo_tx_phase
from joint import timer, timer_phase, zpath

FIRST = 0xe7a8
FOREGROUND = {0x1331e,0x22b16,0x32fe0,0xe436,0xf08a,0x2b4f6}
LIMIT = 6000


SOURCES = ('CompareDeadline.h ComparePhaseClock.h HAL.cpp ExactQueuedPeriod.h '
           'PreparedDirectProfile.h PreparedQueuedProfile.h StepExecutor.cpp '
           'StepExecutor.h ZMotion.h ZMotion.cpp MoveQueue.h Motion.cpp').split()
SOURCE = 'f32fe82f05ddf687882aec7b5cf040015eb80d410a4e58e1fdc2cbf5b98064b1'


def requested():
    """Bounds of the source alternatives reviewed in zpath_retry.md."""
    half=65535
    clock=16000000
    direct=0
    queue=0
    scan=0
    # From d=489 the quotient and the residual are uint16_t. Higher
    # tables in ExactQueuedPeriod return uint16_t directly. Interpolation
    # for the scan stays between the two neighboring quotients.
    for d in range(1,half+1):
        direct=max(direct,(clock+d-1)//d)
        if d<489:
            assert 2*clock+d-1<1<<32
            period=(2*clock+d-1)//d
        else:
            period=half+int(d<512)
        queue=max(queue,period)
        if d<512:
            scan=max(scan,clock//d)
        else:
            width=32 if d<8192 else 4096
            base=d//width*width
            a,b=clock//base,clock//(base+width)
            sub=(a-b)*(d-base)
            assert 0<=sub<1<<32 and sub//width<=a
            scan=max(scan,a-sub//width)
    assert (direct,queue,scan)==(clock,2*clock,clock)
    # reductionRestFloor rounds up a quotient. Even at denominator 1
    # the largest numerator fits signed long with the single anchor.
    queued=max(10000,queue,31250*half)+half
    armed=max(10000,512,direct,32000000,scan)+half
    assert 512>51 and 512+half<2*half
    retry_upper=2*half
    assert max(queued,armed,retry_upper,100000)==2048034285 < (1<<31)-1
    # remaining!=0 before subtraction. An addition of one at commit
    # restores that same nonzero value, also at UINT32_MAX.
    assert 1-1==0 and (1<<32)-1-1==0xfffffffe
    return queued,armed,retry_upper


def nominal(root):
    path=Path(root)/'Repetier'
    data={name:(path/name).read_bytes() for name in SOURCES}
    if not __debug__ or sha256(b''.join(data.values())).hexdigest()!=SOURCE:
        raise ValueError('Different Timer1 request paths')
    assert b'minimumStepIntervalTicks = 512;' in data['StepExecutor.h']
    assert b'const uint32_t numerator=31250UL*' in data['PreparedQueuedProfile.h']
    assert b'if (!ticks || ticks>32000000UL) return 0;' in data['StepExecutor.cpp']
    assert b'delay = remaining - 1U;' in data['HAL.cpp']
    assert b'guardedEdgeLead = 9;' in data['ZMotion.h']
    return requested()


def anchors(ins,irq):
    op = partial(timer_phase.uart.dms.axes.op,ins)
    for test,r in ((0xe862,18),(0xe920,16)):
        assert op(test)==('sbis','0x16, 1') and ins[test+2][:2]==(2,'rjmp')
        assert op(test+4)==('ldi',f'r{r}, 0xff')
        assert [op(test+6+2*n) for n in range(4)]==[
            ('sbc' if n else 'sub',f'r{12+n}, r{r}') for n in range(4)]
    assert [op(0xe92e+4*n) for n in range(4)]==[
        ('sts',f'0x{0x4ff+n:04x}, r{12+n}') for n in range(4)]
    assert [op(p) for p in (0xe718,0xe71c,0xe720,0xe724,0xe728,0xe72c,
                            0xe87a,0xe886,0xe8b6,0xece8,0xecec,0xecf0,0xecf4)]==[
        ('call','0x2ed92'),('cpse','r24, r1'),('lds','r24, 0x0856'),('cpse','r24, r1'),
        ('lds','r24, 0x0a6a'),('and','r24, r24'),('lds','r28, 0x0856'),('and','r28, r28'),
        ('cpse','r28, r1'),('call','0x2ed92'),('cpse','r24, r1'),
        ('lds','r24, 0x0a6a'),('cpse','r24, r1')]
    assert ins[0xe72e][1]=='breq' and irq['target'](ins[0xe72e][2])==0xe780
    assert ins[0xe888][1]=='brne'
    assert [op(p) for p in (0x2ed92,0x2ed96)]==[('lds','r25, 0x0a9d'),('lds','r24, 0x0aa2')]
    assert [op(p) for p in (0xe78a,0xe78c,0xe78e,0xe792)]==[
        ('ldi','r24, 0x48'),('ldi','r25, 0xee'),('sts','0x0089, r25'),('sts','0x0088, r24')]
    assert [op(p) for p in (0xe81a,0xe81c,0xe828,0xe850,0xe854)]==[
        ('ldi','r18, 0x80'),('mov','r9, r18'),('cpc','r24, r1'),
        ('sts','0x0089, r25'),('sts','0x0088, r24')]
    assert [op(p) for p in (0xe626,0xe62e,0xe85e,0xe91c)]==[
        ('lds','r24, 0x020c'),('sts','0x020c, r1'),('sts','0x020c, r18'),('sts','0x020c, r24')]


def immediate(code,ins,irq):
    # The sole foreground instruction between the two selections neither
    # changes interrupt enablement nor cancels or replaces the old slot.
    _,_,rev,_ = timer.timer_wait.entry.fg.graph(code)
    for p in FOREGROUND:
        assert rev[p]
        for q in rev[p]:
            assert ins[q][1] in ('in','ldi','rjmp','breq','cpse','sbrc') and rev[q]
            # For the predecessor of q, a CALL continuation is also OK:
            # RET, unlike RETI, does not defer the next interrupt.
            assert all(ins[r][1] in ('call','rjmp','sbiw','brge','ldi','cpse','lds','eor')
                       for r in rev[q])


def prior(g,start,ins,blocked):
    def at(p):
        return {u for u in g if u[0]==p}
    end, = at(0xe6a2)
    tests=at(0xe862)|at(0xe920)
    assert len(tests)==4
    other=nx.restricted_view(g,tests,[])
    bypass=nx.descendants(other,start)&nx.ancestors(other,end)|{start,end}
    assert len(bypass)==174 and bypass<=blocked and nx.is_directed_acyclic_graph(g.subgraph(bypass))
    assert {u for u in g if not g[u]}=={end}
    for u in tests:
        tail=nx.descendants(g,u)|{u}
        assert tail<=blocked and len(tail)<=64 and nx.is_directed_acyclic_graph(g.subgraph(tail))
        v, = [v for v in g[u] if v[0]==u[0]+4]
        for p in [*range(u[0]+4,u[0]+14,2),*([0xe870] if u[0]==0xe862 else []),
                  0xe92e,0xe932,0xe936,0xe93a]:
            assert v[0]==p
            v, = g[v]
        assert v[0]==0xe93e
        assert all(ins[x[0]][1]!='sts' or x[0]==0xe618 for x in nx.descendants(g,v))
    # Any path missing both tests is short. After either test only a
    # closed tail remains. Even at five cycles per edge, these fit inside
    # the budget for a single other interrupt.
    assert max(174,64)*5+10 < 1567


def current(g,start,ins,irq,archive,blocked):
    op=partial(timer_phase.uart.dms.axes.op,ins)
    gates=timer_phase.uart.dms.axes.adc.MOVING
    view=nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h=nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    node=partial(retry.retire.node,h)
    first,step=node(FIRST),node(retry.STEP)
    head=nx.ancestors(h,first)|{first}
    assert len(head)<=236 and nx.is_directed_acyclic_graph(h.subgraph(head))
    assert {u[0] for u in head if u not in blocked}=={0xe7a4,0xe7a6,FIRST}
    peers,fee=timer_phase.uart.wait.nested(ins,irq,archive)
    assert fee==1567 and 4+fee+5+10+236*5+2*fee<=LIMIT
    assert not nx.has_path(nx.restricted_view(h,[node(0xe792)],[]),start,first)
    # The two stop/pause checks necessarily agree. Both possible later
    # tests of r28 require a zero direct byte. Other vectors may stop a
    # direct move but cannot write a zero state. Hence the earlier tests
    # cannot reach the instruction resetting the stored remainder.
    for p in (0xe6fe,0xe7c6,0xe87a,0xece8,0xecec,0xecf0,0xecf4):
        assert not nx.has_path(nx.restricted_view(h,[node(p)],[]),start,step)
    assert not nx.has_path(nx.restricted_view(h,[node(0xe888),node(0xe8b6)],[]),start,step)
    assert all(gates[p]==q for p,q in ((0xe888,0xe88a),(0xe8b6,0xe8ba),
                                       (0xecec,0xecf0),(0xecf4,0xecf8)))
    watched={0x36,0x856,0xa6a,0xa9d,0xaa2}
    pcs=peers|{u[0] for u in nx.ancestors(h,step)}
    assert {p for p in pcs if ins[p][1]=='sts' and int(op(p)[1].split(',')[0],16) in watched}=={0x2223a}
    assert not any(ins[p][1] in ('out','cbi','sbi') and op(p)[1].startswith('0x16,') for p in pcs)
    assert [op(p) for p in (0x22238,0x2224c,0x22250,0x2225a)]==[
        ('ldi',f'r24, 0x{n:02x}') for n in (3,9,8,10)]
    assert op(0x2223a)==('sts','0x0856, r24')
    # Forbid an unobserved reset of OCF1A or a clear of the skip byte
    # before the new entry. Ordinary indirect writes retain their owners.
    assert {p for p in ins if ins[p][1]=='sts' and op(p)[1]=='0x020c, r1'}=={0xe62e}
    assert not any(ins[p][1]=='sts' and int(op(p)[1].split(',')[0],16) in
                   (0x20c,0x6f,0x84,0x85,0x88,0x89,*range(0x4ff,0x503)) for p in peers)
    assert not any(ins[u[0]][1] in ('out','sbi','cbi') and op(u[0])[1].startswith('0x16,')
                   or ins[u[0]][1]=='sts' and op(u[0])[1].startswith('0x0036,') for u in g)


def linked(g,start,ins,irq,*args,archive):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build=timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    anchors(ins,irq)
    immediate(build.flash[:build.text_size],ins,irq)
    timer_phase.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xe920:'0x16, 0',0xe92e:'0x04ff, r13',0xe728:'r24, 0x0a6b',
        0xe87a:'r29, 0x0856',0xe81a:'r18, 0x08',0xe85e:'0x020c, r19'})
    blocked=irq['admission_blocked_states'](g,ins)
    prior(g,start,ins,blocked)
    current(g,start,ins,irq,archive,blocked)
    rows,marked=retry.bounds(g,start,ins,irq)
    assert rows['sticky']==(386,386,381) and rows['no_split']==(382,375,377)
    assert rows['E']==(271,283,285)
    assert marked==tuple(t-42 for t in retry.retire.PENDING)
    assert max(381-42,283)==339 and 382-3==379
    print('ZPATH_RETRY',LIMIT,'predecessorNominalBelowMax=True releaseProof=False',flush=True)


class Proof(zpath.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            i,t=when
            if (key[0]==FIRST and key[1] in FOREGROUND and i<7 and
                    case[10][FIRST]=={1:561,2:563}):
                assert LIMIT+t+case[1]+a+o+max(prices)+4*82 < 32768 < 61000
                assert i>=1 and times[i]-t in (166,198)
                # Replace the earlier four-clock joint credit. Selection
                # of the new timer and every preceding price stay intact.
                discount=382-(339 if times[i]-t==198 else 379)
                times=times[:i]+tuple(x-discount for x in times[i:])
            yield prices,times,when,slots,a,o


def check(root,observer,archive,directory):
    archive=Path(archive).resolve()
    nominal(root)
    proof=zpath.check(root,observer,archive,directory)
    solo_tx_phase.run(Path(root).resolve(),archive,follow=partial(linked,archive=archive))
    return Proof(proof.caps)


if __name__=='__main__':
    if len(sys.argv)!=5 or not __debug__:
        raise SystemExit('zpath_retry.py SOURCE OBSERVER 2995.zip CACHE')
    check(*sys.argv[1:])
