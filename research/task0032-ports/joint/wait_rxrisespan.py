"""X44 #2995. Joint deadlines across the third sample and the pending byte at X5579."""
from functools import partial
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullspan as full, wait_rxrisefg as fg, wait_rxrisehot as hot

prior,turn,step,prev=full.prior,full.turn,full.step,full.prev
x=fg.cut.motion
PINS={
    'FULLSPAN':'5800793290910add8b029fb25c761ceed4ce1eb8317640abd104000437016048',
    'RISECUT':fg.PINS['RISECUT'],
    'RISEX':'eb9e56110de025426f3e50a2eca02e75d5950dae1509e730008cf7980a9f077a',
    'RISEGRID':fg.PINS['RISEGRID'],
    'RISEFG':'8801621a694451ecd26998c59ac92e0f49157853a91e6d19f6e6483d69658997',
    'BRAKETX':prior.PINS['BRAKETX'],
}


def retiring(first,calendar,clock):
    """Charge the carried OFF on every possible start through its last RETI."""
    end=clock['priorEnd']
    stop=prev.hot.last(first)+full.rx.p.TAIL
    if (clock['booking'] is not None or not first<=clock['off']<end<stop
            or clock['pulse']<=stop or end!=clock['off']+clock['service']['compa']+prev.pulse.OFF):
        raise ValueError('Different OFF carry-in')
    # Include two more arrivals. A run starting on the last eligible byte
    # can still need bounds for both following reads.
    count=min(22,3+(end-first)//prior.v.FRAME)
    prefix=step.reads(first,calendar,clock,None,None,count=count)
    plain=step.reads(first,calendar,clock|dict(off=stop+1),None,None)
    return dict(byRun=list(map(max,zip(prefix['byRun'],plain['byRun']))),
                through=end,count=count,prefix=prefix,plain=plain)


def packet(row,graph,profile,model,foreground,pairs,*,mid,traces):
    n=row['packet']
    if n not in (188,194,197):
        return prior.packet(row,graph,profile,model,foreground,pairs)
    first,last,calendar,front=full.local(row,profile,model,foreground)
    paths,clock=turn.motion(row,graph,front,calendar,model,retiring=n==194)
    if n==188:
        result=hot.n188(row,calendar,paths,front,clock,model)
    elif n==194:
        result=retiring(first,calendar,clock)
    else:
        result=hot.n197(row,mid,calendar,paths,front,clock,model,traces)
    return dict(packet=n,first=first,last=last,stopX=model.WINDOWS[n][1],
                booking=clock['booking'],clock=clock,**result)


def run(traces,*inputs):
    reports=prior.load(PINS,inputs)
    state=reports[1]
    assert [fg.curve(row) for row in state['cuts']]==reports[4]['curves']
    proof=full.height.check(196,state,x,inputs[len(PINS):])
    mid,=state['extra']
    reader=partial(packet,mid=mid,traces=traces)
    return prior.batch(traces,reports,x,fg.cut,{},[3806,17873620,17986252],19587755,proof,reader=reader)


if __name__=='__main__':
    print('WAIT_RXRISESPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
