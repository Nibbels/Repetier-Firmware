"""X44 #2995. First grant of N15. Use only state up to the host cut C."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxhandoff as h, wait_rxtick as tick, wait_rxgrant as grant
from joint import wait_activesettled as settled, zqueue_entry as entry

w,host,rx = h.w,h.host,h.rx
poll,FRAME,READ,RX = rx.poll,h.FRAME,rx.READ,rx.RX
FIRST,C,COUNT = h.FIRST,120474342,22
END = FIRST+(COUNT-1)*FRAME+poll.LIMIT
B,O = 26887,7350
BP,OP = 730,666
FG = h.front.CURVES['noHeater']
ZERO = {0x310f0:0x310f2,0xec84:0xec86,0x30f8e:0x30f90}


def seed(data,t5):
    """No later reads, selections, publications or observed packet times."""
    first,_,_,m,at = data['states'][:5]
    assert at['at']==C and C-m['at']>h.HOLD and at['commands']==m['commands']==7
    assert at['lines']==at['queued']==at['terminal']==at['loss']==at['e']==0
    assert at['xyz']==[1432,0,256] and at['xy']==[1432,0,1432,0]
    assert at['z']==[256,256,0,0,0] and at['cmp']==at['zref']==1
    b,o = data['rows']['22'][:B],data['rows']['23'][:O]
    assert len(b)==B and len(o)==O
    assert all(f==10345920+i*poll.GRID and f<=s<wr<f+poll.WRITE and wr<e<C
               for i,(f,s,wr,e) in enumerate(b))
    assert all(f==52608+i*poll.WRAP and f<=s<e<min(C,f+poll.WRAP)
               for i,(f,s,e) in enumerate(o))
    assert b[-1][0]+poll.GRID-C==BP and o[-1][0]+poll.WRAP-C==OP
    pubs = data['published'][:B//32]
    last = poll.publication_history(pubs,b)
    gap = min(b[i][0]-b[i-1][-1] for i in range(last,B))
    assert last==26880 and gap>poll.WARM and C+BP-b[-1][-1]>poll.WARM
    assert data['timer3']==10331616 and data['wrap']==data['timer3']//256*256+poll.T3
    wrap = data['wrap']+5*poll.T3
    assert wrap<b[last-1][1]<C and C+END+1567<wrap+poll.T3
    renewed = [(t,p) for t,p,*_ in t5[3] if t<C]
    posted,counter = divmod(B,tick.EVERY)
    assert t5[0]<first['at']<b[tick.EVERY-1][1] and len(renewed)==posted==68
    assert all(p==tick.lease.AFTER==tick.poll.RENEW+4 and row[-1]<t
               for row,(t,p) in zip(b[tick.EVERY-1::tick.EVERY],renewed,strict=True))
    assert all(a[0]<z[0] for a,z in zip(renewed,renewed[1:]))
    upper = counter+h.q.quota(END)[0][1]
    assert upper<tick.EVERY
    return dict(c=C,b=B,o=O,lastPublication=last,adcGap=gap,wrap=wrap+poll.T3,
                consumed=posted,tick=counter,upper=upper,lastRenew=renewed[-1][0])


def linked(root,archive,sources):
    files = w.job.sense.sources(sources)
    w.job.sense.writes(files)
    w.job.sense.anchors(files)
    w.job.anchors(files)
    w.job.mesh.ordered(files,'PressureFeatures.cpp','if (authorized && demand && decision.increment',
                       '&& StepExecutor::queuedMotionMoving())','offset.applySenseIncrement(increment);')
    w.profile(files)
    p = w.job.profile()
    assert w.job.local.targets(p,(1432,1432),(0,0),(256,256),live=(0,0))==(0,0)
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    w.anchors(ins)
    w.batch.anchors(ins)
    w.work.active.anchors(ins,irq)
    w.batch.home.anchors(ins)
    w.batch.home.irq_zero(code,op)
    entry.anchors(ins,irq)
    settled.anchors(ins)
    tick.anchors(ins)
    tick.foreground(code,ins,(None,g,r,c))
    grant.linked(ins,g,r,c)
    poll.countdown(ins,irq['target'])
    timer,_ = w.work.phase.irq_graph(code,17)
    assert len(timer)==22101 and ZERO.items()<={(a[0],z[0]) for a,z in timer.edges}
    for lo,hi in ((0x310c8,0x310f0),(0xec4c,0xec84),(0x30f66,0x30f8e)):
        pcs = sorted(p for p in ins if lo<=p<=hi)
        for a,z in zip(pcs,pcs[1:]):
            assert {u[0] for v in timer if v[0]==z for u in timer.pred[v]}=={a}
    wide,fixed = [],[]
    for key in ('idle','resume'):
        base = w.restrict(timer,w.BASE,key)
        wide.append(w.curves(base,op,cost))
        view = nx.subgraph_view(base,filter_edge=lambda u,v:ZERO.get(u[0],v[0])==v[0])
        graph = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
        assert {u for u in graph if not graph[u]}=={w.END}
        assert not {0x311e8,0x3127a,0x30fb0}&{u[0] for u in graph}
        fixed.append(w.curves(graph,op,cost))
    assert [v['nodes'] for v in wide+fixed]==[1185,1054,599,562]
    return merge(wide),merge(fixed)


def merge(rows):
    assert all(row['minimum']==10 for row in rows)
    return {k:[max(pair) for pair in zip(*(v[k] for v in rows),strict=True)]
            for k in ('old','ret','fresh')}


def latency(timer,m,tail):
    """From continuous visibility to selection. Displaced service times are separate."""
    if type(m) is not int or not 0<=m<=6 or type(tail) is not int or not 0<=tail<=85:
        raise ValueError('Bad carry or number of displaced slots')
    answer = tail+timer['old'][m]
    for i in range(m+1):
        for j in range(m-i+1):
            answer = max(answer,max(6,tail)+timer['ret'][i]+FG[j]+timer['fresh'][m-i-j])
    return answer


def flags():
    rows = []
    for i,f in enumerate(range(BP,END+1,poll.GRID),B+1):
        old = 2*(i-1)%256
        assert old and (i-1)%32!=31 and i%125 not in (0,62)
        key = int(bool((old+2)&4))
        rows.append((f,poll.NORMAL[key],poll.QUIET[key]))
    for i,f in enumerate(range(OP,END+1,poll.WRAP),O+1):
        assert (i-1)*3%125<122
        rows.append((f,80,80))
    return sorted(rows)


def prior(timer):
    """The first O can displace TX, the first B can displace O. No RX yet."""
    rows = flags()
    assert [f for f,_,_ in rows[:5]]==[666,730,4826,8922,13018]
    o,b = rows[:2]
    off = o[0]+latency(timer,1,h.TX)+b[1]+o[1]
    assert off<rows[2][0]
    end = []
    for i in range(1,4):
        f,price,_ = rows[i]
        start = f+latency(timer,0,max(h.TX,o[1]) if i==1 else h.TX)
        assert start<FIRST and start+price<f+poll.WRITE
        end.append(start+price)
        assert rows[i+1][0]-end[-1]>poll.WARM
    return dict(o=off,b=end,tail=max(0,end[-1]-FIRST))


def window(timer,k,n,tail,quiet):
    if type(k) is not int or type(n) is not int or not (0<=k<COUNT and 1<=n<=min(3,COUNT-k)):
        raise ValueError('Outside the first packet')
    s = FIRST+k*FRAME
    end = min(s+(n-1)*FRAME+poll.LIMIT,s+3*FRAME-1)
    # Before s all earlier bytes have been read. Only the preceding
    # post-read tail can remain, plus Timer0 flags since its byte end.
    jobs = [row for row in flags() if s-FRAME<=row[0]<=end-READ]
    assert len(jobs)<=2
    for f in range(BP+4*poll.GRID,end+1,poll.GRID):
        previous = f-poll.GRID
        witness = FIRST+((previous-FIRST)//FRAME+1)*FRAME
        assert FIRST<previous<witness<s+(n-1)*FRAME
        assert witness+poll.LIMIT<previous+poll.WRITE and f-witness-poll.LIMIT>poll.WARM
    extra = sum(row[2 if quiet else 1] for row in jobs)+(n-1)*RX
    total = latency(timer,n-1+len(jobs),tail if k==0 else RX-READ)+extra+READ
    return total,end-s


def checks(wide,fixed):
    pre = prior(wide)
    broad = [max(window(wide,i-n+1,n,pre['tail'],False)[0]-(n-1)*FRAME for n in range(1,i+2))
             for i in (0,1)]
    assert max(broad)<=poll.LIMIT
    settled = prior(fixed)
    assert not settled['tail']
    rows = [[window(fixed,k,n,0,True) for k in range(COUNT-n+1)] for n in range(1,4)]
    assert all(t<=limit for row in rows for t,limit in row)
    worst = [max(t for t,limit in row) for row in rows]
    return dict(prior=pre,openZ=broad,fixedPrior=settled,byRun=worst,
                ages=[max(row[j-i][0]-i*FRAME for i,row in enumerate(rows) if i<=j) for j in range(COUNT)])


def run(root,archive,sources,traces,extra):
    if not __debug__:
        raise ValueError('Assertions required')
    host.methods()
    grant_info = host.exercise()
    assert grant_info['firstGap']==h.HOLD+1+FIRST and len(host.credit.host().packets[0])==COUNT
    cuts = []
    for ms,(pin,_) in host.actual.PINS.items():
        cuts.append(seed(host.actual.load(traces/f'pause-{ms}.json',pin),
                         host.actual.load(extra/f't5-{ms}.json',tick.lease.PINS[ms])))
    assert len(cuts)==4 and all(x==cuts[0] for x in cuts)
    wide,fixed = linked(root,archive,sources)
    return dict(build=2995,seed=cuts[0],wide=wide,settled=fixed,flags=flags(),**checks(wide,fixed),
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXV2',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
