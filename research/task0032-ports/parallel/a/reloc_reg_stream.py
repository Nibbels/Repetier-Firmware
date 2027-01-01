"""X44 #3007/#1443. Apply the conditional timer-cost envelope to
C's 16 paired histories. No retiming of the observed residual paths.
Arguments: old A/N, final A/N, C Arduino/Native directories, C audit,
A's paired pause raw paths. (No raw evidence in Git.)
"""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import reloc_reg_head as head
import reloc_stream as stream
import reloc_grant as grant


def bind_pair(old,new):
    for p,q,a,b,pin in zip(old,new,head.reg.ref.ARCH,head.reg.ref.FINAL,head.ELFS,strict=True):
        assert sha256(p.read_bytes()).hexdigest()==a
        assert sha256(q.read_bytes()).hexdigest()==b
        with ZipFile(p) as x,ZipFile(q) as y:
            name='RF2000-X44/build/Repetier.ino.elf'
            data=x.read(name)
            assert data==y.read(name) and sha256(data).hexdigest()==pin


def calendar(d,pause):
    r=d['rows']
    assert set(r)=={'17','21','22','23','25','26'}
    # Exact same initial schedule as the bound pause trace. Archive-paired
    # C traces do not themselves expose the Timer3 initialization clock.
    assert d['states']==pause['states'][:len(d['states'])]
    for k in r:
        limit=143799000
        assert [x for x in r[k] if x[1]<limit]==[x for x in pause['rows'][k] if x[1]<limit]
    b=r['22']
    assert pause['timer3']==10324339 and pause['wrap']==27101440
    phase=(pause['wrap']-b[0][0])%4096
    assert phase==2816
    # Same phase (wrap is a fixed multiple of 4096); no B is active when
    # the next wrap occurs 2816 clocks after its nominal flag.
    assert all(f==b[0][0]+i*4096 and f<=s<t<e<f+phase and e-s<=1567
               for i,(f,s,t,e) in enumerate(b))
    pub={n for n,*_ in d['published']}
    assert pub==set(range(32,len(b)+1,32))
    assert all(b[n-1][1]<t<b[n-1][-1] for n,t,*_ in d['published'])
    for k in ('21','22','23','25','26'):
        assert all(t[-1]<=s[1] and t[0]<s[0] for t,s in zip(r[k],r[k][1:]))
    # A row still open at the cut cannot have entered any analysed
    # complete receive window within the earlier 1280-clock horizon.
    for k in ('21','23','25','26'):
        assert all(len(v)==3 or i==len(r[k])-1 and len(v)==2
                   for i,v in enumerate(r[k]))
    return pub


def price(u,hits):
    bound=u+164
    gross=bound+sum(c+min(0,s) for v,n,f,s,e,c,z in hits)
    marker=None
    for v,n,f,s,e,c,z in sorted(hits,key=lambda row:row[2]):
        if f>=bound:
            if gross>=1280: marker=(gross,bound,f)
            break
        bound+=c+min(0,s)
    # Once selected, RX masks all IRQs until RETI. A flag that
    # arrives strictly after the bounded first selection cannot
    # delay that ISR; and a second byte cannot complete before
    # return if U + 82 < 640. U is conditioned on this residual
    # path through the next candidate selection.
    first=min((z[2] for z in hits),default=1280)
    if bound>=1280 and u<first and u+82<640:
        marker=(gross,u+82,first,'selected RX before flag')
        bound=u+82
    return gross,bound,marker


def controls():
    h=[(23,1,161,921,1001,85,80),
       (22,2,225,244,734,708,490),
       (21,3,289,736,919,231,183)]
    assert price(160,h)==(1348,242,(1348,242,161,'selected RX before flag'))
    # A tie is not proof of RX winning; O has higher priority.
    tied=[(23,1,160,921,1001,85,80),*h[1:]]
    assert price(160,tied)==(1348,1348,None)
    # A completed RX must precede the next possible byte end.
    assert price(558,[(23,1,600,921,1001,85,80),*[(v,n,f+640,s+640,e+640,c,z)
              for v,n,f,s,e,c,z in h[1:]]])[1]>=640
    # A later flag can be outside the two-RX candidate window.
    assert price(96,[(22,1,0,96,586,708,490),(23,1,0,600,680,85,80),
                     (21,1,1204,1210,1393,231,183)])==(1284,1053,(1284,1053,1204))


