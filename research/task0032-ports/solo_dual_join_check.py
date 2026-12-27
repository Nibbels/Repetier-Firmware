"""Both lookahead decisions, E transitions, queue depth and admission of N239."""
from bisect import bisect_right
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import solo_join_check as original
from solo_join_sweep import GRID,TRACES
from solo_endpoint_binary import packets


def prefix(d):
    y=d['b']
    part={k:d[k] for k in ('index','start','dispatch','a','b','probes')}
    part.update(queue=[r for r in d['queue'] if r[0]<y],reads=d['reads'][:22],
                commands=[t for t in d['commands'] if t<y])
    return part


def observe(d):
    first=original.analyze(prefix(d))
    x=d['slots']
    assert len(x)==33 and x[:2]==[d['a'],d['b']]
    assert all(a<b for a,b in zip(x,x[1:]))
    v,w=x[-2:]
    t=d['start']
    ages=[]
    for j,((due,at,b),byte) in enumerate(zip(d['reads'][22:],packets()[224],strict=True),23):
        assert due==t+j*640 and b==byte and 33<=at-due<1280
        ages.append(at-due)
    assert all(a[1]<b[1] for a,b in zip(d['reads'],d['reads'][1:]))
    assert d['reads'][-1][1]<d['commands'][1]
    assert all(a<b for a,b in zip(d['commands'],d['commands'][1:]))
    pubs=[]
    retires=[]
    q=4
    last=147950000
    for at,old,new,pc in d['queue']:
        assert last<at<w and old==q and abs(q-new)==1 and 0<new<=40
        assert pc==(0x1707a if new>q else 0x28484)
        (pubs if new>q else retires).append((at,new))
        q=new
        last=at
    pub=pubs[1][0]
    assert len(retires)==5 and v<retires[4][0]<w
    assert d['commands'][1]<pub<d['commands'][2] and pub<v
    second=d['second']
    last=d['commands'][1]
    for at,n,pc,q,r,p,z,irq in second:
        assert n==239 and last<at<pub and q==next((b for u,a,b,c in reversed(d['queue']) if u<=at),4)
        assert irq==0
        if pc in (0x170f2,0x175e8):
            assert q==r and at==last+2
        last=at
    pc=[r[2] for r in second]
    assert pc[:2]==[0x170ee,0x170f2] and all(q[6]==3301 for q in second)
    limit=retires[2][0]
    assert (second[0][3]<3)==(second[0][0]>limit)
    selected=None
    if second[0][3]<3:
        assert pc[2:]==[0x171f4]
        selected='first'
    else:
        assert pc[2:4]==[0x175e4,0x175e8]
        assert second[2][5]==2455 and (second[2][3]<3)==(second[2][0]>limit)
        if second[2][3]<3:
            assert pc[4:]==[0x17600,0x17604]
            selected='second'
        else:
            assert pc[4:]==[0x175ec] and second[-1][5]>0
            selected='join'
    # Match the 30 internal steps of N238, its final transition and
    # the activated N239 slot to changes in the queue.
    interior=[]
    active=[]
    for at,rate,ptr,gain in d['rates']:
        # Execution stops on the first observation boundary after the
        # edge. A rate call for the first completed step can follow it.
        if at>w:
            assert [at,rate,ptr,gain]==d['rates'][-1] and [ptr,gain]==[3301,152]
            assert rate>0 and at-w<1072
            continue
        assert x[1]<at<w
        if at<v:
            assert [ptr,gain]==[3236,147] and rate>0
            interior.append(bisect_right(x,at))
        else:
            active.append((rate,ptr,gain))
    assert interior==list(range(2,32)),interior
    if selected=='join':
        assert active==[(2455,3301,152)]
    else:
        assert active==[(0,3236,147),(0,3301,152)],active
    lead=[]
    balances={}
    for hi,lo in zip(d['stores'][::2],d['stores'][1::2],strict=True):
        when,pc,a,val,i,k=lo
        assert hi[0]+2==when and hi[2]==a+1 and not hi[4] and not i and hi[5]==k
        assert k in (17,21) and a in (0xa35,0xa37)
        value=int.from_bytes(bytes([val,hi[3]]),'little',signed=True)
        if a==0xa37:
            assert k==17
            lead.append((when,value))
        else:
            balances[when]=value
    gaps=[]
    for j,decision in [(1,first['result']),(32,selected)]:
        a,b=x[j-1:j+1]
        prior=next(n for u,n in reversed(lead) if u<a)
        debt=next(n for u,n in reversed(balances.items()) if u<a)
        values=[(u,n) for u,n in lead if a<u<b]
        rv=[u for u,s,r,n in d['edges'] if a<u<b and r and s==-1]
        if j==32 and decision=='join':
            assert not values and not rv and prior==5 and debt==0
        else:
            (at,value),=values
            if decision=='join':
                assert (j,prior,value,debt)==(1,7,6,-1)
            else:
                assert (prior,value,debt)==(2,0,0)
            assert len(rv)==2 and at+10<rv[0]
            assert balances[at+10]==debt+value-prior==-2
            assert balances[rv[0]+4]==-1 and balances[rv[1]+4]==0
            pairs=[(u,r) for u,s,r,n in d['edges'] if a<u<b and s<0]
            assert pairs==[(rv[0],True),(rv[0]+31,False),(rv[1],True),(rv[1]+31,False)]
        gaps.append((b-a,len(rv)))
    return (first['result'],selected),gaps,max(ages),retires[4][1],second[0][0]-retires[2][0]


