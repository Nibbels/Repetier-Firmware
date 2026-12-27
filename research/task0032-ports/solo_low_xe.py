"""Recheck the five-window policy across a second set of extrusion ratios."""
from collections import Counter
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch
from solo_low_host import extrusion, host, solo_plateau

DIVISORS=(8,10,12,14,15,17,18,20,24,28,32,40,48,64,6,9,11,13,16,19,21,22,23,26,30,36)
DELAYS=((4000,50000),(3200,150000))
LEADS=[(83000,r) for r in (73000,73300,72900,73100,73200,73400,73500,74000,75000,76000,78000,80000)]
LEADS.extend((round(4000000/(r+.35)),round(4000000/(r+inc+.45)))
             for r,inc in product((32,36,40,44,50,52,54,56),(6,7)))


def replay(root,keys,change):
    import trace_replay as trace
    run=trace.replay
    results=[]
    def record(*args,**kwargs):
        data=run((),schedules=(extrusion(*k) for k in keys))
        for line in data.splitlines():
            if line.startswith('timed '):
                results.append(tuple(map(int,line.split()[1:])))
        return run(*args,**kwargs)
    def variant(text,policy):
        assert policy=='reference'
        return solo_plateau.edit(text) if change else text
    with patch.object(trace,'replay',record),patch.object(host.solo.study,'variant',variant), \
         patch.object(host.solo,'CASES',host.solo.CASES[:1]),patch.object(host.solo,'MIXED',()):
        host.solo.scenarios(root,'reference',True)
    return results


def main(root,archive):
    host.solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    keys=[(d,s,r,i,g) for d,(s,r),(i,g) in product(DIVISORS,LEADS,DELAYS)
          if (d,s,r) not in ((16,83000,73000),(16,83000,73300))]
    assert len(set(keys))==len(keys)==1452
    # Leave out the late interruption to isolate the slow lead-in.
    control=(9,123648,104031,4000,1000)
    keys.append(control)
    a,b=(replay(root,keys,mode) for mode in (False,True))
    changes=Counter()
    for k,x,y in zip(keys,a,b,strict=True):
        assert x[:2]==y[:2]==(20000,round(20000/152.38*280/k[0]))
        if k==control:
            assert x[3:5]==(9,11) and y[3:5]==(18,25)
            print('without late pause',x,y)
        else:
            changes[tuple(i for i in range(2,7) if y[i]>x[i])]+=1
    assert changes=={():1283,(2,):159,(6,):8,(3,4):2}
    assert sum(x!=y for x,y in zip(a[:-1],b[:-1],strict=True))==312
    assert sum(y[-1]<x[-1] for x,y in zip(a[:-1],b[:-1],strict=True))==304
    print(len(keys)-1,changes,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
