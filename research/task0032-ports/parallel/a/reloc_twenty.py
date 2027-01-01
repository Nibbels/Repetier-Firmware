"""Shared release bound before the first hot CLI. Requires the validated
reloc_six and reloc_bound traces. Use assertions. No release verdict.
"""
from bisect import bisect_left
import json
from pathlib import Path
import sys

import reloc_fg as fg
from reloc_six import files, digest, PROFILES


def project(d,raw):
    times = {row[0]:row[3] for row in raw}
    irq = d['rows']
    starts = {k:[row[1] for row in v] for k,v in irq.items()}
    for i in range(len(d['grants'])):
        r,n = d['controllers'][i]
        if r not in times:
            assert i<3 and not n
            continue
        end = d['temperatures'][2*i][0]
        subset = {k:v[bisect_left(starts[k],r):bisect_left(starts[k],end)]
                  for k,v in irq.items()}
        cost,slots = fg.grant.project(subset,r,end,times[r])
        assert slots == sorted(set(slots)) and slots[-1] < cost[0]
        prefix = [t for t in slots if 640<t<6660]
        missing = fg.grant.missed(prefix,9)
        assert min(missing)==missing[-1]
        yield cost[0], missing[-1],sum(t>=6660 for t in slots),slots[-5]


def inspect(a,b):
    first,second = files(a),files(b)
    digest(first)
    digest(second)
    assert not a.samefile(b)
    rows=[]
    for name in PROFILES:
        def read(k):
            raw=first[k].read_bytes()
            assert raw==second[k].read_bytes()
            return json.loads(raw)
        rows.extend(project(read(name),read(name+'.open')))
    assert len(rows)==384
    minima=tuple(map(min,zip(*rows)))
    assert minima==(6690,113,20,6683)
    print('prefix',len(rows),minima,flush=True)
    return minima


def allowance(n,prior,current,F=6690,writes=10,count=3):
    """If >=3 remain, k<=n-3 are complete and s<phase+640k."""
    fixed=F+74*writes+count*prior+current
    return min((fixed+82*k+232*max(0,(k-1)*640//4096)-640*k,k)
               for k in range(n-2))


def arrivals(prefix):
    F,holes,slots,_=prefix
    # Nominal CTC or any earlier effective flags. Use wall time
    # including uncertainty; do not assume three nominal periods in
    # the presence of a TOP extension or coalescing.
    assert slots>=2 and 6660>2*(3001+4)
    few=6660+(holes-9)*61
    assert few==13004
    # First of the last two protected opening opportunities. All ten
    # TX and two earlier regular T1 have finished in this branch.
    t=6660+10*74+2*285
    assert t==7970
    for want in (9,10):
        k=min(19,t//640)-3
        assert k==want
        t=6660+10*74+2*285+k*82+232*max(0,(k-1)*640//4096)
    assert t==9022>3*(3001+4)
    result={}
    for tag,a,b,phase in (('X',285,901,164),('idle',517,339,298)):
        budgets=[allowance(n,a,b,F) for n in range(3,21)]
        assert budgets[-1]==(phase,17)
        assert budgets[-2]==(phase+558,16)
        assert all(x>=640 for x,k in budgets[:-1])
        assert all(allowance(n,a,b,F,count=2)[0]>=640 for n in range(3,19))
        assert few>phase+17*640
        # Independently enumerate the amount paid through each
        # number of earlier receptions, including all 640 phases.
        for n in range(3,21):
            for x in range(1,641):
                possible=[]
                for k in range(n-2):
                    flags=sum(4096*j <= 1+(k-1)*640 for j in (1,2,3))
                    spent=F+740+3*a+b+82*k+232*flags
                    if spent < x+640*k:
                        possible.append(k)
                assert bool(possible)==(n==20 and x>phase)
                if possible:assert possible==[17]
        # Removing one charged service from the narrow 20-end case
        # is not licensed by the equality at the boundary.
        assert allowance(20,a,b,writes=9)[0]==phase-74
        assert allowance(20,a,b,count=2)[0]==phase-a
        assert allowance(20,a,b,F=F-1)[0]==phase-1
        result[tag]=phase
    # C's five post-idle windows, using only wire and F/TX counts.
    # No claim these windows actually take either ISR edge.
    for n,x,q,f in ((4,39,15,6704),(11,480,18,6698),(17,81,19,6704),
                    (20,137,19,6704),(9,316,17,6698)):
        assert q>=10 and f>=F
        for tag,a,b in (('X',285,901),('idle',517,339)):
            assert x<=allowance(n,a,b)[0]
    print('few',few,'third',t,'phase',result,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit(__doc__)
    arrivals(inspect(*map(Path,sys.argv[1:])))
