"""Reproduce sub-eight supply increments in the real Solo host planner."""
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch
from solo_rise_build import edit
import solo_pacing as solo

RAMPS=(73000,73300)
N=5000


def command(ramp,count=N,steps=4,fast_at=950,fast=1000,seed=83000,extrude=False):
    assert count*steps<30000
    words=[1,count,0,20 if extrude else 0,0,10,0,0,0,0]
    for i in range(1,count+1):
        if i>1:
            words.append(seed if i<=9 else ramp if i<fast_at else fast)
        x=i*steps/152.38
        words.extend((x,10,x/16 if extrude else 0,5880))
    return ' '.join(map(str,words))+'\n'


def sample(root,schedules,changed):
    import trace_replay
    replay=trace_replay.replay
    cases=[]
    def record(*args,**kwargs):
        # Use the same one-tool setup, without the template's 96-line
        # summary assumptions. The normal control still runs separately.
        extra=replay((),schedules=schedules)
        rows=[]
        for line in extra.splitlines():
            if line.startswith('window '):
                rows.append(tuple(map(int,line.split()[1:])))
            if line.startswith('timed '):
                cases.append((rows,tuple(map(int,line.split()[1:]))))
                rows=[]
        assert not rows and len(cases)==len(schedules)
        return replay(*args,**kwargs)
    def variant(text,policy):
        if changed:
            text=edit(text)
        mark='    const uint8_t queued=PrintLine::queue.count();'
        return solo.study.replace(text,mark,mark+"""
    std::printf("window %u %u %u %u %u %u %u %u\\n",
        unsigned(HAL::timeInMilliseconds()), unsigned(n), unsigned(move.stepProfile.vMax),
        unsigned(queued), unsigned(supply.rate), unsigned(supply.count),
        unsigned(HAL::timeInMilliseconds()-supply.windowStart), unsigned(supply.steps));""")
    with patch.object(trace_replay,'replay',record),patch.object(solo.study,'variant',variant), \
         patch.object(solo,'CASES',solo.CASES[:1]),patch.object(solo,'MIXED',()):
        solo.scenarios(root,'reference',True)
    return cases


def inspect(ramp,ref,test):
    base,old=ref
    trial,new=test
    assert old[:6]==new[:6] and old[:5]==(20000,0,0,9,13)
    assert len(base)==len(trial)==N and all(r[1]==4 for r in base+trial)
    change=next(i+1 for i,(a,b) in enumerate(zip(base,trial,strict=True)) if a!=b)
    assert change=={73000:794,73300:962}[ramp]
    assert (trial[:949]==base[:949])==(ramp==73300)
    assert base[8][5:]==(8,664,28) and base[9][4]==48
    cut=change-2
    _,_,v,q,r,c,age,prev=base[cut]
    assert (q,c,prev)==(39,8,28) and v==r+r//8
    assert 0<32000//age-r<8 and trial[cut+1][4]==r+1
    assert new[-1]<old[-1] and trial[-1][4]>1500
    if ramp==73000:
        assert all(m[1:5]==(4,54,39,48) for m in base[949:])
        wins=Counter(m[6] for m in base[949:] if m[5]==8)
        assert set(wins)=={592,593} and sum(wins.values())==506
        assert {32000//x for x in wins}=={53,54}
        print('full windows',dict(wins))
    print(ramp,'first difference',change,'previous',base[cut],'last',base[-1],trial[-1],old,new)


def main(root,archive):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    schedules=[command(ramp) for ramp in RAMPS]
    schedules.extend(command(ramp,extrude=True) for ramp in RAMPS)
    first,second=[sample(root,schedules,x) for x in (False,True)]
    for i,ramp in enumerate(RAMPS):
        inspect(ramp,first[i],second[i])
        a,b=first[i+2],second[i+2]
        print('with E',ramp,a[-1],b[-1],a[0][-1],b[0][-1])
        assert a[-1][:6]==b[-1][:6] and a[-1][:5]==(20000,2297,5,9,12)
        assert a[-1][-1]>b[-1][-1] and a[0][-1][4]==b[0][-1][4]==3993


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
