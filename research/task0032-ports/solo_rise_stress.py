"""Hold delivery steady or pause it again after entering the 1 ms burst."""
from pathlib import Path
import sys
from itertools import product
from solo_rise_host import command, sample, solo, RAMPS


def schedules():
    cases=[]
    jobs=[]
    for ramp,e in product(RAMPS,(False,True)):
        for later,wait in [(0,ramp),(0,1000),*product((1000,1200,1800),(200000,275000,500000,1000000,2000000,3000000))]:
            words=command(ramp,count=2000,extrude=e,fast=ramp if wait==ramp else 1000).split()
            if later:
                offset=14+5*(later-2)
                assert words[offset]=='1000'
                words[offset]=str(wait)
            jobs.append(' '.join(words)+'\n')
            cases.append((ramp,e,later,wait))
    for ramp,e,later,wait in product(RAMPS,(False,True),(2400,3200,4000,4800),
                                       (50000,100000,150000,200000,275000,500000)):
        words=command(ramp,count=5000,extrude=e).split()
        offset=14+5*(later-2)
        assert words[offset]=='1000'
        words[offset]=str(wait)
        jobs.append(' '.join(words)+'\n')
        cases.append((ramp,e,later,wait))
    return cases,jobs


def main(root,archive):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    cases,jobs=schedules()
    raw,new=[sample(root,jobs,mode) for mode in (False,True)]
    counts=[]
    for k,(_,a),(_,b) in zip(cases,raw,new,strict=True):
        assert a[:2]==b[:2] and a[0]==(8000 if k[2]<2000 else 20000)
        counts.append([x-y for x,y in zip(b[2:],a[2:])])
        if not k[2] or any(x>y for x,y in zip(b[2:-1],a[2:-1])):
            print(k,a,b)
    assert len(counts)==176
    assert all(row[4]<0 for row in counts)
    for ramp in RAMPS:
        i=cases.index((ramp,True,4000,50000))
        assert raw[i][1][2:5]==(5,9,12) and new[i][1][2:5]==(10,9,15)
        assert raw[i][1][5]==new[i][1][5]
        i=cases.index((ramp,True,3200,150000))
        assert raw[i][1][2:5]==(5,9,12) and new[i][1][2:5]==(7,10,13)
    for label,group in [('short',counts[:80]),('long',counts[80:])]:
        expected=(4,9,7,14) if label=='short' else (20,12,15,18)
        assert tuple(sum(r[j]>0 for r in group) for j in range(4))==expected
        for j,key in enumerate(('reverse','drains','stops','gap','elapsed')):
            changes=[r[j] for r in group]
            print(label,key,sum(x>0 for x in changes),sum(x<0 for x in changes),max(changes),min(changes))
    for delay in (50000,100000,150000,200000,275000,500000):
        part=[r for k,r in zip(cases[80:],counts[80:],strict=True) if k[-1]==delay]
        assert len(part)==16
        print('at',delay,[sum(r[j]>0 for r in part) for j in range(5)])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
