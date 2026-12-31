"""X44 #2995. Conditional N253 and first +X edge from the first warm-up flag."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkwarm as p, wait_rxfirstx as x, wait_rxnextfg as fg

w,v=p.arm.w,p.v
WAITS=(31203000,31215500)


def edge(archive,root):
    """Stop at the first positive X SBI. No flag is needed from inside the step."""
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_=w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    x.anchors(ins)
    build=w.fault.builds.inspect(archive)
    graph,_=w.work.phase.irq_graph(build.flash[:build.text_size],17)
    rules=x.gates(True,True)|{0x2d5be:0x2d5c2}
    view=nx.subgraph_view(graph,filter_edge=lambda u,v:u[0]!=0x2d65e and rules.get(u[0],v[0])==v[0])
    g=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    stop,=(u for u in g if not g[u])
    assert stop[0]==0x2d65e and nx.is_directed_acyclic_graph(g)
    assert not {0x2ee72,0x2ee88,0x311e8,0x3127a,0x31480,0x2d236}&{u[0] for u in g}
    for pc in (0x31490,0x2d244,0x2d45a,0x2ee0c,0x2d494,0x2d5c2):
        node,=(u for u in g if u[0]==pc)
        assert not nx.has_path(nx.restricted_view(g,[node],[]),w.START,stop)
    cost=partial(edge_cycles,ins,irq['cost'],irq['target'])
    nx.set_edge_attributes(g,{(u,z):cost(u,z) for u,z in g.edges},'weight')
    low=8+nx.shortest_path_length(g,w.START,stop,weight='weight')
    high=8+nx.dag_longest_path_length(g)+2
    return dict(nodes=len(g),minimum=low,maximum=high,wall=751+p.prefix.s.wall(high,9000))


def timing(wait,credit,prior,first,activationWall,carry):
    """The first actual retirement is given, all later T1 dates follow."""
    active=p.prior.funded(wait,751)
    step=active+47339
    end=first+21*v.FRAME+p.TAIL
    if (not WAITS[0]<=wait<=WAITS[1] or credit>=wait+300003 or prior>=active
            or first-v.FRAME<=active+activationWall+carry or end>=step):
        raise ValueError('Different first wait, late publication or overlapping reception')
    return dict(wait=wait,active=active,step=step,through=end,margin=step-end,
                firstRange=[active+activationWall+carry+v.FRAME+1,step-1-21*v.FRAME-p.TAIL])


def envelope(credit,prior,first,activation,dates,clock):
    """Cover every integer wait and every allowed N253 start without a Cartesian scan."""
    # The window translates by one cycle per cycle of wait. Check
    # both endpoints against the same credit, previous tail and train.
    windows=[timing(wait,credit,prior,first,activation,max(clock['compb'],clock['overflow']))
             for wait in WAITS]
    (lo,a),(b,hi)=[r['firstRange'] for r in windows]
    assert lo<=b<=first<=a<=hi and hi-a==b-lo==WAITS[1]-WAITS[0]
    # The list of eligible flags only changes at entry and one cycle
    # after the inclusive carry limit. Translate each event to byte 0.
    starts={lo,hi}
    for seq,key in zip(dates,('compb','overflow'),strict=True):
        for _,flag,_ in seq:
            if flag+clock[key]<lo or flag>hi+21*v.FRAME+p.TAIL:
                continue
            for i in range(22):
                for k in range(min(3,22-i)):
                    for t in (flag-p.rank.prev.rank(k)+v.READ,flag+clock[key]+1):
                        start=t-i*v.FRAME
                        if lo<=start<=hi:
                            starts.add(start)
    prices=[p.prefix.reads(t,22,dates,clock)['byRun'] for t in sorted(starts)]
    return dict(wait=WAITS,union=[lo,hi],common=[b,a],perWait=a-lo+1,
                changes=len(starts),byRun=list(map(max,zip(*prices))))


def report(root,directory,traces,base,cost):
    from joint import wait_arrival
    wait_arrival.anchors(w.job.sense.sources(root))
    # The published queue head remains unblocked during later lookahead.
    for name,pin in [('MotionPlanner.cpp','f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf'),
                     ('Motion.h','d487ec07e984306e8fead30486e4a54c1702e4ba82cef26d715af7b2f18b3c00')]:
        assert sha256((root/'Repetier'/name).read_bytes()).hexdigest()==pin
    row,raw=p.entry(directory)
    assert raw[0x277]==row['samples']==1 and not row['ticks']
    assert raw[0xa42:0xa46]==bytes.fromhex('ff000100') and raw[0x7da:0x7e2]==bytes(8)
    assert int.from_bytes(raw[0x6b1:0x6b5],'little')==35047
    data=v.host.actual.load(traces/'pause-500.json',v.host.actual.PINS[500][0])
    assert p.prior.quiet.commands(238,16,data)==5326
    ends=[t-v.C for t,b in data['received'][4974:5326]]
    prior=p.schedule(ends[:330])
    first=ends[330]
    assert ends[330:]==[first+640*i for i in range(22)]
    date,a,b,pc=next(r for r in data['depths'] if r[0]>v.C+row['at'] and r[2]<r[1])
    assert a>=4 and b==a-1 and pc==0x28484
    wait,=(f-v.C for f,s,e in data['rows']['17'] if s<=date<e)
    checks=base['checks']
    assert base['timing']['lag']==751 and checks['planner']['top']==47338
    motion=p.motion(wait,751,checks,47338)
    stop=motion['firstStep']+cost['wall']
    last=p.motion(WAITS[1],751,checks,47338)['firstStep']+cost['wall']
    assert last+p.rank.grid.t.B_MAX<min(base['guards']) and last<row['wrap']+p.rank.grid.t.poll.T3
    dates=p.rank.grid.calendar(row['at'],last)
    b,o=dates
    assert [i for i,f,c in b if i%391 in (0,196)]==[34604]
    assert [i for i,f,c in b if i%125 in (0,62)]==[34500,34562]
    assert max(c for _,_,c in b)<=496 and max(c for _,_,c in o)<=80 and len(o)<=32
    front=[t+6 for t in fg.CURVE]
    assert front==[225,227,229,231,233,235,239]
    paths=base['paths']['paths']|{k:checks[k] for k in ('activate','blocked')}
    clock=p.prefix.service(paths,front,*dates)
    credit=ends[7*22]
    ack,=(t-v.C for n,t in data['acknowledgements'] if n==240)
    assert row['at']<ack<=credit-v.FRAME
    window=timing(wait,credit,prior,first,motion['activationWall'],max(clock['compb'],clock['overflow']))
    assert window['step']==motion['firstStep']
    rx=p.prefix.reads(first,22,dates,clock|dict(wide=front))
    allStarts=envelope(credit,prior,first,motion['activationWall'],dates,clock|dict(wide=front))
    observed=p.prefix.observe(traces,first,22,rx['byRun'],5304)
    rise,axis,direction,*_=next(r for r in data['pulses'] if r[0]>row['at']+v.C and r[3])
    assert axis==0 and direction and window['step']+cost['minimum']<=rise-v.C<=stop
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,cut=row['at'],ack240=ack,credit=credit,prior=prior,first=first,feature=p.END+1,
                clock=clock,window=window,activationWall=motion['activationWall'],rx=rx,
                edge=cost,latest=stop,envelope=allStarts,latestAll=last,observed=observed|dict(rise=rise-v.C))


def run(root,archive,directory,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    base=p.run(root,archive,directory)
    return report(root,directory,traces,base,edge(archive,root))


if __name__=='__main__':
    print('WAIT_RXFORK253',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
