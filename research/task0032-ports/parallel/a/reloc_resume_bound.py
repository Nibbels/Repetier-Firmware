"""X44 #3006/#1442. Same six inputs as reloc_resume.py. No simulation."""
from bisect import bisect_left,bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys
import reloc_resume as resume

FRAME=640
SPAN=2*FRAME
RX=82
LIMIT=SPAN-1-2*RX
A,B,P,O=231,632,992,85


def process(d,n):
    # U = CPU outside RX and Timer0. Count all Timer1-owned intervals,
    # resumed foreground and any TX remainder exactly once. Only Timer1 nests.
    rows=d['rows']
    assert set(rows)=={'17','21','22','23','25','26'}
    first=68+(238-15)*22
    last=first+(22*17 if n==254 else 760)
    low=rows['25'][first][0]
    high=rows['25'][last-1][0]+SPAN
    assert high<rows['17'][-1][-1] and low==d['packets'][223][1]+FRAME
    pub={idx for idx,*_ in d['published']}
    cuts=[]
    sources={}
    for vector in (17,21,22,23,25,26):
        part=[]
        for i,(f,s,*_,r) in enumerate(rows[str(vector)],1):
            if r<=low or f>=high:continue
            assert f<=s<r
            if vector==22:
                assert (i in pub)==(i%32==0)
            price={21:A,22:P if i in pub else B,23:O,25:RX,26:84}.get(vector)
            if price is not None:
                assert r-s<=price
                cuts.append((s,r,vector))
            part.append((f,s,r,price))
        assert all(g>f and r<=v for (f,s,r,_),(g,v,*_) in zip(part,part[1:]))
        if vector in (21,22,23):
            sources[vector]=[r for _,_,r,_ in part],part
    cuts.sort()
    assert all(r<=u for (s,r,v),(u,w,k) in zip(cuts,cuts[1:]))
    ends=[r for s,r,v in cuts]
    packet=[end for num,start,end in d['packets']]
    def charge(x,v):
        nonlocal bmax
        # Even a flag appearing after this particular RX-RETI is charged if
        # due before x+1280. An old duty completed by x cannot contribute.
        times,events=sources[v]
        i=bisect_right(times,x)
        if i==len(times) or events[i][0]>=x+SPAN:return 0
        assert i+1==len(times) or events[i+1][0]>=x+SPAN
        f,s,r,price=events[i]
        if v==22:bmax=max(bmax,r-s)
        # Only credit already executed cycles of a non-nesting B.
        return price-(max(0,x-s) if v==22 else 0)

    gaps=doubles=peak=rest=with_a=bmax=0
    outside=[]
    i=first
    while i<last:
        x,q,r=rows['25'][i]
        assert rows['25'][i-1][-1]<x
        j=i+1
        if j<last and rows['25'][j][0]<=r:
            assert rows['25'][j][0]==x+FRAME
            r=rows['25'][j][-1]; j+=1; doubles+=1
        assert j==len(rows['25']) or rows['25'][j][0]>r
        gaps+=1
        # Integrate the disjoint pieces between closed interrupts. RX time
        # and the exact observed read age are not inputs to the cost caps.
        start=x; u=0; count=0
        k=bisect_right(ends,x)
        while start<r:
            s,t,v=cuts[k]; k+=1
            assert s<r and start<t<=r
            if v==26:
                assert s<x
                u+=t-start
            else:
                u+=max(0,s-start)
            if v==25:
                assert t-s==RX
                count+=1
            start=t
        assert count==j-i
        a,b,o=(charge(x,v) for v in (21,22,23))
        bound=u+a+b+o+2*RX
        if d['ms']==275 and x==low+84*FRAME:
            f,s,_,end=rows['22'][33631]
            assert (s-low,end-low,u,b,bound)==(53431,53916,167,P-329,994)
            assert bound+(x-s)==1323>=SPAN
        if d['ms']==500 and x==low+103*FRAME:
            assert (j-i,q+33-x,rows['25'][i+1][1]+33-x,r-x)==(2,636,719,768)
            assert (u,b,bound)==(271,B,1067)
        if bound>=SPAN:
            outside.append([15+bisect_left(packet,x),x-low,bound])
        rest=max(rest,u); with_a=max(with_a,u+a)
        peak=max(peak,bound)
        i=j
    assert gaps+doubles==last-first
    # Alternative using a common B price on the actual flag calendar.
    span_b=max([r-s for f,s,r,p in sources[22][1]],default=0)
    assert bmax<=488 and with_a<=472 and with_a+558+O<=LIMIT
    return dict(gaps=gaps,pairs=doubles,own=rest,ownPlusA=with_a,measuredB=bmax,allB=span_b,
                fullPrices=peak,exceptions=outside)


def main(a,b,c,d,*z):
    resume.verify_pair(z)
    out={}
    for ms,pin in resume.PINS.items():
        name=str(ms)+'.json'
        raw=((a if ms<275 else b)/name).read_bytes()
        assert sha256(raw).hexdigest()==pin and raw.count(resume.PILOT.encode())==1
        assert ((c if ms<275 else d)/name).read_bytes()==raw.replace(resume.PILOT.encode(),resume.NATIVE.encode())
        trace=json.loads(raw)
        resume.check(trace)
        out[ms]={n:process(trace,n) for n in (254,273)}
        wire=resume.wire(trace,trace['packets'][223][1]+FRAME)
        assert out[ms][273]['pairs']==wire['N273'][1]
        assert out[ms][254]['pairs']==wire['N254'][1]
    assert [out[m][273]['fullPrices'] for m in (275,500)]==[1245,1133]
    assert [out[m][254]['fullPrices'] for m in (275,500)]==[1242,1133]
    assert [[v[0] for v in out[m][273]['exceptions']] for m in out]==[[253,263,263],[243,265],[],[]]
    assert max(out[m][273]['ownPlusA'] for m in out)==472
    assert 472+558+O+2*RX==SPAN-1 and 472+559+O+2*RX==SPAN
    print(json.dumps(dict(bounds=out,conditional=True,releaseProof=False),sort_keys=True))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    main(*map(Path,sys.argv[1:]))
