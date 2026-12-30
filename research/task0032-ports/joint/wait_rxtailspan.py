"""X44 #2995. Joint deadlines across B30107, the next ADC pair and the ring wrap."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxslowspan as prior, wait_rxtailfg as fg, wait_rxtailz as height

turn,s,v,rx,prev,step=prior.turn,prior.s,prior.v,prior.rx,prior.prev,prior.step
cut,grid,x=fg.cut,fg.grid,fg.cut.motion
PINS={
    'SLOWSPAN':'9512ba536a63a0b722b0d4a3aaec8aebda3b3e07b910e536580ad9caf19e1456',
    'TAILCUT':'6a59cad5318afa90a4ef632d22b9f6392d8c4f9c7bf07bfb441d550b25bf3a9c',
    'TAILX':'c3880c1fd57584e4fe941a63da1e0cf79bf73cfc7dff3e71455b4da60292131e',
    'TAILGRID':cut.INPUTS['TAILGRID'],
    'TAILFG':'1494aba6b99fad2c343082500925a586896daf52827adda760104cbeb14b54f7',
    'BRAKETX':turn.PINS['BRAKETX'],
}
PAIRS={141:(30156,8168,270)}


def late_pair(first,calendar,clock,*,pair=(8237,14467,30432,498,4428,498)):
    """The pair may affect a second read but is too late for any first read."""
    b,o=calendar
    last=prev.hot.last(first)
    j,offset,i,fee,booking,maximum=pair
    if (o!=[(j,first+offset,80)] or b[-1]!=(i,first+offset+64,fee)
            or clock['booking']!=booking or clock['pulse']+rx.GAP!=clock['off']
            or last-v.FRAME+prev.hot.selection()>=o[0][1]
            or b[-2][1]+clock['service']['compb']>=last):
        raise ValueError('Different terminal pair or previous B')
    partial=step.reads(first,(b[:-1],[]),clock,None,None)
    # A first read starting at byte 22 sees no earlier B or O.
    # Bound selection before admitting the first new flag.
    choices=((0,clock['wide']),(prev.pulse.OFF,clock['wide']),(prev.pulse.PULSE,clock['inside']))
    delay=s.TX+max(fee+curve[int(bool(fee))] for fee,curve in choices)
    if last+delay>=o[0][1] or delay+v.READ>partial['byRun'][0]:
        raise ValueError('Late pair might preempt the first read')
    one=max(c for _,_,c in b)
    if one!=maximum or max(c for _,_,c in o)!=80:
        raise ValueError('Different Timer0 service')
    # For higher ranks allow both services for every start.
    by=[partial['byRun'][0]]
    for k in (1,2):
        price=max(prev.pulse.price(k,curve,fee,one,one+80) for fee,curve in choices)
        if price>prev.rank(k):
            raise ValueError('Unpriced late displacement')
        by.append(price)
    return dict(byRun=by,select=delay,beforePair=partial['byRun'])


def packet(row,graph,profile,model=x,foreground=fg,pairs=PAIRS):
    n=row['packet']
    first=row['firstByte']
    last=prev.hot.last(first)
    calendar=foreground.grid.calendar(row['at'],last+rx.p.TAIL)
    i=n-min(model.WINDOWS)
    curve=profile['curves'][i]
    assert profile['packets'][i]==[n,row['step'],last+rx.p.TAIL]
    assert curve in ('narrow','bedOff','thermal') and first==foreground.grid.TIMES[i]
    front=profile[curve]
    paths,clock=turn.motion(row,graph,front,calendar,model)
    if n in pairs:
        proof,allowed=prior.triple(row,paths,calendar,front,clock,model,pairs)
        result=step.reads(first,calendar,clock,proof,allowed)
    elif n==140:
        assert clock['booking']==row['step']+1
        limit=turn.early.prefix(first,calendar,paths,front,clock,3350)
        result=turn.early.reads(first,calendar,clock,limit)
    elif n==155:
        result=late_pair(first,calendar,clock)
    else:
        result=step.reads(first,calendar,clock,None,None)
    return dict(packet=n,first=first,last=last,stopX=model.WINDOWS[n][1],
                booking=clock['booking'],clock=clock,**result)


def batch(traces,reports,model,foreground,pairs,expected,next_first,proof,*,reader=packet):
    pre,state,graph,cal,front,tx=reports
    calendar=foreground.grid
    assert state['table']==graph['table']==model.TABLE and state['source']==graph['at']
    assert cal['through']==front['through']==calendar.END and cal['first']==list(calendar.TIMES)
    assert front['arbitraryExtra']==6 and front['eInhibit']==0
    assert (s.TX,v.FRAME,v.RX,v.READ)==(84,640,82,33) and tx['graph']['prices']==[61,74,78,84]
    assert [prev.rank(k) for k in range(3)]==[1279,1919,1919]
    prior_state=pre['observed']
    assert prior_state==expected and pre['nextB']==front['begin']
    rows=state['cuts']
    start=min(model.WINDOWS)
    assert list(model.WINDOWS)==list(range(start,start+len(rows)))
    assert len(rows)==len(cal['first']) and graph['motion']==[model.bind(row) for row in rows]
    records=[]
    for n,row in enumerate(rows,start):
        record=reader(row,graph,front,model,foreground,pairs)
        count,end=turn.m.h.review.check(n,prior_state,row,record)
        prior_state=[count,end,cal['first'][n+1-start] if n<start+len(rows)-1 else next_first]
        records.append(record)
    assert [q['booking'] for q in records if q['booking']]==list(model.BASE)
    observed,checks=prev.replay(traces,start,records)
    assert prior_state==observed and observed[1]+rx.p.TAIL<min(observed[-1],calendar.END+1)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks,nextB=calendar.END+1,height=proof)


def load(pins,inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    return [s.load(key,f.read_bytes(),sha)
        for (key,sha),f in zip(pins.items(),inputs[:len(pins)],strict=True)]


def run(traces,*inputs):
    reports=load(PINS,inputs)
    proof=height.check(155,reports[1],x,inputs[len(PINS):])
    return batch(traces,reports,x,fg,PAIRS,[2728,13117403,13183006],14836617,proof)


if __name__=='__main__':
    print('WAIT_RXTAILSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
