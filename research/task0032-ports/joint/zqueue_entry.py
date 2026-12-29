"""X44 #2995, seven admissions after TX before the Z wait test.

Use with the queue, slot ownership and task premises in zqueue_entry.md.
Only old Timer1 CPU time is counted here.
"""
from functools import partial
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_uart as uart
import solo_tx_phase
import solo_tx_slots as slots

NOP,CLI = 0xec24,0xec26
QUEUE = {0x313d8:0x313dc,0x313e0:0x313e2,0x31416:0x31418,
         0x3141a:0x3141c,0x3141c:0x31420,0x31422:0x31424}
ENABLED = {0xec84:0xec88,0xec8a:0xec8c}
MAGNITUDE = ENABLED | {0xec92:0xec96,0xecc0:0xecc2}
ROUTES = {
    'settled':{0xec84:0xec86},
    'zeroTarget':ENABLED | {0xec92:0xec94},
    'positive':MAGNITUDE | {0xeca2:0xeca4},
    'negative':MAGNITUDE | {0xeca2:0xeca6},
}


def route(target,applied,enabled,limit):
    """Classify a snapshot at ec48. None retains the correctionLimited test."""
    pending = target-applied
    if not (-(1<<31)<=min(target,applied)<=max(target,applied)<1<<31
            and -(1<<31)<pending<1<<31 and 0<=limit<1<<16):
        raise ValueError('Invalid signed Z difference or queue threshold')
    if not pending:
        return 'settled'
    if enabled and not target:
        return 'zeroTarget'
    if enabled and abs(pending)<=limit:
        return 'positive' if pending>0 else 'negative'
    return None


def anchors(ins,irq):
    uart.z_anchors(ins,irq)
    op = partial(uart.dms.axes.op,ins)
    def line(start,end,ops):
        assert [op(p) for p in sorted(p for p in ins if start<=p<end)]==ops
    def load(r,address):
        return 'lds',f'r{r}, 0x{address:04x}'
    def difference(r):
        return [('sbc' if i else 'sub',f'r{r+i}, r{20+i}') for i in range(4)]
    line(NOP,0xec28,[('nop',''),('cli','')])
    line(0xec4c,0xec84,[*(load(24+i,0x46a+i) for i in range(4)),
         *(load(20+i,0x46e+i) for i in range(4)),('movw','r14, r24'),('movw','r16, r26'),
         *difference(14),('movw','r22, r16'),('movw','r20, r14'),
         *(('cpc' if i else 'cp',f'r{20+i}, r1') for i in range(4))])
    line(0xec8c,0xec92,[('or',f'r24, r{r}') for r in (25,26,27)])
    # Preserve the signed difference in r20:r23. The negative arm computes
    # zero minus these same bytes after clearing both halves of r12:r15.
    line(0xec9e,0xeca4,[('movw','r12, r14'),('movw','r14, r16'),('sbrs','r23, 7')])
    line(0xeca6,0xecb4,[('eor','r12, r12'),('eor','r13, r13'),('movw','r14, r12'),
                         *difference(12)])
    for p,name,q in ((0xec84,'brne',0xec88),(0xec86,'rjmp',0xebec),
                     (0xec92,'brne',0xec96),(0xec94,'rjmp',0xebec),
                     (0xeca4,'rjmp',0xecb4),(0x313d8,'breq',0x313dc),
                     (0x31416,'breq',0x31438),(0x3141a,'breq',0x31444),
                     (0x31424,'rjmp',0x31452)):
        assert ins[p][1]==name and irq['target'](ins[p][2])==q
    assert [op(p) for p in (0xecd6,0x313ce,0x313d2,0x313d6,0x31412,0x31414,0x31418,
                             0x3141c,0x31420,0x31422,0x31452,0x31454,0x31456)]==[
        ('cpse','r24, r1'),load(28,0x168b),load(29,0x168c),('sbiw','r28, 0x00'),
        ('ld','r24, z'),('cpi','r24, 0x04'),('cpi','r24, 0x05'),('cpse','r24, r1'),
        ('ldd','r24, y+1'),('sbrs','r24, 7'),('sei',''),('ldd','r24, y+1'),('sbrs','r24, 0')]


