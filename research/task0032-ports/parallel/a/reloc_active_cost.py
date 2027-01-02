"""X44 V1 active N88. Bound each full RX group through the last job byte."""
from bisect import bisect_right
from itertools import pairwise
import reloc_reg_stream as stream


def audit(d):
    pub=stream.stream.calendar(d)
    r=d['rows']
    assert d['releaseProof'] is False
    rx=r['25']
    assert len(rx)==len(d['reads'])==4056 and all(y[0]-x[0]>=640 for x,y in pairwise(rx))
    last=rx[-1][0]+1280
    assert min(r[k][-1][-1] for k in ('17','22','23'))>last
    ends={k:[a[-1] for a in r[k]] for k in ('21','22','23')}
    result=[]
    i=0
    while i<len(rx):
        x,u,t=rx[i]
        j=i+1
        if j<len(rx) and rx[j][0]<=t:
            t=rx[j][-1]
            j+=1
        assert j==len(rx) or t<rx[j][0]
        for ix in range(i,j):
            a,b,c=rx[ix]
            assert a<=b and c-b==82 and d['reads'][ix][:2]==[a,b+33]
        own=t-x-82*(j-i)
        hits=[]
        for k,finish in ends.items():
            n=bisect_right(finish,x)
            if n==len(finish):continue
            f,s,*_,e=r[k][n]
            if f>=x+1280:continue
            assert n+1==len(finish) or r[k][n+1][0]>=x+1280
            c=262 if k=='21' else stream.stream.timer_cost(int(k),n+1,n+1 in pub)
            assert f<=s<e and e-s<=c
            hits.append((int(k),n+1,f-x,s-x,e-x,c,e-s))
            if s<t:
                assert e<=t
                own-=e-max(x,s)
        assert own>=0
        # First try two RX, overflow and whole candidate costs, including
        # services already executing. Check the actual selection windows
        # separately for cases where these independent maxima do not fit.
        charges={str(k):c for k,n,f,s,e,c,z in hits}
        gross=own+164+85+charges.get('21',0)+charges.get('22',0)
        all_a=gross+(0 if '21' in charges else 262)
        _,bound,marker=stream.price(own,hits)
        assert t-x<=bound<1280
        if marker and len(marker)==4:assert j-i==1 and u-x<=own
        margin=None
        if gross>=1280:
            # The only two exceptions to a blanket overflow charge are
            # before any E compare. Both neighbours exclude overflow.
            assert x in (114662736,114698576) and set(charges)=={'22'}
            oi=bisect_right(ends['23'],x)
            assert ends['23'][oi-1]<=x and r['23'][oi][0]>=x+1280
            assert r['21'][0][0]>x+1280 and gross-85<1280
        if all_a>=1280 and gross<1280:
            ai=bisect_right(ends['21'],x)
            assert '21' not in charges and ai<len(ends['21'])
            previous=ends['21'][ai-1] if ai else 0
            nxt=r['21'][ai]
            assert previous<=x and nxt[0]>=x+1280
            margin=(x-previous,nxt[0]-x-gross)
        result.append((x,j-i,t-x,own,gross,all_a,bound,hits,marker,margin))
        i=j
    assert [v[0] for v in result if v[4]>=1280]==[114662736,114698576]
    return result


def report(rows):
    assert sum(v[1] for v in rows)==4056
    a=[v[9] for v in rows if v[9]]
    return [len(rows),sum(v[1]==2 for v in rows),*[max(v[k] for v in rows) for k in (2,3,4,6)],
            sum(v[5]<1280 for v in rows),len(a),sum(v[4]>=1280 for v in rows),
            *[min(w[k] for w in a) for k in range(2)]]


def suffix(rows,start):
    after=[v for v in rows if v[0]>=start]
    assert after[0][0]==start+640 and sum(v[1] for v in after)==2645
    charged=[]
    gaps=[]
    for x,n,duration,own,gross,full,bound,hits,marker,margin in after:
        # Permit a 322-clock B even where there was no B in the trace.
        cap=max([322]+[c for k,j,f,s,e,c,z in hits if k==22])
        all_a=own+164+85+cap+262
        if all_a>=1280:
            assert cap==708 and all_a==gross+262 and margin and gross<1280
            gaps.append((x,own,margin[0],margin[1]))
        else:
            assert not margin
            charged.append(all_a)
    assert len(gaps)==(4 if start==148070422 else 3)
    return [len(after),len(charged),max(charged),*[max(v[k] for v in after)
            for k in (2,3,4,6)]],gaps
