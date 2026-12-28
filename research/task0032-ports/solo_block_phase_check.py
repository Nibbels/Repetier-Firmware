"""Reconcile credited N176 starts, planner snapshots and local Advance transitions."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from solo_block_envelope import G,isqrt
from solo_block_gap_check import GAPS,PIN,config,window
from solo_block_phase import LIMITS
from solo_block_pair import LEFT,GROUPS
from solo_block_supply_check import ceiling

PINS={'rate':'df63078c509e5eb85d62ddd50024f33fb015b987ffccf4d2a88502d1b9a834d4',
      'balance':'5220877d54aa42cc15b5adeff222f251b84df3a00f675d12f795d5e3c73d17b4',
      'join':'cfeebd3537798bbde07c29c9c85ef811772236d08cbd0d99a8ad29fdf9bee765'}


def prior(gap):
    h=sha256()
    for ms in (*GAPS,400):
        h.update(sha256((gap/f'wait{ms}.json').read_bytes()).digest())
    assert h.hexdigest()==PIN


def decision(d,sites):
    history=d['depths']
    assert len(history)==100
    changes={}
    depth=history[0][1]
    prev=0
    for t,before,after,pc in history:
        assert prev<t<=d['cut'] and depth==before and 0<after<=40
        assert (after-before,pc) in [(1,94330),(-1,164996)]
        changes[t]=depth=after
        prev=t
    times=list(changes)
    def at(t):
        j=bisect_right(times,t)-1
        assert j>=0 and times[j]<t
        return changes[times[j]]
    t,n,index,q,depth,old,count,start=d['pre'][2]
    assert [n,index,depth,old,count,start]==[176,12,at(t),4752,3,8667]
    assert at(d['commands'][2])>=q>=depth
    vmax=ceiling(n,q,old,count,8)[0]
    reads=[]
    for stamp,num,pc,seen,ptr,flag in d['guards']:
        assert t<stamp and [num,pc,seen,ptr,flag]==[n,sites[len(reads)],at(stamp),0xc63+65*index,0]
        reads.append(seen)
        t=stamp
    assert len(reads)==1+int(reads[0]>=3)
    joined=reads[-1]>=3
    pub,=d['pub']
    stamp,number,k,load,*rest=pub
    assert t<stamp<d['commands'][3] and [number,k,load]==[n,index,at(stamp-1)]
    assert changes[stamp]==load+1 and rest==[vmax,4752,4,8667]
    return q,tuple(reads),load,vmax,joined


def local(d,vmax,load,joined):
    # Fixed entry at X 4876. Two protected slots prevent revising the
    # X 4906 exit via the new tail when fewer than four older slots remain.
    end=vmax if joined else 0
    exit2=31*G+(end*end if load>=4 else 0)
    rates=[isqrt(min(4345**2+k*G,4752**2,exit2+(30-k)*G)) for k in range(31)]
    rates+=[isqrt(min(exit2+k*G,4752**2,end*end+(31-k)*G)) for k in range(1,32)]
    expected=[(k+1,v,10,152) if k<30 else (k+1,v,11,147) for k,v in enumerate(rates[:-1])]
    if not joined:
        expected.append((62,0,11,147))
    expected.append((62,end,12,150))
    # X 4938 can have been followed by the entry to the next update.
    if len(d['rates'])==len(expected)+1:
        expected.append((63,min(vmax,isqrt(end*end+G)),12,150))
    prev=0
    for (t,v,ptr,g),(i,w,slot,gain) in zip(d['rates'],expected,strict=True):
        assert prev<t<=d['cut'] and bisect_right(d['x'],t)==i
        assert (v,ptr,g)==(w,0xc63+65*slot,gain)
        prev=t
    # The cut is an instruction boundary, not a guarantee of a complete
    # update *after* X 4938. Keep every rate and check any unfinished entry.
    if len(d['rates'])!=len(d['locked']):
        t=d['rates'][-1][0]
        assert len(d['rates'])==len(d['locked'])+1 and d['x'][-1]<t<=d['cut']<t+63
        assert len(d['timer'][-1])==2 and not any(w[0]>=t for w in d['writes'])
        d=dict(d,rates=d['rates'][:-1])
    return window(d,shift=d['shift'])


def inspect(d,sites):
    assert d['byteCount']>=71+166*22 and len(d['rx'])==len(d['reads'])==110
    last=latency=0
    for (end,read,_),(ready,service,done) in zip(d['reads'],d['rx'],strict=True):
        assert end==ready and last<=service and end<=service and read==service+33<done<=d['cut']
        last=done
        latency=max(latency,read-end)
    q,guards,load,vmax,joined=decision(d,sites)
    rate,lead,target,clock,actual,halt,empty,gap=local(d,vmax,load,joined)
    assert bool(halt)!=joined and not empty and bool(clock>0)==(lead==11)
    return (rate,lead,target),guards,q,actual,load,vmax,joined,clock,gap,latency


def negatives(raw,sites):
    for key,i,j in [('guards',0,2),('guards',0,3),('pre',2,3),('pub',0,4),
                    ('rates',30,1),('rates',61,2),('rx',17,1),('reads',0,2),
                    ('locked',23,2),('depths',3,2)]:
        d=json.loads(raw)
        d[key][i][j]+=1
        try:
            inspect(d,sites)
        except AssertionError:
            continue
        raise AssertionError(('accepted altered field',key,i,j))


def verify(folder,kind,gap,sites):
    origin=LIMITS[kind]
    outcomes={}
    pairs={}
    digest=sha256()
    partial=[]
    needed={s+side:(name,side) for batch in GROUPS.values() for name,s in batch.items()
            if name.rstrip('AB')==kind for side in (0,1)}
    with (folder/kind/'starts.jsonl').open('rb') as f:
        for i,raw in enumerate(f):
            digest.update(raw)
            d=json.loads(raw)
            shift=d['shift']
            assert d['ms']==origin and shift not in outcomes
            if i<2:
                old=json.loads((gap/f'wait{origin+5*i}.json').read_bytes())
                assert shift==80000*i and all(d[k]==v for k,v in old.items() if k not in ('split','ms'))
            if not i:
                split=d['split']
            assert d['split']==split
            if len(d['rates'])!=len(d['locked']):
                partial.append(shift)
            outcomes[shift]=inspect(d,sites)
            if shift in needed:
                pairs[needed[shift]]=d
                negatives(raw,sites)
    def choice(i):
        (rate,lead,target),guards,q,actual,load,vmax,joined,*_=outcomes[i]
        return dict(rate=target==11,balance=lead==11,join=joined)[kind]
    a,b=0,80000
    order=[a,b]
    assert choice(a) and not choice(b)
    while b-a>1:
        m=(a+b)//2
        order.append(m)
        if choice(m):
            a=m
        else:
            b=m
    assert a==LEFT[kind] and set(pairs)==set(needed.values())
    band=range(b-320,b+320)
    assert list(outcomes)==list(dict.fromkeys([*order,*band]))
    assert (folder/kind/'wait400.json').read_bytes()==(gap/'wait400.json').read_bytes()
    flips=[i for i in band[1:] if choice(i)!=choice(i-1)]
    assert flips==sorted(i for i,(_,side) in needed.items() if side)
    print(kind,digest.hexdigest(),len(outcomes),'partial',partial,'RX',max(v[-1] for v in outcomes.values()))
    print('band',Counter(choice(i) for i in band),'flips',flips)
    print('depths',Counter(outcomes[i][:7] for i in band))
    print('snapshot changed',[i for i,r in outcomes.items() if r[2]!=r[3]])
    for i in sorted(needed):
        print(i,outcomes[i])
    assert digest.hexdigest()==PINS[kind]
    return pairs


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('Supply OBJDUMP original-build reference-gap phase-root booking.json')
    objdump,original,gap,folder,booking=(Path(x).resolve() for x in sys.argv[1:])
    sites=config(objdump,original,'reference',booking)[1]
    prior(gap)
    for name in LEFT:
        verify(folder,name,gap,sites)
    print('Three 640-clock bands, 160 changes rejected, releaseProof=False')
