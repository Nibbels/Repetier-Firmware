"""Reconstruct queued energy with limited tail visibility and two protected slots."""
from bisect import bisect_right
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import solo_block_envelope as base
from solo_block_envelope import END,PROFILES,G,isqrt

PAIR_PIN='3dca92679ca53ad664a37edf82f05bfcb946dc3a5d87e7bfba2a29eb3837eb34'


def admissions(d,caps,slots):
    events=d['depths']
    times=[]
    depth=0
    posted={}
    for t,before,after,pc in events:
        assert before==depth and 0<=after<=40 and (not times or t>times[-1])
        assert (after-before,pc) in ((1,94330),(-1,164996))
        if after>before:
            posted[t]=before
        times.append(t)
        depth=after
    def at(t):
        j=bisect_right(times,t)
        return events[j-1][2] if j else 0
    assert not depth
    guards=defaultdict(list)
    for r in d['guards']:
        guards[r[1]].append(r)
    log=d['rateTrace']
    assert posted=={t:load for t,n,index,load,*_ in log['pub']}
    pub={(n,index):(t,load,v) for t,n,index,load,v,*_ in log['pub']}
    for i,(t,n,index,q,depth,*_) in enumerate(log['pre']):
        start,finish=d['commands'][7+i:9+i]
        assert start<t<finish and at(t)==depth
        if not depth:
            assert q==4 and not at(t)
        else:
            assert at(start)>=q>=depth and q-depth<=1
        g=guards[n]
        assert len(g)==(1 if not depth else 2)
        for record,pc in zip(g,(94446,95716)):
            u,num,site,read,ptr,flag=record
            assert t<u<finish and [num,site,read,ptr,flag]==[n,pc,at(u),0xc63+65*index,0]
            t=u
        joined=len(g)==2 and g[0][3]>=3 and g[1][3]>=3
        repeat=(n,index) not in pub
        if repeat:
            assert joined and slots[i]==slots[i-1]
            count=g[-1][3]
        else:
            u,load,v=pub[n,index]
            assert t<u<finish and posted[u]==load and caps[i]==v
            count=load+1
        assert not joined or count>=4
        if joined:
            # Sufficient sameGrid E jump condition, including both one-sided
            # zero-step cases. The other coordinates are pure positive X.
            a,b=PROFILES[i-1:i+1]
            diff=abs(a[1]*b[2]-a[2]*b[1])
            assert diff*min(caps[i-1:i+1])<(9*280-3)*a[1]*b[1]
        yield i,joined,repeat,count


def reserve(d,caps,slots):
    # One row per distinct publication, including recycled ring positions.
    # A row holds length, cap, reserved exit energy and connection to its left.
    seq=[]
    ids=[]
    stops={END[-1]}
    for i,joined,repeat,count in admissions(d,caps,slots):
        if i and not joined:
            stops.add(END[i])
        if repeat:
            seq[-1][0]+=PROFILES[i][1]
        else:
            seq.append([PROFILES[i][1],caps[i],0,joined])
        ids.append(len(seq)-1)
        # Snapshot model. After publication the immediate predecessor needs
        # four slots, its predecessor five, and so on. The actual clock of
        # each optional write during extendLookahead is not logged.
        suffix=0
        for need,right in enumerate(range(len(seq)-1,0,-1),4):
            length,limit,_,linked=seq[right]
            if need>count or not linked:
                break
            left=seq[right-1]
            value=min(suffix+G*length,limit**2,left[1]**2)
            if value<=left[2]:
                break
            left[2]=suffix=value
    exits=[]
    for i,j in enumerate(ids):
        value=seq[j][2]
        if i+1<len(ids) and ids[i+1]==j:
            value=min(caps[i]**2,value+G*PROFILES[i][1])
        assert (value==0)==(END[i+1] in stops)
        exits.append(value)
    return exits,stops


