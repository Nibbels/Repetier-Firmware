"""Reconcile adjacent starter cycles with both guard decisions and the foreground demand."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
import solo_dual_join_check as joins
from solo_dual_cost_check import profile,load,baseline
from solo_join_budget import price
from solo_join_clock import search,CUTS,TRACES,DELAY


def audit(delta,d,p,ins,reference,stop):
    i,rem=divmod(delta,640)
    assert i==d['index']==p['index'] and d['start']==143621339+DELAY+delta
    if not rem:
        assert d==reference[i]
    if not delta:
        baseline(d,p,stop)
    with patch.object(joins.original,'DELAY',DELAY+rem):
        outcomes,gaps,rx,depth,lag=joins.observe(d)
        stats=profile(d,p,ins)
        demand=price(d,p,stats)
        joins.original.controls(joins.prefix(d))
        assert joins.controls(d)==8
    for j in (0,1):
        assert (gaps[j][0]<10000)==(outcomes[j]=='join')
        assert stats[j]['result']==outcomes[j]
    return outcomes,gaps,stats,demand


# Left offset from the 275 ms control. Each right offset is one CPU clock later.
# First differing foreground branch, last RX head load with different counts,
# received bytes through the end of RX, and change in the two dispatch times.
EDGES={
    -56999:(0xf64e,0xf648,21,20,40538,11101),
    -53416:(0xf64e,0xf648,9,8,-68,-68),
    -51996:(0xf64e,0xf648,2,1,3456,3422),
    -51575:(0xf5ee,0xf5e4,1,0,-6626,-1128),
    -49100:(0xf64e,0xf648,22,21,32095,9933),
    -48473:(0xd604,0xf18a,22,21,-3161,1051),
    -39560:(0xf64e,0xf648,16,8,27704,9538),
}


def capture(d,p):
    rx=p['rows']['25']
    assert len(rx)>=110
    for j,(due,chosen,end) in enumerate(rx[:110],1):
        assert due==d['start']+j*640 and chosen>=due and end==chosen+82
        if j<=44:
            assert d['reads'][j-1][:2]==[due,chosen+33]
    return p['foreground'],rx[:110],p['rows']['17'],p['rows']['22']


def transition(left,first,second,d0,d1,ins):
    a,x,m,h=first
    b,y,n,g=second
    k=next(i for i,(u,v) in enumerate(zip(a,b)) if u[1]!=v[1])
    branch,head,count0,count1,shift0,shift1=EDGES[left]
    assert a[k-1][1]==b[k-1][1]==branch and ins[branch][1] in ('brne','breq')
    assert all(t+1==s for (t,_,_),(s,_,_) in zip(x,y,strict=True))
    assert ins[head][1]=='lds' and '0x0626' in ins[head][2]
    # No RX can be active during a foreground load. Count completed
    # RX handlers at the load, not the current ring occupancy.
    def done(rows,t):
        assert not any(start<t<end for due,start,end in rows)
        return sum(end<=t for due,start,end in rows)
    i=next(i for i in reversed(range(k)) if a[i][1]==head and done(x,a[i][0])!=done(y,b[i][0]))
    assert (done(x,a[i][0]),done(y,b[i][0]))==(count0,count1)
    assert (shift0,shift1)==tuple(d1['commands'][j]-d0['commands'][j] for j in (0,1))
    t=b[i][0]
    if left!=-39560:
        assert count0==count1+1 and x[count1]==[t,t,t+82]
        assert a[i][0]==t+82 and y[count1]==[t+1,t+2,t+84]
    else:
        assert count0-count1==8 and t==147987463 and a[i][0]==t+5240
        assert [t,t,t+5240] in m and [t+2,t+2,t+5242] in n
        for offset,rx,compb in ((0,x,h),(2,y,g)):
            begin=t+offset
            adjacent=lambda r:begin<=r[1]<r[-1]<=begin+5240
            assert sum(map(adjacent,rx))==8 and sum(map(adjacent,compb))==2
    print('branch',hex(branch),'sample',hex(head),'received',count0,count1,'dispatch delta',shift0,shift1)


def main(objdump,root,stop,dual,prev,folder):
    ins=load(objdump,root)
    reference={d['index']:d for d in joins.trials(dual,prev)}
    earlier={i:joins.observe(d)[0] for i,d in reference.items()}
    toggles=[(i,j) for i in range(-100,50) for j in (0,1)
             if (earlier[i][j]=='join')!=(earlier[i+1][j]=='join')]
    assert toggles==list(CUTS)
    records={}
    cuts={}
    digest=sha256()
    with (folder/'prices.jsonl').open('rb') as f:
        for line in f:
            digest.update(line)
            delta,d,p=json.loads(line)
            assert delta not in records
            result=audit(delta,d,p,ins,reference,stop)
            recordings=capture(d,p)
            if delta in EDGES or delta-1 in EDGES:
                cuts[delta]=recordings
            records[delta]=d,result
    assert sha256((folder/'control.json').read_bytes()).hexdigest()==TRACES[8000000]
    assert digest.hexdigest()=='6f6a88b83fb920ef09eeea1a95ddeb98be409ce7dab304780b089e6435ffcd0a'
    assert len(records)==78
    visited={0}
    def read(delta):
        visited.add(delta)
        return tuple(v=='join' for v in records[delta][1][0])
    pairs=search(read)
    assert visited==records.keys() and {r[2] for r in pairs}==EDGES.keys()
    assert json.loads((folder/'grid.jsonl').read_text())==[list(r) for r in pairs]
    for i,which,left,right,first in pairs:
        d0,r0=records[left]
        d1,r1=records[right]
        assert right==left+1 and d1['start']==d0['start']+1
        assert all(t+1==s and x==y for (t,a,x),(s,b,y) in zip(d0['reads'],d1['reads'],strict=True))
        print('PAIR',i,238+which,left,right,first)
        transition(left,cuts[left],cuts[right],d0,d1,ins)
        for d,(outcomes,gaps,stats,demand) in ((d0,r0),(d1,r1)):
            print(' ',d['start']-143621339,outcomes,gaps,'wait',[r['wait'] for r in stats],
                  'spare',[r['spare'] for r in stats],'need',demand[1:3])
    print(len(pairs),'pairs',12*len(records),'controls, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply OBJDUMP reference-build stop275.json dual join clock')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
