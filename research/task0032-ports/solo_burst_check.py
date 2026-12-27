"""Measure motion left before a timed G1 and compare it with the actual interruption."""
from collections import Counter
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch
import solo_burst
from solo_low_host import travel, schedules, XE, extrusion, run, solo_plateau, host
import solo_low_xe

# Deliberately cut before the selected G1. The executor now drains the identical
# prefix with no further input. Timer1 wins ties in the normal timed replay.
OBSERVE=r"""
    const uint64_t cut=elapsedCpu;
    uint64_t locked=0;
    const unsigned depth=ring.count();
    assert(depth);
    uint8_t idx=ring.writeIndex();
    MoveQueue::previousIndex(idx);
    const unsigned vmax=ring.slot(idx).stepProfile.vMax;
    const unsigned left=unsigned(x-x0step-xyPulseRise[X_AXIS]);
    while (ring.count()) {
        auto old=ring.count();
        tick();
        if (old==3 && ring.count()==2) locked=elapsedCpu-cut;
    }
    std::printf("cut %llu %u %u %u %llu %llu\n",(unsigned long long)cut,depth,vmax,left,
        (unsigned long long)locked,(unsigned long long)(elapsedCpu-cut));"""


def schedule(n,e,index,gap,count,spacing):
    words=host.command(73000,count=count,steps=n,fast=spacing,extrude=bool(e)).split()
    if e:
        for i in range(count):
            words[12+5*i]=str((i+1)*e/280)
    if index<=count:
        field=14+5*(index-2)
        assert words[field]==str(spacing)
        words[field]=str(gap)
    return ' '.join(words)+'\n'


def episodes(keys):
    for n,e,i,w,c,s in keys:
        yield schedule(n,e,i,w,c,s)


def replays(root,keys,change):
    import trace_replay as trace
    replay=trace.replay
    results={}
    def record(*args,**kwargs):
        path=trace.HERE/'trace_replay.inc'
        # solo.scenarios installs a temporary fixture next to its test overlay.
        assert path.resolve().parent!=root/'research/task0044-lookahead'
        text=path.read_text()
        path.write_text(host.solo.study.replace(text,'    while (ring.count()) tick();',OBSERVE))
        try:
            output=replay((),schedules=episodes(keys))
        finally:
            path.write_text(text)
        cuts=[tuple(map(int,l.split()[1:])) for l in output.splitlines() if l.startswith('cut ')]
        totals=[tuple(map(int,l.split()[1:])) for l in output.splitlines() if l.startswith('timed ')]
        for k,r,t in zip(keys,cuts,totals,strict=True):
            n,e,i,w,c,s=k
            assert r[0]+r[-1]==t[-1] and t[0]==n*c and r[-2]<=r[-1]
            assert abs(t[1]-e*c)<=0.501
            results[k]=(r,t)
        return replay(*args,**kwargs)
    def variant(text,policy):
        assert policy=='reference'
        return solo_burst.edit(text) if change else text
    with patch.object(trace,'replay',record),patch.object(host.solo.study,'variant',variant), \
         patch.object(host.solo,'CASES',host.solo.CASES[:1]),patch.object(host.solo,'MIXED',()):
        host.solo.scenarios(root,'reference',True)
    return results


def costs(root,xe):
    if xe:
        cases=[(n,e,i,w,5000,s) for n,e,(i,w),s in product((2,3,4),(.05,.1,.25,.5,.75,.9,.95,1,1.05,1.25,1.5,2),
                 ((4000,50000),(3200,150000),(4800,500000),(4800,1000000)),(1000,4000)) if e<=n/2]
    else:
        cases=[(n,0,i,w,6000,s) for n,i,w,s in product((2,3,4),(3200,4000,5800),
                 (50000,150000,275000,500000,1000000,2000000),(500,1000,4000,5000,10000,60000))]
    def cut(k):
        n,e,i,w,c,s=k
        return (n,e,i,0,i-1,s)
    keys=cases+sorted(set(map(cut,cases)))
    old,new=(replays(root,keys,m) for m in (False,True))
    changes=Counter()
    for k in cases:
        b=old[cut(k)][0]
        t=new[cut(k)][0]
        x=old[k][1]
        y=new[k][1]
        delta=tuple(j for j in range(2,7) if y[j]>x[j])
        at=16*k[3]
        kind='empty' if at>=t[-1] else ('locked' if at>=t[-2] else 'available')
        changes[kind,delta]+=1
        if k in ((4,0,5800,500000,6000,1000),(4,1,4800,1000000,5000,1000)):
            print(k,b,x,t,y)
    print(len(cases),changes)
    if not xe:
        assert changes=={('available',()):291,('empty',(3,4,5)):27,('empty',(3,4)):3,('locked',(4,)):3}
        assert sum(new[k][1][-1]<old[k][1][-1] for k in cases)==162
    else:
        assert len(cases)==248
        assert sum(v for (kind,d),v in changes.items() if d)==30
        assert tuple(sum(v for (kind,d),v in changes.items() if j in d) for j in range(2,7))==(23,0,4,2,8)
        assert all(kind=='locked' for kind,d in changes if 4 in d)


def controls(root,mode):
    if mode=='ratios':
        keys=[(d,s,r,i,g) for d,(s,r),(i,g) in product(solo_low_xe.DIVISORS,solo_low_xe.LEADS,solo_low_xe.DELAYS)]
        old,new=(solo_low_xe.replay(root,keys,m) for m in (False,True))
        assert old==new and len(old)==1456
    else:
        if mode=='pauses':
            cases,jobs=schedules()
            keys=cases+list(XE)
            jobs.extend(extrusion(*k) for k in XE)
        else:
            keys,jobs=zip(*travel(int(mode)),strict=True)
        old,new=(dict(run(root,keys,jobs,m)) for m in ('ref','plateau'))
        assert all(old[k][0][:6]==new[k][0][:6] and new[k][0][-1]<=old[k][0][-1] for k in keys)
        faster={k for k in keys if new[k][0][-1]<old[k][0][-1]}
        if mode=='pauses':
            assert len(keys)==180 and len(faster)==86
        else:
            assert faster=={k for k in keys if old[k][2]}
            assert len(faster)=={2:217,3:166,4:114}[int(mode)]
            assert not any(v[2] for v in new.values())
        print('faster',len(faster))
    print(mode,len(keys),'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4 or sys.argv[3] not in ('2','3','4','pauses','ratios','x','xe'):
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip 2|3|4|pauses|ratios|x|xe')
    root,archive=(Path(x).resolve() for x in sys.argv[1:3])
    host.solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    mode=sys.argv[3]
    if mode in ('x','xe'):
        costs(root,mode=='xe')
    else:
        with patch.object(solo_plateau,'edit',solo_burst.edit):
            controls(root,mode)