def transitions(h,ins,irq,blocked):
    """All entries into the arithmetic block come through the captured loads."""
    nodes = [u for u in h if NOP<=u[0]<=0xecc2]
    by_pc = {u[0]:u for u in nodes}
    assert len(nodes)==len(by_pc) and set(by_pc)=={p for p in ins if NOP<=p<=0xecc2}
    assert {u[0] for u in nodes if u not in blocked}=={NOP,CLI}
    parents = {p:set() for p in by_pc}
    parents[NOP].add(0xec22)
    for p,u in by_pc.items():
        width,name,args = ins[p]
        assert width==(4 if name=='lds' else 2)
        q = p+width
        if name=='rjmp':
            dst = {irq['target'](args)}
        elif name.startswith('br'):
            dst = {q,irq['target'](args)}
        elif name in irq['SKIP']:
            dst = {q,q+ins[q][0]}
        else:
            assert name in ('nop','cli','lds','ldi','movw','cp','cpc','sub','sbc','or','and','eor')
            dst = {q}
        assert {v[0] for v in h[u]}==dst
        for pc in dst:
            if pc in parents:
                parents[pc].add(p)
    assert all({v[0] for v in h.pred[u]}==parents[p] for p,u in by_pc.items())
    assert parents[0xec48]=={0xec3e,0xec46}
    return by_pc


def first_seven(h,source,blocked,cost,choices):
    """Follow all alternatives to the seventh compulsory admission. No early RETI."""
    result = [{} for _ in range(7)]
    todo,seen = [(source,0,0)],{}
    while todo:
        u,n,t = todo.pop()
        assert 0<=t<500
        if seen.get((u,n),-1)>=t:
            continue
        seen[u,n] = t
        if u!=source and u not in blocked:
            row = result[n]
            row[u[0]] = max(t,row.get(u[0],0))
            n += 1
            if n==7:
                continue
        children = [v for v in h[u] if choices.get(u[0],v[0])==v[0]]
        assert children
        todo.extend((v,n,t+cost(u,v)) for v in children)
    assert choices.keys()<={u[0] for u,n in seen}
    return result


def linked(g,start,ins,irq,*_):
    from pwm_sample_state import edge_cycles
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins,irq)
    uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xec50:'r25, 0x046a',0xec70:'r14, r21',0xec8e:'r24, r27',0xec9e:'r12, r16',
        0xeca2:'r23, 6',0xecaa:'r14, r14',0xecae:'r13, r22',
        0xecbc:'r26, r13',0x31422:'r24, 6'})
    rules = slots.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    slots.check(h,blocked,ins,irq)
    by_pc = transitions(h,ins,irq,blocked)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])

    def measure(choices):
        def at(pc):
            return first_seven(h,by_pc[pc],blocked,cost,QUEUE|choices)
        left,right = at(NOP),at(CLI)
        assert left[0]=={CLI:1} and set(left[1])==set(right[0])=={0x31456}
        assert set(right[1])=={0x31458,0x3145a}
        assert left[1:]==[{p:t+1 for p,t in row.items()} for row in right[:-1]]
        return {NOP:tuple(max(row.values()) for row in left),
                CLI:tuple(max(row.values()) for row in right)}

    # Independently allow the endstop check but require dispatch at ecd6.
    assert measure({0xecd6:0xecd8})=={NOP:(1,231,233,235,237,240,242),CLI:(230,232,234,236,239,241,243)}
    rows = {k:measure(path) for k,path in ROUTES.items()}
    assert {k:v[CLI][:2] for k,v in rows.items()}=={
        'settled':(139,141),'zeroTarget':(146,148),'positive':(163,165),'negative':(169,171)}
    union = measure({0xec8a:0xec8c,0xecc0:0xecc2})
    for pc in (NOP,CLI):
        assert union[pc]==tuple(map(max,zip(*(r[pc] for r in rows.values()),strict=True)))
    assert union=={NOP:(1,170,172,174,176,179,181),CLI:(169,171,173,175,178,180,182)}
    return union


if __name__=='__main__':
    source,image = (Path(arg).resolve() for arg in sys.argv[1:])
    def inspect(*args):
        print('ZQUEUE_ENTRY',linked(*args),'conditional=True releaseProof=False')
    solo_tx_phase.run(source,image,follow=inspect)
