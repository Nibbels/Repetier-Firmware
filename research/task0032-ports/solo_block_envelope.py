"""Reconstruct the maximum squared-speed profile for a fixed Solo block trace."""
from bisect import bisect_right
from collections import Counter
from math import isqrt
from pathlib import Path
import sys
from solo_block_geometry import geometry,f

PROFILES=geometry()[1]
# Configuration.h, RFx000Defaults.h and MotionPlanner::prepareAcceleration
ACCEL=int(f(f(152.38)*1500))
assert ACCEL==228570 and 280*6000>ACCEL
G=2*ACCEL
END=[0]+[r[0] for r in PROFILES]


def layout(d):
    # Begin after X10 Y10 and use the physical X rises to locate queue drains.
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and sign and rise]
    assert len(x)==END[-1]==6392 and all(a<b for a,b in zip(x,x[1:]))
    stops=[bisect_right(x,t) for t,old,new,_ in d['depths'] if not new]
    assert stops in ([6392],[4937,6392])
    pre=d['rateTrace']['pre']
    assert [r[1] for r in pre]==list(range(15,271))
    # Warm-up publications use the same command number, not the same slot.
    pub={(n,index):v for _,n,index,_,v,*_ in d['rateTrace']['pub']}
    assert len(pub)==len(d['rateTrace']['pub'])
    caps=[]
    slots=[]
    for i,(_,n,index,*_) in enumerate(pre):
        if (n,index) in pub:
            v=pub[n,index]
            assert 0<v<=31250
            slots.append(index)
        else:
            assert i and (n-1,slots[-1]) in pub and index==(slots[-1]+1)%40
            assert PROFILES[i][1:3]==PROFILES[i-1][1:3] and PROFILES[i][-1]==PROFILES[i-1][-1]
            slots.append(slots[-1])
            v=caps[-1]
        caps.append(v)
    return x,set(stops),caps,slots


def propagate(values,upper):
    # The largest compatible upper bound, or smallest compatible lower bound.
    for route in (range(256),range(255,-1,-1)):
        for i in route:
            distance=G*PROFILES[i][1]
            a,b=(i,i+1) if route.step>0 else (i+1,i)
            if upper:
                values[b]=min(values[b],values[a]+distance)
            else:
                values[b]=max(values[b],values[a]-distance)
    return values


def energies(caps,stops):
    ceiling=[0]+[min(a,b)**2 for a,b in zip(caps,caps[1:])]+[0]
    for x in stops:
        ceiling[END.index(x)]=0
    return ceiling,propagate(ceiling.copy(),True)


def interior(left,right,cap,n,k):
    return isqrt(min(left+k*G,right+(n-k)*G,cap*cap))


def construct(d,tight=False):
    x,stops,caps,slots=layout(d)
    top,nominal=energies(caps,stops)
    # Forget every boundary's fractional energy independently. Only the
    # floor roots of the nominal trajectory, not measured speeds, remain.
    roots=list(map(isqrt,nominal))
    low=[r*r for r in roots]
    high=[r*r+2*r for r in roots]
    if tight:
        high=[min(h,m) for h,m in zip(high,top,strict=True)]
        propagate(low,False)
        propagate(high,True)
    result=[]
    for i,((end,n,*_,gain),v,slot) in enumerate(zip(PROFILES,caps,slots,strict=True)):
        start=end-n
        assert start==END[i] and low[i]<=nominal[i]<=high[i]
        # At a continuous boundary the call belongs to the new segment.
        # After a drain the outgoing zero and incoming zero are distinct.
        for k in range(n+int(end in stops)):
            if k in (0,n):
                lo=mid=hi=roots[i+(k==n)]
            else:
                lo,mid,hi=(interior(t[i],t[i+1],v,n,k) for t in (low,nominal,high))
            assert lo<=mid<=hi and hi-lo<=1
            assert (mid==0)==(start+k==0 or start+k in stops)
            result.append((start+k,slot,gain,lo,mid,hi))
    return x,result


