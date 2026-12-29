"""X44 #2995, TX at retireFront (0x28454) after a Z correction.

Use the regular MOVING, immediately preceding opening and warm PWM
assumptions of step_grant_entry, zpath_retry and solo_tx_rearm.
"""
from functools import partial
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import accept, step_grant_entry as entry, step_retry, step_third_clock
from joint import timer_phase, timer_retire, wait_deadline as w, zpath_retry

WARM = 0x28454
SITES = (0xe438,0xf08c,0x2b4f8)
SPLIT = 32768
COUNTER = 29523
OWN,OPEN = 338,11
FLOORS = {'recent':1151,'broad':1172}


def bound(t,level=0):
    """Upper bounds on C and age+C, assuming both final flags clear."""
    assert 1<=t<=SPLIT-w.SKEW
    return dict(counter=SPLIT-t-w.SKEW,total=w.ticks(level)-t-w.SKEW)


def pulse():
    """Upper bound on C minus the selected post-pulse probe."""
    a,b,other = w.solo_tx_phase.LINKED[0],max(timer_phase.timer.B[0]),111
    assert (a,b)==(250,850)
    # Allow one carried B. Even the earliest possible third B requires
    # two new matches separated by 4096 clocks on the continuous grid.
    before_third = OWN+2*b+(OPEN-3)*a+w.SKEW
    assert before_third==4042<4096
    total = before_third+a
    # On a single autonomous I=36 run even a short initial residual
    # permits only two free A. A fourth would require two full gaps.
    assert total==4292<2*2300
    autonomous = OWN+2*b+3*a+(OPEN-5)*other+w.SKEW
    assert autonomous==3458
    def floor(x):
        return min(SPLIT-COUNTER,w.ticks(0)-x)-w.SKEW
    assert (floor(total),floor(autonomous))==(1706,2540)
    return dict(total=total,autonomous=autonomous,timer=floor(total),
                timerAutonomous=floor(autonomous))


def anchors(ins,irq):
    op = partial(w.slots.axes.op,ins)
    assert {p for p in ins if op(p)==('call','0x28454')}=={
        0x31438,0x31444,0x3144c,0x31464,0x2ca4e}
    assert op(WARM)==('cli','') and op(0x31452)==('sei','')
    assert [op(p) for p in (0x31454,0x31456,0x3145a,0x3145e,0x31460)]==[
        ('ldd','r24, y+1'),('sbrs','r24, 0'),('lds','r24, 0x168f'),
        ('ldd','r25, y+2'),('cp','r25, r24')]
    assert ins[0x31462][1]=='brcc' and irq['target'](ins[0x31462][2])==0x31426
    assert [op(p) for p in range(0xe818,0xe822,2)]==[
        ('mov','r8, r1'),('ldi','r18, 0x80'),('mov','r9, r18'),
        ('mov','r10, r1'),('mov','r11, r1')]
    assert 100000>=0xff00 and SPLIT==0x8000
    assert op(0x31130)==('sbic','0x16, 1') and op(0x311e8)==('sbi','0x11, 3')
    assert op(0x28470)==('st','z, r1')


