"""X44 #2995. Second waiting byte at the only ADC publication in the ASCII prelude."""
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtimeline as t

w,b = t.w,t.b
FG = b.front.CURVES['noHeater']
FALLBACK,EDGE = 0x31090,0x311e8


def suffix(g,ins,irq):
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    def node(pc):
        u, = (u for u in g if u[0]==pc)
        return u
    def omit(pc):
        graph = nx.restricted_view(g,[node(pc)],[])
        use = (nx.descendants(graph,w.START)|{w.START})&(nx.ancestors(graph,w.END)|{w.END})
        return w.curves(graph.subgraph(use).copy(),op,cost)
    assert {u[0] for u in g.pred[node(FALLBACK)]}=={0x31076,0x3108c}
    assert [op(pc) for pc in (EDGE,0x31008,0x31010,0x31076,0x3108c)]==[
        ('sbi','0x11, 3'),('lds','r12, 0x0084'),('sbic','0x16, 1'),
        ('breq','.+24'),('brge','.+2')]
    # On a path from STEP to the deadline sample, the stored phase
    # follows the edge. No other compare credit intervenes.
    span = nx.descendants(g,node(EDGE))&nx.ancestors(g,node(0x31008))
    assert node(0x3121c) in span and node(0x31248) in span
    assert {u[0] for u in span if op(u[0])[0] in ('sei','cli')}=={0xe7ee,0xe7f6,0xe802}
    assert not any(op(u[0])[0]=='out' and op(u[0])[1].startswith('0x3f,') for u in span)
    assert [op(p)[0] for p in range(0xe7ee,0xe7f8,2)]==['sei','nop','nop','nop','cli']
    assert not {0xe61e,0xe6a4,0xe6c2}&{u[0] for u in span}
    full = w.curves(g,op,cost)
    assert full['full']==1153 and full['ret'][3]==932
    # Conservative price even for a non-quiet Timer0 service.
    age = full['full']+3*1567
    assert age==5854<min(t.epoch.cadence.cadence())==6002
    no_pulse,no_fallback = omit(EDGE),omit(FALLBACK)
    assert (no_pulse['ret'][3],no_fallback['ret'][3])==(818,925)
    not_due = omit(0x3119e)
    assert {u[0] for u in g.pred[node(0x3119e)]}=={0x3119a}
    assert [op(pc) for pc in (0x3119a,0x3119e)]==[('brcc','.+2'),('ldi','r24, 0x01')]
    assert not_due['old'][0]==253 and 73+253<337
    return dict(age=age,noPulse=no_pulse['ret'][3],noFallback=no_fallback['ret'][3],
                beforeDue=not_due['old'][0])


def modes(m,tail,services,origin,ret,fg=FG,fresh=True):
    """Price a cut already busy up to the second waiting byte's selection."""
    if type(m) is not int or not 1<=m<=3 or len(ret)<=m:
        raise ValueError('Expected one to three competing services')
    add = origin+tail+services+t.READ-t.STEP
    rows = [b.OLD[m]+add]
    for h in range(m+1):
        rows.append(add+ret[h]+max(fg[j]+(b.FRESH[m-h-j] if fresh else 0)
                                   for j in range(m-h+1)))
    return rows


def results(ret3):
    ret = (*b.RET[:3],ret3)
    jobs = [t.carry.flags(k,2,True) for k in (55,56,57)]
    assert jobs==[[(977,80),(1041,517)],[(337,80),(401,517)],[(-303,80),(-239,517)]]
    assert [r['n'] for r in b.poll.calendar(58)['b'] if r['flag']==57*t.STEP-239]==[25472]
    cost = sum(c for _,c in jobs[2])+t.RX
    # At 57 the earliest competing service (first RX selection) cannot
    # precede +607. No counted slot can be occupied in the old Timer1.
    first = t.carry.case(55,2,fg=FG)[0]
    assert first==1279
    # At 58 distinguish h=3, and keep both possibilities for a pulse.
    center = modes(3,73,cost,0,ret)
    short = modes(3,73,cost,0,(*ret[:3],604))
    # At 59 at most one remaining timer can use a slot if either has
    # already finished. Otherwise both were still due from the overflow.
    done = modes(2,73,517+t.RX,0,ret)
    both = modes(3,t.RX,cost,-303,ret)
    return dict(at57=first,at58=center,at58NoResume=max(short),
                at59AtMostOne=max(done),at59Both=both)


def run(root,archive):
    if not __debug__:
        raise ValueError('Assertions required')
    with redirect_stdout(sys.stderr),patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
        build = w.fault.builds.inspect(archive)
        code = build.flash[:build.text_size]
        t.epoch.paths(code,ins,irq)
        h,_ = w.work.phase.irq_graph(code,17)
        origin = w.bound(h,ins,irq,w.ORIGIN)
        b.bind(dict(admission=8,reti=5,prefix=1943,origin=origin))
        paths = suffix(w.restrict(h,w.ORIGIN,'resume'),ins,irq)
    claim = results(max(paths['noFallback'],paths['noPulse']))
    assert claim['at59AtMostOne']==1184 and max(claim['at59Both'])==1278
    assert max(claim['at58'][:-1])==claim['at58NoResume']==1279
    assert claim['at58'][-1]==1572 and paths['beforeDue']+73<337
    return dict(**claim,paths=paths,conditional=True,requiresNoHeater=True,
                earlierRxLossExcluded=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXADC',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