def squared(d,flatten=True):
    x,empty,caps,slots=base.layout(d)
    exits,stops=reserve(d,caps,slots)
    assert empty<=stops
    rows=[]
    energy=0
    for i,((end,n,*_,gain),goal) in enumerate(zip(PROFILES,exits,strict=True)):
        ceiling=caps[i]**2
        span=n*G
        assert energy<=ceiling and goal<=ceiling and energy<=goal+span
        change=abs(energy-goal)
        high=max(energy,goal)
        if flatten and energy and n>=2 and span<ceiling and change<=span and (span-change)//2<=high//32:
            ceiling=high
        # The exit reservation is an upper bound. Only the attained energy
        # crosses the next compatible junction, including repetitions.
        for k in range(n+int(end in stops)):
            value=min(ceiling,energy+k*G,goal+(n-k)*G)
            pos=end-n+k
            assert (value==0)==(not pos or pos in stops)
            rows.append((pos,slots[i],gain,value))
        energy=min(energy+span,goal)
    return x,rows


def construct(d,flatten=True):
    x,grid=squared(d,flatten)
    rows=[]
    for pos,slot,gain,value in grid:
        v=isqrt(value)
        rows.append((pos,slot,gain,v,v,v))
    return x,rows


def exact(d):
    return [r[4] for r in construct(d)[1]]


def negatives(d,x,rows):
    base.controls(d,x,rows)
    # The changes touch the actual inputs, not the measured rates.
    n=176
    first=next(r for r in d['guards'] if r[1]==n)
    offer=d['rateTrace']['pre'][n-15]
    pub=next(r for r in d['rateTrace']['pub'] if r[1:3]==offer[1:3])
    for row,i in ((first,3),(first,4),(offer,4),(pub,3)):
        row[i]^=1
        try:
            construct(d)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged input',row,i))
        finally:
            row[i]^=1


def check(key,d):
    from solo_block_supply_check import ceiling
    if d['blockFeed']==5880:
        divisor=16 if key.startswith('half/') else 8
        _,_,caps,_=base.layout(d)
        # Compare with queuedEntries, which can differ from the depth at
        # entry to the planner, both protected reads and publication.
        for (_,n,_,q,_,old,count,_),v in zip(d['rateTrace']['pre'],caps,strict=True):
            assert v==ceiling(n,q,old,count,divisor)[0]
    x,rows=construct(d)
    base.compare(d,x,rows)
    negatives(d,x,rows)
    _,old=base.construct(d)
    if key=='join0':
        _,_,caps,slots=base.layout(d)
        exits,_=reserve(d,caps,slots)
        assert exits[159:161]==[31*G,674**2]
        assert exits[172:175]==[1395**2,3196**2,2954**2]
        assert min(exits[173],exits[172]+8*G)==5603145
    prior={r[0]:r[4] for r in old}
    changed=[pos for pos,_,_,_,v,_ in rows if v!=prior[pos]]
    _,free=construct(d,False)
    hump=[(a[0],a[4],b[4]) for a,b in zip(rows,free,strict=True) if a[4]!=b[4]]
    if key=='join0':
        assert changed==[*range(4888,4907),5043] and hump==[(5043,2954,2967)]
        assert (rows[4906][4],rows[4937][4])==(3764,674)
    elif key=='join1':
        assert changed==[*range(4888,4938),4937] and not hump
        assert rows[4937][4]==rows[4938][4]==0
        retirement=next(r for r in d['depths'] if r[0]>x[4936])
        assert retirement[1:3]==[7,6] and retirement[0]<x[4937]
        assert not any(t>x[0] and t<x[-1] and not size for t,_,size,_ in d['depths'])
    else:
        assert not changed and not hump
    print(key,len(rows),rows[4899][4],rows[4906][4],rows[4937][4],len(changed),flush=True)
    return len(rows)


def pairs(folder):
    digest=sha256()
    for tag in ('balance','join','rate'):
        for side in ('0','1'):
            key=tag+side
            raw=(folder/(key+'.json')).read_bytes()
            digest.update(sha256(raw).digest())
            yield key,json.loads(raw)
    assert digest.hexdigest()==PAIR_PIN


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply pairs-dir block-root gap-root supply-root')
    from solo_block_jitter import traces
    folder,*roots=map(Path,sys.argv[1:])
    new=sum(check(key,d) for key,d in pairs(folder))
    old=sum(check(name+'/'+key,d) for name in ('reference','half')
            for key,d in traces(name,*(p/name for p in roots)))
    assert (new,old)==(38359,179006)
    print(new+old,'calls, 408 negative controls, releaseProof=False')
