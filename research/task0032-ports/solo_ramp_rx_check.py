"""Cross-check every long opening and all sampled N20..N22 branches on #2995 Solo.

Run after solo_ramp_guard.py. Supply ARDUINO ramp-traces-dir replay-dir.
"""
from collections import Counter
import json
from pathlib import Path
import sys
import solo_ramp_guard as guard


def chain(row,first_age,all_packets=False):
    assert row[0][0]==first_age
    assert len(row)==30 if all_packets else 2<=len(row)<10
    for i,(age,end) in enumerate(row):
        assert 33<=age<1280 and end==age+49
        if i:
            assert age-33+640>row[i-1][1]
        if not all_packets:
            assert (end<640)==(i==len(row)-1)


def audit(d,x,a):
    assert a['case']==d['case'] and a['stores']>0 and a['status']==len(d['reads'])
    h=a['histo']
    assert len(h)==1280 and h[0]==0 and all(type(n) is int and n>=0 for n in h)
    top=max(k for k,n in enumerate(h) if n)
    assert 558<top<=1247
    brackets=a['brackets']
    least=Counter()
    for i,(edge,(p,u,t)) in enumerate(zip(x,brackets,strict=True)):
        assert edge==u and p<u<=t and (not i or brackets[i-1][2]<=p)
        least[t-max(p+1,x[0])+1]+=1
    assert all(n<=h[k] for k,n in least.items())
    # Arrival range is closed. Subtract the suffix of the very last
    # instruction interval after the last X rise.
    points=x[-1]-x[0]+1
    assert sum(k*n for k,n in enumerate(h))==points+brackets[-1][2]-x[-1]
    measured=Counter()
    second=finish=pairs=offsets=threes=third=triples=0
    prev=x[0]-1
    peak,at,packet=a['peak']
    assert peak==top-1
    hit=False
    for p,t,first,rows in a['follow']:
        assert first==max(p+1,x[0]) and prev<=first<=x[-1]
        assert len(rows)==min(t-558,x[-1])-first+1>0
        measured[t-first+1]+=1
        prev=t+1
        for due,row in enumerate(rows,first):
            chain(row,t+33-due)
            assert len(row) in (2,3)
            if len(row)==3:
                threes+=1
                third=max(third,row[2][0])
                # Delay d2 by j clocks, then d3 by j+k clocks.
                # A completion exactly at RETI is included.
                triples+=sum(row[1][1]-639-j for j in range(min(row[0][1],row[1][1])-639))
            second=max(second,row[1][0])
            finish=max(finish,row[1][1])
            pairs+=row[0][1]-640+1
            offsets+=1
        if first==at:
            assert packet[:len(rows[0])]==rows[0]
            chain(packet,peak+33,True)
            hit=True
    assert hit and measured=={k:n for k,n in enumerate(h) if n and k>=559}
    if d['case']!='dry':
        def window(v):
            return [[z-at for z in row] for row in d['rows'][v] if at<row[-1] and row[1]<at+peak]
        assert [row[1] for row in window('17')]==[365]
        assert [row[1:] for row in window('22')]==[[530,613,1015]]
        assert [row[1:] for row in window('23')]==[[1016,1096]]
        assert peak==1097 and threes==155 and triples==632710
        assert packet[:3]==[[1130,1179],[745,794],[244,293]]
    return dict(arrivals=points,openings=sum(h),first=top+32,overlaps=offsets,
                threes=threes,third=third,triples=triples,pairs=pairs,second=second,secondEnd=finish,peakAt=at,
                burstMax=max(r for r,e in packet),burstTailMax=max(r for r,e in packet[1:]))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    archive,folder,replay=(Path(q).resolve() for q in sys.argv[1:])
    guard.ramps.linked(archive)
    assert guard.transport(archive)==33
    for name in ('dry','wet','split'):
        raw=(folder/f'{name}.json').read_bytes()
        assert raw==(replay/f'{name}.json').read_bytes()
        d=json.loads(raw)
        x,_=guard.trace(d,name)
        a=json.loads((replay/f'{name}-rx.json').read_bytes())
        print(name,audit(d,x,a))
    three=next(row for *_,rows in a['follow'] for row in rows if len(row)==3)
    for row,k in ((three[2],0),(a,'status'),(a['histo'],1),(a['brackets'][0],1),
                  (a['follow'][0],2),(a['follow'][0][3][0][0],0),
                  (a['follow'][0][3][0][1],1),(a['peak'],1),(a['peak'][2][-1],0)):
        row[k]+=1
        guard.reject(audit,d,x,a)
        row[k]-=1
    print('9 negative controls, releaseProof=False')
