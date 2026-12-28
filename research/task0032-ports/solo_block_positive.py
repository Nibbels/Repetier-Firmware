"""Upper bounds on X rises without a positive E pulse on the mixed F5880 path."""
from bisect import bisect_left,bisect_right
from math import isqrt
from pathlib import Path
from zipfile import ZipFile
import sys
import numpy as np
from solo_block_service import (BASE, CAP, CLOCK, G, LARGE, N, PROFILES, Q, SMALL,
                                V_MAX, ceil, lower, timing, transfer)


def energy(h):
    # L is the floor or ceil of the Q16 product. No measured rates
    # are used. A zero at start or restart is also covered.
    first=(h-1)*Q//LARGE+1 if h else 0
    return first**2,ceil((h+1)*Q,SMALL)**2-1


def horizon(slope,credit,first):
    # Seen after X[k] but before X[k+1], with lead <= l. If the
    # balance stays >= 2 thereafter, how far could X get before F?
    # Ignore the first partial gap and every initial gap of a G1.
    starts={end-width for end,width,*_ in PROFILES}
    interior=np.array([k not in starts for k in range(N)],dtype=int)
    last=np.repeat(np.arange(N+1)[:,None],CAP+1,axis=1)
    elapsed=np.zeros_like(last)
    for d in range(1,N+1):
        m=N+1-d
        if d>1:
            # From X[k+d-1] to X[k+d]. The lead can refer to
            # X[k-1], so budget d+1 energy changes.
            speeds=[min(V_MAX,isqrt(energy(h)[1]+(d+1)*slope)) if slope else V_MAX
                    for h in range(CAP+1)]
            elapsed[:m]+=interior[d-1:,None]*np.array([ceil(CLOCK,v)+credit for v in speeds])
        possible=elapsed[:m]<=first
        if not possible.any():
            break
        last[:m]+=possible
    return last


def bound(slope,credit,first):
    # Begin just after any positive E rise at X index i. The residual
    # p is >=0. Without another positive E rise q=p-L can only grow.
    # Also allow the start with p=L=0, and a terminal suffix.
    reach=horizon(slope,credit,first)
    base=np.insert(np.bincount(BASE,minlength=N+1).cumsum(),0,0)
    upper=np.array([energy(h)[1] for h in range(CAP+1)])
    answer=[]
    for h in range(CAP+1):
        low=energy(h)[0]
        # At index i either service is already due within F or the
        # lead at a later p<=1 in the same index is at most h+1.
        end=reach[:,min(h+1,CAP)].copy()
        i=np.arange(N)
        for d in range(1,N+1):
            i=i[(i+d<=N)&(i+d<=end[i])]
            if not len(i):
                break
            k=i+d
            # A visit to p<=1 at index k forces this lead cap. Omit
            # both endpoint bookings. Previous/next lead index may
            # differ by up to d+1. A negative pulse only tightens it.
            cap=np.minimum(CAP,h+1-(base[k]-base[i+1]))
            ok=cap>=0
            if slope:
                ok &= low<=upper[cap.clip(min=0)]+(d+1)*slope
            picks=i[ok]
            end[picks]=np.maximum(end[picks],reach[k[ok],cap[ok]])
        length=end-np.arange(N+1)
        answer.append((int(length.max()),h,int(length.argmax())))
    return max(answer),answer


def direct(i,h,slope,credit,first,*,start=False):
    # Independent scalar scan at selected origins. Recount each geometry
    # window, and walk the remaining deadline to the next excluded edge.
    starts={end-width for end,width,*_ in PROFILES}
    left=0 if start else bisect_right(BASE,i)
    end=k=i
    while k<=end and k<N:
        count=max(0,bisect_left(BASE,k)-left)
        limit=min(CAP,1+h-count)
        if limit<0:
            break
        v0=max(0,(h-1)*Q//LARGE+1)
        if slope:
            minimum=isqrt(max(0,v0*v0-slope*(k-i+1)))
            if minimum*SMALL//Q>limit:
                k+=1
                continue
        top=((limit+1)*Q-1)//SMALL
        remaining=first
        for j in range(k,N):
            if j>k and j not in starts:
                v=min(V_MAX,isqrt((top+1)**2-1+(j-k+2)*slope)) if slope else V_MAX
                remaining-=(CLOCK+v-1)//v+credit
                if remaining<0:
                    break
            end=max(end,j+1)
        k+=1
    return end-i


def check_paths(block,gap,supply,phase):
    from itertools import chain
    from solo_block_finish import records
    from solo_block_jitter import traces
    total=0
    for key,d in chain(traces('reference',block,gap,supply),records(phase)):
        if d['blockFeed']!=5880:
            continue
        x=[t for t,axis,sign,rise,*_ in d['pulses']
           if t>d['commands'][7] and axis==0 and sign and rise]
        assert len(x)==N and all(a<b for a,b in zip(x,x[1:]))
        positive=[bisect_right(x,t) for t,sign,rise,*_ in d['extruder'] if sign==1 and rise]
        assert len(positive)>=len(BASE) and positive[0]==1
        edges=[0,*positive,N]
        assert max((b-a,a,b) for a,b in zip(edges,edges[1:]))==(73,1472,1545)
        total+=1
    assert total==23
    print(total,'reference jobs, observed maximum 73 X rises, releaseProof=False')


def run(root,archive,*folders):
    credit=lower(root,archive)[17]
    with ZipFile(archive) as z:
        _,price=timing(z)
    first=price['first']
    assert first==19585 and credit==338
    for slope,prefix,expected in [(None,0,342),(G,0,209),(G,credit,209),(transfer(),credit,216)]:
        peak,rows=bound(slope,prefix,first)
        assert peak[0]==expected
        for gap,h,i in rows:
            assert direct(i,h,slope,prefix,first)==gap
        first_gap=direct(0,0,slope,prefix,first,start=True)
        assert first_gap==(10 if slope else 27)
        print(slope,prefix,peak,'from rest',first_gap,flush=True)
    print('4 envelopes, 140 scalar checks, releaseProof=False')
    if folders:
        check_paths(*folders)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,7):
        raise SystemExit('Supply clean source at 1b16d032 and Arduino #2995 ZIP, optionally reference block/gap/supply and phase directories')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
