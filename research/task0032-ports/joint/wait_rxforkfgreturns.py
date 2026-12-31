"""X44 #2995. Account for all Timer1 and COMPA returns in the first streams."""
from bisect import bisect_left
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkfgspan as span

C,f=span.C,span.f
PINS={'FORKFG':span.PINS['FORKFG']}


def opening(history,vector,event,owner):
    """Only recorded, enabled boundaries qualify. Never invent an opening."""
    end=event[2]
    t=min((t for t in history if end<t<=end+5),default=None)
    if t is None:
        return None
    h=history[t]
    known=h['last17'] if vector==17 else h['compa'][-1]
    if (known!=event or bool(h['irq'])!=(owner is not None)
            or owner is not None and (h['last17']!=owner[:2] or t>=owner[2])):
        raise ValueError('Different return or interrupted vector')
    return h


def exception(history,events,ms,vector,event,owner):
    """The one A return observed later inside a complete Timer1 record."""
    if (ms,vector,event,owner)!=(200,21,[26401306,26401450,26401681],[26400468,26400468,26402454]):
        raise ValueError('Unexpected missing opening')
    follower=min((s,v,a,e) for v,rows in events.items() for a,s,*_,e in rows if s>=event[2])
    if follower!=(26401689,25,26401397,26401771):
        raise ValueError('Different next selection')
    later=opening(history,17,owner,None)
    if not later or later['compa'][-1]!=event:
        raise ValueError('No later confirmation of A')
    return dict(nextSelection=list(follower),confirmed=later['at'])


def branch(history,trace,ms,first):
    begin,end=first['start'],first['through']
    events={int(v):[[k-C for k in r] for r in rows] for v,rows in trace['rows'].items()}
    wire=[t-C for t,_ in trace['received']]
    reads=[t-C for _,t,_ in trace['reads']]
    rows=[]
    for vector in (17,21):
        for event in events[vector]:
            flag,selected,ret=event
            if not begin<=ret<=end:
                continue
            assert first['first']<=ret and flag<=selected<ret
            owner=None
            if vector==21:
                active=[v for v in events[17] if v[1]<selected<v[2]]
                if active:
                    owner,=active
                    assert ret<owner[2]
            row=dict(vector=vector,event=event,owner=owner)
            h=opening(history,vector,event,owner)
            if h is None:
                rows.append(row|dict(at=None)|exception(history,events,ms,vector,event,owner))
                continue
            t=h['at']
            received,read=bisect_left(wire,t),bisect_left(reads,t)
            assert t<=end and h['received']==received and h['reads']==read
            assert h['fifo']==received-read and read>=4974
            rows.append(row|dict(at=t,pc=h['pc'],irq=h['irq'],step=h['xyz'][0]+1372,
                                 received=received,reads=read,fifo=h['fifo'],memory=h['memory']))
    rows.sort(key=lambda r:r['event'][2])
    counts=Counter(r['vector'] for r in rows)
    return dict(returns=rows,timer1=counts[17],compa=counts[21],
                nested=sum(r['owner'] is not None for r in rows),
                missing=[r['event'][2] for r in rows if r['at'] is None])


def run(directory,traces,*inputs):
    if not __debug__ or len(inputs)!=1:
        raise ValueError('Require FORKFG with assertions enabled')
    prices,=f.cut.rank.prior.load(PINS,inputs)
    branches={}
    for ms in f.HEADS:
        history=f.boot.read(directory,ms,f.HISTORY[ms])
        trace=span.actual.load(traces/f'pause-{ms}.json',span.actual.PINS[ms][0])
        b=branch(history,trace,ms,prices['branches'][str(ms)])
        assert b['missing']==([26401681] if ms==200 else [])
        branches[ms]=b
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,branches=branches)


if __name__=='__main__':
    print('WAIT_RXFORKFGRETURNS',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
