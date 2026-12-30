"""X44 #2995. Intersect the uninterrupted RX bound with idle Timer1 flag times."""
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwarm as w, wait_rxcarry as carry, wait_rxepoch as epoch

b = carry.b
STEP,READ,RX = b.BYTE,b.READ,b.RX
LIMIT = b.poll.LIMIT
PERIOD,START = 3001,-12
OPEN = (0xe7a4,0xe7a6,0xe7a8,0xec12,0xec14,0xec1e,0xec20,0xec22,0xec24,0xec26)


def graph(root,archive):
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    w.anchors(ins)
    build = w.fault.builds.inspect(archive)
    h,_ = w.work.phase.irq_graph(build.flash[:build.text_size],17)
    idle = w.restrict(h,w.ORIGIN,'idle')
    assert op(0x311e8)==('sbi','0x11, 3')
    view = nx.subgraph_view(idle,filter_node=lambda u:u[0]!=0x311e8)
    g = view.subgraph((nx.descendants(view,w.START)|{w.START})&
                      (nx.ancestors(view,w.END)|{w.END})).copy()
    order = list(nx.topological_sort(g))
    # I was clear on entry. The sole OUT restores its stacked entry value.
    writes = {u[0] for u in g if op(u[0])[0]=='out' and op(u[0])[1].startswith('0x3f,')}
    assert writes=={0xe69c}
    assert [op(pc) for pc in (0xe5be,0xe5c0,0xe69a,0xe69c)]==[
        ('in','r0, 0x3f'),('push','r0'),('pop','r0'),('out','0x3f, r0')]
    opened = w.guaranteed(g,order,op)
    # Check upper as well as lower bound at every join. Exclude the
    # instruction immediately following SEI on each incoming edge.
    on,possible = {},set()
    for u in order:
        if any(on[p] and op(p[0])[0]!='sei' for p in g.pred[u]):
            possible.add(u)
        name = op(u[0])[0]
        on[u] = name=='sei' or (name!='cli' and any(on[p] for p in g.pred[u]))
    assert possible==opened and tuple(u[0] for u in order if u in opened)==OPEN
    curve = w.curves(g,op,cost)
    assert curve['minimum']==len(opened)==10 and curve['full']==1118
    times = []
    for extremum in (min,max):
        d = {w.START:w.ADMIT}
        for u in order[1:]:
            d[u] = extremum(d[p]+cost(p,u) for p in g.pred[u])
        times.append([d[u] for u in order if u in opened])
    assert times==[[126,127,128,186,187,241,242,243,244,245],
                   [170,171,172,233,234,513,514,515,516,517]]
    assert curve['ret'][:3]==[601,602,603] and curve['old'][:3]==[279,280,341]
    # At the verified epochs there is no skip, fault, scan or new
    # compare pending. Ten positive steps are still outstanding.
    assert [op(pc) for pc in (0xe62c,0x310b0,0x310b4,0x310b8,0x310bc,0x310f0,0x31130)]==[
        ('breq','.+118'),('lds','r24, 0x0aa2'),('cpse','r24, r1'),('lds','r24, 0x0486'),
        ('cpse','r24, r1'),('brne','.+54'),('sbic','0x16, 1')]
    gates = {0xe62c:0xe6a4,0x310b4:0x310b8,0x310bc:0x310c0,0x310f0:0x31128,
             0x31130:0x31134,0x3119a:0x3119c}
    assert gates.items()<={(u[0],v[0]) for u,v in g.edges}
    tight = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    eighth, = (u for u in opened if u[0]==OPEN[7])
    low = w.ADMIT+nx.shortest_path_length(tight,w.START,eighth,weight='weight')
    assert low==378
    return dict(times=times,full=curve['full'],ret=curve['ret'][:3],old=curve['old'][:3],
                pendingEighth=low)


def wall():
    # Earlier flags must precede an already read byte before the current
    # Timer1 flag. One initial service and ten nested slots suffice.
    past = STEP+LIMIT
    front = b.front.bound(0,'bedOff')
    extra = max(b.poll.QUIET[:2])-RX
    last = 517+front+10*RX+extra
    end = 1118+front+11*RX+extra
    assert (past,last,end)==(1919,1984,2667)
    assert past+last<b.poll.GRID<b.poll.WRAP
    assert end<2870<PERIOD
    calendar = b.poll.calendar(63)
    assert all(r['quiet']<=355 for r in calendar['b'] if r['flag']<=START+10*PERIOD+last)
    assert all(r['cycles']<=RX for r in calendar['o'])
    return dict(lookback=past,last=last,reti=end)


