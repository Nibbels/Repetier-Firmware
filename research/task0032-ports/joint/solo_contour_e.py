"""X44 #2995. Compare demanded, booked and emitted E at all 64 corners."""
from bisect import bisect_left
from itertools import accumulate

BASE,EXTRA=0x2d454,0x2d4f4
UNIT=1<<23


def demand(corner):
    """Three moves of 1/64 mm at 280 steps/mm, rounded on the absolute sum."""
    return (105*corner+4)//8


def bookings(rows):
    """Only positive queued E here. Check ECMP against the observed ratio."""
    base,extra=[],[]
    previous=carry=0
    last=None
    for t,pc,ratio,seen in rows:
        if not (t>previous and 0<=ratio<=UNIT and seen==carry):
            raise ValueError('Different ECMP state',t,seen,carry)
        previous=t
        if pc==BASE and carry<UNIT:
            base.append(t)
            carry+=ratio
        elif pc==EXTRA and carry>=UNIT and ratio==last:
            extra.append(t)
            carry-=UNIT
        else:
            raise ValueError('Unexpected E booking',t,pc)
        last=ratio
    if carry>=UNIT:
        raise ValueError('Missing ECMP step')
    return base,extra


def check(data,corners):
    """Corners are the corresponding retirement records in geometric order."""
    if len(corners)!=64 or any(a[0]>=b[0] for a,b in zip(corners,corners[1:])):
        raise ValueError('Expected 16 sets of four corners')
    retired={r[0]:r for r in data['retired']}
    if any(retired.get(r[0])!=r for r in corners):
        raise ValueError('Corner without retirement')
    base,extra=bookings(data['book'])
    edges=[(t,s) for t,s,high,_ in data['extruder'] if high]
    times=[t for t,s in edges]
    if any(s not in (-1,1) for t,s in edges) or any(t>=u for t,u in zip(times,times[1:])):
        raise ValueError('Unexpected E edge')
    net=list(accumulate((s for t,s in edges),initial=0))
    local=[]
    for j,row in enumerate(corners,1):
        t=row[0]
        motor,pending,lead=row[5:8]
        done=net[bisect_left(times,t)]
        nominal=bisect_left(base,t)
        if nominal!=demand(j):
            raise ValueError('Different nominal E at corner',j,nominal,demand(j))
        booked=nominal+bisect_left(extra,t)
        if done!=motor or lead<0 or done+pending-lead!=booked:
            raise ValueError('Unexplained E balance at corner',j,done,pending,lead,booked)
        local.append(done-booked)
    end=data['checkpoints'][-2]   # M114 after M400
    if (len(base)!=840 or base[-1]>=corners[-1][0] or (extra and extra[-1]>=corners[-1][0])
            or not times or corners[-1][0]>=end[1] or times[-1]>=end[1]
            or net[-1]!=840+len(extra) or net[-1]!=end[5] or net[-1]!=data['finalE']):
        raise ValueError('E not settled after M400')
    return dict(corners=64,base=len(base),extra=len(extra),net=net[-1],
                local=[min(local),max(local)],maxLocal=max(map(abs,local)),
                lastCorner=local[-1],endDifference=net[-1]-len(base)-len(extra))
