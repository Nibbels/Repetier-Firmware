"""Explain the 0 and 275 ms feed measurements. Run after the full trace auditors."""
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
from statistics import mean, pstdev
import sys


def measure(d,ms):
    assert d['ms']==ms and len(d['commands'])==266 and len(d['reads'])==5734
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    assert len(x)==9174 and x==sorted(x)
    a={15:0}
    for n in range(16,272):
        a[n]=1402+int(152.38*(n-15)/5+.5)-30
    assert a[271]==len(x)
    starts=[x[a[n]] for n in range(15,271)]
    assert starts==sorted(starts)
    back=[t for t,s,r,n in d['extruder'] if r and s<0]
    # Label by the latest rising X edge. E belongs to an independent timer.
    loc=Counter(bisect_right(starts,t)+14 for t in back)
    assert min(loc)>=15 and max(loc)<=270
    early=[t-x[a[45]] for t in back if t<x[a[200]]]
    speeds={n:16e6/152.38*(a[n+8]-a[n])/(x[a[n+8]]-x[a[n]]) for n in range(17,262)}
    m=mean(speeds.values())
    cv=100*pstdev(speeds.values())/m
    cuts=(17,25,65,130,150,225,262)
    parts=[sum((speeds[n]/m-1)**2 for n in range(i,j))*10000/245
           for i,j in zip(cuts,cuts[1:])]
    assert abs(sum(parts)-cv**2)<1e-8
    pub={bisect_right(d['commands'],t)+7:(t,p) for t,p,q,pc in d['depths'] if p<q}
    u,v=pub[37][0],pub[44][0]
    assert [pub[n][1] for n in range(37,45)]==list(range(22,30))
    assert x[0]<u<v<x[a[16]-1]
    assert a[45]-a[38]==213 and a[38]-a[31]==213
    rows=d['rows']
    t1=rows['17']
    ticks=[s for due,s,e in t1]
    inclusive=sum(max(0,min(v,e)-max(u,s)) for due,s,e in t1)
    other=0
    for vector,spans in rows.items():
        if vector=='17':
            continue
        for row in spans:
            s,e=row[1],row[-1]
            if e<=u or s>=v:
                continue
            j=bisect_right(ticks,s)-1
            assert j>=0
            if s<t1[j][-1]:
                assert e<=t1[j][-1]
            else:
                other+=min(v,e)-max(u,s)
    free=v-u-inclusive-other
    assert 0<free<v-u
    assert x[a[45]]+333<d['commands'][141-8]
    assert sorted(set(range(15,271))-pub.keys()) in ([57,223,265],[57,141,223,265])
    # Actual next compare due minus STEP rise, not an inferred planner field.
    modes=[]
    for i,j in ((31,36),(38,42),(45,46),(48,69)):
        values=[]
        for n in range(i,j+1):
            for t in x[a[n]+1:a[n+1]-2]:
                k=bisect_right(ticks,t)-1
                assert ticks[k]<=t<t1[k][-1]
                values.append(t1[k+1][0]-t)
        value,count=Counter(values).most_common(1)[0]
        assert count*2>len(values)
        modes.append([value,count,len(values)])
    return dict(pause=ms,cv=round(cv,4),parts=[round(y,2) for y in parts],back=loc,
                near45=early,before=v-u,previous=u-pub[30][0],free=free,modes=modes)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply six audited JSON traces in #2995, plain, prefix order, each 0 then 275 ms')
    for name,pair,extra in zip(('ref','plain','prefix'),(sys.argv[1:3],sys.argv[3:5],sys.argv[5:]),([],[-162],[333]),strict=True):
        a,b=[measure(json.loads(Path(s).read_bytes()),ms) for s,ms in zip(pair,(0,275),strict=True)]
        assert a['near45']==extra
        assert all(a[k]==b[k] for k in ('near45','before','previous','free','modes'))
        for data in (a,b):
            print(name,json.dumps(data))
