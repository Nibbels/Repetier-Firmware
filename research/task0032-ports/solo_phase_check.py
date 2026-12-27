"""Reproduce the alternating-interval experiment and transition failures."""
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch
import solo_phase_build
from solo_burst_check import controls, schedule
from solo_low_host import host, solo_plateau, extrusion
from solo_space_host import build, run
from solo_transitions import check, REFERENCE

PHASE=((3345410884,478,72,0,0),(3191581542,597,72,0,0),(2847179551,717,72,0,0),
       (2787879198,836,72,0,0),(2264320676,954,72,5,0))

# cases, unchanged, faster, more E reversals / drains / stops / worst gap / time
EXPECTED={'switch':(264,0,244,86,0,1,0,20),
          'length':(216,0,186,12,0,0,0,30),
          'constant':(48,27,21,0,0,0,0,0),
          'stress':(324,54,270,0,45,52,45,0),
          'fixed':(248,248,0,0,0,0,0,0)}


def transition(n,start,step,e,count,spacing,index,gap):
    words=[1,count,0,20,0,10,0,0,0,0]
    for i in range(1,count+1):
        if i>1:
            words.append(83000 if i<=9 else 73000 if i<950 else spacing)
        n2=max(0,i-start+1)
        x=((i-n2)*n+n2*step)/152.38
        assert x<190
        words.extend((x,10,n2*e/280,5880))
    if index:
        offset=14+5*(index-2)
        assert 949<index<=count and words[offset]==spacing
        words[offset]=gap
    return ' '.join(map(str,words))+'\n'


def keys(kind):
    if kind=='switch':
        for n,start,e in product((2,3,4),(1100,1500,2400,3200,4000,4800),(.05,.5,1,1.5)):
            if e>n/2:continue
            for where,gap in [(0,0),(start,50000),(start+100,150000),(start+100,500000)]:
                yield (n,start,n,e,5000,1000,where,gap)
    if kind=='length':
        for n,start,step,e in product((2,4),(1200,2400,3200),(2,4,8,16),(0,.5,1)):
            for gap in (1000,50000,150000):
                yield (n,start,step,e,start+400,1000,start,gap)
    if kind=='constant':
        for n,spacing in product((2,3,4), (500,1000,4000,5000,8000,10000,15000,20000,25000,30000,35000,40000,50000,60000,70000,73000)):
            yield (n,5001,n,0,5000,spacing,0,0)
    if kind=='stress':
        for n,i,s in product((2,3,4),(3200,4000,5800),(500,1000,4000,5000,10000,60000)):
            for g in (50000,150000,275000,500000,1000000,2000000):
                yield (n,6001,n,0,6000,s,i,g)

    if kind=='fixed':
        for n,e,(i,w),s in product((2,3,4),(.05,.1,.25,.5,.75,.9,.95,1,1.05,1.25,1.5,2),
                                   ((4000,50000),(3200,150000),(4800,500000),(4800,1000000)),(1000,4000)):
            if e<=n/2:
                yield n,e,i,w,5000,s


def compare(a,b,kind):
    job=schedule if kind=='fixed' else transition
    result=[]
    for args in keys(kind):
        data=job(*args)
        x,y=(run(binary,data,False) for binary in (a,b))
        assert x[:2]==y[:2]
        result.append((x,y))
    score=(len(result),sum(x==y for x,y in result),sum(x[6]>y[6] for x,y in result),
           *(sum(x[i]<y[i] for x,y in result) for i in range(2,7)))
    print(kind,score,flush=True)
    assert score==EXPECTED[kind]


def test(root,archive,mode):
    if mode in ('2','3','4','pauses','ratios'):
        host.solo.verify(root,archive)
        sys.path.insert(0,str(root/'research/task0044-lookahead'))
        with patch.object(solo_plateau,'edit',solo_phase_build.edit):
            controls(root,mode)
        return
    with build(root,archive) as a,build(root,archive,solo_phase_build.edit) as b:
        if mode=='witness':
            check(a,REFERENCE)
            check(b,PHASE)
            control=extrusion(9,123648,104031,4000,1000)
            assert run(a,control,False)==run(b,control,False)
        else:
            for group in EXPECTED if mode=='mixed' else (mode,):
                compare(a,b,group)
    print(mode,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4 or sys.argv[3] not in ('2','3','4','pauses','ratios','witness','mixed',*EXPECTED):
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip 2|3|4|pauses|ratios|witness|mixed')
    test(*(Path(x).resolve() for x in sys.argv[1:3]),sys.argv[3])
