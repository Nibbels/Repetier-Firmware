"""X44 #2995. Account for the previous A and B before a ready TX.
Extends txready. The active branch needs the full I=36 autonomous
booking, no shorter residual and the same Timer0/3 continuity.
"""
from functools import partial
from unittest.mock import patch

import networkx as nx

import solo_auto_frontier as front
import solo_auto_heat as heat
import solo_tx_final_arm as arm
import solo_tx_retry_age as age
from joint import txready

retry = age.retry
STEP = retry.STEP
GRANT, STOP = 0xe438, 0x27812


def history(ins, irq, g, start):
    """First A cannot be reprogrammed between its RETI and the TX window."""
    view = nx.subgraph_view(g,filter_edge=lambda u,v:
                            retry.slots.axes.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    node = partial(retry.retire.node,h)
    first,step = map(node,(txready.ENTRY,STEP))
    controls = {u for u in h if u[0] in (0x2ee10,0x2ee6a,0x2ee6e,0x2ee72)}
    assert len(controls)==52 and not controls & nx.ancestors(h,step)
    distance = nx.multi_source_dijkstra_path_length(
        h.reverse(copy=False),controls,weight=lambda v,u,_:int(v not in blocked))
    assert distance[start]>=34 and (step not in distance or distance[step]>=7)
    assert {pc for pc in ins if arm.idle.operation(ins,pc)[0]=='out' and
            arm.idle.operation(ins,pc)[1].split(',')[0]=='0x27'} == {0xd996,0x2ee6a}
    assert nx.has_path(h,first,step)
    # The pulse and direction arms read TCNT0 before the shared OUT.
    # A full wait word (36 or 40) uses the same suffix and one clock less.
    pulse,direction = arm.clocks(ins,irq)
    def duration(start):
        return sum(irq['cost'](ins[p][1]) for p in range(start,start+6,2))
    assert [arm.idle.operation(ins,p) for p in (0xd990,0xd992,0xd994)]==[
        ('in','r24, 0x26'),('subi','r24, 0xff'),('add','r24, r20')]
    tail = 48-duration(0xda80)+duration(0xd990)
    wait = min((n+1)*64+t-tail for n in (36,40) for t in range(1,65))
    assert (tail,pulse,direction,wait)==(47,2321,2577,2322)
    return min(pulse,direction,wait)


def flag_tail(g,start,ins,irq):
    """Even a long retry after an already visible OCF1A sets both flags."""
    from pwm_sample_state import edge_cycles
    masked = irq['admission_blocked_states'](g,ins)
    origin = retry.retire.node(g,retry.FLAG)
    # Same linked zero correction as solo_tx_retry.bounds. A set OCF1A
    # cannot disappear before either test, including on the short branch.
    forced = {retry.slots.slots.z.TEST:0x30f90,0xe82c:0xe83a,
              0xe916:0xe91a,0xe920:0xe924,0xe858:0xe85c,0xe862:0xe866}
    h = nx.subgraph_view(g,filter_edge=lambda u,v:forced.get(u[0],v[0])==v[0])
    tail = nx.DiGraph(h.subgraph(nx.descendants(h,origin)|{origin}))
    assert set(tail)<=masked and nx.is_directed_acyclic_graph(tail)
    end, = (u for u in tail if not tail[u])
    assert end[0]==0xe6a2 and ins[end[0]][1]=='reti'
    for u,v in tail.edges:
        tail[u][v]['ticks'] = edge_cycles(ins,irq['cost'],irq['target'],u,v)
    # The 52-cycle prefix is checked independently in retry.bounds.
    ticks = 52+nx.dag_longest_path_length(tail,weight='ticks')+5
    assert ticks == 364
    return ticks


def prepare(g,start,ins,irq,*extra):
    txready.prefix(g,start,ins,irq,*extra)
    separation = history(ins,irq,g,start)
    costs,_ = retry.bounds(g,start,ins,irq)
    _,_,(debt,_) = age.bounds(g,start,ins,irq)
    assert debt==2487 and 512+debt==2999
    # AGE short if stored age >= -2487. FLAG is independent of that test.
    stop = max(flag_tail(g,start,ins,irq),*costs['short'],*costs['E'])
    assert stop==364 and max(costs['sticky'])==386
    return separation,stop


def previous(pulse):
    """Two remaining selections before STEP after the A at e7a4."""
    caps,plain = heat.PROOF['heat']
    assert caps[GRANT][0]==392 and plain==(584,695,653,653)
    assert pulse==2321 and txready.PRIOR[STEP]==3
    # With both B and O serviced, the grid allows only OC0B=0.
    # Otherwise budget one R alongside B or O, or two R.
    def delay(b):
        return 177+max(b[0]+87,max(b)+82,87+82,2*82)
    fast,full = delay(plain),delay((739,850,808,808))
    assert (fast,full)==(954,1109)
    # Same Timer3 ownership as solo_tx_heat_shared. Include pre-TX
    # from the opening, TX through the last selection and all postwork.
    assert 233+full+2560+1567+691 < 2*4096
    assert 691+12501*256+2*4096 < 65536*256
    return pulse-fast,pulse-full


def check(case,split,proof):
    name,tx,first,pairs = case[:4]
    assert first==1 and tx in (74,84)
    early,late = previous(proof[0])
    assert (early,late)==(1367,1212)
    key = STEP,GRANT
    assert case[10][STEP]=={0:386}
    # Without a previous synchronization, retain BOTH original heater
    # alternatives. With one already charged, the 392 cap is mandatory
    # and later B keeps its full price.
    alternatives = list(heat.variants(case,key))
    assert len(alternatives)==2 and alternatives[1][0][4][GRANT][0]==392
    required = []
    for branch,limit in alternatives:
        data = front.rectangles(branch,key,split,verify=True,limit=limit)
        assert data
        need = max(a for a,t in data)+1
        assert front.covered(data,need,1) and not front.covered(data,need-1,1)
        required.append(need)
    assert required == [(1343 if name=='broad' else 1326)-(84-tx),1114-(84-tx)]
    assert max(required)<=early and required[1]<=late
    # Neither the A age alone nor ignoring the coupling suffices.
    assert txready.EARLIEST[STEP]<required[0] and late<required[0]
    result = dict(previousA=[early,late],requiredA=required,withoutAgeBound=[],
                  ifAgeAtLeastMinus2487=[],releaseProof=False)
    if name=='broad':
        key = STEP,STOP
        assert pairs[key]==front.chain.COMMON
        def trial(n):
            test = (*case[:10],{STEP:{0:n}},*case[11:])
            # Do not keep joint retry savings after replacing its tail.
            with patch.object(front.cost,'transition',lambda *_:None):
                return heat.rectangles(test,key,split,verify=True)
        assert not trial(proof[1]) and not trial(451-tx) and trial(452-tx)
        assert trial(386)[front.LIMIT,front.LIMIT]==front.chain.COMMON
        result.update(withoutAgeBound=[[hex(STEP),hex(STOP)]],oldTail=proof[1],
                      allowedTail=451-tx)
    return result