def crossing(age,jobs,early,fg=b.BED):
    """First RX after the old RETI. Price to selection, before the UDR read."""
    m = len(jobs)
    assert 0<=m<=2
    from_byte = 73+b.RET[m]+fg[m]
    from_flag = 1118+11*RX+6+fg[m+1]+sum(max(0,c-RX) for _,c in early)-age
    price = min(from_byte,from_flag)+sum(c for _,c in jobs)
    if age+price>=PERIOD:
        price += b.FRESH[m]
    return price


def first(k,fg=b.BED):
    """Test only the active old-timer branch. Other starts are covered separately."""
    if type(k) is not int or not 0<=k<52:
        raise ValueError('Outside the first eleven idle periods')
    s = k*STEP
    age = (s-START)%PERIOD
    flag = s-age
    cal = b.poll.calendar(k)
    charges = sorted((r['flag']-s,r['quiet' if kind=='b' else 'cycles'])
                     for kind in ('b','o') for r in cal[kind]
                     if flag-1919<=r['flag']<=s+LIMIT-READ)
    early = [(t,c) for t,c in charges if t < -STEP]
    jobs = [(t,c) for t,c in charges if t >= -STEP]
    assert len(jobs)<=2 and all(c<=355 for _,c in early)
    # The upper bound within the old timer is independent of whether
    # all timer jobs can be selected before its return.
    inside = 73+341+sum(c for _,c in jobs)
    assert inside+READ<=LIMIT
    if age<378 or age>2667:
        return inside+READ
    active = []
    for t,c in jobs:
        if t>crossing(age,active,early,fg):
            break
        active.append((t,c))
    after = crossing(age,active,early,fg)
    prior = [t for t,c in jobs if t<0]
    if prior and age+LIMIT-READ<PERIOD and min(prior)>=-age:
        # Either all older Timer0 work has finished or one such flag
        # kept the processor occupied from before this byte. There can
        # be only one Timer1 in that interval.
        future = [(t,c) for t,c in jobs if t>=0]
        clear = crossing(age,future,early+[(t,c) for t,c in jobs if t<0],fg)
        m = len(jobs)
        carry_in = max(prior)+RX+6+fg[m+1]+b.RET[m]+sum(c for _,c in jobs)
        after = min(after,max(clear,carry_in))
    return max(inside,after)+READ


def profile(end,fg=b.BED):
    if end not in (6,11):
        raise ValueError('Expected six or eleven periods')
    until = START+end*PERIOD
    assert all(not row['open'] for row in b.check()['noPriorTimer'])
    base = carry.profile()
    unresolved = []
    for n,row in enumerate(base,1):
        keep = []
        for pos in row['open']:
            k = pos-n
            if k*STEP>=until or (first(k,fg)>LIMIT if n==1 else
                                  carry.case(k,n,fg=fg,resume=False)[0]>LIMIT):
                keep.append(pos)
        unresolved.append(keep)
    return unresolved


def run(root,archive,sources,traces):
    if not __debug__:
        raise ValueError('Assertions required')
    with redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()):
        result = epoch.run(root,archive,sources,traces)
    record = ('WAIT_RXEPOCH '+json.dumps(result,sort_keys=True)+'\n').encode()
    assert sha256(record).hexdigest()=='6d457729a94422f65bd0793b30f88396ea0b8e63cc32f3ccda0e53b5d8e8885f'
    with redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()):
        prices = graph(root,archive)
    budget = wall()
    assert result['flags']==[START+PERIOD*i for i in range(12)]
    assert result['prePublication']==result['flags'][:7]
    assert result['responseAssumed']==budget['reti']
    assert result['flags'][-2]+budget['reti']<result['edgeFloor']
    a,z = profile(6),profile(11)
    assert a==[[12,30,31,32,37,38,43,44,45,50,51,56,57,58,63,64],[33,57,58,59]]
    assert z==[[12,31,44,45,50,56,57,58,63,64],[57,58,59]]
    return dict(archive=result['archive'],timer=prices,wall=budget,flags=result['flags'],
                six=a,elevenIfIdle=z,conditional=True,releaseProof=False,
                earlierRxLossExcluded=False,serverProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXTIMELINE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
