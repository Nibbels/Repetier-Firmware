"""Reprice adjacent X pairs without consuming periods or editing the linked simulator.
Call measure(row) from the Task0032 heated all75 trace after the existing assertions.
"""
from bisect import bisect_right
from collections import Counter
import json


def matching(costs):
    # Maximal count of disjoint consecutive pairs, minimal erased foreground
    # among all maximum-cardinality solutions (lexicographically).
    two=one=(0,0)
    for charge in costs:
        offer=(two[0]+1,two[1]-charge)
        two,one=one,max(one,offer)
    return (one[0],-one[1])


def pair_gain(values):
    two=one=0
    for gain in values:
        two,one=one,max(one,two+gain)
    return one


def controls():
    assert pair_gain([8,17,8])==17 and pair_gain([5,-25,7])==12
    assert matching([])==(0,0)
    assert matching([80,30])==(1,30)
    assert matching([30,1,100])==(2,130)
    assert matching([1,100,10,5])==(2,6)


def measure(row):
    controls()
    board=row['board']
    edges=[r for r in row['actualPlanner']['physicalXYZEdges'] if r['axis']=='X' and r['value']]
    periods=row['armedPrimaryPeriods']
    assert [r['generation'] for r in edges]==[p['generation'] for p in periods]
    top=[]
    nested=[]
    for r in row['irqSpans']:
        assert 0<r['end']-r['start']
        if not r['nested']:
            if top:assert top[-1]['end']<=r['start']
            top.append(r)
            nested.append([])
        else:
            assert top and top[-1]['vector']==17 and r['vector']!=17
            assert top[-1]['start']<=r['start']<r['end']<=top[-1]['end']
            nested[-1].append((r['start'],r['end']))
    for chunk in nested:
        chunk.sort()
        assert all(g[1]<=h[0] for g,h in zip(chunk,chunk[1:]))
    starts=[r['start'] for r in top]
    groups={}
    active=[]
    for e,p in zip(edges,periods):
        tag=e['generation']
        if not 79<=tag<=206:continue
        pos=bisect_right(starts,e['cycle'])-1
        assert e['sign']==1 and pos>=0 and top[pos]['vector']==17
        a,m,b=starts[pos],e['cycle'],top[pos]['end']
        assert a<m<b and p['period']>=1401
        sub=nested[pos]
        assert all(y<=m or x>=m for x,y in sub)
        pre=m-a-sum(y-x for x,y in sub if y<=m)
        post=b-m-sum(y-x for x,y in sub if x>=m)
        assert pre>=381 and post>=(292 if board=='RF1000' else 289)
        active.append((tag,pos,pre,post,m,p['period']))
        groups.setdefault(tag,[]).append(len(active)-1)
    assert len(active)==1219 and list(groups)==list(range(79,207))
    assert Counter(map(len,groups.values()))=={9:61,10:67}
    foreground=[]
    own=[]
    for prior,nxt in zip(active,active[1:]):
        p,q=prior[1],nxt[1]
        assert p<q and all(t['vector']!=17 for t in top[p+1:q])
        idle=top[q]['start']-top[p]['end']-sum(t['end']-t['start'] for t in top[p+1:q])
        assert idle>=0 and nxt[4]-prior[4]>=nxt[5]+318
        foreground.append(idle)
        own.append(prior[3]+nxt[2])
    timers=[a+b for _,_,a,b,_,_ in active]
    seams=[k for k in range(len(active)-1) if active[k][0]!=active[k+1][0]]
    assert len(seams)==127
    jump=[own[i] for i in seams]
    totals=dict(seamOwn=sum(jump),minSeam=min(jump),maxSeam=max(jump),
                seamInteractions=len(jump),
                minSeamForeground=min(foreground[i] for i in seams),
                gainIfCrossed=sum(max(0,x-1401) for x in jump),
                freeCrossPairs=sum(timers)-pair_gain(x-1401 for x in own),
                freeCrossAny=sum(timers)-sum(max(0,x-1401) for x in own))
    assert totals['seamInteractions']==127 and totals['minSeam']>1401
    lo,hi=active[0][1], active[-1][1]
    slab=top[hi]['end']-top[lo]['start']
    assert slab==sum(foreground)+sum(t['end']-t['start'] for t in top[lo:hi+1])
    assert sum(own)+active[0][2]+active[-1][3]==sum(timers)

    # Strip all individual steps' own costs never needed inside a hypothetical
    # grouped implementation. First and final boundary costs must be unchanged.
    # Nesting may fill all waiting time. Additional services outside groups,
    # CPU re-entry and interrupt contention get zero extra charge.
    budget=128*19*800
    edgefloor=673 if board=='RF1000' else 670
    cases=[]
    for cut in (0,1):
        inside=[indices[1:-1] if cut else indices for indices in groups.values()]
        slots=[idx for indices in inside for idx in indices[:-1]]
        counts=[matching([foreground[idx] for idx in indices[:-1]]) for indices in inside]
        erased=sum(v[1] for v in counts)
        pairs=sum(v[0] for v in counts)
        assert pairs==(451 if cut else 579)
        # Exact minimum prefix+post for each solo handler; for grouped pairs
        # only the prefix up to the first X and suffix after the second remain.
        floors=(1219-pairs)*edgefloor+pairs*1401
        # Same dynamic first/last bodies, only pairs between the inner slots.
        # Best arrangement at maximum pair count under that stronger premise.
        specific=[matching([1401-own[idx] for idx in indices[:-1]]) for indices in inside]
        assert all(a[0]==b[0] for a,b in zip(counts,specific))
        conditional=sum(timers)+sum(cost for _,cost in specific)
        assert conditional>=floors
        # Replacing a boundary removes at most the preceding measured tail
        # and next measured entry up to SBI. Give all code between two X rises
        # away apart from the mandatory spacing. No other IRQ or foreground
        # costs are included. Optional groups do not cross a generation.
        savings=[[own[i]-1401 for i in indices[:-1]] for indices in inside]
        optional=sum(timers)-sum(pair_gain(v) for v in savings)
        unbounded=sum(timers)-sum(max(0,x) for v in savings for x in v)
        assert unbounded<=optional<=conditional
        cases.append(dict(interiorOnly=bool(cut),pairs=pairs,
                          observedZero=sum(foreground[i]==0 for i in slots),
                          observedMin=min(foreground[i] for i in slots),
                          erasedIfUnchanged=erased,conditional=conditional,
                          floor=floors,available=budget-floors,
                          maxGroupTwo=optional,maxGroupAny=unbounded))
    # These are reviewed negative results. An improved observation should
    # force a new review. This is not a permanent success threshold.
    assert cases[0]['maxGroupAny']>budget and cases[0]['observedMin']>0
    assert cases[0]['maxGroupAny']-totals['gainIfCrossed']==totals['freeCrossAny']
    assert totals['freeCrossAny']<=totals['freeCrossPairs']<=cases[0]['maxGroupTwo']
    result=dict(board=board,elapsed=slab,foreground=sum(foreground),seams=totals,
                own=sum(timers),minPre=min(v[2] for v in active),
                minPost=min(v[3] for v in active),minOwn=min(timers),
                noPairFloor=edgefloor*1219,
                measuredPeriodMin=min(v[5] for v in active),
                cases=cases,releaseProof=False)
    print('PAIR',json.dumps(result,sort_keys=True),flush=True)
    return result


if __name__=='__main__':
    from pathlib import Path
    import runpy
    import sys
    from unittest.mock import patch
    import g1_stream_linked as stream

    if not __debug__ or len(sys.argv)!=5 or sys.argv[-1]!='all75':
        raise SystemExit('Run with assertions on the complete all75 V1 trace')
    trial=stream.trial
    rows=[]
    def inspect(*args, **kw):
        row=trial(*args, **kw)
        result=measure(row)
        rows.append(result)
        return row

    with patch.object(stream,'trial',inspect):
        runpy.run_path(str(Path(__file__).with_name('task0032-v1-rate.py')),run_name='__main__')
    assert rows and {r['board'] for r in rows}=={sys.argv[-2]}

