"""X44 #2995. Origins of a pending stepperWait after the idle grid."""
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxadc as adc, wait_rxarm as arm, wait_activeblock as block

t,w = adc.t,adc.w
F11,FIRST,S = 32999,34834,56*640
DUE,EDGE = 0x3119e,0x311e8


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x311ac,'call 0x1fdfa','cpse r24, r1','rjmp .-194')
    row(0x310f2,'ldi r24, 0x0f','sts 0x020d, r24','rjmp .+26')
    row(0x31128,'lds r24, 0x0084','lds r25, 0x0085','sbic 0x16, 1')
    row(0xe7ee,'sei ','nop ','nop ','nop ','cli ','ldi r18, 0x01',
        'sub r12, r18','sbc r13, r1','sbc r14, r1','sbc r15, r1','cli ','call 0x30f4e')
    row(0x29f12,'lds r24, 0x00c1','andi r24, 0xdf','sts 0x00c1, r24')
    row(0x29f3c,'sts 0x00c6, r25')
    row(0x30f4a,'ldi r25, 0x01','rjmp .-12')
    row(0x30f42,'mov r24, r25','ret ')
    row(0xe7dc,'call 0x30f0a','and r24, r24','breq .+10')


def linked(root,archive):
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    t.epoch.paths(code,ins,irq)
    arm.anchors(ins)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x311b2:'.-192',0x31128:'r24, 0x0085',
                                         0xe7f8:'r18, 0x00',0x29f16:'r24, 0xff'})
    img = block.tx.w.cold_boot.linked.Image(archive,block.tx.w.image.BOARD)
    block.linked(img,ins,irq,g,r,c)
    for charge in (61,74):
        cpu = block.tx.Nested(img)
        cpu.run_case('negative',charge)
        block.tx.verify_tx(cpu,ins,irq,edge_cycles)
        assert bool(cpu.writes_tx)==(charge==74)
    assert block.tx.FRAME==640
    h,_ = w.work.phase.irq_graph(code,17)
    return {key:measure(w.restrict(h,w.ORIGIN,key),op,cost,key) for key in w.CASES}


def measure(graph,op,cost,key):
    order = list(nx.topological_sort(graph))
    openings = w.guaranteed(graph,order,op)
    enabled,possible = {},set()
    for u in order:
        if any(enabled[p] and op(p[0])[0]!='sei' for p in graph.pred[u]):
            possible.add(u)
        name = op(u[0])[0]
        enabled[u] = name=='sei' or (name!='cli' and any(enabled[p] for p in graph.pred[u]))
    writes = {u[0] for u in order if op(u[0])[0]=='out' and op(u[0])[1].startswith('0x3f,')}
    assert writes=={0xe69c},(key,writes)
    def node(pc):
        u, = (u for u in graph if u[0]==pc)
        return u
    def longest(start,end,charge='weight'):
        span = (nx.descendants(graph,start)|{start})&(nx.ancestors(graph,end)|{end})
        assert {start,end}<=span
        return nx.dag_longest_path_length(graph.subgraph(span),weight=charge)
    curve = w.curves(graph,op,cost)
    nx.set_edge_attributes(graph,{(u,v):int(v in possible) for u,v in graph.edges},'slots')
    slots = longest(w.START,w.END,'slots')
    probe = 0xe8fa if key=='retry' else 0xe83c
    head = 8+longest(w.START,node(0xe792))+2
    tail = longest(node(probe),w.END)+5
    assert head<=202 and tail<=115 and slots<=36 and curve['full']<=1356,(key,head,tail,slots)
    assert not (nx.descendants(graph,node(probe))|{node(probe)})&possible
    span = nx.descendants(graph,node(EDGE))&nx.ancestors(graph,node(0x3121c))
    assert not span&possible and longest(node(EDGE),node(0x3121c))==27
    assert {u[0] for u in graph[node(0x311b2)]}=={0x310f2}
    assert w.END not in nx.descendants(nx.restricted_view(graph,[node(0x310f4)],[]),node(0x311b2))
    if key=='idle':
        assert possible==openings and slots==10
        assert longest(w.START,node(0x31128),'slots')==5
        assert 8+longest(w.START,node(0x31128))<451
        no_due = nx.restricted_view(graph,[node(DUE)],[])
        prior = nx.ancestors(no_due,node(probe))|{node(probe)}
        assert 8+nx.dag_longest_path_length(no_due.subgraph(prior))==937
    return [head,slots,tail]


def windows(level,missed):
    if (type(level) is not int or not 12<=level<=15 or type(missed) is not int
            or not 0<=missed<8):
        raise ValueError('Expected third correction and three earlier periods')
    periods = (114632881-114631196,114635882-114632881,114638883-114635882)
    assert periods==(1685,3001,3001)
    lost = sum(v for i,v in enumerate(periods) if missed&(1<<i))
    nominal = FIRST+(level-12)*t.PERIOD+lost
    return nominal+1,nominal+1+27+4


def floors():
    assert t.START+11*t.PERIOD==F11
    third = t.epoch.RISES[-1]-t.epoch.START
    low = t.epoch.state(3)
    assert (third,low)==(-7180,12)
    assert third+(low+2)*t.PERIOD==FIRST
    candidates = [windows(level,missed) for level in range(12,16) for missed in range(8)]
    assert [pair for pair in candidates if pair[0]<=S]==[(34835,34866)]
    latest = candidates[0][1]
    assert t.epoch.cadence.level_floor(10,15)==15
    assert 493+214+202<FIRST-F11
    assert 214+493+1356+36*493+160<61000
    assert latest==34866 and third+15*t.PERIOD>S+433+73
    assert F11+3001>S and FIRST-F11==1835
    assert FIRST+6002>S+1919 and third+17*t.PERIOD>S+1919
    return latest


def run(root,archive):
    if not __debug__:
        raise ValueError('Active assertions required')
    with redirect_stdout(sys.stderr):
        checks = linked(root,archive)
    return dict(build=2995,paths=checks,idle=F11,first=FIRST,unclampedBy=floors(),
                guard=133,probe=937,serial=[61,74,640],conditional=True,
                earlierRxLossExcluded=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXORIGIN',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
