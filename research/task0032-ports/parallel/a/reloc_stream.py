"""X44 V1/V2. Same inputs as reloc_resume_bound plus both V1 directories. Requires D's regular IRQ
premises and the publication bounds in reloc_light. No new simulation.
"""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys

import reloc_resume as resume
import reloc_six as six


def timer_cost(v,n,published):
    if v!=22:
        return {21:231,23:85}[v]
    if n%4:
        if n%128!=1 and not published:
            return 604 if n%125 in (0,62) else 536
        return 992 if published else 632
    assert (2*n)&4==0 and 2*(n-1)%256!=0
    return ((390,776) if n%125 in (0,62) else (322,708))[published]


def calendar(d):
    rows=d['rows']
    assert set(rows)=={'17','21','22','23','25','26'}
    timers=[]
    for k in ('21','22','23','25','26'):
        assert all(t[-1]<=s[1] and t[0]<s[0] for t,s in zip(rows[k],rows[k][1:]))
        timers.extend((t[1],t[-1]) for t in rows[k])
    timers.sort()
    assert all(t<=s for (_,t),(s,_) in zip(timers,timers[1:]))
    b=rows['22']
    assert d['restarts']==len(b)+1 and d['polls']==2*len(b) and not d['adcLost']
    assert d['wrap']==(d['timer3']//256+65536)*256
    assert d['timer3']<d['w1c']<b[0][0]<=d['w1c']+16384
    phase=(d['wrap']-b[0][0])%4096
    assert phase in (2048,2816)
    # No wrap inside any B in the observed calendar. One old flag
    # at entry is allowed. Check this before using the smaller prices.
    assert all(f==b[0][0]+i*4096 and f<=s<t<e<f+phase and e-s<=1567
               for i,(f,s,t,e) in enumerate(b))
    assert b[-1][0]>rows['25'][-1][0]+1280
    assert rows['17'][-1][-1]>rows['25'][-1][0]+1280
    pub={n for n,*_ in d['published']}
    assert pub==set(range(32,len(b)+1,32))
    assert all(b[n-1][1]<t<b[n-1][-1] for n,t,*_ in d['published'])
    return pub


def audit(d,start,end):
    r=d['rows']
    rx=82
    pub=calendar(d)
    timelines={int(k):([v[-1] for v in rows],rows) for k,rows in r.items()}
    def prices(x,v):
        ends,rows=timelines[v]
        idx=bisect_right(ends,x)
        hits=[]
        while idx<len(rows):
            f,s,*_,t=rows[idx]
            if f>=x+1280:break
            c=timer_cost(v,idx+1,idx+1 in pub)
            assert s<t and 0<t-s<=c and f<=s
            hits.append((v,idx+1,f-x,s-x,t-x,c,t-s))
            idx+=1
        return hits
    totals=[]
    early=[]
    i=start
    while i<end:
        x,q,t=r['25'][i]
        assert i==0 or r['25'][i-1][-1]<x
        j=i+1
        while j<end and r['25'][j][0]<=t:
            t=r['25'][j][-1];j+=1
        if j-i==2:assert r['25'][i+1][0]==x+640
        assert j-i<=2 and (j==len(r['25']) or r['25'][j][0]>t)
        for ix in range(i,j):
            f,s,ret=r['25'][ix]
            short=d.get('focus')=='gap' and 694<=ix<706
            assert ret-s==(66 if short else 82) and d['reads'][ix]==[f,s+33,d['received'][ix][1]]
            assert f==d['received'][ix][0]
        hits=sum((prices(x,v) for v in (21,22,23)),[])
        assert len({z[0] for z in hits})==len(hits)
        # Only the outer Timer1 can nest these vectors. A TX remainder
        # and all costs not assigned to a listed timer or RX stay in U.
        # Charge even the 12 short RX entries in gap at full 82 in the bound.
        u=t-x-sum(e-s for _,s,e in r['25'][i:j])-sum(min(e,t-x)-max(s,0) for v,n,f,s,e,c,z in hits if s<t-x)
        assert u>=0
        # Pay two RX even if only one is required. A timer cannot
        # delay the gap when its first flag is no earlier than the
        # sum of work due strictly before it. No nesting within a
        # Timer0 duty, so subtract work already performed before x.
        bound=u+2*rx
        gross=bound+sum(c+min(0,s) for v,n,f,s,e,c,z in hits)
        for v,n,f,s,e,c,z in sorted(hits,key=lambda row:row[2]):
            if f>=bound:
                if gross>=1280:early.append((i,x,bound,gross,f))
                break
            bound+=c+min(0,s)
        assert t-x<=bound<1280, (i,t-x,u,hits,bound)
        totals.append((u,t-x,gross,bound))
        i=j
    return (len(totals),end-start-len(totals),*map(max,zip(*totals))),early


def run(a,b,c,d,board,native,pilot,other):
    # Boundary controls for the inclusive third-byte deadline and
    # the effect of an A first due after the B/O workload.
    assert 708+85+164+96==1053<1204
    assert 1053+231==1284>=1280
    assert timer_cost(22,48096,True)==708
    assert timer_cost(22,48095,True)==992
    assert timer_cost(22,48000,True)==776
    z=board,native
    resume.verify_pair(z)
    history=None
    parts=[]
    setup={}
    def boot(tag,trace,count):
        rx=trace['rows']['25']
        through=rx[count-1][0]+1280
        assert trace['rows']['22'][0][0]<rx[0][0] and through<rx[count][0]
        record={k:[v for v in rows if v[0]<through] for k,rows in trace['rows'].items()}
        if tag in setup:
            assert setup[tag]==record
            return
        setup[tag]=record
        result=audit(trace,0,count)
        expected={'V1':((69,3,583,945,1223,1223),[]),
                  'V2':((67,1,533,1030,1285,1233),[(61,114674177,492,1285,959)])}
        assert result==expected[tag]
        print(tag,'startup',result,flush=True)

    for ms,pin in resume.PINS.items():
        name=str(ms)+'.json'
        raw=((a if ms<275 else b)/name).read_bytes()
        assert sha256(raw).hexdigest()==pin and raw.count(resume.PILOT.encode())==1
        assert ((c if ms<275 else d)/name).read_bytes()==raw.replace(resume.PILOT.encode(),resume.NATIVE.encode())
        trace=json.loads(raw)
        resume.check(trace)
        rx=trace['rows']['25']
        assert len(rx)==5734 and all(k[0]-h[0]>=640 for h,k in zip(rx,rx[1:]))
        boot("V2",trace,68)
        for lo,hi in ((68,4974),(4974,len(rx))):
            stats,exceptions=audit(trace,lo,hi)
            # Verify equality through the entire last 1,280-clock
            # test window, including future flags in the prefix.
            if lo==68:
                through=rx[hi-1][0]+1280
                prefix={k:[v for v in rows if v[0]<through]
                        for k,rows in trace['rows'].items()}
            if lo==68:
                if history is not None:
                    assert history==(stats,exceptions,prefix)
                    continue
                history=(stats,exceptions,prefix)
            assert not exceptions
            parts.append(stats)
            print('V2',ms,lo,stats,flush=True)

    left,right=six.files(pilot),six.files(other)
    six.digest(left)
    six.digest(right)
    assert not pilot.samefile(other)
    for name in six.PROFILES:
        raw=left[name].read_bytes()
        assert raw==right[name].read_bytes()
        trace=json.loads(raw)
        rx=trace['rows']['25']
        assert trace['focus']==name and all(k[0]-h[0]>=640 for h,k in zip(rx,rx[1:]))
        assert rx[71][0]<trace['packets'][0][1] and rx[72][0]==trace['packets'][0][1]+640
        boot("V1",trace,72)
        stats,exceptions=audit(trace,72,len(rx))
        print('V1',name,stats,exceptions,flush=True)
        assert exceptions==([(1241,156863820,1053,1284,1204)] if name=='aligned' else [])
        parts.append(stats)
    for p,expected in ((parts[:5],(7926,20,355,968,1237,1196)),
                       (parts[5:],(24179,22,364,1014,1284,1239))):
        result=tuple(fn(col) for fn,col in
                     zip((sum,sum,max,max,max,max),zip(*p),strict=True))
        assert result==expected
        print('gaps,pairs,U,observed,gross,bound',result)
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
