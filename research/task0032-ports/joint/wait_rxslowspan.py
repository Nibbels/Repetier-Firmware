"""X44 #2995. Joint read deadlines across B29716, B29912 and the first negative Z step."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxslowfg as fg, wait_rxslowz as z, wait_rxturnspan as turn
from joint import wait_rxshiftpost as thermal, wait_rxshiftcarry as carry

cut,grid,x=fg.cut,fg.grid,fg.cut.motion
s,v,rx,prev,tail,step=turn.s,turn.v,turn.rx,turn.prev,turn.tail,turn.step
PINS={
    'TURNSPAN':'375552950a680598aecdba803a6b54f81cb1351b76fa6c304adf4e3665095d38',
    **z.PINS,
    'SLOWFG':'0e16c5da53f295233c80df53009ce74d43d5df6004a4f167cf72394b21e88c0a',
    'SLOWZ':'718cf9c717eb6ac34984c7007f642fd7d9cffab6b12b501d2697c545136a664c',
    'BRAKETX':turn.PINS['BRAKETX'],
}
PAIRS={124:(29744,8065,270),130:(29880,8099,270)}


def triple(row,paths,calendar,front,clock,model=x,pairs=PAIRS):
    """The join before the pulse cannot be the old Timer1 at a subsequent OFF."""
    n=row['packet']
    i,j,fee=pairs[n]
    b,o=calendar
    f,=(at for k,at,c in b if k==i and c==fee)
    if (o!=[(j,f-64,80)] or (i-1,f-4096,339) not in b or front[:6]!=list(tail.FRONT)):
        raise ValueError('Different Timer0 pair, predecessor or foreground')
    shape=model.trajectory(n)
    booking=clock['booking']
    if shape['base']!=[booking] or any(k>=booking for k in shape['joins']):
        raise ValueError('Another join or pulse is possible')
    later={model.name(k,d) for k in range(booking,shape['stop']) for d in (0,2)}
    owners={model.name(booking,d) for d in (0,2)}
    proof=tail.bound({q:paths[q] for q in later},owners,front,339,(fee,80),max(c for _,_,c in b),85)
    if (proof['wide']!=clock['wide'] or proof['service']!=clock['service']
            or proof['split']!=tail.raster.costs(paths,front)
            or f-proof['geometry']['bLatest']-proof['geometry']['last']<=row['at']):
        raise ValueError('Different service or predecessor before cut')
    return proof,((i,fee),(j,80))


def packet(row,graph,profile):
    n=row['packet']
    first=row['firstByte']
    last=prev.hot.last(first)
    curve=fg.curve(row)
    assert profile['curves'][n-123]==curve and first==grid.TIMES[n-123]
    front=profile[curve]
    calendar=grid.calendar(row['at'],last+rx.p.TAIL)
    paths,clock=turn.motion(row,graph,front,calendar,x)
    if n==123:
        result=thermal.reads(row,calendar,paths,front,clock,x)
    elif n in PAIRS:
        proof,allowed=triple(row,paths,calendar,front,clock)
        result=step.reads(first,calendar,clock,proof,allowed)
    elif n in (127,129):
        assert clock['booking']==row['step']+1
        limit=turn.early.prefix(first,calendar,paths,front,clock,3350)
        result=turn.early.reads(first,calendar,clock,limit)
    elif n==136:
        result=carry.reads(first,calendar,clock)
        assert result['critical']==[13,14]
    else:
        result=step.reads(first,calendar,clock,None,None)
    return dict(packet=n,first=first,last=last,stopX=x.WINDOWS[n][1],
                booking=clock['booking'],clock=clock,**result)


def run(traces,*inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,state,graph,cal,front,height,tx=[s.load(key,f.read_bytes(),sha)
        for (key,sha),f in zip(PINS.items(),inputs,strict=True)]
    assert state['table']==graph['table']==x.TABLE and state['source']==graph['at']
    assert state['prior']['SHIFTGRID']==front['prior']['SHIFTGRID']==PINS['SHIFTGRID']
    assert cal['through']==front['through']==grid.END and cal['first']==list(grid.TIMES)
    assert front['arbitraryExtra']==6 and front['eInhibit']==0
    assert (s.TX,v.FRAME,v.RX,v.READ)==(84,640,82,33) and tx['graph']['prices']==[61,74,78,84]
    assert [prev.rank(k) for k in range(3)]==[1279,1919,1919]
    assert height['windows']==state['windows'][-3:] and height['proof']['margin']>0
    prior=pre['observed']
    assert prior==[2376,11512460,11583797] and pre['nextB']==front['begin']
    rows=state['cuts']
    assert len(rows)==16 and graph['motion']==[x.bind(row) for row in rows]
    records=[]
    for n,row in enumerate(rows,123):
        record=packet(row,graph,front)
        count,end=turn.m.h.review.check(n,prior,row,record)
        prior=[count,end,cal['first'][n+1-123] if n<138 else 13183006]
        records.append(record)
    assert [q['booking'] for q in records if q['booking']]==list(x.BASE)
    observed,checks=prev.replay(traces,123,records)
    assert prior==observed==[2728,13117403,13183006]
    assert observed[1]+rx.p.TAIL<observed[-1]<grid.END+1==13185754
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks,nextB=grid.END+1)


if __name__=='__main__':
    print('WAIT_RXSLOWSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