def bounds(d,tight=False):
    return [(lo,hi) for _,_,_,lo,_,hi in construct(d,tight)[1]]


def exact(d):
    return [r[4] for r in construct(d)[1]]


def compare(d,x,expected):
    spans=d['rows']['17']
    times=[t for _,t,_ in spans]
    prior=0
    prev=-1
    zero=0
    for (t,s,ptr,gain),(pos,slot,m,lo,v,hi) in zip(d['rates'],expected,strict=True):
        assert t>prior and bisect_right(x,t)==pos and (s,ptr,gain)==(v,0xc63+65*slot,m)
        j=bisect_right(times,t)-1
        assert j>=0 and times[j]<t<spans[j][2]
        if pos>prev and pos:
            assert times[j]<x[pos-1]<t
        else:
            assert not v and (not pos or pos==prev)
        prior=t
        prev=pos
        zero+=int(s==0)
    assert prev==6392 and zero==2*(len(expected)-6392)


def controls(d,x,expected):
    # Rates at entry, interior, exit, gain, slot, timing, terminal and a lost call.
    rates=d['rates']
    tests=[(4876,1,1),(4899,1,1),(4906,1,1),(4899,3,1),(4899,2,65),
           (4899,0,x[4898]-rates[4899][0]),(-1,1,1)]
    for i,j,delta in tests:
        rates[i][j]+=delta
        try:
            compare(d,x,expected)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged rate',i,j))
        finally:
            rates[i][j]-=delta
    try:
        compare(dict(d,rates=rates[:-1]),x,expected)
    except ValueError:
        return
    raise AssertionError('missing final call')


def footprint(d):
    _,stops,caps,slots=layout(d)
    top,e=energies(caps,stops)
    stats=Counter(repeats=sum(a==b for a,b in zip(slots,slots[1:])))
    for i,(_,n,*_) in enumerate(PROFILES):
        left,right=e[i:i+2]
        gain=n*G
        high=max(left,right)
        change=abs(left-right)
        assert e[i]<=top[i] and change<=gain
        # Apply the small-hump condition to the reconstructed endpoints.
        # This does not claim that the actual reserved exit equalled right.
        if left and gain<caps[i]**2 and (gain-change)//2<=high//32:
            if gain==change:
                stats['monotone']+=1
            else:
                assert high==caps[i]**2
                stats['ceiling']+=1
    return stats


def run(d):
    x,a=construct(d)
    _,b=construct(d,True)
    compare(d,x,a)
    controls(d,x,a)
    stats=footprint(d)
    for plain,narrow in zip(a,b,strict=True):
        pos,slot,m,l,v,h=plain
        assert plain[:3]==narrow[:3] and l<=narrow[3]<=narrow[4]==v<=narrow[5]<=h
        stats['calls']+=1
        for key,z in (('local',plain),('chain',narrow)):
            if z[3]<z[5]:
                stats[key]+=1
                def parts(r):
                    integer,remainder=divmod(r*m,65536)
                    return integer,bool(remainder)
                stats[key+'Q']+=int(parts(z[3])!=parts(z[5]))
    assert a[4899][:3:2]==(4899,152) and b[4899][3]*152//65536==b[4899][5]*152//65536
    return a[4899][3:],stats


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply block-root gap-root supply-root with reference and half subdirectories')
    from solo_block_jitter import traces
    totals=Counter()
    for name in ('reference','half'):
        for key,d in traces(name,*(Path(q)/name for q in sys.argv[1:])):
            pivot,stats=run(d)
            print(name,key,'pivot',pivot,stats,flush=True)
            totals.update(stats)
    assert totals==dict(calls=179006,local=14264,chain=618,localQ=23,chainQ=0,
                        repeats=568,monotone=338,ceiling=135)
    print(totals,'224 negative controls, releaseProof=False')
