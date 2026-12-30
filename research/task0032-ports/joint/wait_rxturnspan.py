"""X44 #2995. Joint read deadlines across B29325 and B29521, N107..122."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxturncopy as copy, wait_rxturnearly as early
from joint import wait_rxturnx as x, wait_rxturnfg as fg

m,s,v,rx,prev,tail=early.m,early.s,early.v,early.rx,early.prev,early.tail
step,grid,cut=m.h.step,copy.grid,fg.cut
PINS={
    'MORESPAN':'5a7e221d24ebf442453dc0d08a8a4271f8dd922aaabac8fbbe1e822a815b84d3',
    'TURNCUT':'4e4120fe4d2d524391233fae337dc551d5d1965fa1e30c274a559de6a32a349e',
    'TURNX':'15b64062205f2f9cc947f795280fb0a30a7994f87eb722a2a992e77f2476bb31',
    'TURNFG':'840261586a8efb03ac4e9a85ce221a687e1d2c84b03ad2e544db62d645661dce',
    'TURNGRID':copy.PIN,
    'TURNCOPY':'b748fd71a8cc0bedbd0e2db96887d76d2dbd860c771c4fee283dfb281ed8853e',
    'BRAKETX':step.PINS['BRAKETX'],
}


def quiet_stop(row,front):
    """No other enabled source until the first byte except TX and this OFF."""
    due,first=row['nextA'],row['firstByte']
    if (not row['at']<due<first<=min(row[k] for k in ('nextT','nextB','nextO'))
            or row['fifo'] or row['flags']&row['mask'] or row['irq']):
        raise ValueError('Earlier service could interfere with OFF')
    end=due+s.TX+front[0]+6+prev.pulse.OFF
    if end>=first:
        raise ValueError('An older OFF may still interfere')
    return end


def motion(row,graph,front,calendar,model=x,*,retiring=False):
    """Use one Timer1 interval per step, including changes in braking and rounding."""
    shape=model.bind(row)
    first,stop=shape['first'],shape['stop']
    b,o=calendar
    if (row['irq'] or not row['enabled'] or row['skip'] or row['fifo'] or row['sticky']
            or not row['neutral'] or row['flags']&row['mask']
            or not row['at']<min(row['firstByte'],row['nextT'],row['nextB'],row['nextO'])
            or b[0][1]!=row['nextB'] or (o and o[0][1]!=row['nextO'])):
        raise ValueError('Different Timer1 or Timer0 boundary')
    kinds={model.name(k,d) for k in range(first,stop) for d in (0,2)}
    paths={q:graph['paths'][q] for q in kinds}
    heavy=max(c for _,_,c in b)
    if heavy>step.timer.service.q.LIGHT or any(c>85 for _,_,c in o) or min(q['minimum'] for q in paths.values())<=5:
        raise ValueError('Missing vector price')
    wide=rx.costs(paths,front,True)
    service=tail.tail.n.response(wide,heavy,85,rx.GAP)
    if max(service['overflow'],service['compb'])+rx.p.TAIL-v.READ>=4032:
        raise ValueError('More than one pair possible')
    lag=heavy+front[0]+6
    wall=step.timer.service.service(max(q['full'] for q in paths.values()),14700,True)
    flags=[row['nextT']]
    bookings=[]
    for k in range(first,stop):
        names={model.name(k,d) for d in (0,2)}
        if k in model.BASE:
            owners={name:paths[name] for name in names}
            bookings.append((k,flags[-1]+min(q['read'][0] for q in owners.values())))
        intervals=[step.timer.interval(paths[name],model.period(k),lag,wall) for name in names]
        flags.append(flags[-1]+min(span[0] for span in intervals))
    exclude=prev.hot.last(row['firstByte'])+rx.p.TAIL
    if len(bookings)>1 or flags[-1]<=exclude:
        raise ValueError('New motion class before last read')
    result=dict(wide=wide,flags=flags,service=service,wall=wall,booking=None,pulse=exclude+1,off=exclude+1)
    if row['nextA'] is not None:
        due=row['nextA']
        if row['mask']!=519 or bookings or row['pending'] or due<=row['at']:
            raise ValueError('Different OFF carry-in')
        end=due+service['compa']+prev.pulse.OFF
        if end>=row['firstByte']:
            if retiring:
                result['off']=due
            else:
                end=quiet_stop(row,front)
        result['priorEnd']=end
    elif row['mask']!=517:
        raise ValueError('Unpriced pending A')
    if not bookings:
        if any('arm' in q for q in paths.values()):
            raise ValueError('Unbound A owner')
        return paths,result
    (k,at),=bookings
    if row['pending'] or row['compa'][-1][-1]+rx.GAP>=at:
        raise ValueError('Unpriced earlier booking')
    result.update(booking=k,pulse=at,off=at+rx.GAP,inside=step.pulse.inside(owners))
    return paths,result


def split(row,point,old):
    first=old['firstByte']
    count=68+22*(107-15)+11
    cut.timer(row)
    if (point['at']!=copy.AT or point['count']!=11 or old['step']!=3200
            or not first==copy.FIRST or point['byte']!=first+11*v.FRAME
            or point['doneBy']-point['byte']>s.TX or point['selectedBy']>=point['byte']):
        raise ValueError('Different interior split')
    cut.same(row,{key:point[key] for key in ('packet','step','at','memory','pc','nextT','nextA','nextB','nextO')})
    cut.same(row,x.initial(107,3202,old['queue'][-1]-1))
    cut.same(row,dict(firstByte=first,irq=0,enabled=1,flags=0,skip=False,neutral=True,
             reads=count,received=count,fifo=0,sticky=False,txenabled=0x98,sp=point['y'],
             last=first+4163,top=2916,xyz=[1830,0,256],z=[256,256,0,0,0],xy=[1830,0,1830,0]))
    if (row['last17'][-1]!=first+6692 or row['nextA']-row['compa'][-1][1] not in range(2553,2617)
            or fg.pressure(row,first+cut.TAIL)):
        raise ValueError('Different Timer1 or COMPA history')
    raw=bytearray.fromhex(old['successor'])
    raw[60:64]=row['remaining'].to_bytes(4,'little')
    cut.same(row,dict(descriptorNow=raw.hex(),successor=old['following']))
    for i,field in enumerate(('descriptorNow','successor','following')):
        n=row['n']+i
        x.validate_slot(bytes.fromhex(row[field]),n,row['remaining'] if not i else x.plan(n)['dx'])


def n107(row,mid,point,calendar,paths,front,clock):
    """No RX run crosses the empty FIFO at X3202. O is already selected before byte 12."""
    split(mid,point,row)
    first=row['firstByte']
    count=point['count']
    before=grid.calendar(row['at'],point['at'])
    head=step.reads(first,before,clock,None,None,count=count)
    b,o=calendar
    assert o==[(7965,point['nextO'],80)] and clock['booking']==3202
    assert {x.name(k,d) for k in range(3203,x.WINDOWS[107][1]) for d in (0,2)}=={'fall'}
    plain=paths['fall']
    single=rx.costs([plain],front,False)
    second=point['nextT']+plain['anchor'][0]+x.period(3203)-4
    price=[0]*3
    for i in range(count,22):
        t=first+i*v.FRAME
        for k in range(min(3,22-i)):
            until=t+prev.rank(k)-v.READ
            extra=prev.eligibility(b,t,until,clock['service']['compb'])
            # O7965 costs at most one UART remainder at the start of a run.
            # No other O can enter. Always charge a full OFF.
            curve=single if until<second else clock['wide']
            work=curve[1+k+len(extra)]+prev.pulse.OFF+sum(fee for _,fee in extra)
            total=s.TX+v.READ+k*v.RX+work
            if total>prev.rank(k):
                raise ValueError('Unproved N107 suffix',i,k,total)
            price[k]=max(price[k],total)
    return dict(byRun=list(map(max,zip(head['byRun'],price))),head=head,
                after=price,at=point['at'],second=second)


def packet(row,graph,front,mid,point):
    n=row['packet']
    first=row['firstByte']
    last=prev.hot.last(first)
    stop=last+rx.p.TAIL
    assert fg.window(row['at'],stop)==int(n>114) and first==grid.TIMES[n-107]
    calendar=grid.calendar(row['at'],stop)
    paths,clock=motion(row,graph,front,calendar)
    if n==107:
        result=n107(row,mid,point,calendar,paths,front,clock)
    elif n in (118,119):
        if clock['booking']!=row['step']+1:
            raise ValueError('Pulse is not on first Timer1')
        limit=early.prefix(first,calendar,paths,front,clock)
        result=early.reads(first,calendar,clock,limit)
    else:
        result=step.reads(first,calendar,clock,None,None)
    return dict(packet=n,first=first,last=last,stopX=x.WINDOWS[n][1],
                booking=clock['booking'],clock=clock,**result)


def run(traces,*inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,state,graph,front,cal,mid,tx=[s.load(key,f.read_bytes(),sha)
        for (key,sha),f in zip(PINS.items(),inputs,strict=True)]
    assert state['table']==graph['table']==x.TABLE and state['source']==graph['at']
    assert mid['grid']==front['prior']['TURNGRID']==PINS['TURNGRID']
    assert cal['through']==front['through']==grid.END and cal['first']==list(grid.TIMES)
    assert front['arbitraryExtra']==6 and front['eInhibit']==0
    assert (s.TX,v.FRAME,v.RX,v.READ)==(84,640,82,33) and tx['graph']['prices']==[61,74,78,84]
    assert [prev.rank(k) for k in range(3)]==[1279,1919,1919]
    prior=pre['observed']
    assert prior==[2024,9934012,10053470] and pre['nextB']==front['begin']
    rows=state['cuts']
    assert len(rows)==16 and graph['motion']==[x.bind(row) for row in rows]
    inside,=state['inside']
    records=[]
    for n,row in enumerate(rows,107):
        record=packet(row,graph,front['narrow'],inside,mid['point'])
        count,end=m.h.review.check(n,prior,row,record)
        prior=[count,end,cal['first'][n+1-107] if n<122 else 11583797]
        records.append(record)
    assert [q['booking'] for q in records if q['booking']]==list(x.BASE)
    observed,checks=prev.replay(traces,107,records)
    assert prior==observed==[2376,11512460,11583797]
    assert observed[1]+rx.p.TAIL<observed[-1]<grid.END+1==11584218
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks,nextB=grid.END+1)


if __name__=='__main__':
    print('WAIT_RXTURNSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