def paths(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    zpath_retry.prior(g,start,ins,blocked)
    gates = w.slots.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    sites = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    callers = {u for u in h if u[0]==WARM}
    assert len(callers)==8 and callers-sites==callers&blocked
    assert {u[1] for u in callers-sites}=={(0xe8d0,p) for p in (0x3143c,0x31448,0x31450)}
    assert {u[1] for u in callers&sites}=={(0xe8d0,0x31468),
        *((0xe8d0,p,0x2ca52) for p in (0x2d0ae,0x2d194,0x2d23a))}
    tx, = (u for u in callers if 0x31468 in u[1])
    pre = nx.DiGraph(h.subgraph(nx.ancestors(h,tx)|{tx}))
    assert len(pre)==984 and nx.is_directed_acyclic_graph(pre)
    # Transfer the zero-remainder argument only on identical prefixes.
    def cut(graph):
        sub = nx.subgraph_view(graph,filter_edge=lambda u,v:u[0] not in entry.TESTS)
        return sub.subgraph(nx.descendants(sub,start)|{start})
    step = w.compare.dms.retire.node(h,entry.STEP)
    ref = cut(h.subgraph(nx.ancestors(h,step)|{step}))
    assert ref.nodes==cut(pre).nodes and ref.edges==cut(pre).edges
    node = partial(w.compare.dms.retire.node,pre)
    edge,sample = node(0x311e8),node(0x3121c)
    for a,b,mandatory in ((start,tx,(0xe792,0xe796,0x31456,0x31464)),
                          (start,edge,(0x31130,0x31134)),
                          (edge,tx,(0x3121c,0x31248,0x3124c,0x31250,0x31254))):
        assert nx.has_path(pre,a,b)
        for pc in mandatory:
            assert not nx.has_path(nx.restricted_view(pre,[node(pc)],[]),a,b)
    assert not nx.has_path(pre,node(0x31132),edge)
    for u,v in pre.edges:
        pre[u][v].update(ticks=cost(u,v),admit=int(u in sites))
    post = pre.subgraph(nx.descendants(pre,sample)|{sample})
    def peak(graph):
        return tuple(nx.dag_longest_path_length(graph,weight=k) for k in ('ticks','admit'))
    assert peak(pre)==(1302,17) and peak(post)==(OWN,OPEN)
    assert 4+1567+1+10+1302+17*1567==COUNTER
    # No intervening rearm, counter rewrite or competing age store.
    tail = nx.descendants(h,tx)
    assert tail<=blocked
    pcs = {u[0] for u in set(post)|tail}
    op = partial(w.slots.axes.op,ins)
    assert {p for p in pcs if ins[p][1] in ('st','std','xch','lac','las','lat')}=={0x28470}
    watched = {0x36,0x6e,0x84,0x85,*range(0x208,0x20c)}
    assert {p for p in pcs if ins[p][1]=='sts' and
            int(op(p)[1].split(',')[0],16) in watched}==set(range(0x31248,0x31258,4))
    assert 0x2ee72 not in pcs
    # The 100000 return forces the split, including a positive remainder.
    forced = {0xe8f4:0xe8f6,0x30f26:0x30f4a,0xe816:0xe818}
    end = w.compare.dms.retire.node(h,0xe6a2)
    def high(extra):
        rules = forced|extra
        sub = nx.subgraph_view(h,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
        m = nx.DiGraph(sub.subgraph((nx.descendants(sub,tx)|{tx})&(nx.ancestors(sub,end)|{end})))
        assert nx.is_directed_acyclic_graph(m) and nx.has_path(m,tx,end)
        for u,v in m.edges:
            m[u][v]['ticks'] = cost(u,v)
        return nx.dag_longest_path_length(m,weight='ticks')+5
    assert COUNTER+84+high({})+4<61000
    clear = {0xe858:0xe85a,0xe862:0xe864,0xed1c:0xed1e}
    assert high(clear)==550 and high(clear|{0x31090:-1})==543
    assert high(clear|{0x31014:-1,0xe82c:0xe83a})==409
    assert high(clear|{0x30f8e:0x30f90})==283
    assert 113+4<128 and COUNTER+84+550+4+128<SPLIT
    return dict(old=550,withoutFallback=543,noCorrection=409,settled=283)


def linked(g,start,ins,irq,*_,archive):
    """Use after zpath_retry.nominal on the same clean sources."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins,irq)
    w.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0x31464:'0x28456',0x31456:'r24, 1',0xe81a:'r18, 0x81',0x31130:'0x16, 0'})
    assert entry.linked(g,start,ins,irq,archive)['first']==196
    assert set(step_third_clock.linked(ins,irq,archive)['predecessors'])==set(map(hex,SITES))
    step_retry.ownership(ins,irq)
    timer_retire.linked(g,start,ins,irq)
    assert w.linked(g,start,ins,irq,archive=archive)['minTicks']==6002
    build = timer_phase.timer.builds.inspect(archive)
    with ZipFile(archive) as z:
        q = json.loads(z.read('task0032/irq-cpu.json'))['boards'][timer_phase.timer.m.BOARD]
    assert timer_phase.budget(build.flash[:build.text_size],ins,irq,q,archive)==58785
    zpath_retry.anchors(ins,irq)
    costs = paths(g,start,ins,irq)
    limits = {name:bound(t) for name,t in FLOORS.items()}
    assert all(row['counter']>=COUNTER for row in limits.values())
    assert 84+costs['old']+w.SKEW<min(FLOORS.values())
    return dict(counter=COUNTER,limits=limits,pulse=pulse(),short=282-5,**costs,
                conditional=True,releaseProof=False)


def curves(data):
    """Leave every other foreground row at its original Timer1 bound."""
    out = []
    for m in data['models']:
        name,tx,a = m['model']
        if a!=1:
            continue
        for tag in ('regular','conditionalZ15'):
            rows = {int(q,16):c for p,q,n,c in m[tag]['timerBounds']['byPair'] if int(p,16)==WARM}
            target = rows.keys()&set(SITES)
            extra = sorted(q for q,c in rows.items() if not c)
            assert extra==([0x1168a,0x27812] if name=='broad' else [])
            remaining = {q for q,c in rows.items() if not any(x<=2433 and y==1 for x,y in c)}
            assert remaining==target|set(extra)
            need = max(min(y for x,y in rows[q] if x<=2433) for q in target)
            assert need==FLOORS[name]-(84-tx)
            def at(t):
                return max(min(x for x,y in rows[q] if y<=t) for q in target)
            p = pulse()
            assert at(p['timerAutonomous'])<=at(p['timer'])<=2433
            assert all(any(x==1 and y<=1086 for x,y in rows[q]) for q in target-{0xe438})
            out.append(dict(model=m['model'],case=tag,need=need,requiredA=at(p['timer']),
                            autonomousA=at(p['timerAutonomous']),covered=len(target),
                            remaining=list(map(hex,extra))))
    assert len(out)==8
    return out


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,4):
        raise SystemExit('wait_level.py SOURCE 2995.zip [PROGRESS.json]')
    root,archive,*report = (Path(s).resolve() for s in sys.argv[1:])
    zpath_retry.nominal(root)
    def inspect(*args):
        print('WAIT_LEVEL',linked(*args,archive=archive),flush=True)
    w.solo_tx_phase.run(root,archive,follow=inspect)
    if report:
        data = accept.checked(report[0].read_bytes(),accept.p.sources())
        print('WARM_CURVES',curves(data),'releaseProof=False')
