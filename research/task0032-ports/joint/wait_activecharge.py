"""Charge Timer1 to its nested arbitration points, with no Timer1 period bound."""
from fractions import Fraction
from functools import partial
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_z as z
import solo_tx_retry as retry
from joint import wait_activecut as cut

RATE = 226
COSTS = ((231,740,85,82),(262,850,87,82))
PERIODS = (2470,4096,16384,640)
CARRY = (2,2,2,4)


def initial(n,costs,rate=RATE,peak=0):
    """Upper time without TX. A final Timer1 prefix may add peak cycles."""
    if type(n) is not int or n<1 or type(rate) is not int or rate<1:
        raise ValueError('Bad count or rate')
    terms = list(zip(costs,PERIODS,CARRY,strict=True))
    slope = sum(Fraction(c+rate,p) for c,p,b in terms)
    if slope>=1 or any(type(c) is not int or c<1 for c,_,_ in terms):
        raise ValueError('No initial bound')
    return int((5*n+peak+sum((c+rate)*b for c,p,b in terms))/(1-slope))


def exclude(n,costs,rate=RATE):
    """Contradiction for n consecutive foreground slots, visible UDRE, no TX."""
    t = initial(n,costs,rate)
    terms = list(zip(costs,PERIODS,CARRY,strict=True))
    steps = []
    while True:
        h = sum(b+t//p for c,p,b in terms)
        q = sum(c*(b+t//p) for c,p,b in terms)
        steps.append([t,h,q])
        if h<n:
            return steps
        # The net number of Timer1 openings m is at least four per Timer1.
        # n <= h - m + m/4. Only non-nested services cover foreground slots.
        bound = 5*n+q+rate*min(h,4*(h-n)//3)
        if bound>=t:
            raise ValueError('No contradiction')
        t = bound


def potential(h,start,end,edges,entry):
    """A checkable potential on all retained states, including cyclic regions."""
    if h[end] or any(not h[u] for u in h if u!=end):
        raise ValueError('Bad exit')
    distance = {start:entry}
    dag = nx.condensation(h)
    for i in nx.topological_sort(dag):
        part = dag.nodes[i]['members']
        for _ in range(len(part)):
            changed = False
            for u in part:
                if u not in distance:
                    continue
                for v,w in edges[u]:
                    d = distance[u]+w
                    if v not in distance or distance[v]<d:
                        distance[v] = d
                        changed |= v in part
            if not changed:
                break
        else:
            raise ValueError('Positive cycle')
    if set(distance)!=set(h) or distance[start]!=entry or any(
            distance[v]<distance[u]+w for u in h for v,w in edges[u]):
        raise ValueError('Incomplete potential')
    return distance[end],max(distance.values())


ARM = 0x2ee72


def proof(h,start,end,blocked,cost,rate):
    if end not in blocked:
        raise ValueError('Expected masked RETI')
    def gain(u):
        return int(u[0]==ARM)-int(u not in blocked)
    count = {u:[(v,gain(u)) for v in h[u]] for u in h}
    least = -potential(h,start,end,count,0)[0]
    edges = {u:[(v,cost(u,v)+rate*gain(u)+262*(u[0]==ARM)) for v in h[u]] for u in h}
    total,peak = potential(h,start,end,edges,8)
    excess = total+5
    if least<4 or excess>0:
        raise ValueError((least,excess))
    return dict(states=len(h),minOpen=least,excess=excess,peak=peak,armSites=sum(u[0]==ARM for u in h))


def linked(g,start,ins,irq,*args):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    mask = irq['admission_blocked_states'](g,ins)
    end, = (u for u in g if not g[u])
    assert len(g)==38254 and ins[end[0]][1]=='reti' and irq['cost']('reti')==5
    cut.active.anchors(ins,irq)
    op = partial(cut.active.top.late.op,ins)
    assert op(ARM)==('sts','0x006e, r19') and ARM==z.adc.ARM
    assert op(0xe884)==('breq','.+40') and irq['target'](ins[0xe884][2])==0xe8ae
    assert op(0xe87e)==('lds','r24, 0x0aa2')
    assert op(0xebec)==('lds','r24, 0x168f') and op(0xebf0)==('cpse','r24, r1')
    # Reuse the slot, nested-writer, zero-return and 512-return checks.
    z.nested(ins,irq)
    first, = (u for u in g if u[0]==z.adc.OPEN)
    moving = nx.subgraph_view(g,filter_edge=lambda u,v:z.adc.MOVING.get(u[0],v[0])==v[0])
    h = moving.subgraph(nx.descendants(moving,first)|{first}).copy()
    assert z.check_slot(h,first,ins,irq,{u for u in h if u[0] in z.RETRY})[0]==z.TEST
    assert retry.bounds(g,start,ins,irq)[0]['all']==(388,386,388)
    assert [op(pc) for pc in (0x30f90,0x30f92,0x30f94,0xe82c)]==[
        ('ldi','r22, 0x00'),('ldi','r23, 0x00'),('movw','r24, r22'),('breq','.+12')]
    regular = cut.active.NORMAL | {0xe884:0xe8ae,0xe8b2:0xe8b6,0xe8b6:0xe8ba,
                                    0xe8c0:0xe8c2,0xecec:0xecf0,0xecf4:0xecf8}
    active = regular | {0xebea:0xebec,0xebf0:0xebf2,0x313d8:0x313da}
    assert all(active.get(k)==v for k,v in z.adc.MOVING.items() if k!=0xe888)
    assert 0xe888 not in {u[0] for u in nx.descendants(
        nx.subgraph_view(g,filter_edge=lambda u,v:active.get(u[0],v[0])==v[0]),start)}
    def solve(rules,omit=()):
        view = nx.subgraph_view(g,filter_node=lambda u:u[0] not in omit,
                                filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
        nodes = (nx.descendants(view,start)|{start}) & (nx.ancestors(view,end)|{end})
        return proof(view.subgraph(nodes).copy(),start,end,mask,cost,RATE)
    # These are supersets of the four classes. A class-specific implication
    # never removes a path in any other class.
    return dict(null=solve(regular|{0xebea:0xec0e}),
                ordinary=solve(active,z.RETRY|{retry.E}),
                eRetry=solve(active|{0xe8f4:0xe8f8}),
                zRetry=solve(active|{z.TEST:0x30f90,0xe82c:0xe83a}))


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    rows = []
    def visit(*args):
        rows.append(linked(*args))
    cut.resume.d.solo_tx_phase.run(root,archive,follow=visit)
    report, = rows
    peak = max(row['peak'] for row in report.values())
    assert peak==314
    return dict(timer1=report,rate=RATE,tailBy=[initial(98,c,peak=peak)+46 for c in COSTS],
                windows={n:[exclude(n,c) for c in COSTS] for n in (98,700,1800)},
                conditional=True,runHistory=False,physicalAcceptance=False)


if __name__=='__main__':
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True,separators=(',',':')))