def trials(folder,prev):
    raw=(folder/'grid.jsonl').read_bytes()
    assert sha256((folder/'control.json').read_bytes()).hexdigest()==TRACES[8000000]
    assert sha256(raw).hexdigest()=='8563ca421265a9fa19ac7c44a1d4972361d4ec08ed05b98f41d929fbad45d58a'
    original_file=(prev/'grid.jsonl').read_bytes()
    assert sha256(original_file).hexdigest()=='5f636aad084c0a10abc35aa6f6dec98551b00fb7fe598cdbc1432b30b2193b77'
    rows=list(map(json.loads,raw.splitlines()))
    assert [r['index'] for r in rows]==[0]+[j for j in GRID if j]
    for d,old in zip(rows,map(json.loads,original_file.splitlines()),strict=True):
        assert prefix(d)==old
        yield d


def controls(d):
    # Corrupt the additional observations without changing the earlier prefix.
    cases=[('reads',-1,2),('second',0,3),('second',1,4),('second',-1,2),
           ('rates',-1,3),('queue',-1,1)]
    cases.extend([('edges',next(i for i,row in enumerate(d['edges']) if d['a']<row[0]<d['b'] and row[1]<0),1),
                  ('stores',next(i for i,row in enumerate(d['stores']) if d['a']<row[0]<d['b'] and row[2]==0xa37),3)])
    for key,index,col in cases:
        other=deepcopy(d)
        other[key][index][col]^=1
        try:
            observe(other)
        except AssertionError:
            continue
        raise AssertionError((d['index'],key,index,col))
    return len(cases)


def main(root,previous):
    counts=Counter()
    ranges={}
    rx=0
    after_commit=[]
    checks=0
    for d in trials(root,previous):
        key,gaps,age,left,delta=observe(d)
        i=d['index']
        counts[key]+=1
        if key[1]=='join':
            pub=[(t,a) for t,a,b,p in d['queue'] if b>a][1]
            if pub[1]==2:
                at=[t for t,a,b,p in d['queue'] if b<a][2]
                after_commit.append((i,d['second'][2][0]-at,pub[0]-at))
        ranges.setdefault(key,[]).append((i,gaps[0][0],gaps[1][0],gaps[0][1],gaps[1][1],age,left,delta))
        rx=max(rx,age)
        checks+=controls(d)
    for k,v in sorted(ranges.items()):
        print(k,len(v),[(min(q),max(q)) for q in zip(*v)])
    assert counts=={('first', 'first'): 76, ('first', 'second'): 8, ('join', 'first'): 1, ('join', 'join'): 17, ('join', 'second'): 20, ('second', 'first'): 28, ('second', 'second'): 1}
    assert rx==654
    assert checks==8*len(GRID)
    assert after_commit==[(-82,-1681,6158)],after_commit
    print('max N239 RX',rx,'controls',checks,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply completed second and first sweep')
    main(*map(Path,sys.argv[1:]))
