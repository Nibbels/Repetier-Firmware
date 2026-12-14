"""Reconstruct internal queue arms and interrupt time from heated G1 traces.

This checks the supplied exit reservation and the actual pressure-scale
publications, not the planner that created them. Segment transitions,
retries, error returns and the first arm are outside this calculation.
"""
from collections import Counter
from math import isqrt


def scales(r):
    previous=None
    for v in r['xeBranches']['schedule']:
        if v[1]==21:
            assert previous and previous[1]==22 and previous[0]+2==v[0]
            assert previous[4]==v[4]==0
            scale=previous[2]*256+v[2]
            assert not scale or 1024<=scale<=20480
            yield v[0],scale
        previous=v


def internal(step,scale,fast):
    old=step['before']
    new=step['after']
    g=old['generation']
    a=old['profile']
    m=a['maximumRate']
    assert 0<m<=31250 and 0<a['acceleration']<1024000000
    assert a['remaining']-1==new['profile']['remaining']>0
    assert new['generation']==g and step['consumedGeneration']==g
    left=a['remaining']-2
    drop=2*a['acceleration']
    entry=old['clock']['ticks']
    exit_energy=old['queuedExitEnergy']
    assert entry<=m*m and exit_energy==new['queuedExitEnergy']
    horizon=old['clock']['steps']
    assert horizon==new['clock']['steps']
    cap=exit_energy+(left*drop if horizon else 0)
    if horizon==0xffffffff:
        cap=min(cap,max(exit_energy,entry))
    else:
        assert horizon in (0,(m*m+drop-1)//drop)
    low=max(0,entry-drop)
    high=min(cap,entry+drop,m*m)
    assert low<=high
    target=m*1024//scale if a['primaryAxis']<=1 and scale else m
    end=max(low,min(high,target*target))
    v0,v1=isqrt(entry),isqrt(end)
    assert old['clock']['peak']==new['queuedRate']==v0
    assert new['clock']['ticks']==end and new['clock']['peak']==v1
    assert v0+v1>0
    delay=(32_000_000+v0+v1-1)//(v0+v1)
    assert new['stepIntervalTicks']==delay
    assert step['consumedPeriod']==old['stepIntervalTicks']
    tm=step['timerCommit']
    epoch=tm['compareEpoch']
    assert tm['stepperWaitBefore']==0
    reads=tm['reads']
    assert [v['address'] for v in reads]==[54,132,133,132,133,54,54]
    assert all(not v['value']&2 for v in reads if v['address']==54)
    for i in (1,3):
        lo,hi=reads[i:i+2]
        assert hi['cycle']==lo['cycle']+2
        assert lo['cycle']-epoch==lo['value']+256*hi['value']
    anchor=reads[1]['cycle']-epoch
    guard=reads[3]['cycle']-epoch
    nominal=delay+anchor
    owner,*other=tm['calls']
    assert owner['symbol']=='StepExecutor::performQueueMove()'
    assert int.from_bytes(bytes.fromhex(owner['returnAbiHex']),'little')==owner['returnValue']==nominal
    assert [v['returnValue'] for v in other]==([0] if nominal>=3000 else [])
    assert all(v['symbol']=='StepExecutor::correctionDeadline()' for v in other)
    requested=nominal if nominal<65280 else 32768
    offset=128 if nominal>=3000 else fast
    assert guard+offset<65536
    top=max(requested,guard+offset)
    assert tm['finalTop']==top and tm['stepperWaitAfter']==max(0,nominal-top)
    assert tm['nextCompareEpoch']==epoch+top+1>step['end']
    writes=tm['writes']
    assert [v['address'] for v in writes]==[111,137,136,137,136,111]
    assert [v['value'] for v in writes[1:5]]==[*divmod(61000,256),*divmod(top,256)]
    assert not writes[0]['value']&2 and writes[-1]['value']==writes[0]['value']|2
    return dict(internal=1,clamped=int(top>requested),
                rising=int(entry<end),falling=int(entry>end),
                settledCalls=len(other),targetBelowExit=int(entry<=target*target<=exit_energy),
                shortSlots=int(nominal<3000),
                extraClocks=top-max(requested,guard+128),
                cyclesToReturn=step['end']-step['start'])


def account(r,fast=128):
    assert fast in (128,160)
    assert r['status']=='completed'
    changes=iter(scales(r))
    next_change=next(changes,None)
    scale=0
    spans=r['irqSpans']
    top={v['start']:v for v in spans if not v['nested'] and v['vector']==17}
    nested=Counter()
    for v in spans:
        if v['nested']:
            assert owner<=v['start']<v['end']<=top[owner]['end']
            nested[owner]+=v['end']-v['start']
        else:
            owner=v['start']
    totals=Counter()
    peak=0
    for step in r['newGenerationEnergyBoundaries']['records']:
        if not step['consumedSlots'] or step['before']['generation']!=step['after']['generation']:
            continue
        if step['before']['profile']['remaining']<=1:
            continue
        start=step['start']
        assert top[start]['end']==step['end']
        while next_change and next_change[0]<=start:
            _,scale=next_change
            next_change=next(changes,None)
        assert not next_change or step['end']<=next_change[0]
        one=internal(step,scale,fast)
        own=one['cyclesToReturn']-nested[start]
        assert own>0
        totals.update(one)
        totals['own']+=own
        peak=max(own,peak)
    assert totals['internal']==sum(a['remaining']-1 for a in r['actualPlanner']['activations'][3:])
    totals['peakOwn']=peak
    totals['middleWindow']=central(r)
    return dict(totals)


def central(r):
    # Wall time from quartile to quartile. Count each interrupt once.
    # No interpolation across an unfinished job or a terminal RX drop.
    edges=[e['cycle'] for e in r['actualPlanner']['physicalXYZEdges']
           if e['generation']>0 and e['axis']=='X' and e['value']]
    if not edges:
        edges=[e['cycle'] for e in r['extrusion']['pulses']]
    i,j=len(edges)//4,len(edges)*3//4
    a,b=edges[i],edges[j]

    def overlap(x,y):
        return max(0,min(y,b)-max(x,a))

    totals=Counter()
    for v in r['irqSpans']:
        t=overlap(v['start'],v['end'])
        if v['nested']:
            totals['nested']+=t
        elif v['vector']==17:
            totals['timer1']+=t
        else:
            totals['other']+=t
    fg=sum(overlap(x,y) for x,y in r['actualForeground']['foregroundSlices'])
    assert fg+totals['timer1']+totals['other']==b-a
    own=totals['timer1']-totals['nested']
    assert 0<own<=b-a
    return dict(ticks=b-a,steps=j-i,foreground=fg,timer1Own=own,
                otherIrq=totals['nested']+totals['other'])


def controls(r, fast):
    # Corrupt one item at a time and force a fresh reconstruction.
    seq=r['newGenerationEnergyBoundaries']['records']
    sample=next(s for s in seq if s['consumedSlots'] and
                s['before']['generation']==s['after']['generation'] and
                s['before']['profile']['remaining']>1)
    scale=0
    for at,x in scales(r):
        if at>sample['start']:
            break
        scale=x
    def verify():
        internal(sample,scale,fast)
    verify()
    after=sample['after']
    timer=sample['timerCommit']
    items=[(after['clock'],'ticks'),(after,'stepIntervalTicks'),
           (timer,'finalTop'),(timer['writes'][4],'value'),
           (timer['reads'][3],'value'),(timer,'nextCompareEpoch')]
    for obj,key in items:
        old=obj[key]
        try:
            obj[key]=old^1
            verify()
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted corruption',key))
        finally:
            obj[key]=old
    verify()
    return len(items)