def inspect(d,pause):
    r=d['rows']
    pub=calendar(d,pause)
    timelines={int(k):([v[-1] for v in rows],rows) for k,rows in r.items() if k in ('21','22','23')}
    end=d['stop']
    def prices(x,v):
        ends,rows=timelines[v]
        i=bisect_right(ends,x)
        hits=[]
        while i<len(rows):
            f,s,*_,t=rows[i]
            if f>=x+1280:break
            assert len(rows[i])==(4 if v==22 else 3), (x,rows[i])
            c=stream.timer_cost(v,i+1,i+1 in pub)
            assert f<=s<t and t-s<=c,(v,i+1,rows[i],c)
            hits.append((v,i+1,f-x,s-x,t-x,c,t-s));i+=1
        return hits
    rx=r['25']
    i=bisect_right([v[0] for v in rx],d['start'])
    assert rx[i][0]==d['start']+640 and rx[i-1][-1]<rx[i][0]
    totals=[]
    early=[]
    while i<len(rx) and rx[i][0]+1280<end:
        assert len(rx[i])==3
        x,s,t=rx[i]
        j=i+1
        while j<len(rx) and rx[j][0]<=t:
            assert len(rx[j])==3
            t=rx[j][-1];j+=1
        assert j-i<=2 and (j-i==1 or rx[i+1][0]==x+640)
        assert j==len(rx) or rx[j][0]>t
        for ix in range(i,j):
            a,b,c=rx[ix]
            assert c-b==82 and d['reads'][ix][:2]==[a,b+33]
        hits=sum((prices(x,v) for v in (21,22,23)),[])
        assert len({z[0] for z in hits})==len(hits)
        u=t-x-82*(j-i)-sum(min(e,t-x)-max(s,0) for v,n,f,s,e,c,z in hits if s<t-x)
        assert u>=0
        gross,bound,marker=price(u,hits)
        if marker is not None:
            early.append((x,*marker))
            if len(marker)==4:
                assert j-i==1 and rx[i][1]-x<=u
        assert t-x<=bound,(x,t-x,bound)
        totals.append((x,j-i,u,t-x,gross,bound,[(v,n) for v,n,*_ in hits]))
        i=j
    assert all(v[0]+1280>=end for v in rx[i:])
    return totals,early,len(rx)-i


def run(old_a,old_n,new_a,new_n,ca,cn,audit,pa,pn):
    controls()
    bind_pair((old_a,old_n),(new_a,new_n))
    assert pa.read_bytes()==pn.read_bytes() and sha256(pa.read_bytes()).hexdigest()==grant.OBS['pause']
    pause=json.loads(pa.read_bytes())
    raw=audit.read_bytes()
    assert sha256(raw).hexdigest()==head.AUDIT
    source=[json.loads(line) for line in raw.splitlines()]
    assert len(source)==16
    assert {int(x.name) for x in ca.iterdir() if x.name.isdigit()}=={v['start'] for v in source}
    assert {int(x.name) for x in cn.iterdir() if x.name.isdigit()}=={v['start'] for v in source}
    h=sha256();allrows=[];excluded=[]
    for row in source:
        s=row['start']; a=(ca/str(s)).read_bytes()
        assert a==(cn/str(s)).read_bytes()
        assert sha256(a).hexdigest()==row['sha256']
        h.update(a)
        d=json.loads(a)
        groups,early,remaining=inspect(d,pause)
        if remaining: excluded.append((s,remaining))
        stats=(len(groups),sum(r[1]-1 for r in groups),
               *map(max,zip(*(r[2:6] for r in groups))))
        worst=[r for r in groups if r[5]==stats[-1]]
        bad=[r for r in groups if r[5]>=1280]
        allrows.extend(groups)
        print(s,stats,'worst',worst,'early',early,'uncovered',bad,flush=True)
    assert h.hexdigest()==head.TRACE
    stats=(len(allrows),sum(r[1]-1 for r in allrows),
           *map(max,zip(*(r[2:6] for r in allrows))))
    assert stats==(9640,14,419,910,1348,1203)
    assert all(r[5]<1280 for r in allrows)
    assert excluded==[(144010319,1),(145966040,2)]
    print('total',stats,'uncovered',0,'cut exclusions',excluded,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
