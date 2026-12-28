"""Reconcile the longest fulfilled E request after the first pulse on complete Solo block traces."""
from bisect import bisect_right
from collections import deque
import json
from pathlib import Path
import sys
from solo_block_geometry import geometry

INPUTS,PROFILES,BASE=geometry()
ENDS=[row[0] for row in PROFILES]


def longest(d):
    x=[t for t,a,s,r,*_ in d['pulses'] if t>d['commands'][7] and a==0 and s and r]
    assert len(x)==6392 and all(u<v for u,v in zip(x,x[1:]))
    writes=d['eLog']['writes']
    assert all(a[0]<b[0] for a,b in zip(writes,writes[1:]))
    initial=bytes.fromhex(d['eLog']['begin'][1])
    assert initial[:4]==bytes(4) and initial[14:16]==bytes((0,1))
    assert not any(a==0xa44 for _,_,a,*_ in writes)
    words=[r for r in writes if 0xa35<=r[2]<=0xa38]
    controls=d['controls']
    assert controls[0][1]&0x50==0
    signal={t:b&0x50 for t,b,pc in controls[1:]}
    assert len(signal)==len(controls)-1
    dirs={}
    for t,pc,a,v,i,k in writes:
        if a==0xa42:
            assert k==21 and not i and v in (1,255)
            dirs[t-(2 if v==1 else 4)]=1 if v==1 else -1
    assert all(signal[t]==(64 if sign==1 else 0) for t,sign in dirs.items())
    # Pending units form a contiguous signed distance to the live target.
    # A pulse consumes the nearest unit. A receding target withdraws the farthest.
    debt=deque()
    paid=[]
    withdrawals={}
    base=[]
    changes=[]
    q=lead=carry=position=0
    for hi,lo in zip(words[::2],words[1::2],strict=True):
        t,pc,a,v,i,k=lo
        assert hi[0]+2==t and hi[2]==a+1 and hi[4:]==[0,k] and not i
        value=int.from_bytes(bytes((v,hi[3])),'little',signed=True)
        if a==0xa37:
            assert k==17 and not carry and value!=lead
            carry,lead=value-lead,value
            continue
        assert a==0xa35
        delta=value-q
        if k==17:
            if carry:
                assert delta==carry
                carry=0
                kind='lead'
            else:
                assert delta==1
                base.append(bisect_right(x,t))
                kind='base'
            sign=1 if delta>0 else -1
            for _ in range(abs(delta)):
                if debt and debt[-1][1]!=sign:
                    cancelled,_=debt.pop()
                    withdrawals[cancelled]=(t,kind,lead)
                else:
                    debt.append((t,sign))
            changes.append((t,q,value,kind))
        else:
            assert k==21 and not carry and abs(delta)==1
            start,sign=debt.popleft()
            assert sign==-delta
            tick=t-4
            bits=64 if sign==1 else 0
            assert signal[tick]==bits+16 and signal[tick+31]==bits
            idx=2*len(paid)
            assert [r[:3] for r in d['extruder'][idx:idx+2]]==[[tick,sign,True],[tick+31,sign,False]]
            position+=sign
            paid.append((tick-start,start,tick,sign))
        q=value
        assert abs(q)==len(debt) and q+position==len(base)+lead
    assert not (debt or q or lead or carry) and position==734 and base==BASE
    assert len(signal)==len(dirs)+len(d['extruder'])==len(dirs)+2*len(paid)
    age,t,rise,sign=max(paid[1:])
    relevant=[r for r in changes if t<=r[0]<rise]
    first,second=relevant[:2]
    assert first==(t,0,sign,'base') and second[1:]==(sign,2*sign,'base')
    change,=[u for u in dirs if t<u<rise]
    assert dirs[max(u for u in dirs if u<t)]==-sign and dirs[change]==sign
    eligible=second[0]
    assert not any(u<rise and a==0xa43 and v for u,pc,a,v,i,k in writes)
    assert sign==1 and t<eligible<change<rise and rise-change>=40*64
    calls=[r for r in d['rows']['21'] if r[2]>t and r[1]<=rise]
    first_irq,second_irq=calls
    assert eligible<=first_irq[0]<=first_irq[1]<change<first_irq[2]
    assert first_irq[2]<second_irq[0]<=second_irq[1]<rise<second_irq[2]
    a,b,c=(bisect_right(x,u) for u in (t,eligible,rise))
    n,m=(bisect_right(ENDS,i)+15 for i in (a,b))
    assert BASE.index(b)==BASE.index(a)+1 and a<b
    slots=[v for u,_,v,_ in d['depths'] if u<=t][-1:]
    slots.extend(v for u,_,v,_ in d['depths'] if t<u<=rise)
    if d['blockFeed']==7260:
        assert (n,m,a,b,c)==(66,68,2636,2651,2652)
        assert [p[1:4] for p in PROFILES[51:54]]==[(8,1,304),(7,0,304),(8,1,305)]
        assert 304.49999<INPUTS[52][2]*280<304.5
        assert sum(s for u,s,r,*_ in d['extruder'] if r and u<t)==305
        assert len(relevant)==2 and BASE.index(a)==303
        assert {(speed,gain) for u,speed,ptr,gain in d['rates'] if t<=u<rise}=={(1281,150),(1304,150)}
        assert all(u==v for u,v,_ in calls)
    if d.get('supply')=='early':
        # The longest delay need not refer to the same G1 in both images.
        # Compare base pulses at identical X coordinates on N128 and N129.
        nominal={bisect_right(x,u):u for u,old,new,kind in changes if kind=='base'}
        t0,t1=nominal[3840],nominal[3847]
        done={start:span for span,start,end,s in paid}
        previous=dirs[max(u for u in dirs if u<t1)]
        if previous==1:
            assert done[t0]==332 and done[t1]==322
        else:
            assert t1==t and t0 not in done and withdrawals[t0]==(t0+512,'lead',2)
            assert (t0+512,1,0,'lead') in changes
            assert nominal[3855]==eligible and done[t1]==111077
    return dict(feed=d['blockFeed'],start=t,age=age,hold=eligible-t,dir=change-eligible,
                step=rise-change,irq=first_irq[1]-eligible,x=[a,b,c],lines=[n,m],
                slots=[min(slots),max(slots)],changes=len(relevant))


def negatives(d,r):
    t=r['start']
    u=t+r['hold']
    v=u+r['dir']
    step=t+r['age']
    def write(at,addr):
        return next(row for row in d['eLog']['writes'] if row[0]==at and row[2]==addr)
    tests=[(write(t,0xa35),3),(write(u,0xa35),0),(write(step+4,0xa35),3),
           (next(row for row in d['controls'] if row[0]==v),1),
           (next(row for row in d['extruder'] if row[0]==step),1),
           (next(row for row in d['rows']['21'] if row[1]<v<row[2]),0)]
    for row,index in tests:
        old=row[index]
        if index==0 and old!=u:
            row[index]=t
        elif row[0]==v:
            row[index]=old^64
        else:
            row[index]=old+1
        try:
            longest(d)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged trace',row,index))
        finally:
            row[index]=old
    return len(tests)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit('Supply completed full block traces with assertions enabled')
    for fn in map(Path,sys.argv[1:]):
        d=json.loads(fn.read_bytes())
        result=longest(d)
        print(fn.name,json.dumps(result),negatives(d,result),'changes rejected',flush=True)
